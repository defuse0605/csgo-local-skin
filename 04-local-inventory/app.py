"""第四阶段本地库存入口。与游戏、账号和其他项目目录分开。"""
from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service import Session
from ui.inventory import InventoryView
from ui.editor_host import EditorHost
from ui.batch_host import BatchHost
from ui.data_manager import DataManager
from local_store import LocalSession
from contract import LocalError


def mount_panel(view, api):
    from ui.loadout import LoadoutPanel
    panel = LoadoutPanel(view, api, view.refresh)
    panel.grid(row=5, column=0, sticky="ew", pady=(12, 0))

    def update_panel(*_):
        selection = view.table.selection()
        uid = selection[0] if selection and selection[0] in view.row_by_id else None
        panel.sync(uid)

    view.table.bind("<<TreeviewSelect>>", update_panel, add="+")
    update_panel()
    return panel


def build(root, api):
    root.title("本地饰品库 · 自动保存")
    root.geometry("1100x660")
    root.minsize(900, 540)
    root.configure(bg="#101720")
    view = InventoryView(root, api)
    view.pack(expand=True, fill="both", padx=28, pady=24)
    view.panel = mount_panel(view, api)
    view.editor_host = EditorHost(view, api)
    view.data_manager = DataManager(view, view.panel, api)
    view.batch_host = BatchHost(view, api)
    return view


def recover(root, api):
    if not api.problem:
        return True
    candidate = api.latest_valid()
    if not messagebox.askyesno("恢复本地库存",
            api.problem + "\n\n发现有效备份 " + candidate.name + "\n" + candidate.summary +
            "\n\n原文件如存在，将保留在 local/recovery。是否从这份备份恢复？",
            parent=root, default="no"):
        return False
    api.replace_from(candidate)
    return True


def main():
    root = tk.Tk()
    root.withdraw()
    try:
        api = LocalSession()
        if not recover(root,api):
            root.destroy()
            return
        build(root, api)
    except LocalError as exc:
        messagebox.showerror("本地库存未打开", str(exc), parent=root)
        root.destroy()
        return
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
