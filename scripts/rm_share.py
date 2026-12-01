import glob, re, json, sys, collections
S = sys.argv[1]
eng = {}
for fn in sorted(glob.glob(S + '/rm_g*_t*.log')):
    g, t = map(int, re.search(r'rm_g(\d+)_t(\d+)', fn).groups())
    r = []
    for l in open(fn):
        p = l.split()
        if len(p) >= 9 and p[1] == 'P' and p[2] == '1':
            r.append((int(p[4]), int(p[5]), int(p[6], 16)))
    eng[(g, t)] = r
def cls(a):
    if 0x20000 <= a < 0x22000: return 'W'
    if 0x22000 <= a < 0x32000: return 'Y'
    return 'X'
tot = collections.Counter()
for k, r in eng.items():
    for c, w, a in r:
        tot[(cls(a), 'wr' if w else 'rd')] += 1
print('engines', len(eng), dict(tot))
# W reads: sharers within a window, per group and cluster-wide
def clusters(evs, H):
    # evs: list of (cycle, addr); a fetch serves all reads of the same address that arrive within H cycles of the first
    by = collections.defaultdict(list)
    for c, a in evs: by[a].append(c)
    n = 0
    for a, cs in by.items():
        cs.sort(); first = None
        for c in cs:
            if first is None or c - first > H: n += 1; first = c
    return n
for kind in ('W', 'X', 'Y'):
    grp = collections.defaultdict(list); allv = []
    for (g, t), r in eng.items():
        for c, w, a in r:
            if not w and cls(a) == kind: grp[g].append((c, a)); allv.append((c, a))
    n = len(allv)
    if not n: continue
    print(kind, 'reads', n, 'distinct addresses', len(set(a for c, a in allv)))
    for H in (8, 32, 128, 512, 10**9):
        f = sum(clusters(v, H) for v in grp.values())
        print('   window %6s: fetches per group-merge %6d (%.2f loads/fetch)   cluster-wide %6d (%.2f)' % (H if H < 10**9 else 'inf', f, n / f, clusters(allv, H), n / clusters(allv, H)))
# skew between engines of a group on the same W line
sk = []
for g in range(16):
    first = collections.defaultdict(dict)
    for t in range(4):
        blk = 0; seen = set()
        for c, w, a in eng.get((g, t), []):
            if w or cls(a) != 'W': continue
            if a in seen: blk += 1; seen = set()
            seen.add(a); first[(blk, a)][t] = c
    for k, d in first.items():
        if len(d) == 4: sk.append(max(d.values()) - min(d.values()))
sk.sort()
if sk: print('skew of the 4 engines of a group on the same W line (same block number): n', len(sk), 'p10', sk[len(sk)//10], 'median', sk[len(sk)//2], 'p90', sk[9*len(sk)//10], 'max', sk[-1])
# points of group 0 for the page
pts = []
for t in range(4):
    for c, w, a in eng.get((0, t), []):
        pts.append([t, c, 'WYX'.index(cls(a)), w, (a - 0x20000) // 0x80 if cls(a) == 'W' else 0])
json.dump(pts, open(S + '/../rm_pts_g0.json', 'w'))
print('first/last cycle', min(p[1] for p in pts), max(p[1] for p in pts), 'points', len(pts))
