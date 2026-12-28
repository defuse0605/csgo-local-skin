"""Local backups, VDF exchange and explicit replacement preview."""
from tkinter import messagebox, ttk
import tkinter as tk

from contract import LocalError
from ui.board import ACCENT, BG, FG, FONT, MUTED, PANEL

TABS = (("backups","备份"),("inbox","待导入"),("exports","已导出"),("samples","示例文件"))
PROMPTS = {
    "backups": "选择自动或手动备份，查看恢复后的变化。",
    "inbox": "请将本地 VDF 放入项目的 local/inbox 文件夹，然后刷新。",
    "exports": "这里列出 local/exports 中的 VDF。导出不会覆盖已有文件。",
    "samples": "这些是随程序附带的示例文件。导入只影响本地库存。"
}


def button(parent, title, cmd, primary=False):
    return tk.Button(parent, text=title, command=cmd, font=(FONT,10,"bold"),
                     padx=12, pady=6, bd=0, relief="flat", cursor="hand2",
                     fg=BG if primary else FG, bg=ACCENT if primary else "#314151",
                     activebackground="#adffe4", activeforeground=BG, disabledforeground="#758496")


class DataManager:
    def __init__(self, view, panel, session):
        self.view, self.panel, self.session = view, panel, session
        self.dialog = None
        self.preview = None
        self.button = button(view.header, "数据管理", self.open)
        self.button.pack(side="right")

    def open(self):
        if self.dialog is not None:
            self.dialog.lift()
            return
        win = self.dialog = tk.Toplevel(self.view)
        win.withdraw()
        win.title("本地库存 · 数据管理")
        win.geometry("688x492")
        win.minsize(688,492)
        win.transient(self.view.winfo_toplevel())
        win.configure(bg=BG)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Escape>", lambda _:self.close())
        body = tk.Frame(win,bg=BG)
        body.pack(fill="both", expand=True, padx=20, pady=16)
        body.columnconfigure(0,weight=1)
        body.rowconfigure(2,weight=1)
        header=tk.Frame(body,bg=BG)
        header.grid(row=0,column=0,sticky="ew")
        tk.Label(header,text="本地库存",font=(FONT,16,"bold"),fg=FG,bg=BG).pack(side="left")
        self.actions = {}
        for key, label, fn in (("export","导出 VDF",self.export), ("backup","立即备份",self.backup),
                               ("reload","重新载入",self.reload)):
            self.actions[key]=button(header,label,fn)
            self.actions[key].pack(side="right",padx=(8,0))
        strip = tk.Frame(body,bg=BG)
        strip.grid(row=1,column=0,sticky="ew",pady=(17,9))
        self.tabs = {}
        for key, label in TABS:
            self.tabs[key]=button(strip,label,lambda k=key:self.load(k))
            self.tabs[key].pack(side="left",padx=(0,6))
        button(strip,"刷新",lambda:self.load(self.folder)).pack(side="right")
        box=tk.Frame(body,bg=PANEL)
        box.grid(row=2,column=0,sticky="nsew")
        self.listing=tk.Listbox(box,exportselection=False,selectmode="browse",height=5,
                                fg=FG,bg=PANEL,font=(FONT,10),bd=0,highlightthickness=0,
                                activestyle="none", selectbackground="#214942",selectforeground=ACCENT)
        scrollbar=ttk.Scrollbar(box,orient="vertical",command=self.listing.yview)
        self.listing.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right",fill="y")
        self.listing.pack(side="left",fill="both",expand=True,padx=8,pady=6)
        self.listing.bind("<<ListboxSelect>>",self.select)
        self.summary=tk.StringVar(win)
        self.message=tk.StringVar(win)
        self.summary_label=tk.Label(body,textvariable=self.summary,bg=PANEL,fg=FG,anchor="w",
                                    font=(FONT,10),justify="left",padx=10,pady=6,height=4,wraplength=610)
        self.summary_label.grid(row=3,column=0,sticky="ew",pady=(5,0))
        self.status=tk.Label(body,textvariable=self.message,bg=BG,anchor="w",justify="left",
                             fg=ACCENT,font=(FONT,9),height=2,wraplength=640)
        self.status.grid(row=4,column=0,sticky="ew",pady=(4,4))
        footer=tk.Frame(body,bg=BG)
        footer.grid(row=5,column=0,sticky="ew")
        tk.Label(footer,text="仅处理本地模拟数据",font=(FONT,9),bg=BG,fg=MUTED).pack(side="left")
        self.apply_button=button(footer,"恢复所选备份",self.apply,True)
        self.apply_button.pack(side="right")
        button(footer,"关闭",self.close).pack(side="right",padx=10)
        self.load("backups")
        win.deiconify()
        win.grab_set()

    def close(self):
        if self.dialog is not None:
            self.dialog.destroy()
            self.dialog = self.preview = None

    def say(self, text, error=False):
        self.message.set(text)
        self.status.configure(fg="#ffb4b4" if error else ACCENT)

    def load(self, folder):
        self.folder=folder
        self.preview=None
        for key, tab in self.tabs.items():
            tab.configure(fg=BG if key==folder else FG, bg=ACCENT if key==folder else "#314151")
        self.listing.delete(0,"end")
        self.summary.set(PROMPTS[folder])
        self.apply_button.configure(state="disabled",text="恢复所选备份" if folder=="backups" else "导入所选 VDF")
        self.say(self.session.description)
        try:
            names=self.session.files(folder)
            for name in names:
                self.listing.insert("end",name)
            if not names:
                self.say("当前没有文件。"+PROMPTS[folder])
        except LocalError as exc:
            self.say(str(exc),True)

    def select(self, *_):
        self.preview=None
        self.apply_button.configure(state="disabled")
        selection=self.listing.curselection()
        if not selection:
            self.summary.set(PROMPTS[self.folder])
            return
        try:
            p=self.session.preview(self.folder,self.listing.get(selection[0]))
        except LocalError as exc:
            self.summary.set("无法预览该文件，当前库存未被修改。")
            self.say(str(exc),True)
            return
        self.preview=p
        self.summary.set(p.summary)
        self.say("确认替换前会自动备份当前库存。")
        self.apply_button.configure(state="normal")

    def refresh_view(self):
        self.view.refresh()
        self.view.editor_host.sync()
        self.view.editor_host._notice.grid_remove()
        self.panel.status.set("")
        selected=self.view.table.selection()
        self.panel.sync(selected[0] if selected else None)

    def apply(self):
        p=self.preview
        selection=self.listing.curselection()
        if (p is None or not selection or p.folder!=self.folder or
                self.listing.get(selection[0])!=p.name):
            return
        if not messagebox.askyesno("确认替换本地库存",
                p.name+"\n\n"+p.summary+"\n\n将先备份当前库存，再整体替换。继续吗？",
                parent=self.dialog,default="no"):
            return
        try:
            self.session.replace_from(p)
        except LocalError as exc:
            self.load(self.folder)
            self.say(str(exc),True)
            return
        self.refresh_view()
        self.load("backups")
        self.say("已替换本地库存并备份上一版。主窗口保留当前筛选条件。")

    def reload(self):
        try:
            self.session.reload()
        except LocalError as exc:
            self.say(str(exc),True)
            return
        self.refresh_view()
        self.load(self.folder)
        self.say("已重新载入磁盘上的库存。")

    def backup(self):
        try:
            name=self.session.backup()
        except LocalError as exc:
            self.say(str(exc),True)
            return
        self.load("backups")
        self.say("已备份到 local/backups/"+name)

    def export(self):
        try:
            name=self.session.export()
        except LocalError as exc:
            self.say(str(exc),True)
            return
        self.load("exports")
        self.say("已导出到 local/exports/"+name)
