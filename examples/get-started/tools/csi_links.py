#!/usr/bin/env python3
# -*-coding:utf-8-*-

# SPDX-FileCopyrightText: 2021-2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#
# Modified by Ayu102938
# - 2026-12-04: Added.  The dashboard read the receiver as one link; a fan of
#   transmitters needs the packets split by sender MAC before "which side is
#   the person on" can be answered.
#
"""Per-link motion tracking and a sector decision for a fan of transmitters.

The receiver serves every transmitter whose MAC carries the configured prefix
and prints that MAC on each ``CSI_DATA`` line, so a fan is several links
interleaved in one stream.  This module keeps one ``MotionDetector`` per link
and turns their scores into a single sector:

* every link's score is compared with its own recent median, so the slow
  drift the idle floor shows (it moves by a factor of two over minutes) does
  not push the display around;
* the sector is the link that is disturbed most, but only when it beats the
  runner-up by ``margin`` and clears ``threshold``, and only after the same
  answer has held for ``hold`` packets.  Without that, a visitor walking past
  makes the display flicker between sides.

The scores are only comparable after the per-link baseline is removed: one
link reads several times higher than the other even with nobody in the room,
because the links differ in length, antenna orientation and cable.
"""

import time
from collections import deque

import numpy as np

from csi_detectors import MotionDetector

# Smallest spread a link is credited with.  A perfectly quiet link would
# otherwise turn a 0.001 wobble into a large z and flash on noise.
MIN_SCALE = 0.004

WAVE_POINTS = 40         # subcarrier amplitudes sent per link for the display

SECTOR_EMPTY = ''
SECTOR_CENTER = 'CENTER'   # two links disturbed alike: the middle of the fan


def link_name(mac):
    """Short display name for a transmitter MAC: its last two bytes."""
    parts = (mac or '').strip().split(':')
    if len(parts) >= 2 and parts[-1] and parts[-2]:
        return ('%s:%s' % (parts[-2], parts[-1])).upper()
    return parts[-1].upper() if parts and parts[-1] else '??'


