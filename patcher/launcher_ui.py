"""SPT 5.0 WTT Patcher V44 beta 2 — guided desktop launcher."""
from __future__ import annotations
import json
import os
import queue
import subprocess
import threading
import traceback
from dataclasses import replace
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from installer import (Installation, discover, probe, installed_mods, mod_summary, eligible,
                       load_settings, save_settings, blocking_processes, deploy, list_backups,
                       restore_backup, resolved, SafetyError)
from workflow import Options, run_all

BG="#F0F3F7"; CARD="#FFFFFF"; INK="#172536"; MUTED="#64748B"; BORDER="#DCE3EA"
NAVY="#142A3D"; TEAL="#087F76"; GREEN="#157253"; AMBER="#986009"; RED="#B34242"
FONT="Segoe UI"

def open_path(p):
    p=Path(p)
    if not p.exists():raise ValueError("Path is missing: "+str(p))
    if os.name=="nt":os.startfile(str(p))
    else:subprocess.Popen(["xdg-open",str(p)])

class Launcher:
    def __init__(self, root):
        self.root=root
        self.config=load_settings()
        if not isinstance(self.config,dict):self.config={}
        self.installation=None
        self.mods={}
        self.rows={}
        self.last_batch=None
        self.busy=False
        self.task=None
        self.stop=threading.Event()
        self.q=queue.Queue()
        self.options=Options()
        for k,v in dict(self.config.get("options",{}) or {}).items():
            if hasattr(self.options,k):setattr(self.options,k,v)
        self.work=tk.StringVar(value="")
        self.search=tk.StringVar()
        self.status=tk.StringVar(value="Looking for SPT…")
        self.phase=tk.StringVar(value="Ready")
        self.percent=tk.StringVar(value="")
        self.step=tk.DoubleVar(value=0)
        self.path=tk.StringVar(value="")
        self.count=tk.StringVar(value="0 detected")
        self.build()
        self.root.after(80,self.pump)
        self.root.after(160,lambda:self.auto_find(initial=True))

    def style(self):
        s=ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".",font=(FONT,10),background=BG,foreground=INK)
        s.configure("TFrame",background=BG)
        s.configure("Card.TFrame",background=CARD)
        s.configure("TLabel",background=BG,foreground=INK)
        s.configure("Card.TLabel",background=CARD,foreground=INK)
        s.configure("Muted.TLabel",background=CARD,foreground=MUTED,font=(FONT,9))
        s.configure("Title.TLabel",background=CARD,foreground=INK,font=(FONT,13,"bold"))
        s.configure("TButton",padding=(11,7),background="#E5EBF1",foreground=INK,bordercolor=BORDER,lightcolor="#E5EBF1",darkcolor="#E5EBF1",font=(FONT,10))
        s.map("TButton",background=[("active","#DCE5ED"),("disabled","#EEF1F5")],foreground=[("disabled","#9BA7B4")])
        s.configure("Accent.TButton",background=TEAL,foreground="white",bordercolor=TEAL,lightcolor=TEAL,darkcolor=TEAL,font=(FONT,10,"bold"),padding=(16,9))
        s.map("Accent.TButton",background=[("active","#096D66"),("disabled","#B9CEC9")],foreground=[("disabled","#F5F8F7")])
        s.configure("TEntry",fieldbackground=CARD,padding=6,bordercolor=BORDER)
        s.configure("TRadiobutton",background=CARD,foreground=INK,font=(FONT,10),padding=(1,4))
        s.map("TRadiobutton",background=[("active",CARD)])
        s.configure("Treeview",background=CARD,fieldbackground=CARD,foreground=INK,rowheight=27,bordercolor=BORDER,relief="flat",font=(FONT,10))
        s.configure("Treeview.Heading",background="#E9EEF3",foreground=MUTED,font=(FONT,9,"bold"),padding=(6,6),relief="flat")
        s.map("Treeview",background=[("selected","#D8F1ED")],foreground=[("selected",INK)])
        s.configure("TNotebook",background=BG,borderwidth=0)
        s.configure("TNotebook.Tab",background="#E6EBF0",foreground=MUTED,padding=(14,7))
        s.map("TNotebook.Tab",background=[("selected",CARD)],foreground=[("selected",INK)])
        s.configure("Horizontal.TProgressbar",troughcolor="#DDE5EA",background=TEAL,bordercolor="#DDE5EA",lightcolor=TEAL,darkcolor=TEAL,thickness=8)
        return s

    def card(self,parent,padding=12):
        outer=tk.Frame(parent,bg=BORDER,bd=0,highlightthickness=0)
        inner=ttk.Frame(outer,style="Card.TFrame",padding=padding)
        inner.pack(fill="both",expand=True,padx=1,pady=1)
        return outer,inner

    def build(self):
        r=self.root;r.title("SPT 5.0 Compatibility Patcher • V44 BETA 2")
        r.configure(bg=BG)
        w=min(1180,r.winfo_screenwidth()-35);h=min(890,r.winfo_screenheight()-80)
        r.geometry(f"{max(w,860)}x{max(h,650)}")
        r.minsize(860,650)
        self.style()
        self.buttons=[]
        header=tk.Frame(r,bg=NAVY,padx=21,pady=14)
        header.pack(fill="x")
        left=tk.Frame(header,bg=NAVY);left.pack(side="left",fill="x",expand=True)
        tk.Label(left,text="SPT Compatibility Patcher",bg=NAVY,fg="white",font=(FONT,20,"bold")).pack(anchor="w")
        tk.Label(left,text="SPT 5.0  /  WTT and supported mod packs",bg=NAVY,fg="#B8CBD7",font=(FONT,10)).pack(anchor="w",pady=(2,0))
        tk.Label(header,text="V44 BETA 2",bg="#254760",fg="#EAF5F8",font=(FONT,11,"bold"),padx=11,pady=7).pack(side="right")
        body=ttk.Frame(r,padding=(16,12,16,10));body.pack(fill="both",expand=True)

        box,setup=self.card(body,10);box.pack(fill="x",pady=(0,10))
        top=ttk.Frame(setup,style="Card.TFrame");top.pack(fill="x")
        ttk.Label(top,text="1. SPT installation",style="Title.TLabel").pack(side="left")
        self.btn(top,"Advanced settings",self.advanced).pack(side="right")
        self.btn(top,"Restore backup",self.restore_dialog).pack(side="right",padx=(0,7))
        path_row=ttk.Frame(setup,style="Card.TFrame");path_row.pack(fill="x",pady=(7,4))
        self.path_entry=ttk.Entry(path_row,textvariable=self.path,state="readonly")
        self.path_entry.pack(side="left",fill="x",expand=True)
        self.btn(path_row,"Browse…",self.browse_install).pack(side="left",padx=(7,0))
        self.btn(path_row,"Find automatically",self.auto_find).pack(side="left",padx=(7,0))
        self.setup_line=tk.Label(setup,textvariable=self.status,bg=CARD,fg=MUTED,anchor="w",font=(FONT,9),justify="left")
        self.setup_line.pack(fill="x",pady=(3,0))

        middle=ttk.Frame(body);middle.pack(fill="x",pady=(0,10))
        middle.columnconfigure(0,weight=3);middle.columnconfigure(1,weight=2)
        modbox,modcard=self.card(middle);modbox.grid(row=0,column=0,sticky="nsew",padx=(0,8))
        opbox,opcard=self.card(middle);opbox.grid(row=0,column=1,sticky="nsew")
        title=ttk.Frame(modcard,style="Card.TFrame");title.pack(fill="x")
        self.mod_title=tk.StringVar(value="2. Detected mods")
        ttk.Label(title,textvariable=self.mod_title,style="Title.TLabel").pack(side="left")
        ttk.Label(title,textvariable=self.count,style="Muted.TLabel").pack(side="right")
        sr=ttk.Frame(modcard,style="Card.TFrame");sr.pack(fill="x",pady=(6,6))
        ttk.Label(sr,text="Filter",style="Muted.TLabel").pack(side="left",padx=(0,6))
        ttk.Entry(sr,textvariable=self.search,width=16).pack(side="left",fill="x",expand=True)
        self.btn(sr,"Add folder…",self.add_mod).pack(side="left",padx=(4,0))
        self.search.trace_add("write",lambda *_:self.render_mods())
        listframe=ttk.Frame(modcard,style="Card.TFrame");listframe.pack(fill="both",expand=True)
        self.modtree=ttk.Treeview(listframe,columns=("check","name","info"),show="headings",selectmode="none",height=5)
        self.modtree.heading("check",text="");self.modtree.heading("name",text="Mod");self.modtree.heading("info",text="Content")
        self.modtree.column("check",width=31,minwidth=31,stretch=False,anchor="center")
        self.modtree.column("name",width=235,minwidth=140,stretch=True)
        self.modtree.column("info",width=108,minwidth=94,stretch=False)
        sb=ttk.Scrollbar(listframe,orient="vertical",command=self.modtree.yview)
        self.modtree.configure(yscrollcommand=sb.set);self.modtree.pack(side="left",fill="both",expand=True);sb.pack(side="right",fill="y")
        self.modtree.tag_configure("added",foreground=TEAL)
        self.mod_note=tk.StringVar(value="All supported installed mods will be processed.")
        ttk.Label(modcard,textvariable=self.mod_note,style="Muted.TLabel",wraplength=455).pack(anchor="w",pady=(6,0))

        ttk.Label(opcard,text="Repair everything",style="Title.TLabel").pack(anchor="w")
        ttk.Label(opcard,text="All stages run automatically for every supported mod.",style="Muted.TLabel",wraplength=365).pack(anchor="w",pady=(3,7))
        for label in ("Server compatibility & TCF metadata","Shaders, textures & original firing sounds","First-person animations, weapon icons & quests","Duplicate-item scan, backups & installation"):
            ttk.Label(opcard,text="✓  "+label,style="Card.TLabel",wraplength=365).pack(anchor="w",pady=2)
        self.action_btn=self.btn(opcard,"Repair & install all",self.start,accent=True)
        self.action_btn.pack(side="bottom",fill="x",pady=(10,0))

        bottom_box,bottom=self.card(body,10);bottom_box.pack(fill="both",expand=True,pady=(0,8))
        title2=ttk.Frame(bottom,style="Card.TFrame");title2.pack(fill="x")
        ttk.Label(title2,text="4. Results",style="Title.TLabel").pack(side="left")
        self.open_work_btn=self.btn(title2,"Open work folder",self.open_work);self.open_work_btn.pack(side="right")
        self.report_btn=self.btn(title2,"Open report",self.report);self.report_btn.pack(side="right",padx=(0,6))
        self.build_log_btn=self.btn(title2,"Client build log",self.build_log);self.build_log_btn.pack(side="right",padx=(0,6))
        progressbar=ttk.Frame(bottom,style="Card.TFrame");progressbar.pack(fill="x",pady=(6,3))
        ttk.Label(progressbar,textvariable=self.phase,style="Muted.TLabel").pack(side="left",fill="x",expand=True)
        ttk.Label(progressbar,textvariable=self.percent,style="Muted.TLabel").pack(side="right")
        self.bar=ttk.Progressbar(bottom,variable=self.step,maximum=100,mode="determinate");self.bar.pack(fill="x",pady=(0,6))
        self.tabs=ttk.Notebook(bottom);self.tabs.pack(fill="both",expand=True)
        resframe=ttk.Frame(self.tabs,style="Card.TFrame");logframe=ttk.Frame(self.tabs,style="Card.TFrame")
        self.tabs.add(resframe,text="Repair results");self.tabs.add(logframe,text="Activity log")
        self.results=ttk.Treeview(resframe,columns=("mod","status","summary"),show="headings",selectmode="extended",height=4)
        for c,t,width,stretch in (("mod","Mod",180,False),("status","Result",175,False),("summary","Details",525,True)):
            self.results.heading(c,text=t);self.results.column(c,width=width,minwidth=100,stretch=stretch)
        rs=ttk.Scrollbar(resframe,orient="vertical",command=self.results.yview)
        self.results.configure(yscrollcommand=rs.set);self.results.pack(side="left",fill="both",expand=True);rs.pack(side="right",fill="y")
        self.results.bind("<<TreeviewSelect>>",lambda *_:self.update_buttons())
        self.results.bind("<Double-1>",lambda *_:self.report())
        for t,color in (("review",AMBER),("failed",RED),("good",GREEN),("plain",INK)):
            self.results.tag_configure(t,foreground=color)
        self.log=tk.Text(logframe,wrap="word",state="disabled",height=5,bg="#F8FAFC",fg=INK,relief="flat",font=("Consolas",9),padx=8,pady=7)
        ls=ttk.Scrollbar(logframe,orient="vertical",command=self.log.yview);self.log.configure(yscrollcommand=ls.set)
        self.log.pack(side="left",fill="both",expand=True);ls.pack(side="right",fill="y")
        foot=ttk.Frame(body);foot.pack(fill="x")
        ttk.Label(foot,text="Originals are kept. Static checks do not guarantee gameplay compatibility.",foreground=MUTED,font=(FONT,9)).pack(side="left")
        self.stop_btn=ttk.Button(foot,text="Stop after current mod",command=self.request_stop,state="disabled")
        self.stop_btn.pack(side="right")
        r.protocol("WM_DELETE_WINDOW",self.close)
        self.update_buttons()

    def btn(self,parent,text,callback,accent=False):
        b=ttk.Button(parent,text=text,command=callback,style="Accent.TButton" if accent else "TButton")
        self.buttons.append(b);return b
    def append(self,msg):
        self.log.configure(state="normal");self.log.insert("end",str(msg)+"\n");self.log.see("end");self.log.configure(state="disabled")
    def emit(self,kind,data):self.q.put((kind,data))
    def run_task(self, task, callback, phase="Working…", stoppable=False):
        if self.busy:return
        self.busy=True;self.stop.clear();self.task=(callback,stoppable)
        self.phase.set(phase);self.percent.set("");self.bar.configure(mode="indeterminate");self.bar.start(11)
        self.update_buttons()
        def work():
            try:self.emit("done",task())
            except Exception as e:
                self.emit("log",traceback.format_exc())
                self.emit("error",str(e))
        threading.Thread(target=work,daemon=True).start()
    def pump(self):
        try:
            while True:
                kind,data=self.q.get_nowait()
                if kind=="log":self.append(data)
                elif kind=="phase":
                    a,b,name=data;self.bar.stop();self.bar.configure(mode="determinate");self.step.set(100*a/max(b,1));self.percent.set(f"{int(100*a/max(b,1))}%");self.phase.set(name if len(name)<110 else name[:107]+"…")
                elif kind=="result":self.add_result(data)
                elif kind in ("done","error"):
                    cb=self.task[0] if self.task else None
                    self.busy=False;self.task=None;self.bar.stop();self.bar.configure(mode="determinate")
                    if kind=="error":
                        self.phase.set("Action stopped");self.percent.set("");self.append(data)
                        messagebox.showerror("SPT Patcher",data,parent=self.root)
                    else:
                        self.phase.set("Finished");self.step.set(100);self.percent.set("100%")
                        if cb:cb(data)
                    self.update_buttons()
        except queue.Empty:pass
        except Exception as e:
            self.busy=False;self.task=None;self.bar.stop();self.update_buttons()
            messagebox.showerror("SPT Patcher",str(e),parent=self.root)
        self.root.after(80,self.pump)
    def request_stop(self):
        if self.busy:
            self.stop.set();self.phase.set("Stopping after the current mod…");self.stop_btn.configure(state="disabled")
    def remember(self):
        if self.installation:
            i=self.installation
            self.config.update(root=str(i.root),mods=str(i.mods),shaders=str(i.shaders or ""),commonlib=str(i.commonlib or ""),
                               runtime=str(i.runtime),work=self.work.get(),options=vars(self.options))
        if self.last_batch:self.config["last_batch"]=str(self.last_batch)
        else:self.config.pop("last_batch",None)
        save_settings(self.config)
    def choose_install(self,items):
        if not items:return None
        if len(items)==1:return items[0]
        win=tk.Toplevel(self.root);win.title("Choose SPT installation");win.transient(self.root);win.grab_set()
        win.geometry("750x310")
        ttk.Label(win,text="Multiple installations found. Choose the one you use.",font=(FONT,12,"bold"),padding=12).pack(anchor="w")
        tree=ttk.Treeview(win,columns=("root","details"),show="headings",selectmode="browse")
        tree.heading("root",text="Installation");tree.heading("details",text="Detected files")
        tree.column("root",width=420);tree.column("details",width=270)
        for n,i in enumerate(items):
            desc=("Game assets found" if i.shaders else "Game assets missing")+" / "+("CommonLib found" if i.commonlib else "CommonLib missing")
            tree.insert("","end",iid=str(n),values=(str(i.root),desc))
        tree.pack(fill="both",expand=True,padx=12);tree.selection_set("0")
        ret=[]
        def accept():
            s=tree.selection()
            if s:ret.append(items[int(s[0])]);win.destroy()
        ttk.Button(win,text="Use selected installation",command=accept,style="Accent.TButton").pack(anchor="e",pady=10,padx=12)
        tree.bind("<Double-1>",lambda _:accept());self.root.wait_window(win)
        return ret[0] if ret else None
    def auto_find(self,initial=False):
        if self.busy:return
        saved=self.config.get("root")
        def task():
            if initial and saved:
                same=[i for i in probe(saved) if str(i.mods)==self.config.get("mods")]
                if same:return same
            return discover([saved])
        def done(items):
            if not items:
                self.status.set("No installation found automatically. Browse to the folder containing SPT_Runtime.")
                self.setup_line.configure(fg=AMBER)
                return
            found=self.choose_install(items)
            if found:self.set_installation(found,restore_settings=initial)
        self.run_task(task,done,"Finding local SPT installations…")
    def browse_install(self):
        if self.busy:return
        folder=filedialog.askdirectory(title="Choose SPT game or SPT_Runtime folder",initialdir=str(self.installation.root) if self.installation else None,parent=self.root)
        if not folder:return
        try:items=probe(folder)
        except Exception as ex:messagebox.showerror("Installation",str(ex),parent=self.root);return
        if not items:
            messagebox.showerror("Not an SPT folder","Select the parent containing SPT_Runtime, or SPT_Runtime itself (must contain user/mods).",parent=self.root);return
        found=self.choose_install(items)
        if found:self.set_installation(found)
    def set_installation(self,i,restore_settings=False):
        old=self.installation
        if restore_settings and self.config.get("mods")==str(i.mods):
            o={k:Path(self.config[k]) for k in ("shaders","commonlib") if self.config.get(k)}
            o={k:v for k,v in o.items() if v.exists()}
            i=replace(i,**o)
            # Older launcher versions stored a server EXE in the runtime field.
            legacy=self.config.get("runtime")
            if legacy and Path(legacy).exists() and Path(legacy)!=i.runtime and not self.options.server_path:
                self.options.server_path=legacy
        elif self.config.get("mods")!=str(i.mods):
            self.options.server_path=None
        self.installation=i;self.path.set(str(i.root))
        self.work.set(self.config.get("work") if restore_settings and self.config.get("mods")==str(i.mods) and self.config.get("work") else str(i.work))
        self.mods={str(p):(p,info,False) for p,info in installed_mods(i)}
        self.search.set("")
        self.render_mods()
        self.status.set(f"Game assets: {'found' if i.shaders else 'missing'}     •     CommonLib: {'found' if i.commonlib else 'missing'}     •     {len(self.mods)} supported installed mod(s)")
        self.setup_line.configure(fg=GREEN if i.shaders and i.commonlib else AMBER)
        if old and old.mods!=i.mods:self.clear_results();self.last_batch=None
        if restore_settings and self.config.get("last_batch"):
            try:
                path=Path(self.config["last_batch"])
                data=json.loads((path/"SUMMARY.json").read_text(encoding="utf-8"))
                if isinstance(data,list):
                    self.last_batch=path
                    for row in data:
                        if isinstance(row,dict):self.add_result(row)
            except (OSError,ValueError,KeyError):pass
        self.remember();self.update_buttons()
    def render_mods(self):
        if not hasattr(self,"modtree"):return
        self.modtree.delete(*self.modtree.get_children())
        q=self.search.get().strip().casefold()
        for id,(p,info,ext) in sorted(self.mods.items(),key=lambda kv:kv[1][0].name.casefold()):
            if q and q not in p.name.casefold():continue
            self.modtree.insert("","end",iid=id,values=("✓",p.name+("  (external)" if ext else ""),info),tags=("added",) if ext else ())
        self.count.set(f"{len(self.mods)} detected")
        self.mod_note.set("All supported mods are included. The filter only changes this list." if self.mods else "No supported mod folders detected. Automatic repair will check again.")
        self.update_buttons()
    def add_mod(self):
        if not self.installation:
            messagebox.showinfo("Setup","Choose your SPT installation first.",parent=self.root);return
        p=filedialog.askdirectory(title="Choose extracted mod folder containing bundles.json",parent=self.root)
        if not p:return
        p=resolved(p)
        if not eligible(p):
            # A common zip layout has one named mod folder under the extraction directory.
            options=[q for q in p.iterdir() if q.is_dir() and eligible(q)]
            if len(options)==1:p=options[0]
            else:
                messagebox.showerror("Unsupported folder","Select the extracted mod itself, containing bundles.json, bundles and a server DLL (or EpicsAIO.dll).",parent=self.root);return
        if "commonlib" in p.name.casefold():
            messagebox.showerror("CommonLib","CommonLib is a dependency; it is not a repair target.",parent=self.root);return
        key=str(p);self.mods[key]=(p,mod_summary(p),p.parent!=self.installation.mods);self.search.set("");self.render_mods()
    def update_buttons(self):
        if not hasattr(self,"report_btn"):return
        state="disabled" if self.busy else "normal"
        for b in self.buttons:b.configure(state=state)
        ok=not self.busy and self.installation is not None
        self.action_btn.configure(state="normal" if ok else "disabled")
        self.report_btn.configure(state="normal" if not self.busy and (self.rows or self.last_batch) else "disabled")
        self.open_work_btn.configure(state="normal" if ok else "disabled")
        if hasattr(self,"stop_btn"):self.stop_btn.configure(state="normal" if self.busy and self.task and self.task[1] and not self.stop.is_set() else "disabled")
    def clear_results(self):
        self.results.delete(*self.results.get_children());self.rows.clear()
    def add_result(self,row):
        # Validate saved result schema lightly; never treat a report as execution instructions.
        name=row.get("name","Mod");status=str(row.get("status",""));summary=str(row.get("summary",""))
        plan=row.get("plan")
        ready=False
        if plan:
            try:
                d=json.loads(Path(plan).read_text(encoding="utf-8"))
                ready=d.get("state")=="ready" and self.installation and d.get("mods")==str(self.installation.mods)
            except (OSError,ValueError):pass
        row=dict(row);row["plan"]=plan if ready else None
        if status.startswith("INSTALL ERROR"):label="Install error";tag="failed"
        elif status.startswith("INSTALLED"):label="Installed • review needed" if "REVIEW" in status else "Installed • test in game";tag="review" if "REVIEW" in status else "good"
        elif status.startswith("UNCHANGED"):label="Unchanged • review needed" if "REVIEW" in status else "Unchanged";tag="review" if "REVIEW" in status else "plain"
        elif "FAILED" in status:label="Failed";tag="failed"
        elif ready and "REVIEW" in status:label="Ready • review needed";tag="review"
        elif ready:label="Ready to install";tag="good"
        elif "REVIEW" in status:label="Review needed";tag="review"
        elif "COMPLETED" in status:label="Complete";tag="good"
        else:label=status.replace(" — "," • ")[:35];tag="plain"
        iid=self.results.insert("","end",values=(name,label,summary),tags=(tag,))
        self.rows[iid]=row
        self.update_buttons()
    def confirmed_closed(self,message):
        active=[p for p in blocking_processes() if p!="Process check unavailable"]
        if active:
            messagebox.showerror("Close SPT first","These apps are still running:\n"+"\n".join(active),parent=self.root);return False
        return messagebox.askyesno("Confirm action",message+"\n\nMake sure Tarkov, SPT server and TCF are completely closed.",parent=self.root)
    def start(self):
        if self.busy or not self.installation:return
        external=[p for p,info,ext in self.mods.values() if ext]
        i=self.installation;out=self.work.get()
        opts=replace(self.options,shader=True,audio=True,animation=True,animation_filter="",install_review=True)
        identity=" Local TCF identities may change old mod GUIDs; original Content Backport identity is preserved." if opts.local_identity else ""
        msg=("Repair and install ALL supported mods in this SPT installation?\n\n"
             "All repair stages run automatically. Every replaced original is backed up. A separate preview-only client plugin is built against the local SPT 5.0 API. It requires the .NET 10 SDK. "
             "Unsupported and failed repairs are not installed. Epic’s AIO includes server/quest repair and the content-detected optic layout repair; unrelated assets and the original client plugin are left unchanged.\n\n"
             "Completed repairs with outstanding review warnings will also be installed; "
             "they may still need fixes."+identity+" Static checks cannot guarantee in-game compatibility.")
        if not self.confirmed_closed(msg):return
        self.clear_results();self.last_batch=None;self.tabs.select(0);self.remember()
        self.append("\nREPAIR & INSTALL ALL")
        def task():
            return run_all(i,out,True,opts,self.emit,self.stop,external=external)
        def done(data):
            rows,batch=data;self.last_batch=batch;self.remember()
            installed=sum(r.get("status","").startswith("INSTALLED") for r in rows)
            review=sum("REVIEW" in r.get("status","") for r in rows)
            errors=sum("FAILED" in r.get("status","") or "INSTALL ERROR" in r.get("status","") for r in rows)
            skipped=sum(r.get("status","").startswith("SKIPPED") for r in rows)
            self.phase.set(f"{installed} installed/repaired • {review} review • {errors} errors • {skipped} skipped")
            self.tabs.select(0)
        self.run_task(task,done,"Checking prerequisites…",stoppable=True)
    def report(self):
        if self.busy:return
        selected=self.results.selection()
        p=self.rows.get(selected[0],{}).get("report") if selected else None
        if not p and self.last_batch:p=Path(self.last_batch)/"SUMMARY.txt"
        if p:
            try:open_path(p)
            except Exception as e:messagebox.showerror("Open report",str(e),parent=self.root)
    def build_log(self):
        if self.busy:return
        batch=Path(self.last_batch) if self.last_batch else None
        p=batch/"RUNTIME-PREVIEW"/"BUILD.txt" if batch else None
        if not p or not p.is_file():
            messagebox.showinfo("Client build log","No client build log was generated in the last completed batch.",parent=self.root);return
        try:open_path(p)
        except Exception as e:messagebox.showerror("Client build log",str(e),parent=self.root)
    def open_work(self):
        if not self.installation:return
        try:
            p=Path(self.work.get());p.mkdir(parents=True,exist_ok=True);open_path(p)
        except Exception as e:messagebox.showerror("Work folder",str(e),parent=self.root)
    def restore_dialog(self):
        if not self.installation:
            messagebox.showinfo("Restore","Choose your SPT installation first.",parent=self.root);return
        i=self.installation
        backups=list_backups(i)
        if not backups:
            messagebox.showinfo("Restore","No registered backups found for this installation. Earlier patcher versions may have backups in their report folders.",parent=self.root);return
        win=tk.Toplevel(self.root);win.title("Restore an original mod");win.transient(self.root);win.grab_set();win.geometry("750x350")
        ttk.Label(win,text="Choose the original mod version to restore",font=(FONT,13,"bold"),padding=12).pack(anchor="w")
        tr=ttk.Treeview(win,columns=("name","date","type"),show="headings",selectmode="browse")
        for k,t,w in (("name","Mod",250),("date","Backup date",230),("type","Action",220)):
            tr.heading(k,text=t);tr.column(k,width=w)
        for n,(p,j) in enumerate(backups):
            date=j.get("created","");tr.insert("","end",iid=str(n),values=(j.get("name"),date,("Undo "+j.get("mode","file")+" repair") if j.get("kind")=="file_repair" else ("Restore original" if j.get("original_exists") else "Remove new mod (keep copy)")))
        tr.pack(fill="both",expand=True,padx=12);tr.selection_set("0")
        def accept():
            sel=tr.selection()
            if not sel:return
            folder,j=backups[int(sel[0])]
            win.destroy()
            if not self.confirmed_closed(f"Restore {j.get('name')}? The currently installed version, if present, will also be kept as a backup."):return
            self.run_task(lambda:restore_backup(i,folder,lambda s:self.emit("log",s)),lambda _:self.phase.set("Original restored; replaced version preserved."),"Restoring backup…")
        ttk.Button(win,text="Restore selected backup",style="Accent.TButton",command=accept).pack(anchor="e",padx=12,pady=10)
    def advanced(self):
        if not self.installation:
            messagebox.showinfo("Advanced settings","Choose your SPT installation first.",parent=self.root);return
        i=self.installation
        win=tk.Toplevel(self.root);win.transient(self.root);win.grab_set();win.title("Advanced settings");win.geometry("860x470");win.minsize(700,430)
        frm=ttk.Frame(win,padding=16);frm.pack(fill="both",expand=True);frm.columnconfigure(1,weight=1)
        ttk.Label(frm,text="Detected paths and repair options",font=(FONT,15,"bold")).grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,14))
        fields=[("Game shaders",str(i.shaders or ""),False),("CommonLib server DLL",str(i.commonlib or ""),False),
                ("SPT server folder / EXE / shortcut",self.options.server_path or str(i.runtime),True),("Work and report folder",self.work.get(),True),
                ("Old game assets (optional)",self.options.legacy_root or "",True)]
        vs=[]
        for n,(label,value,isdir) in enumerate(fields,1):
            v=tk.StringVar(value=value);vs.append(v)
            ttk.Label(frm,text=label).grid(row=n,column=0,sticky="w",pady=4)
            ttk.Entry(frm,textvariable=v).grid(row=n,column=1,sticky="ew",padx=8)
            def pick(v=v,isdir=isdir,label=label):
                if label=="SPT server folder / EXE / shortcut":
                    use_file=messagebox.askyesno("Server path","Select the SPT.Server shortcut, EXE or DLL? Choose No to browse for the server directory.",parent=win)
                    p=filedialog.askopenfilename(title=label,parent=win,filetypes=[("Server files","*.lnk *.exe *.dll"),("Windows shortcut","*.lnk"),("Windows executable","*.exe"),("Managed library","*.dll"),("All files","*.*")]) if use_file else filedialog.askdirectory(title=label,parent=win)
                else:p=filedialog.askdirectory(title=label,parent=win) if isdir else filedialog.askopenfilename(title=label,parent=win)
                if p:v.set(p)
            ttk.Button(frm,text="Browse…",command=pick).grid(row=n,column=2)
        identity=tk.BooleanVar(value=self.options.local_identity)
        ttk.Checkbutton(frm,text="Create local TCF identity (changes old mod GUID; may affect dependencies)",variable=identity).grid(row=7,column=0,columnspan=3,sticky="w",pady=4)
        ttk.Label(frm,text="All repair stages and automatic installation are enabled.",foreground=MUTED).grid(row=9,column=0,columnspan=3,sticky="w",pady=4)
        def save():
            x=[v.get().strip() for v in vs]
            if not x[2] or not Path(x[2]).exists() or not x[3]:
                messagebox.showerror("Settings","Server path and work folder are required.",parent=win);return
            self.installation=replace(i,shaders=resolved(x[0]) if x[0] else None,commonlib=resolved(x[1]) if x[1] else None)
            self.work.set(x[3]);self.options=Options(local_identity=identity.get(),legacy_root=x[4] or None,server_path=x[2])
            self.status.set(f"Game assets: {'found' if self.installation.shaders and self.installation.shaders.is_file() else 'missing'}     •     CommonLib: {'found' if self.installation.commonlib and self.installation.commonlib.is_file() else 'missing'}     •     {len(self.mods)} supported mod(s)")
            self.remember();win.destroy()
        ttk.Button(frm,text="Save settings",style="Accent.TButton",command=save).grid(row=13,column=2,sticky="e",pady=(8,0))
    def close(self):
        if self.busy:
            messagebox.showinfo("Patcher is working","Wait for the current operation, or stop after the current mod.",parent=self.root);return
        self.remember();self.root.destroy()

def main():
    root=tk.Tk()
    Launcher(root)
    root.mainloop()

if __name__=="__main__":main()
