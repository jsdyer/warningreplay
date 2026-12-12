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
