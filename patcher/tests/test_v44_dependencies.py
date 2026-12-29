import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from dependency_identity import CAG,BACKPORT,local_guid,matches,resolve_backport
from jsonc_reader import loads
from conflicts import run_conflicts

class Dependencies(unittest.TestCase):
    def setUp(self):
        self.cag={"guid":CAG,"dependencies":[("com.wtt.commonlib","^3.0.6"),(BACKPORT,"^2.0.5")]}
        self.installed={"guid":BACKPORT,"version":(2,0,7),"spt":"~5.0.1"}
    def test_exact_identity(self):
        self.assertEqual(resolve_backport(self.cag,[self.installed],(5,0,1,0))[0],{})
    def test_local_identity(self):
        row=dict(self.installed,guid=local_guid(BACKPORT))
        self.assertEqual(resolve_backport(self.cag,[row],(5,0,1,0))[0],{BACKPORT:row["guid"]})
        self.assertEqual(len(row["guid"]),len(BACKPORT))
    def test_already_local(self):
        alias=local_guid(BACKPORT)
        self.cag["guid"]=local_guid(CAG)
        self.cag["dependencies"]=[(alias,"^2.0.5")]
        self.assertEqual(resolve_backport(self.cag,[dict(self.installed,guid=alias)],(5,0,1,0))[0],{})
        self.assertEqual(resolve_backport(self.cag,[self.installed],(5,0,1,0))[0],{alias:BACKPORT})
    def test_missing_ambiguous(self):
        for rows in ([],[self.installed,dict(self.installed,guid=local_guid(BACKPORT))]):
            with self.assertRaises(ValueError):resolve_backport(self.cag,rows,(5,0,1,0))
    def test_bad_version_and_old_spt(self):
        for row in (dict(self.installed,version=None),dict(self.installed,version=(2,0,4)),dict(self.installed,version=(3,0,0)),dict(self.installed,spt="~4.1.6")):
            with self.assertRaises(ValueError):resolve_backport(self.cag,[row],(5,0,1,0))
    def test_caret_and_tilde(self):
        self.assertTrue(matches((2,3,0),"^2.0.5"));self.assertFalse(matches((2,3,0),"~2.0.5"))
        self.assertFalse(matches((0,3,0),"^0.2.0"));self.assertTrue(matches((0,2,7),"^0.2.0"))
        self.assertFalse(matches((5,0,1),">=4.0.0"))
    def test_unrelated(self):
        self.assertEqual(resolve_backport({"guid":"com.example.other"},[],(5,0,1,0)),({},[]))

class Jsonc(unittest.TestCase):
    def test_comments_strings_trailing(self):
        self.assertEqual(loads('{"url":"https://example.test/a//b", /* comment */ "a":[1,2,], // hi\n}'),{"url":"https://example.test/a//b","a":[1,2]})
        self.assertEqual(loads(r'{"value":"/*,*/ \""}'),{"value":'/*,*/ "'})
    def test_reject_duplicate_and_unterminated(self):
        for value in ('{"x":1,"x":2}', '{"x":1,/*'):
            with self.assertRaises(ValueError):loads(value)
    def test_conflict_cross_json_types(self):
        with TemporaryDirectory() as td:
            root=Path(td);mods=root/"mods";out=root/"report"
            id="a"*24
            for name,ext in (("One","json"),("Two","jsonc")):
                p=mods/name/"db"/"CustomItems";p.mkdir(parents=True)
                text='{"'+id+'":{"itemTplToClone":"clone","overrideProperties":{}}}'
                (p/("items."+ext)).write_text(("// comment\n"+text if ext=="jsonc" else text))
            r,_=run_conflicts(mods,out,log=lambda _:None)
            self.assertEqual(r["counts"]["duplicate_ids"],1)
            self.assertEqual(r["counts"]["files"],2)

if __name__=="__main__":unittest.main()

class NativeCAG(unittest.TestCase):
    def test_native_references(self):
        import json
        from native_cag import audit
        with TemporaryDirectory() as td:
            root=Path(td);stock=root/"stock";stock.mkdir()
            a,b,c=("a"*24,"b"*24,"c"*24)
            (stock/"items.json").write_text(json.dumps({a:{"_id":a}}))
            (stock/"handbook.json").write_text(json.dumps({"Categories":[{"Id":c}]}))
            p=root/"mod"/"db"/"CustomItems";p.mkdir(parents=True)
            file=p/"items.jsonc"
            d={b:{"itemTplToClone":a,"overrideProperties":{"Slots":[{"_props":{"filters":[{"Filter":[a,b],"ExcludedFilter":[c]}]}}]}}}
            file.write_text(json.dumps(d))
            self.assertIn("2 referenced item IDs resolved",audit(root/"mod",stock/"items.json"))
            d[b]["itemTplToClone"]="d"*24
            file.write_text(json.dumps(d))
            with self.assertRaisesRegex(ValueError,"unresolved"):audit(root/"mod",stock/"items.json")
    def test_native_plan_rejects_wrong_target(self):
        from unittest.mock import patch
        from dependency_identity import plan
        with patch("dependency_identity.read_record",return_value={"guid":CAG,"version":(1,2,0)}),patch("managed.target_version",return_value=(5,0,0,0)):
            with self.assertRaisesRegex(ValueError,"5.0.1"):plan("example.dll",{},None)
