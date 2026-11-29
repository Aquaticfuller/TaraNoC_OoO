#!/usr/bin/env python3
# Copyright 2026 ETH Zurich and University of Bologna.
# Solderpad Hardware License, Version 0.51, see LICENSE for details.
# SPDX-License-Identifier: SHL-0.51
"""Entry-by-entry trace and statistics of the merge units from a simulation transcript.

The hardware must be built with +define+MSHR_TRACE (one "[mctrace]" line per change of an entry and of
"a shared load waits") and, for the counters of the narrow units, +define+GROUP_MSHR_ENABLE_STATS=1.

usage: mc_trace.py [--iv-group G] <name>=<transcript> [<name>=<transcript> ...] > trace.json
  --iv-group G: keep the entry intervals of group G only (the counters of all units are kept)

Output: {runs: {name: {cycles_per_block, check, units: [{id, kind, group, index, entries,
  iv: [[entry, state, start, end, subscribers]...], stall: [[start, end]...], stat: {...}}]}}}
Times are clock cycles (the transcript's time is in ns, one cycle is 2 ns).
States: 0 idle, 1 hold, 2 flight, 3 cast, 4 cached, 5 response hold.
"""
import json
import re
import sys

GRP = re.compile(r'gen_groups_x\[(\d+)\]\.gen_groups_y\[(\d+)\]')
NAR = re.compile(r'gen_mcast_narrow\[(\d+)\]')
WID = re.compile(r'gen_slice\[(\d+)\]')
KV = re.compile(r'([a-z_0-9A-Z]+)=([0-9.]+)')


def unit_of(path):
    g = GRP.search(path)
    grp = (int(g.group(1)), int(g.group(2))) if g else (0, 0)
    w = WID.search(path)
    if 'i_mshr_group_wide' in path and w:
        return ('wide', grp, int(w.group(1)))
    n = NAR.search(path)
    if n:
        return ('narrow', grp, int(n.group(1)))
    return None


def parse(fn):
    units = {}
    run = {'cycles_per_block': None, 'check': None}

    def unit(key):
        if key not in units:
            units[key] = {'kind': key[0], 'group': key[1], 'index': key[2], 'iv': [], 'stall': [], 'stat': {},
                          '_open': {}, '_stall': None}
        return units[key]

    cur_stats = None
    with open(fn, errors='replace') as f:
        for line in f:
            if line.startswith('[mctrace]'):
                p = line.split()
                key = unit_of(p[3])
                if key is None:
                    continue
                u = unit(key)
                t = int(p[2]) // 2
                if p[1] == 'E':
                    e, st, n = int(p[4]), int(p[5]), int(p[6])
                    o = u['_open'].pop(e, None)
                    if o is not None and o[0] != 0 and t > o[1]:
                        u['iv'].append([e, o[0], o[1], t, o[2]])
                    u['_open'][e] = (st, t, n)
                else:
                    if p[4] == '1':
                        u['_stall'] = t
                    elif u['_stall'] is not None:
                        u['stall'].append([u['_stall'], t])
                        u['_stall'] = None
                continue
            if line.startswith('[mcstat]'):
                p = line.split()
                key = unit_of(p[1])
                if key and '=' in line:
                    unit(key)['stat'].update({k: float(v) for k, v in KV.findall(line)})
                elif key and 'expired' in line:
                    unit(key)['stat']['expired_msgs'] = unit(key)['stat'].get('expired_msgs', 0) + 1
                continue
            if 'MSHR stats (final)' in line:
                key = unit_of(line)
                cur_stats = unit(key)['stat'] if key else None
                continue
            if line.startswith('[MSHRLIFE'):
                key = unit_of(line)
                if key:
                    unit(key)['stat'].update({'life_' + k: float(v) for k, v in KV.findall(line) if k != 'MshrNum'})
                cur_stats = None
                continue
            if cur_stats is not None and line.startswith('  '):
                for k, v in KV.findall(line):
                    cur_stats.setdefault(k, float(v))
                m = re.search(r'bank_alloc_hist: (.*)', line)
                if m:
                    cur_stats['bank_alloc'] = [int(x) for x in m.group(1).split()]
                continue
            cur_stats = None
            m = re.search(r'mean_cycles_vector=(\d+)', line)
            if m:
                run['cycles_per_block'] = int(m.group(1))
            if 'check PASS' in line:
                run['check'] = 'PASS'
            if 'check FAIL' in line:
                run['check'] = 'FAIL'
    out = []
    # Groups are numbered x * side + y, with the side taken from the largest coordinate seen.
    side = 1 + max([max(k[1]) for k in units] + [0])
    for key in sorted(units, key=lambda k: (k[0], k[1][0] * side + k[1][1], k[2])):
        u = units[key]
        u['group'] = key[1][0] * side + key[1][1]
        u.pop('_open')
        u.pop('_stall')
        if not u['iv'] and not u['stat']:
            continue
        u['iv'].sort(key=lambda r: (r[2], r[0]))
        u['entries'] = 1 + max([r[0] for r in u['iv']] + [7])
        u['id'] = '%s g%d %s%d' % (key[0], u['group'], 'tile ' if key[0] == 'narrow' else 'slice ', key[2])
        out.append(u)
    run['units'] = out
    ts = [r[2] for u in out for r in u['iv']]
    te = [r[3] for u in out for r in u['iv']]
    run['t0'] = min(ts) if ts else 0
    run['t1'] = max(te) if te else 0
    return run


if __name__ == '__main__':
    runs = {}
    args = sys.argv[1:]
    only = None
    if args and args[0] == '--iv-group':
        only = int(args[1])
        args = args[2:]
    for a in args:
        name, fn = a.split('=', 1)
        runs[name] = parse(fn)
        if only is not None:
            for u in runs[name]['units']:
                if u['group'] != only:
                    u['iv'] = []
                    u['stall'] = []
    json.dump({'runs': runs}, sys.stdout, separators=(',', ':'))
