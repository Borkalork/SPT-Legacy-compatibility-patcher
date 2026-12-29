// SPDX-License-Identifier: MPL-2.0
package main

import (
    "archive/zip"
    "bytes"
    "crypto/sha256"
    "encoding/hex"
    "encoding/json"
    "fmt"
    "io"
    "io/fs"
    "os"
    "path/filepath"
    "strings"
)

type entry struct { Size int64 `json:"size"`; SHA256 string `json:"sha256"` }
type manifest map[string]entry

func safePath(name string) bool {
    if !fs.ValidPath(name) || name=="." || strings.ContainsAny(name, "\\:\x00") { return false }
    for _,part:=range strings.Split(name,"/") {
        if strings.HasSuffix(part,".") || strings.HasSuffix(part," ") {return false}
        upper:=strings.ToUpper(strings.Split(part,".")[0])
        if upper=="CON"||upper=="PRN"||upper=="AUX"||upper=="NUL"||upper=="COM1"||upper=="LPT1" {return false}
    }
    return true
}
func parseManifest(data []byte) (manifest,error) {
    var m manifest
    if err:=json.Unmarshal(data,&m);err!=nil{return nil,err}
    seen:=map[string]bool{}
    for name,v:=range m {
        key:=strings.ToLower(name)
        if !safePath(name)||seen[key]||v.Size<0||len(v.SHA256)!=64{return nil,fmt.Errorf("invalid payload manifest: %s",name)}
        if _,err:=hex.DecodeString(v.SHA256);err!=nil{return nil,err}
        seen[key]=true
    }
    if len(m)==0{return nil,fmt.Errorf("empty payload")}
    return m,nil
}
func fileHash(r io.Reader)(int64,string,error) {
    h:=sha256.New()
    n,err:=io.Copy(h,r)
    return n,hex.EncodeToString(h.Sum(nil)),err
}
func checkCache(root string,m manifest) error {
    count:=0
    returnErr:=filepath.WalkDir(root,func(p string,d fs.DirEntry,err error)error {
        if err!=nil{return err}
        if d.Type()&os.ModeSymlink!=0{return fmt.Errorf("cache contains a linked path")}
        if d.IsDir(){return nil}
        if !d.Type().IsRegular(){return fmt.Errorf("unexpected cache entry")}
        rel,err:=filepath.Rel(root,p);if err!=nil{return err}
        name:=filepath.ToSlash(rel)
        want,ok:=m[name];if !ok{return fmt.Errorf("unexpected cached file: %s",name)}
        f,err:=os.Open(p);if err!=nil{return err}
        n,h,err:=fileHash(f);f.Close()
        if err!=nil{return err}
        if n!=want.Size||h!=want.SHA256{return fmt.Errorf("cached file integrity mismatch: %s",name)}
        count++;return nil
    })
    if returnErr!=nil{return returnErr}
    if count!=len(m){return fmt.Errorf("incomplete cache")}
    return nil
}
func extractPayload(data []byte,root string,m manifest) error {
    z,err:=zip.NewReader(bytes.NewReader(data),int64(len(data)))
    if err!=nil{return err}
    if len(z.File)!=len(m){return fmt.Errorf("payload file count mismatch")}
    seen:=map[string]bool{}
    for _,f:=range z.File {
        name:=f.Name
        want,ok:=m[name]
        if !safePath(name)||!ok||seen[name]||!f.Mode().IsRegular()||uint64(want.Size)!=f.UncompressedSize64{return fmt.Errorf("invalid payload file: %s",name)}
        seen[name]=true
        target:=filepath.Join(root,filepath.FromSlash(name))
        if err:=os.MkdirAll(filepath.Dir(target),0700);err!=nil{return err}
        src,err:=f.Open();if err!=nil{return err}
        dst,err:=os.OpenFile(target,os.O_WRONLY|os.O_CREATE|os.O_EXCL,0600)
        if err!=nil{src.Close();return err}
        h:=sha256.New()
        n,err:=io.Copy(io.MultiWriter(dst,h),io.LimitReader(src,want.Size+1))
        srcErr:=src.Close();dstErr:=dst.Close()
        if err!=nil{return err};if srcErr!=nil{return srcErr};if dstErr!=nil{return dstErr}
        if n!=want.Size||hex.EncodeToString(h.Sum(nil))!=want.SHA256{return fmt.Errorf("payload integrity mismatch: %s",name)}
    }
    return nil
}
func installPayload(base string,data []byte,m manifest)(string,error) {
    if err:=os.MkdirAll(base,0700);err!=nil{return "",err}
    sum:=sha256.Sum256(data)
    dest:=filepath.Join(base,fmt.Sprintf("V44-%x",sum[:8]))
    if _,err:=os.Lstat(dest);err==nil {
        if err:=checkCache(dest,m);err==nil{return dest,nil}
        // A changed cache is never executed or overwritten. Build a fresh private copy.
        dest+=fmt.Sprintf("-%d",os.Getpid())
    } else if !os.IsNotExist(err){return "",err}
    tmp,err:=os.MkdirTemp(base,".v40-prepare-");if err!=nil{return "",err}
    defer os.RemoveAll(tmp)
    if err=extractPayload(data,tmp,m);err!=nil{return "",err}
    if err=checkCache(tmp,m);err!=nil{return "",err}
    if err=os.Rename(tmp,dest);err!=nil {
        if checkCache(dest,m)==nil{return dest,nil}
        return "",err
    }
    return dest,nil
}