class Baseline:
    """Robust empty-room reference for one link's motion score.

    Only samples that look like the empty state feed the window.  A booth
    that is occupied most of the time would otherwise pull the median up to
    the occupied level within one window and go blind - a visitor staying one
    to two minutes is a third of a five-minute window, and a queue of them
    covers it completely.
    """

    QUIET_SIGMAS = 1.5
    SETTLE_SECONDS = 20.0     # no reading until the reference has this much history

    def __init__(self, seconds=300.0, floor=MIN_SCALE):
        self.seconds = seconds
        self.floor = floor
        self.samples = deque()
        self.median = 0.0
        self.scale = floor
        self.ready = False
        self.first_sample = 0.0

    def update(self, now, value):
        """Offer one score; returns ``(median, scale)`` after the update."""
        quiet = (not self.ready
                 or value <= self.median + self.QUIET_SIGMAS * self.scale)
        if quiet:
            if not self.samples:
                self.first_sample = now
            self.samples.append((now, value))
            while self.samples and now - self.samples[0][0] > self.seconds:
                self.samples.popleft()
            self._recompute()
        return self.median, self.scale

    def settled(self, now):
        """True once the reference is old enough to trust.

        Right after a start the window holds seconds of data and the spread
        sits on the floor, so every link would read several sigma; a short
        silent period avoids a display that flickers for the first minute.
        """
        return self.ready and (now - self.first_sample) >= self.SETTLE_SECONDS

    def _recompute(self):
        if len(self.samples) < 8:
            return
        values = np.fromiter((value for _, value in self.samples), dtype=float)
        # Stride the array so the median stays cheap over a long window.
        step = max(1, values.size // 800)
        sample = values[::step]
        median = float(np.median(sample))
        mad = float(np.median(np.abs(sample - median)))
        self.median = median
        self.scale = max(1.4826 * mad, self.floor)
        self.ready = True


class LinkState:
    """Everything kept for one transmitter."""

    def __init__(self, mac, detector):
        self.mac = mac
        self.name = link_name(mac)
        self.detector = detector
        self.metrics = None
        self.rssi = 0
        self.packets = 0
        self.last_seen = 0.0
        self.wave = []              # last normalized amplitude, downsampled
        self.samples = deque()      # (time, smoothed score)
        self.baseline_ref = None   # set by LinkTracker
        self.baseline = 0.0
        self.level = 0.0
        self.scale = 0.0        # robust spread of that link's own score
        self.z = 0.0            # level in units of that spread
        self.recalc_at = 0.0

    def reset(self):
        self.samples.clear()
        self.baseline = 0.0
        self.level = 0.0


class LinkTracker:
    """One motion score per link plus the sector they point at."""

    def __init__(self, window=200, edge_skip=10, subcarriers=None,
                 baseline_seconds=300.0, threshold=3.0, margin=1.3, hold=90,
                 stale_seconds=5.0):
        self.window = window
        self.edge_skip = edge_skip
        self.subcarriers = subcarriers
        self.baseline_seconds = baseline_seconds
        self.threshold = threshold
        self.margin = margin
        self.hold = hold
        self.stale_seconds = stale_seconds
        # One link can sit next to a corridor or a working area and see real
        # motion all day.  Its own spread does not catch that, because the
        # activity is bursty rather than Gaussian, so it gets its own limit.
        self.thresholds = {}       # link name -> threshold override
        self.states = {}
        self.sector = SECTOR_EMPTY
        self.sector_since = time.time()
        self._candidate = SECTOR_EMPTY
        self._streak = 0

    def update(self, row, amplitude, rssi, now=None):
        """Feed one packet; returns the metrics of that link (or None)."""
        now = time.time() if now is None else now
        mac = row[2]
        state = self.states.get(mac)
        if state is None:
            state = LinkState(mac, MotionDetector(
                window=self.window, subcarriers=self.subcarriers,
                edge_skip=self.edge_skip))
            self.states[mac] = state
            state.detector.selector.changed = True

        metrics = state.detector.update(amplitude, rssi)
        if metrics is None:
            return None
        state.metrics = metrics
        state.rssi = rssi
        state.packets += 1
        state.last_seen = now
        normalized = state.detector.last_normalized
        if normalized is not None and len(normalized):
            step = max(1, len(normalized) // WAVE_POINTS)
            state.wave = [round(float(value), 3)
                          for value in normalized[::step][:WAVE_POINTS]]
        smoothed = metrics['smoothed']
        if smoothed is None:
            return metrics

        # The reference is recomputed a few times a second, not per packet,
        # and it only learns from quiet samples (see Baseline).
        if state.baseline_ref is None:
            state.baseline_ref = Baseline(self.baseline_seconds)
        if now >= state.recalc_at:
            state.baseline, state.scale = state.baseline_ref.update(now, smoothed)
            state.recalc_at = now + 0.25

        state.level = max(0.0, smoothed - state.baseline)
        state.z = (state.level / state.scale
                   if state.scale and state.baseline_ref.settled(now) else 0.0)
        self._decide()
        return metrics

    def _decide(self):
        """Pick the sector, with a dominant link and a hold time."""
        # A transmitter that stopped sending must not freeze a zone: leave it
        # out of the decision until it comes back.
        now = time.time()
        ranked = sorted((state for state in self.states.values()
                         if now - state.last_seen <= self.stale_seconds),
                        key=lambda s: s.z, reverse=True)
        if not ranked:
            self._candidate = SECTOR_EMPTY
            if self.sector != SECTOR_EMPTY:
                self._streak += 1
                if self._streak >= self.hold:
                    self.sector = SECTOR_EMPTY
                    self.sector_since = now
            return
        best = ranked[0]
        runner = ranked[1] if len(ranked) > 1 else None

        limit = self.thresholds.get(best.name, self.threshold)
        if best.z < limit:
            target = SECTOR_EMPTY
        elif (runner is not None
              and runner.z >= self.thresholds.get(runner.name, self.threshold)
              and best.z < runner.z * self.margin):
            # Two links are disturbed about equally and both are above the
            # threshold: the person is between them.  No single link can name
            # that, but "middle" is still a useful answer.
            target = SECTOR_CENTER
        else:
            target = best.name

        if target == self._candidate:
            self._streak += 1
        else:
            self._candidate = target
            self._streak = 1
        if self._streak >= self.hold and target != self.sector:
            self.sector = target
            self.sector_since = time.time()

    def snapshot(self):
        """JSON-ready view of every link and the current sector."""
        links = []
        for state in sorted(self.states.values(), key=lambda s: s.name):
            metrics = state.metrics or {}
            links.append({
                'name': state.name,
                'alive': (time.time() - state.last_seen) <= self.stale_seconds,
                'level': round(state.level, 5),
                'z': round(state.z, 2),
                'scale': round(state.scale, 5),
                'baseline': round(state.baseline, 5),
                'motion': metrics.get('smoothed'),
                'rssi': state.rssi,
                'packets': state.packets,
                'wave': state.wave,
            })
        scores = [link['z'] for link in links]
        total = sum(scores)
        return {
            'links': links,
            'sector': self.sector,
            'confidence': (round(max(scores) / total, 3)
                           if self.sector and total > 0 else 0.0),
            'threshold': self.threshold,
            'thresholds': dict(self.thresholds),
            'since': round(time.time() - self.sector_since, 1),
        }
