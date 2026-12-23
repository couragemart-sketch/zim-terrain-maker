# Zim Terrain Maker
Turns maps of Zimbabwe into a 3D terrain (.glb) for Godot, Unity, Unreal, Blender or three.js.

## Run it
Put these files in a GitHub repository, then turn on Settings > Pages > Deploy from branch (main, root).
In CodeSpaces you can also run: python3 -m http.server

## Data
- Heights: terrain tiles from the AWS Open Data "Terrain Tiles" set. Credit the data sources if you publish.
- Roads: GeoJSON from OpenStreetMap (e.g. exported with overpass-turbo.eu). Credit "© OpenStreetMap contributors".
- Only upload maps you are allowed to reuse.

## Limits
- The model is 10,000 units wide, so the whole country is heavily shrunk and roads are wider than true scale.
- For driving, build one small area (e.g. a city and its surroundings) by changing the area edges.

## Buildings
Buildings, roads, rail and rivers come from OpenStreetMap (credit "© OpenStreetMap contributors"). Buildings with no recorded height are 4 m. Very large buildings mapped as relations are skipped.
