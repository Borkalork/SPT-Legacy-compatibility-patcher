package main

import (
 "archive/zip"
 "bytes"
 "crypto/sha256"
 "fmt"
 "os"
 "path/filepath"
 "testing"
)
func fixture(name,content string)([]byte,manifest){
 var b bytes.Buffer
 z:=zip.NewWriter(&b)
 f,_:=z.Create(name);f.Write([]byte(content));z.Close()
 h:=sha256.Sum256([]byte(content))
 return b.Bytes(),manifest{name:entry{Size:int64(len(content)),SHA256:fmt.Sprintf("%x",h)}}
}
func TestPortableCache(t *testing.T){
 d,m:=fixture("app/entry.py","print('ok')")
 base:=filepath.Join(t.TempDir(),"spaces test")
 root,err:=installPayload(base,d,m);if err!=nil{t.Fatal(err)}
 again,err:=installPayload(base,d,m);if err!=nil||again!=root{t.Fatalf("verified cache reuse failed: %v",err)}
 os.WriteFile(filepath.Join(root,"app","entry.py"),[]byte("changed"),0600)
 if checkCache(root,m)==nil{t.Fatal("changed file accepted")}
 repaired,err:=installPayload(base,d,m);if err!=nil||repaired==root{t.Fatalf("corrupt cache not isolated: %v",err)}
 if checkCache(repaired,m)!=nil{t.Fatal("fresh cache invalid")}
}
func TestUnsafePath(t *testing.T){
 for _,name:=range []string{"../outside","/absolute","foo/../bar","foo\\bar","C:/outside","foo/CON.txt"}{
    d,m:=fixture(name,"x")
    if extractPayload(d,t.TempDir(),m)==nil{t.Fatalf("accepted %s",name)}
 }
}
func TestUnexpectedFile(t *testing.T){
 d,m:=fixture("file.py","x")
 root,err:=installPayload(t.TempDir(),d,m);if err!=nil{t.Fatal(err)}
 os.WriteFile(filepath.Join(root,"shadow.py"),[]byte("x"),0600)
 if checkCache(root,m)==nil{t.Fatal("unexpected file accepted")}
}
