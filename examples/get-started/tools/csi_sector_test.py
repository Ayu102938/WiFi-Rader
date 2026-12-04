#!/usr/bin/env python3
# -*-coding:utf-8-*-

# SPDX-FileCopyrightText: 2021-2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#
# Modified by Ayu102938
# - 2026-12-04: Added.  The other tools read the receiver as a single link;
#   a fan of transmitters needs the packets split by sender MAC before the
#   per-link scores mean anything, and an accuracy experiment needs labeled
#   captures plus a report, which no tool did.
#
"""Labeled per-link capture and accuracy report for the fan setup.

The receiver serves every transmitter whose MAC starts with the configured
prefix and prints that MAC on each ``CSI_DATA`` line, so the stream of a fan
is several links interleaved.  This tool

* splits the stream per transmitter MAC and keeps one ``MotionDetector`` per
  link (the score is the variance of the gain-normalized amplitude, so it is
  comparable across links),
* records labeled snapshots of those scores while a person stands at a known
  place (``record``), and
* turns a capture into an accuracy figure and a confusion matrix
  (``report``).

Collect ground truth with one label per position, repeated in several rounds
so that ``report`` can hold a round out and still score it::

    python csi_sector_test.py record -p /dev/ttyACM0 -o fan.csv \
        --labels empty,left,center,right --seconds 20 --rounds 3
    python csi_sector_test.py report fan.csv

Labels are free text and may be angles (``-45,-30,0,30,45``).

The capture is one row per link per ``--sample-interval`` seconds, so a run
can be analyzed without the raw CSI (which would be hundreds of megabytes).
"""

import argparse
import csv
import sys
import time

import numpy as np

from csi_common import (PacketStats, Progress, SerialOpenError, fmt_opt,
                        iter_csi_packets, open_serial)
from csi_detectors import MotionDetector

SAMPLE_INTERVAL = 0.25      # seconds between recorded snapshots
CSV_COLUMNS = ['timestamp', 'round', 'label', 'link', 'score', 'smoothed',
               'rssi']


def link_name(mac):
    """Short display name for a transmitter MAC: its last two bytes.

    The boards are flashed with sequential MACs, so the tail is what
    distinguishes ``...:00:01`` from ``...:00:02`` on screen.
    """
    parts = (mac or '').strip().split(':')
    if len(parts) >= 2 and parts[-1] and parts[-2]:
        return ('%s:%s' % (parts[-2], parts[-1])).upper()
    return parts[-1].upper() if parts and parts[-1] else '??'


