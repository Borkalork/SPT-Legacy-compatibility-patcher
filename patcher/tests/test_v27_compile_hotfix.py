"""Source/dependency regression checks for the two observed local compiler errors."""
import tempfile, unittest
from pathlib import Path
import runtime_preview

class CategoryBuildHotfix(unittest.TestCase):
    def test_no_unavailable_api_or_direct_overloaded_mongoid_constructor(self):
        code=(Path(__file__).resolve().parents[1]/"runtime-client"/"CategoryReference.cs").read_text()
        self.assertNotIn("new EFT.MongoID(",code)
        self.assertNotIn("Paths.ConfigPath",code)
        self.assertIn("typeof(EFT.MongoID).GetConstructor(new[]{typeof(string)})",code)
        self.assertIn('Path.Combine(bepInEx.FullName,"config")',code)
        self.assertIn('string.Equals(interop.Name,"interop"',code)
        self.assertIn('string.Equals(bepInEx.Name,"BepInEx"',code)
    def test_bitpacking_is_optional_and_included_if_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=Path(tmp);d=b/"interop";d.mkdir()
            self.assertNotIn("BitPacking.dll",runtime_preview.REQUIRED)
            self.assertNotIn("BitPacking.dll",runtime_preview.references(b))
            f=d/"BitPacking.dll";f.write_bytes(b"test fixture only")
            self.assertEqual(runtime_preview.references(b)["BitPacking.dll"],f)
if __name__=="__main__":unittest.main()
