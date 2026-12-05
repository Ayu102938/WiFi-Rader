#!/usr/bin/env python3
# -*-coding:utf-8-*-

# SPDX-FileCopyrightText: 2021-2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#
# Modified by Ayu102938
# - 2026-12-05: Added.  Whether a fan geometry can tell two sides apart is a
#   floor-plan question; rooms often force the transmitters closer together
#   than the sketch wants, so the check needs numbers, not a drawing.
#
"""Can this fan geometry separate the sectors?  Floor-plan check.

A link only reacts to a person near the line between its transmitter and the
receiver: at 2.4 GHz the first Fresnel zone is about 25 cm wide, so a person
within roughly 30 cm of that line shadows it, and one standing 60 cm away
barely touches it.

Sector separation therefore depends on how far the person is from *each* link,
not on how far the transmitters are from each other::

    link_geometry.py --rx 0,0 --tx -2.5,-0.6 --tx 2.5,-0.6 \\
        --at -1.2,-1.8 --at 0,-1.8 --at 1.2,-1.8

Prints, for every candidate position, the distance to each link's line and
whether one link is clearly closer than all the others.  Coordinates are
metres on the floor plan; any origin and axis will do as long as they are
consistent.
"""

import argparse
import sys

NEAR = 0.30      # a person this close to a link shadows it
RATIO = 2.0      # the nearest link must react this much more than the next


def parse_point(text):
    try:
        x, y = text.split(',')
        return float(x), float(y)
    except ValueError:
        raise argparse.ArgumentTypeError('expected "x,y" in metres, got %r'
                                         % text)


def shadowing(distance):
    """Idealised shadowing strength: 1 on the line, half at ``NEAR``.

    The exact law does not matter; what matters is that a link two Fresnel
    radii away reacts far less than one the person is standing on.
    """
    return 1.0 / (1.0 + (distance / NEAR) ** 2)


def distance_to_line(point, a, b):
    """Perpendicular distance from ``point`` to the segment ``a``-``b``."""
    px, py = point
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    if length2 == 0.0:
        return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
    cx, cy = ax + t * dx, ay + t * dy
    return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Check whether a fan of transmitters can separate sectors',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('--rx', type=parse_point, required=True,
                        help='receiver position, "x,y" in metres')
    parser.add_argument('--tx', type=parse_point, action='append', required=True,
                        help='transmitter position, "x,y" (repeat per board)')
    parser.add_argument('--at', type=parse_point, action='append', required=True,
                        help='candidate person position, "x,y" (repeat)')
    args = parser.parse_args(argv)

    links = [('TX%d' % (index + 1), args.rx, tx)
             for index, tx in enumerate(args.tx)]
    print('receiver %s, %d links' % (args.rx, len(links)))
    for name, a, b in links:
        length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        print('  %s at %s  (link length %.2f m)' % (name, b, length))

    ok = 0
    for index, point in enumerate(args.at):
        measured = sorted((distance_to_line(point, a, b), name)
                          for name, a, b in links)
        strengths = sorted(((shadowing(distance), name, distance)
                            for distance, name in measured), reverse=True)
        best, best_name, best_distance = strengths[0]
        runner = strengths[1] if len(strengths) > 1 else (0.0, '-', 0.0)
        ratio = best / runner[0] if runner[0] > 0 else float('inf')
        usable = ratio >= RATIO
        if usable:
            ok += 1
        print('\nposition %d at %s' % (index + 1, point))
        print('  ' + '  '.join('%s %.2f m' % (name, distance)
                               for distance, name in measured))
        print('  nearest %s at %.2f m; it reacts %.1fx more than %s'
              % (best_name, best_distance, ratio, runner[1]))
        print('  -> %s' % ('usable: only %s is shadowed here' % best_name
                           if usable else
                           'weak: %s and %s react alike, the position is not '
                           'separable' % (best_name, runner[1])))

    print('\n%d of %d positions are separable' % (ok, len(args.at)))
    if ok < len(args.at):
        print('Fix: move the positions deeper into the fan (farther from the '
              'receiver) or spread the transmitters. The separation between '
              'links grows with distance from the receiver, so a narrow fan '
              'needs positions further away.')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
