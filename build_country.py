"""Zimbabwe as layered 3D tiles: out/{terrain,roads,buildings}/tile_X_Y.glb
pip install osmium trimesh numpy pillow mapbox-earcut requests
python build_country.py                       (whole country)
python build_country.py 31.0,-17.9,31.1,-17.8 (test area: west,south,east,north)"""
import io, math, os, sys, functools
from collections import defaultdict
import numpy as np, requests, trimesh, osmium, mapbox_earcut
from PIL import Image

TILE, N, Z = 0.25, 128, 10                 # tile degrees, grid cells per tile, elevation zoom
LON0, LAT0 = 29.0, -19.0                   # shared origin of every file
MX, MY = 111320*math.cos(math.radians(LAT0)), 110574
AREA = [float(v) for v in sys.argv[1].split(',')] if len(sys.argv) > 1 else [25.2,-22.45,33.1,-15.6]
PBF = 'zimbabwe.osm.pbf'
STEP = TILE/N

def fetch(url):
    r = requests.get(url, timeout=600); r.raise_for_status(); return r.content

@functools.lru_cache(maxsize=256)
def dem(x, y):
    a = np.asarray(Image.open(io.BytesIO(fetch(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png'))).convert('RGB'), float)
    return a[..., 0]*256 + a[..., 1] + a[..., 2]/256 - 32768

@functools.lru_cache(maxsize=300000)
def node_height(i, j):
    lon, lat, n = i*STEP, j*STEP, 2**Z
    x = (lon+180)/360*n; y = (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
    return float(dem(int(x), int(y))[int(y % 1*256), int(x % 1*256)])

def ground(lon, lat):                      # matches the terrain triangles exactly
    u, v = lon/STEP, lat/STEP; i, j = math.floor(u), math.floor(v); a, b = u-i, v-j
    h0, h1 = node_height(i, j), node_height(i+1, j+1)
    if a >= b:
        h = node_height(i+1, j); return h0+(h-h0)*a+(h1-h)*b
    h = node_height(i, j+1); return h0+(h1-h)*a+(h-h0)*b

key = lambda lon, lat: (math.floor(lon/TILE), math.floor(lat/TILE))
inside = lambda lon, lat: AREA[0] <= lon <= AREA[2] and AREA[1] <= lat <= AREA[3]
def origin(k): return ((k[0]*TILE-LON0)*MX, 0.0, -(k[1]*TILE-LAT0)*MY)
def pos(k, lon, lat, h): return ((lon-k[0]*TILE)*MX, h, -(lat-k[1]*TILE)*MY)

roads, builds = defaultdict(list), defaultdict(list)
WIDTHS = {'motorway':12,'trunk':10,'primary':9,'secondary':8,'tertiary':7,'residential':6,'unclassified':6,'service':4,'track':3}

class Reader(osmium.SimpleHandler):
    def way(self, w):
        hw, b = w.tags.get('highway'), w.tags.get('building')
        if not (hw or b): return
        pts = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
        if len(pts) < 2 or not inside(*pts[0]): return
        if b and len(pts) > 3 and pts[0] == pts[-1]:
            try: h = float(w.tags.get('height', '').split()[0])
            except (ValueError, IndexError):
                try: h = 3*float(w.tags.get('building:levels'))
                except (ValueError, TypeError): h = 4.0
            builds[key(*pts[0])].append((np.array(pts[:-1]), h))
        elif hw and hw.split('_')[0] in WIDTHS:
            width = WIDTHS[hw.split('_')[0]]
            for p, q in zip(pts, pts[1:]):
                roads[key(*p)].append((p, q, width))

def save(layer, k, verts, faces, color):
    if not faces: return
    m = trimesh.Trimesh(np.array(verts, np.float32), np.array(faces), process=False)
    m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(baseColorFactor=color, roughnessFactor=1.0, metallicFactor=0.0))
    s = trimesh.Scene()
    T = np.eye(4); T[:3, 3] = origin(k)
    s.add_geometry(m, node_name=f'{layer}_{k[0]}_{k[1]}', transform=T)
    os.makedirs(f'out/{layer}', exist_ok=True)
    s.export(f'out/{layer}/tile_{k[0]}_{k[1]}.glb')

def terrain(k):
    V, F = [], []
    for j in range(N+1):
        for i in range(N+1):
            gi, gj = k[0]*N+i, k[1]*N+j
            V.append(pos(k, gi*STEP, gj*STEP, node_height(gi, gj)))
    for j in range(N):
        for i in range(N):
            a = j*(N+1)+i; F += [(a, a+1, a+N+2), (a, a+N+2, a+N+1)]
    save('terrain', k, V, F, [140, 138, 85, 255])

def road_tile(k):
    V, F = [], []
    for p, q, width in roads[k]:
        e, n = (q[0]-p[0])*MX, (q[1]-p[1])*MY; d = math.hypot(e, n)
        if not d: continue
        le, ln = -n/d*width/2/MX, e/d*width/2/MY
        parts = math.ceil(d/40)
        for s in range(parts):
            a, c = [(p[0]+(q[0]-p[0])*t/parts, p[1]+(q[1]-p[1])*t/parts) for t in (s, s+1)]
            o = len(V)
            for lon, lat in ((a[0]+le, a[1]+ln), (a[0]-le, a[1]-ln), (c[0]-le, c[1]-ln), (c[0]+le, c[1]+ln)):
                V.append(pos(k, lon, lat, ground(lon, lat)+1.0))
            F += [(o+1, o+2, o+3), (o+1, o+3, o)]
    save('roads', k, V, F, [50, 50, 54, 255])

def building_tile(k):
    V, F = [], []
    for ring, h in builds[k]:
        x, y = (ring[:, 0]-ring[0, 0])*MX, (ring[:, 1]-ring[0, 1])*MY
        if np.dot(x, np.roll(y, -1))-np.dot(y, np.roll(x, -1)) < 0: ring, x, y = ring[::-1], x[::-1], y[::-1]
        tris = mapbox_earcut.triangulate_float64(np.column_stack([x, y]), np.array([len(ring)], np.uint32))
        base = min(ground(*p) for p in ring); o, m = len(V), len(ring)
        for height in (base, base+h):
            V += [pos(k, lon, lat, height) for lon, lat in ring]
        F += [tuple(o+m+int(t) for t in tris[i:i+3]) for i in range(0, len(tris), 3)]
        for i in range(m):
            j = (i+1) % m; F += [(o+i, o+j, o+m+j), (o+i, o+m+j, o+m+i)]
    save('buildings', k, V, F, [217, 195, 165, 255])

if not os.path.exists(PBF):
    print('Downloading Zimbabwe map data...')
    open(PBF, 'wb').write(fetch('https://download.geofabrik.de/africa/zimbabwe-latest.osm.pbf'))
print('Reading roads and buildings...')
Reader().apply_file(PBF, locations=True)
xs = range(math.floor(AREA[0]/TILE), math.floor(AREA[2]/TILE)+1)
ys = range(math.floor(AREA[1]/TILE), math.floor(AREA[3]/TILE)+1)
tiles = [(x, y) for x in xs for y in ys]
for n, k in enumerate(tiles, 1):
    terrain(k); road_tile(k); building_tile(k)
    print(f'{n}/{len(tiles)} tiles', flush=True)
print('Done. Credit: (c) OpenStreetMap contributors')