class LinkBank:
    """One motion score per transmitter MAC.

    Every detector keeps its own sliding window, so a transmitter that sends
    half as often is not penalized: the score is always computed over that
    link's own last ``window`` packets.
    """

    def __init__(self, window=300, edge_skip=10, subcarriers=None):
        self.window = window
        self.edge_skip = edge_skip
        self.subcarriers = subcarriers
        self.detectors = {}         # mac -> MotionDetector
        self.latest = {}            # mac -> last metrics dict
        self.packet_count = {}      # mac -> packets used
        self.last_rssi = {}         # mac -> RSSI of that link's last packet

    def update(self, row, amplitude, rssi):
        """Feed one packet to the detector of its transmitter."""
        mac = row[2]
        detector = self.detectors.get(mac)
        if detector is None:
            detector = MotionDetector(window=self.window,
                                      subcarriers=self.subcarriers,
                                      edge_skip=self.edge_skip)
            self.detectors[mac] = detector
            self.packet_count[mac] = 0
        metrics = detector.update(amplitude, rssi)
        if metrics is None:
            return None
        self.latest[mac] = metrics
        self.packet_count[mac] += 1
        self.last_rssi[mac] = rssi
        return metrics

    def links(self):
        """Transmitter MACs in a stable order."""
        return sorted(self.detectors)

    def snapshot(self, ready_only=True):
        """Return ``[(link, score, smoothed, rssi), ...]`` for every link.

        A link is ready once its own sliding window is full: before that the
        variance is still inflated by the warm-up and cannot be compared with
        the other links.
        """
        out = []
        for mac in self.links():
            metrics = self.latest.get(mac)
            if metrics is None or metrics['smoothed'] is None:
                continue
            if ready_only and metrics['window_fill'] < metrics['window_size']:
                continue
            out.append((link_name(mac), metrics['score'],
                        metrics['smoothed'], self.last_rssi.get(mac, 0)))
        return out

    def ready_links(self):
        """Links whose window has filled, for the end-of-run summary."""
        return [link_name(mac) for mac, metrics in sorted(self.latest.items())
                if metrics['window_fill'] >= metrics['window_size']]


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description='Per-link labeled capture and accuracy report for the '
                    'fan (sector) setup',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    sub = parser.add_subparsers(dest='command')

    rec = sub.add_parser('record', help='capture labeled per-link scores')
    rec.set_defaults(func=cmd_record)
    rec.add_argument('-p', '--port', default='/dev/ttyACM0',
                     help='serial port of the CSI receiver board')
    rec.add_argument('-b', '--baud', type=int, default=921600,
                     help='serial baud rate')
    rec.add_argument('-o', '--out', required=True,
                     help='CSV file to write the capture to')
    rec.add_argument('--labels', required=True,
                     help='comma-separated ground-truth labels, e.g. '
                          '"empty,left,center,right" or "-45,-30,0,30,45"')
    rec.add_argument('--seconds', type=float, default=20.0,
                     help='capture time per label')
    rec.add_argument('--rounds', type=int, default=3,
                     help='how many times to visit every label '
                          '(report holds one round out to score the rest)')
    rec.add_argument('--settle', type=float, default=3.0,
                     help='seconds ignored after the label is set, so the '
                          'operator can step away from the link')
    rec.add_argument('--sample-interval', type=float, default=SAMPLE_INTERVAL,
                     help='seconds between recorded snapshots')
    rec.add_argument('-w', '--window', type=int, default=200,
                     help='packets per link in the sliding window; a link is '
                          'only recorded once its window has filled')
    rec.add_argument('--edge-skip', type=int, default=10,
                     help='subcarriers to skip at each edge (guard/DC/null)')
    rec.add_argument('--subcarriers', default=None,
                     help='subcarrier indexes/ranges to use, e.g. "5-25,35-55"')
    rec.add_argument('--no-prompt', action='store_true',
                     help='start every label immediately (no keypress)')

    rep = sub.add_parser('report', help='score a capture')
    rep.set_defaults(func=cmd_report)
    rep.add_argument('csv_path', help='CSV written by the record command')
    rep.add_argument('--min-samples', type=int, default=8,
                     help='snapshots a (round, label) group needs per link '
                          'to be scored')
    return parser


def parse_labels(text):
    labels = [part.strip() for part in text.split(',')]
    labels = [label for label in labels if label]
    if not labels:
        raise argparse.ArgumentTypeError('no labels given')
    return labels


def wait_for_label(label, index, total, round_no, rounds, args):
    """Announce the next label and wait for the operator's return."""
    print('\n[%d/%d] round %d/%d: 「%s」  --  %.0f s 取ります'
          % (index, total, round_no, rounds, label, args.seconds))
    print('   （被験者を所定の位置に置いてから Enter。空のときは誰も入れない）')
    if args.no_prompt:
        return
    try:
        input()
    except EOFError:
        pass


def capture(ser, bank, stats, writer, out_file, label, round_no, args):
    """Record one label until ``--seconds`` of samples are taken."""
    progress = Progress()
    start = time.monotonic()
    settle_end = start + args.settle
    deadline = settle_end + args.seconds
    next_sample = settle_end
    samples = 0

    for packet in iter_csi_packets(ser, stats):
        now = time.monotonic()
        if packet is not None:
            row, amplitude, rssi = packet
            bank.update(row, amplitude, rssi)

        if now >= next_sample:
            for link, score, smoothed, rssi in bank.snapshot(ready_only=True):
                writer.writerow(['%.3f' % time.time(), round_no, label, link,
                                 fmt_opt(score), fmt_opt(smoothed), rssi])
            out_file.flush()
            samples += 1
            next_sample = now + args.sample_interval

        if now < settle_end:
            progress.show('  準備中... 残り %.0f s' % (settle_end - now))
        else:
            progress.show('  取得中... 残り %4.1f s   %s'
                          % (max(0.0, deadline - now), describe(bank)))

        if now >= deadline:
            break

    print()
    return samples


