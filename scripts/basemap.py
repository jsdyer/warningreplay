"""Optional regeneration with pyshp and Shapely. Natural Earth public domain."""

from archive import *
import shapefile, io, zipfile, sys
from shapely.geometry import shape

url = "https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_1_states_provinces.zip"
z = zipfile.ZipFile(sys.argv[1] if len(sys.argv) > 1 else io.BytesIO(get(url)))
r = shapefile.Reader(
    **{
        k: io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith("." + k))))
        for k in ["shp", "dbf", "shx"]
    }
)
out = []
for x in r.iterShapeRecords():
    if x.record.adm0_a3 not in ["CAN", "USA"]:
        continue
    geom = shape(x.shape.__geo_interface__).simplify(0.035)
    rings = [
        [[round(a, 3), round(b, 3)] for a, b in p.exterior.coords]
        for p in getattr(geom, "geoms", [geom])
        if p.area > 0.003
    ]
    out.append(dict(name=x.record.name, canada=x.record.adm0_a3 == "CAN", rings=rings))
save(DATA / "map.json", out)
