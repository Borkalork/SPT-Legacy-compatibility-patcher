import io,os,hashlib,zipfile,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import portable_support as ps
class V39Tests(unittest.TestCase):
    def test_reported_compiler_shadowing_removed(self):
        s=(Path(__file__).resolve().parents[1]/"runtime-client/PreviewCompat.cs").read_text()
        self.assertIn("Vector3? v=Marker(full,name);",s)
        self.assertIn("float projectedAcross=Vector2.Dot(q-m.Mean,markerNormal);",s)
        self.assertNotIn("float v=Vector2.Dot(q-m.Mean,markerNormal);",s)
    def test_decoder_uses_known_local_dependency(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp);p=base/"venv-312"/"Lib"/"site-packages"/ps.DLL_ENTRY
            p.parent.mkdir(parents=True);p.write_bytes(b"fixture")
            with patch.object(ps,"DLL_SHA",ps.digest(b"fixture")),patch.dict(os.environ,{},clear=False):
                self.assertEqual(ps.ensure_decoder(base,lambda:self.fail("unexpected prompt")),p)
                self.assertEqual(os.environ["PYFMODEX_DLL_PATH"],str(p))
    def test_download_requires_consent_and_verifies(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):ps.ensure_decoder(tmp,lambda:False)
            with self.assertRaises(ValueError):ps.ensure_decoder(tmp,lambda:True,fetch=lambda:b"bad")
            w=io.BytesIO()
            with zipfile.ZipFile(w,"w") as z:z.writestr(ps.DLL_ENTRY,b"fixture")
            data=w.getvalue()
            with patch.object(ps,"WHEEL_SHA",ps.digest(data)),patch.object(ps,"DLL_SHA",ps.digest(b"fixture")),patch.dict(os.environ,{},clear=False):
                p=ps.ensure_decoder(tmp,lambda:True,fetch=lambda:data)
                self.assertEqual(p.read_bytes(),b"fixture")