def describe(bank):
    """One-line per-link score summary for the progress display."""
    parts = []
    for mac in bank.links():
        metrics = bank.latest.get(mac)
        if metrics is None or metrics['smoothed'] is None:
            parts.append('%s=--' % link_name(mac))
        else:
            parts.append('%s=%.4f' % (link_name(mac), metrics['smoothed']))
    return ' '.join(parts)


def cmd_record(args):
    labels = parse_labels(args.labels)
    try:
        ser = open_serial(args.port, args.baud)
    except SerialOpenError as exc:
        print('error: %s' % exc, file=sys.stderr)
        return 2

    bank = LinkBank(window=args.window, edge_skip=args.edge_skip,
                    subcarriers=args.subcarriers)
    stats = PacketStats()

    print('Recording %d labels x %d rounds, %.0f s each (settle %.0f s)'
          % (len(labels), args.rounds, args.seconds, args.settle))
    print('Listening on %s @ %d baud' % (args.port, args.baud))

    try:
        with open(args.out, 'w', newline='') as out_file:
            writer = csv.writer(out_file)
            writer.writerow(CSV_COLUMNS)
            index = 0
            for round_no in range(1, args.rounds + 1):
                for label in labels:
                    index += 1
                    wait_for_label(label, index, len(labels) * args.rounds,
                                   round_no, args.rounds, args)
                    capture(ser, bank, stats, writer, out_file, label,
                            round_no, args)
    except KeyboardInterrupt:
        print('\nstopped: %s' % stats.summary())
    finally:
        ser.close()

    print('wrote %s' % args.out)
    print('packets per link: %s'
          % ', '.join('%s=%d' % (link_name(mac), count)
                      for mac, count in sorted(bank.packet_count.items())))
    ready = bank.ready_links()
    print('links with a full window: %s'
          % (', '.join(ready) if ready else 'none -- use a longer --seconds'))
    return 0


def load_capture(path):
    """Read the capture into ``{(round, label): {link: [smoothed, ...]}}``."""
    groups = {}
    with open(path, newline='') as handle:
        for row in csv.DictReader(handle):
            try:
                round_no = int(row['round'])
                smoothed = float(row['smoothed'])
            except (TypeError, ValueError, KeyError):
                continue
            key = (round_no, row['label'])
            groups.setdefault(key, {}).setdefault(row['link'], []).append(
                smoothed)
    return groups


def fmt_matrix(matrix, row_labels, col_labels):
    """Render a confusion matrix as fixed-width text."""
    width = max([10] + [len(str(label)) + 2 for label in col_labels])
    lines = [' ' * 14 + ''.join(str(label).rjust(width)
                                for label in col_labels)]
    for true_label in row_labels:
        lines.append(str(true_label).ljust(14)
                     + ''.join(str(count).rjust(width)
                               for count in matrix[true_label]))
    return '\n'.join(lines)


