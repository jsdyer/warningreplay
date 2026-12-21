import json
import pathlib
import sys
import unittest
import io
import openpyxl

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from uk import collect, BASE
from uk_library import parse, available

UUID = '720aba1a-8463-400b-b99c-65be2c40c75d'
STAMP = '2026-07-08T23:12:00Z'
def fetch(path):
    if path == "feed":
        return f'<feed xmlns="http://www.w3.org/2005/Atom"><updated>{STAMP}</updated><link href="{BASE}issued/{UUID}"/><entry><updated>{STAMP}</updated><link href="{BASE}updated/{UUID}"/></entry></feed>'.encode()
    rows = [] if path.startswith('issued') else [{"properties":{
        "warningHeadline":"Private example text", "warningVersion":"2.0",
        "weatherType":["FOG","ICE"], "warningStatus":"ISSUED",
        "affectedAreas":[{"regionName":"Wales"}]}}]
    return json.dumps({"type":"FeatureCollection","features":rows})


class UK(unittest.TestCase):
    def test_count_once_in_uk_time(self):
        a=collect(None,STAMP,fetch)
        b=collect(a,STAMP,fetch)
        self.assertEqual(b["count"],1)
        self.assertEqual(b["days"]["2026-07-09"]["Fog + Ice"]["changes"],{"REVISED":1})
        self.assertNotIn("Private",json.dumps(b))
        self.assertNotIn(UUID,json.dumps(b))

    def test_no_untrusted_destination_or_bad_response(self):
        with self.assertRaises(ValueError):
            collect(None,STAMP,lambda x:fetch(x).replace(b"data.hub.api.metoffice.gov.uk",b"example.org"))
        with self.assertRaises(ValueError):
            collect(None,STAMP,lambda x:b"<html/>")

    def test_duplicates_and_dual_types(self):
        b=openpyxl.Workbook()
        s=b.active
        s.append(["Title"]);s.append(["Heading"])
        for i in range(2):
            s.append(["NSWWS_20170101_1210_Y_Ic.pdf","day","Yellow","Ice; Snow","Scotland; Grampian"])
        out=io.BytesIO()
        b.save(out)
        self.assertEqual(parse(out.getvalue()),[["NSWWS_20170101_1210_Y_Ic","Yellow",["Ice","Snow"],["Scotland","Grampian"]]])
        self.assertEqual(available(f'<a href="https://digital.nmla.metoffice.gov.uk/IO_{UUID}/">NSWWS_Metadata_2027</a>'.encode()),[('IO_'+UUID,'NSWWS_Metadata_2027')])

    def test_ods_month_with_and_without_column_headings(self):
        import zipfile
        from uk_library import TABLE, ODS

        def row(*values):
            cells = ''.join(f'<t:table-cell><p>{value}</p></t:table-cell>' for value in values)
            return f'<t:table-row>{cells}</t:table-row>'

        def workbook(rows, mime=ODS):
            doc = (f'<doc xmlns:t="{TABLE[1:-1]}">'
                   f'<t:table t:name="INFO">{row("Ignore this sheet")}</t:table>'
                   f'<t:table t:name="2026_11">{row("November 2026")}{rows}'
                   '<t:table-row t:number-rows-repeated="1048544">'
                   '<t:table-cell t:number-columns-repeated="16384"/></t:table-row>'
                   '</t:table></doc>')
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as z:
                z.writestr("mimetype", mime)
                z.writestr("content.xml", doc)
            return out.getvalue()

        uid = "NSWWS_20261103_0348_Y_Fo"
        first = row(uid, "03/11/2026", "Yellow", "Fog", "Northern Ireland")
        for header in ("", row("Warning ID", "Date", "Classification", "Element", "Region")):
            self.assertEqual(parse(workbook(header + first)),
                             [[uid, "Yellow", ["Fog"], ["Northern Ireland"]]])
        for invalid in (workbook(first, b"application/zip"),
                        workbook(first + first.replace("Yellow", "Blue")),
                        workbook(first + first.replace("Yellow", "Red")),
                        workbook(first + row(uid, "03/11/2026", "Yellow", "Fog"))):
            with self.assertRaises(ValueError):
                parse(invalid)
