"""Windowed entrypoint: preserve error details when the console is hidden."""
from pathlib import Path
import os
import sys
import traceback
def error_log():
    p=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/".config")))/"SPT-WTT-Patcher"
    p.mkdir(parents=True,exist_ok=True)
    return p/"launcher-error.txt"
def show_error(exc):
    try:
        p=error_log();p.write_text(exc,encoding="utf-8")
        import tkinter.messagebox as mb
        mb.showerror("SPT Patcher",f"The launcher encountered an error. Details saved to:\n{p}\n\n{exc.splitlines()[-1]}")
    except Exception:
        print(exc,file=sys.stderr)
def main():
    try:
        import tkinter as tk
        root=tk.Tk()
        root.withdraw()
        from portable_support import configure_portable
        configure_portable(root)
        from launcher_ui import Launcher
        root.report_callback_exception=lambda kind,value,tb:show_error("".join(traceback.format_exception(kind,value,tb)))
        Launcher(root)
        root.deiconify()
        root.mainloop()
    except Exception:
        show_error(traceback.format_exc())
        raise SystemExit(1)

if __name__=="__main__":
    from multiprocessing import freeze_support
    freeze_support()
    main()