def cmd_report(args):
    groups = load_capture(args.csv_path)
    if not groups:
        print('error: no usable rows in %s' % args.csv_path, file=sys.stderr)
        return 2

    links = sorted({link for per_link in groups.values() for link in per_link})
    labels = sorted({label for _, label in groups})
    rounds = sorted({round_no for round_no, _ in groups})

    print('capture: %s' % args.csv_path)
    print('links: %s' % ', '.join(links))
    print('labels: %s' % ', '.join(labels))
    print('rounds: %s' % ', '.join(str(r) for r in rounds))

    # Per (round, label) mean smoothed score per link.  A group that is
    # missing a link (that transmitter was silent) is reported, not averaged.
    table = {}
    for key, per_link in groups.items():
        if any(len(values) < args.min_samples for values in per_link.values()):
            print('  skip %s: fewer than %d samples'
                  % (key, args.min_samples))
            continue
        if len(per_link) != len(links):
            print('  skip %s: only %d of %d links seen'
                  % (key, len(per_link), len(links)))
            continue
        table[key] = np.array([float(np.mean(per_link[link])) for link in links])

    if not table:
        print('error: nothing to score', file=sys.stderr)
        return 2

    print('\n== per-round mean score (higher = that link is disturbed) ==')
    header = 'label'.ljust(12) + 'round'.rjust(6)
    header += ''.join(link.rjust(12) for link in links)
    header += '   dominant'
    print(header)
    for (round_no, label) in sorted(table):
        vector = table[(round_no, label)]
        print(label.ljust(12) + str(round_no).rjust(6)
              + ''.join(('%12.5f' % value) for value in vector)
              + '   ' + links[int(np.argmax(vector))])

    # Links do not share a baseline - a short link reads several times lower
    # than a long one, and the level drifts between rounds.  Dividing by the
    # round's own ``empty`` capture gives the disturbance relative to that
    # round, which is what the classes are about.  Without an ``empty`` label
    # fall back to scaling each link by its overall mean.
    baselines = {round_no: table[(round_no, 'empty')]
                 for round_no in rounds if (round_no, 'empty') in table}
    features = {}
    if baselines:
        for key, vector in table.items():
            base = baselines.get(key[0])
            if base is not None:
                features[key] = vector / np.where(base > 0, base, 1.0)
        print('\n== score relative to that round\'s empty capture ==')
        header = 'label'.ljust(12) + 'round'.rjust(6)
        header += ''.join(link.rjust(12) for link in links)
        print(header)
        for key in sorted(features):
            print(key[1].ljust(12) + str(key[0]).rjust(6)
                  + ''.join(('%11.2fx' % value) for value in features[key]))
        if 'empty' not in labels:
            print('  (no empty capture: using raw scores)')
    else:
        totals = np.array([np.mean([table[key][i] for key in table])
                           for i in range(len(links))])
        scale = np.where(totals > 0, totals, 1.0)
        features = {key: table[key] / scale for key in table}

    # Leave one round out: build the class centroids from the other rounds and
    # score this round.
    true_labels, predicted = [], []
    for round_no in rounds:
        train = [key for key in features if key[0] != round_no]
        test = [key for key in features if key[0] == round_no]
        if not train or not test:
            continue
        centroids = {}
        for label in labels:
            vectors = [features[key] for key in train if key[1] == label]
            if vectors:
                centroids[label] = np.mean(vectors, axis=0)
        for key in test:
            if not centroids:
                continue
            vector = features[key]
            best = min(centroids,
                       key=lambda label: float(np.linalg.norm(
                           vector - centroids[label])))
            true_labels.append(key[1])
            predicted.append(best)

    if not true_labels:
        print('\n(1 ラウンドしかないので精度は出せません。--rounds 2 以上で)')
        return 0

    used = [label for label in labels if label in true_labels]
    matrix = {label: [0] * len(used) for label in used}
    for truth, guess in zip(true_labels, predicted):
        matrix[truth][used.index(guess)] += 1
    correct = sum(1 for truth, guess in zip(true_labels, predicted)
                  if truth == guess)
    total = len(true_labels)

    print('\n== accuracy (leave one round out, nearest centroid) ==')
    print('%d/%d correct = %.1f%%' % (correct, total, 100.0 * correct / total))
    print('\nconfusion matrix (rows = true, columns = predicted)')
    print(fmt_matrix(matrix, used, used))
    print('\nper label')
    for label in used:
        hits = matrix[label][used.index(label)]
        runs = sum(matrix[label])
        print('  %-12s %d/%d = %5.1f%%'
              % (label, hits, runs, 100.0 * hits / runs if runs else 0.0))
    return 0


def main():
    parser = build_arg_parser()
    args = parser.parse_args()
    if not getattr(args, 'command', None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
