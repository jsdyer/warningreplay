"""Index Open Government Licence Met Office Library warning metadata."""
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
import openpyxl
from archive import DATA, get, now, read, save, sha

HOST = "https://digital.nmla.metoffice.gov.uk/"
FILE = DATA / "uk-archive.json"
CONFIG = Path(__file__).with_name("uk-library.json")


def available(html):
    return re.findall(
        r'<a\s+href="https://(?:metoffice.access.preservica.com|digital.nmla.metoffice.gov.uk)/'
        r'([IS]O_[a-f0-9-]{36})/?"[^>]*>\s*(NSWWS[^<]*)<', html.decode(), re.I)


def terms(s):
    if not isinstance(s, str):
        raise ValueError("Unrecognised region")
    return [x.strip() for x in s.split(";") if x.strip()]


TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
ODS = b"application/vnd.oasis.opendocument.spreadsheet"


def ods_rows(package):
    info = package.getinfo("content.xml")
    if info.file_size > 16_000_000:
        raise ValueError("Oversized NMLA spreadsheet")
    content = package.read(info)
    if b"<!DOCTYPE" in content or b"<!ENTITY" in content:
        raise ValueError("Unexpected XML declaration")
    root = ET.fromstring(content)
    for sheet in root.iter(TABLE + "table"):
        if sheet.get(TABLE + "name", "").upper() == "INFO":
            continue
        for number, record in enumerate(sheet.findall(TABLE + "table-row")):
            cells = []
            for cell in record:
                if cell.tag not in (TABLE + "table-cell", TABLE + "covered-table-cell"):
                    continue
                # Spreadsheet exports repeat empty cells out to the sheet edge.
                # Only materialize the five metadata columns.
                count = int(cell.get(TABLE + "number-columns-repeated", "1"))
                if count < 1:
                    raise ValueError("Invalid column repeat")
                cells.extend(["".join(cell.itertext()).strip()] * min(count, 5 - len(cells)))
                if len(cells) == 5:
                    break
            if not any(cells):
                continue
            if number == 0 and re.fullmatch(r"[A-Za-z]+ 20[0-9]{2}", cells[0]):
                continue
            # November 2026 starts with a warning immediately after the title.
            if number < 2 and cells[0] == "Warning ID":
                continue
            if len(cells) != 5 or not cells[0] or record.get(TABLE + "number-rows-repeated", "1") != "1":
                raise ValueError("Unexpected NMLA metadata row")
            yield cells


def metadata_rows(body):
    with zipfile.ZipFile(io.BytesIO(body)) as package:
        if "mimetype" in package.namelist():
            if package.getinfo("mimetype").file_size != len(ODS) or package.read("mimetype") != ODS:
                raise ValueError("Expected an OpenDocument spreadsheet")
            yield from ods_rows(package)
            return
    workbook = openpyxl.load_workbook(io.BytesIO(body), data_only=True, read_only=True)
    try:
        for sheet in workbook:
            if sheet.title.upper() != "INFO":
                yield from sheet.iter_rows(min_row=3, values_only=True)
    finally:
        workbook.close()


def parse(body):
    rows = {}
    for row in metadata_rows(body):
        if not row or not row[0]:
            continue
        uid, original, colour, hazard, region = row[:5]
        uid = uid.strip().removesuffix(".pdf")
        if not re.fullmatch(r"NSWWS_[a-zA-Z0-9_-]{10,120}", uid):
            raise ValueError("Unexpected NMLA identifier")
        code = re.search(r"_(20\d{6}_\d{4})", uid)[1]
        datetime.strptime(code, "%Y%m%d_%H%M")
        if colour not in ("Red", "Amber", "Yellow") or not terms(hazard) or not terms(region):
            raise ValueError("Unexpected NMLA classification")
        item = [uid, colour, terms(hazard), terms(region)]
        if uid in rows and rows[uid] != item:
            raise ValueError("Conflicting NMLA records")
        rows[uid] = item
    if not rows:
        raise ValueError("No Met Office Library records")
    return list(rows.values())


def build(fetch=get, stamp=None, previous=None):
    settings = read(CONFIG)
    editions = {}
    for key in settings["roots"]:
        for folder, title in available(fetch(HOST + key + "/")):
            match = re.match(r"NSWWS (\d{4})", title)
            if match and int(match[1]) >= settings["first_year"]:
                editions[match[1]] = folder
    if not editions:
        raise ValueError("Missing annual folders")
    data = {}
    for year, folder in sorted(editions.items()):
        items = [(k, n) for k, n in available(fetch(HOST + folder + "/")) if
                 k.startswith("IO_") and "metadata" in n.lower() and year in n]
        if not items:
            if int(year) < datetime.now().year:
                raise ValueError("Missing annual index")
            continue
        key = items[0][0]
        content = fetch(HOST + "download/file/" + key)
        data[year] = dict(folder=folder, source=key, digest=sha(content), rows=parse(content))
    if not data or any(y not in data or len(data[y]["rows"]) < len(x["rows"]) * 0.95
                       for y, x in (previous or {}).get("years", {}).items()):
        raise ValueError("Incomplete catalogue")
    count = len({r[0] for d in data.values() for r in d["rows"]})
    return dict(checked=stamp or now(), count=count, years=data)


if __name__ == "__main__":
    previous = read(FILE)
    if not previous or datetime.fromisoformat(now()) - datetime.fromisoformat(previous["checked"]) >= timedelta(days=7):
        save(FILE, build(previous=previous))
        print("Updated library metadata.")
    else:
        print("Within weekly interval.")
