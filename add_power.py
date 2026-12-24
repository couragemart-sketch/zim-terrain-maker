"""Adds out/power and out/telecom tiles. Put next to build_country.py and run: python add_power.py"""
exec(open('build_country.py').read().split('if not os.path.exists(PBF):')[0])

# per tile: lines (points, wire height) and posts (lon, lat, height, base width)
lines = {'power': defaultdict(list), 'telecom': defaultdict(list)}
posts = {'power': defaultdict(list), 'telecom': defaultdict(list)}

def post_type(t):
    if t.get('power') == 'tower': return 'power', 30, 6
    if t.get('power') == 'pole': return 'power', 10, 0.35
    if t.get('man_made') in ('mast', 'tower') and (t.get('tower:type') == 'communication' or any(x.k.startswith('communication:') for x in t)):
        return 'telecom', 35, 3
    if t.get('man_made') == 'utility_pole' and t.get('utility') == 'telecom' or t.get('telecom') == 'pole':
        return 'telecom', 8, 0.3

print('Reading power and telecom features...')
for o in osmium.FileProcessor(PBF).with_locations():
    if o.is_node() and len(o.tags):
        kind = post_type(o.tags)
        if kind and inside(o.location.lon, o.location.lat):
            posts[kind[0]][key(o.location.lon, o.location.lat)].append((o.location.lon, o.location.lat, kind[1], kind[2]))
    elif o.is_way():
        power = o.tags.get('power')
        if power in ('line', 'minor_line'): layer, h = 'power', 27 if power == 'line' else 9.5
        elif o.tags.get('communication') == 'line' or o.tags.get('telecom') == 'line':
            if o.tags.get('location') in ('underground', 'underwater'): continue
            layer, h = 'telecom', 7.5
        else: continue
        pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        for p, q in zip(pts, pts[1:]):
            if inside(*p): lines[layer][key(*p)].append((p, q, h))

COLOR = {'power': [90, 92, 96, 255], 'telecom': [190, 80, 40, 255]}
for layer in lines:
    keys = sorted(set(lines[layer]) | set(posts[layer]))
    print(f'{layer}: {sum(map(len, posts[layer].values()))} poles and masts, {sum(map(len, lines[layer].values()))} line sections')
    for k in keys:
        V, F = [], []
        for lon, lat, h, w in posts[layer].pop(k, []):
            base, o = ground(lon, lat), len(V)
            for height, half in ((base, w/2), (base+h, w/6)):
                V += [pos(k, lon+a*half/MX, lat+b*half/MY, height) for a, b in ((-1,-1),(1,-1),(1,1),(-1,1))]
            for i in range(4):
                j = (i+1) % 4; F += [(o+i, o+j, o+4+j), (o+i, o+4+j, o+4+i)]
            F += [(o+4, o+5, o+6), (o+4, o+6, o+7)]
        for p, q, h in lines[layer].pop(k, []):
            e, n = (q[0]-p[0])*MX, (q[1]-p[1])*MY; d = math.hypot(e, n)
            if not d: continue
            le, ln = -n/d*0.1/MX, e/d*0.1/MY; o = len(V)
            hp, hq = ground(*p)+h, ground(*q)+h
            V += [pos(k, p[0]+le, p[1]+ln, hp), pos(k, p[0]-le, p[1]-ln, hp), pos(k, q[0]-le, q[1]-ln, hq), pos(k, q[0]+le, q[1]+ln, hq)]
            F += [(o+1, o+2, o+3), (o+1, o+3, o), (o+3, o+2, o+1), (o, o+3, o+1)]
        save(layer, k, V, F, COLOR[layer])
print('Done.')
