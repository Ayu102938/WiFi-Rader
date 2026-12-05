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

SECTOR_EMPTY = ''
SECTOR_CENTER = 'CENTER'   # two links disturbed alike: the middle of the fan


def link_name(mac):
    """Short display name for a transmitter MAC: its last two bytes."""
    parts = (mac or '').strip().split(':')
    if len(parts) >= 2 and parts[-1] and parts[-2]:
        return ('%s:%s' % (parts[-2], parts[-1])).upper()
    return parts[-1].upper() if parts and parts[-1] else '??'


class LinkState:
    """Everything kept for one transmitter."""

    def __init__(self, mac, detector):
        self.mac = mac
        self.name = link_name(mac)
        self.detector = detector
        self.metrics = None
        self.rssi = 0
        self.packets = 0
        self.samples = deque()      # (time, smoothed score)
        self.baseline = 0.0
        self.level = 0.0

    def reset(self):
        self.samples.clear()
        self.baseline = 0.0
        self.level = 0.0


class LinkTracker:
    """One motion score per link plus the sector they point at."""

    def __init__(self, window=200, edge_skip=10, subcarriers=None,
                 baseline_seconds=60.0, threshold=0.010, margin=1.3, hold=40):
        self.window = window
        self.edge_skip = edge_skip
        self.subcarriers = subcarriers
        self.baseline_seconds = baseline_seconds
        self.threshold = threshold
        self.margin = margin
        self.hold = hold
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
        smoothed = metrics['smoothed']
        if smoothed is None:
            return metrics

        state.samples.append((now, smoothed))
        while state.samples and now - state.samples[0][0] > self.baseline_seconds:
            state.samples.popleft()
        if len(state.samples) >= 4:
            state.baseline = float(np.median([value for _, value in state.samples]))
        state.level = max(0.0, smoothed - state.baseline)
        self._decide()
        return metrics

    def _decide(self):
        """Pick the sector, with a dominant link and a hold time."""
        ranked = sorted(self.states.values(), key=lambda s: s.level, reverse=True)
        if not ranked:
            return
        best = ranked[0]
        runner = ranked[1] if len(ranked) > 1 else None

        if best.level < self.threshold:
            target = SECTOR_EMPTY
        elif (runner is not None and runner.level >= self.threshold
              and best.level < runner.level * self.margin):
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
                'level': round(state.level, 5),
                'baseline': round(state.baseline, 5),
                'motion': metrics.get('smoothed'),
                'rssi': state.rssi,
                'packets': state.packets,
            })
        levels = [link['level'] for link in links]
        total = sum(levels)
        return {
            'links': links,
            'sector': self.sector,
            'confidence': (round(max(levels) / total, 3)
                           if self.sector and total > 0 else 0.0),
            'threshold': self.threshold,
            'since': round(time.time() - self.sector_since, 1),
        }
