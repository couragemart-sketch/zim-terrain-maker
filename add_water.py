"""Adds out/rivers, out/lakes and out/bridges tiles. Put next to build_country.py and run: python add_water.py"""
# reuse the settings and helpers of build_country.py without running its build
exec(open('build_country.py').read().split('if not os.path.exists(PBF):')[0])

rivers, lakes, bridges = defaultdict(list), defaultdict(list), defaultdict(list)
RIVER = {'river': 25, 'canal': 8, 'stream': 5}

def strip(k, V, F, pts, width, heights):
    for p, q, hp, hq in zip(pts, pts[1:], heights, heights[1:]):
        e, n = (q[0]-p[0])*MX, (q[1]-p[1])*MY; d = math.hypot(e, n)
        if not d: continue
        le, ln = -n/d*width/2/MX, e/d*width/2/MY; o = len(V)
        for c, s, h in ((p, 1, hp), (p, -1, hp), (q, -1, hq), (q, 1, hq)):
            V.append(pos(k, c[0]+s*le, c[1]+s*ln, h))
        F += [(o+1, o+2, o+3), (o+1, o+3, o)]

def dense(pts):                            # a point at least every 40 m
    out = [pts[0]]
    for p, q in zip(pts, pts[1:]):
        m = max(1, math.ceil(math.hypot((q[0]-p[0])*MX, (q[1]-p[1])*MY)/40))
        out += [(p[0]+(q[0]-p[0])*t/m, p[1]+(q[1]-p[1])*t/m) for t in range(1, m+1)]
    return out

def xy(ring): return [(n.lon, n.lat) for n in ring]

print('Reading rivers, lakes and bridges...')
fp = osmium.FileProcessor(PBF).with_locations().with_areas(osmium.filter.TagFilter(('natural', 'water')))
for o in fp:
    if o.is_way():
        river, bridge = o.tags.get('waterway'), o.tags.get('bridge', 'no') != 'no'
        road = o.tags.get('highway', '').split('_')[0]
        if not (river in RIVER or (bridge and (road or 'railway' in o.tags))): continue
        pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        if len(pts) < 2 or not inside(*pts[0]): continue
        if river in RIVER: rivers[key(*pts[0])].append((pts, RIVER[river]))
        else: bridges[key(*pts[0])].append((pts, WIDTHS.get(road, 5)+1))
    elif o.is_area() and o.tags.get('natural') == 'water':
        for outer in o.outer_rings():
            rings = [xy(outer)[:-1]] + [xy(r)[:-1] for r in o.inner_rings(outer)]
            if len(rings[0]) > 2 and inside(*rings[0][0]): lakes[key(*rings[0][0])].append(rings)

for n, k in enumerate(sorted(set(rivers) | set(lakes) | set(bridges)), 1):
    V, F = [], []
    for pts, w in rivers.pop(k, []):
        pts = dense(pts); strip(k, V, F, pts, w, [ground(*p)+0.6 for p in pts])
    save('rivers', k, V, F, [63, 127, 176, 255])
    V, F = [], []
    for rings in lakes.pop(k, []):
        level = float(np.median([ground(*p) for p in rings[0]]))+0.8
        flat = [p for r in rings for p in r]
        xyz = np.array([((a-flat[0][0])*MX, (b-flat[0][1])*MY) for a, b in flat])
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        tris = mapbox_earcut.triangulate_float64(xyz, ends); o0 = len(V)
        V += [pos(k, a, b, level) for a, b in flat]
        for i in range(0, len(tris), 3):
            a, b, c = (int(t) for t in tris[i:i+3])
            u, v = xyz[b]-xyz[a], xyz[c]-xyz[a]
            if u[0]*v[1]-u[1]*v[0] < 0: b, c = c, b
            F.append((o0+a, o0+b, o0+c))
    save('lakes', k, V, F, [52, 108, 160, 255])
    V, F = [], []
    for pts, w in bridges.pop(k, []):
        pts = dense(pts)
        along = np.cumsum([0]+[math.hypot((q[0]-p[0])*MX, (q[1]-p[1])*MY) for p, q in zip(pts, pts[1:])])
        h0, h1, total = ground(*pts[0]), ground(*pts[-1]), along[-1] or 1
        hs = [h0+(h1-h0)*d/total+1.1+min(4, 0.12*min(d, total-d)) for d in along]
        strip(k, V, F, pts, w, hs)
    save('bridges', k, V, F, [150, 145, 138, 255])
    print(f'{n} tiles with water or bridges', flush=True)
print('Done.')
