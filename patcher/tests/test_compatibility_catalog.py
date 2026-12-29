import unittest
from compatibility_catalog import CATALOG, audit, render

class CatalogTests(unittest.TestCase):
    def test_complete_unique_inventory(self):
        self.assertEqual(len(CATALOG),9)
        self.assertEqual(len({m["guid"] for m in CATALOG}),9)
        self.assertEqual(sum(m["creator"]=="Eco" for m in CATALOG),6)
        self.assertEqual(sum(m["previously_processed"] for m in CATALOG),4)
    def test_missing_and_unknown(self):
        result=audit([{"name":"unrelated","status":"INSTALLED"}])
        self.assertTrue(all(r["audit_status"]=="NOT REPORTED" for r in result))
    def test_each_alias(self):
        rows=[{"name":m["aliases"][0]+"-v1.2.3","status":"SKIPPED"} for m in CATALOG]
        result=audit(rows)
        self.assertTrue(all(len(r["batch_rows"])==1 for r in result))
        self.assertTrue(all(r["batch_rows"][0]["batch_status"]=="SKIPPED" for r in result))
        self.assertTrue(all("UNVERIFIED" in r["audit_status"] for r in result))
    def test_duplicate_preserved(self):
        result=audit([{"name":"WTT-Legends","status":"FAILED"},{"name":"WTTLegends","status":"INSTALLED"}])
        row=next(m for m in result if m["guid"]=="com.wtt.legends")
        self.assertTrue(row["audit_status"].startswith("AMBIGUOUS"))
        self.assertEqual(len(row["batch_rows"]),2)
    def test_exact_match_and_static_notice(self):
        self.assertTrue(all(not m["batch_rows"] for m in audit([{"name":"not-WTT-Armory","status":"OK"}])))
        self.assertIn("NOT a compatibility certification",render([]))
    def test_malformed_summary(self):
        with self.assertRaises(ValueError): audit({"name":"WTT-Legends"})
        with self.assertRaises(ValueError): audit([None])
if __name__=="__main__": unittest.main()
