// SPDX-License-Identifier: MPL-2.0
package main
import (
    _ "embed"
    "fmt"
    "os"
    "os/exec"
    "path/filepath"
    "strings"
    "syscall"
    "unsafe"
)

//go:embed payload.zip
var payload []byte
//go:embed manifest.json
var manifestBytes []byte

func box(title,message string,flags uintptr) {
    t,_:=syscall.UTF16PtrFromString(title)
    m,_:=syscall.UTF16PtrFromString(message)
    syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0,uintptr(unsafe.Pointer(m)),uintptr(unsafe.Pointer(t)),flags)
}
func main() {
    base:=os.Getenv("LOCALAPPDATA")
    if base=="" {box("SPT Patcher V43","LOCALAPPDATA is unavailable.",0x10);return}
    appbase:=filepath.Join(base,"SPT-WTT-Patcher")
    m,err:=parseManifest(manifestBytes)
    if err!=nil{box("SPT Patcher V43",err.Error(),0x10);return}
    root,err:=installPayload(filepath.Join(appbase,"portable"),payload,m)
    if err!=nil{box("SPT Patcher V43","Unable to prepare private runtime:\n"+err.Error(),0x10);return}
    app:=filepath.Join(root,"app")
    py:=filepath.Join(root,"python")
    entrypoint:=filepath.Join(app,"launcher_entry.py")
    args:=[]string{"-I","-B","-c","import sys,runpy;sys.path.insert(0,sys.argv[1]);runpy.run_path(sys.argv[2],run_name='__main__')",app,entrypoint}
    cmd:=exec.Command(filepath.Join(py,"pythonw.exe"),args...)
    cmd.Dir=app
    // Don't inherit Python paths or an arbitrary decoder DLL. Select only verified
    // local dependencies in the portable launcher.
    env:=[]string{}
    for _,v:=range os.Environ() {
        key:=strings.ToUpper(strings.SplitN(v,"=",2)[0])
        if strings.HasPrefix(key,"PYTHON")||key=="PYFMODEX_DLL_PATH"||key=="SPT_PATCHER_PORTABLE"||key=="SPT_PATCHER_LAUNCH_DIR"||key=="TCL_LIBRARY"||key=="TK_LIBRARY"{continue}
        env=append(env,v)
    }
    env=append(env,"SPT_PATCHER_PORTABLE=1","TCL_LIBRARY="+filepath.Join(py,"tcl","tcl8.6"),"TK_LIBRARY="+filepath.Join(py,"tcl","tk8.6"))
    if exe,err:=os.Executable();err==nil{env=append(env,"SPT_PATCHER_LAUNCH_DIR="+filepath.Dir(exe))}
    cmd.Env=env
    cmd.SysProcAttr=&syscall.SysProcAttr{HideWindow:true}
    if err=cmd.Run();err!=nil {
        box("SPT Patcher V43",fmt.Sprintf("The launcher did not complete successfully.\n%s\n\nSee %s",err,filepath.Join(appbase,"launcher-error.txt")),0x10)
    }
}
