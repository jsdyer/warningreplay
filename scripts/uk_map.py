"""Regenerate UK/Irish coastline from Natural Earth (optional pyshp)."""
import io
import zipfile
import sys
import shapefile
from shapely.geometry import shape
from archive import DATA, save, get

url = "https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_0_countries.zip"
archive = zipfile.ZipFile(sys.argv[1] if len(sys.argv) > 1 else io.BytesIO(get(url)))
source = shapefile.Reader(**{
    ext: io.BytesIO(archive.read(next(n for n in archive.namelist() if n.endswith("." + ext))))
    for ext in ("shp", "dbf", "shx")
})
regions = {}
for item in source.iterShapeRecords():
    if item.record.ADM0_A3 not in ("GBR", "IRL", "IMN"):
        continue
    geom = shape(item.shape.__geo_interface__).simplify(.019)
    regions[item.record.ADM0_A3] = [
        [[round(a, 3), round(b, 3)] for a, b in land.exterior.coords]
        for land in getattr(geom, "geoms", [geom]) if land.area > .002
    ]
save(DATA / "uk-map.json", regions)
