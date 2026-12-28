import hashlib
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch
from server_bundle import candidate_paths,read_assemblies,MARKER,shortcut_paths
from managed import TARGETS

class ServerDiscovery(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"Game"
        self.runtime=self.root/"SPT_Runtime"
        self.mod=self.runtime/"user/mods/c11-tn-4"
        self.mod.mkdir(parents=True)
        self.common=self.runtime/"user/mods/WTT-ServerCommonLib/WTT-ServerCommonLib.dll"
        self.common.parent.mkdir();self.common.touch()
        self.shader=self.root/"EscapeFromTarkov_Data/StreamingAssets/Windows/shaders"
        self.shader.parent.mkdir(parents=True);self.shader.touch()
    def touch(self,p):
        p.parent.mkdir(parents=True,exist_ok=True);p.touch();return p.resolve()
    def discover(self,selected=None,log=lambda _:None):
        return candidate_paths(self.mod,self.shader,self.common,selected or self.runtime,TARGETS,log)
    def test_old_runtime_override_does_not_hide_game_root(self):
        core=self.touch(self.root/"SPTarkov.Server.Core.dll")
        reflection=self.touch(self.root/"SPT_Server/publish/bin/SPTarkov.Reflection.dll")
        not_used=self.touch(self.runtime/"user/mods/bad/SPTarkov.Server.Core.dll")
        self.assertIn(core,self.discover())
        self.assertIn(reflection,self.discover())
        self.assertNotIn(not_used,self.discover())
    def test_shortcut_target_outside_original_search_and_unusual_exe(self):
        shortcut=self.touch(self.root/"SPT.Server.lnk")
        target=self.touch(self.root/"other-folder/publish/HostProcess.exe")
        core=self.touch(target.parent/"SPTarkov.Server.Core.dll")
        data={"target":str(target),"arguments":"","working":str(target.parent)}
        logs=[]
        with patch("server_bundle._windows_shortcut",return_value=data):
            files=self.discover(log=logs.append)
        self.assertIn(target,files);self.assertIn(core,files)
        self.assertTrue(any("Resolved server shortcut" in x for x in logs))
    def test_dotnet_launcher_arguments_and_space_in_folder(self):
        shortcut=self.touch(self.root/"SPT.Server.lnk")
        dotnet=self.touch(Path(self.temp.name)/"host/dotnet.exe")
        server=self.touch(self.root/"server publish/SPTarkov.Server.dll")
        core=self.touch(server.parent/"SPTarkov.Server.Core.dll")
        data={"target":str(dotnet),"arguments":'"'+str(server)+'" --flag',"working":str(server.parent)}
        with patch("server_bundle._windows_shortcut",return_value=data):
            files=self.discover(shortcut)
        self.assertIn(server,files);self.assertIn(core,files);self.assertNotIn(dotnet,files)
    def test_external_override_isolated_from_other_install(self):
        self.touch(self.root/"SPTarkov.Server.Core.dll")
        external=self.touch(Path(self.temp.name)/"selected/SPTarkov.Reflection.dll")
        self.assertEqual(self.discover(external.parent),[external])
    def test_invalid_saved_path_falls_back(self):
        core=self.touch(self.runtime/"SPTarkov.Server.Core.dll")
        self.assertIn(core,self.discover(self.root/"missing"))
    def test_named_tushonka_executable(self):
        server=self.touch(self.runtime/"bin/tushonka.exe")
        self.assertIn(server,self.discover())
    def test_marker_beyond_8m_and_incidental_marker(self):
        # A synthetic .NET 6 bundle has an irrelevant first marker, a valid
        # header beyond the previous scan limit, and a compressed target DLL.
        blob=bytearray(b"\0"*(9*1024*1024))
        blob[32:40]=struct.pack("<Q",999999999);blob[40:40+len(MARKER)]=MARKER
        pos=len(blob);blob+=b"\0"*8+MARKER
        payload=b"MZ"+b"test managed assembly bytes"*100
        compressed=zlib.compressobj(wbits=-15);packed=compressed.compress(payload)+compressed.flush()
        off=len(blob);blob+=packed
        header=len(blob);struct.pack_into("<Q",blob,pos,header)
        def string(s):
            out=s.encode();return bytes([len(out)])+out
        blob+=struct.pack("<IIi",6,0,1)+string("id")+struct.pack("<QQQQQ",0,0,0,0,0)
        blob+=struct.pack("<qqqB",off,len(payload),len(packed),1)+string("SPTarkov.Server.Core.dll")
        exe=self.root/"fixture.exe";exe.write_bytes(blob)
        self.assertEqual(read_assemblies(exe,{"sptarkov.server.core.dll"}),{"sptarkov.server.core.dll":payload})
    def test_invalid_shortcut_does_not_hide_detected_server(self):
        self.touch(self.root/"SPT.Server.lnk");core=self.touch(self.runtime/"SPTarkov.Server.Core.dll")
        with patch("server_bundle._windows_shortcut",side_effect=ValueError("not available")):
            self.assertIn(core,self.discover())
if __name__=="__main__":unittest.main()
