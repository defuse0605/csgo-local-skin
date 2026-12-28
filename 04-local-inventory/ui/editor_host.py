"""由主程序管理窗口、选区和筛选。表单只需要实现 ui.editor.EditorForm。"""
from pathlib import Path
import tkinter as tk

from contract import LocalError
from editor_api import EditorAPI
from ui.board import ACCENT, BG, FG, FONT


class EditorHost:
    def __init__(self, view, session):
        self.view = view
        self._session = session
        self.dialog = self.form = None
        self.available = Path(__file__).with_name("editor.py").is_file()
        self.message = tk.StringVar(view, "")
        self._notice = tk.Label(view, textvariable=self.message, font=(FONT, 9),
                                fg=ACCENT, bg=BG, anchor="w")
        tools = tk.Frame(view.header, bg=BG)
        tools.pack(side="right", padx=12)
        common = dict(relief="flat", borderwidth=0, font=(FONT, 10, "bold"),
                      activebackground="#b0f5d8", activeforeground=BG, padx=12, pady=6)
        self.add_button = tk.Button(tools, text="＋ 新增", command=self.open_new,
                                    bg=ACCENT, fg=BG, **common)
        self.add_button.pack(side="left")
        self.edit_button = tk.Button(tools, text="编辑所选", command=self.open_edit,
                                     bg="#314151", fg=FG, **common)
        self.edit_button.pack(side="left", padx=(8, 0))
        view.table.bind("<<TreeviewSelect>>", self.sync, add="+")
        self.sync()

    def _selected(self):
        selection = self.view.table.selection()
        if selection and selection[0] in self.view.row_by_id:
            return selection[0]
        return None

    def sync(self, *_):
        free = self.available and self.dialog is None
        self.add_button.configure(state="normal" if free else "disabled")
        self.edit_button.configure(state="normal" if free and self._selected() else "disabled")

    def _show(self, text):
        self.message.set(text)
        self._notice.grid(row=2, column=0, sticky="ew", pady=(0, 6))

    def open_new(self):
        self._open(None)

    def open_edit(self):
        uid = self._selected()
        if uid:
            self._open(uid)

    def _open(self, uid):
        if not self.available or self.dialog is not None:
            return
        from ui.editor import EditorForm
        try:
            api = EditorAPI(self._session, uid)
        except LocalError as exc:
            self._show(str(exc))
            return
        self._notice.grid_remove()
        dialog = self.dialog = tk.Toplevel(self.view)
        dialog.withdraw()
        self.sync()
        dialog.title("编辑饰品  #" + uid if uid else "新增饰品")
        dialog.configure(bg=BG)
        dialog.geometry("540x470")
        dialog.minsize(540, 470)
        dialog.transient(self.view.winfo_toplevel())
        dialog.protocol("WM_DELETE_WINDOW", self.close)
        dialog.bind("<Escape>", self._escape)
        try:
            self.form = EditorForm(dialog, api, self._saved, self.close)
            self.form.pack(expand=True, fill="both", padx=20, pady=16)
            dialog.bind("<Map>", self._grab, add="+")
            dialog.deiconify()
        except Exception:
            self.close()
            raise

    def _grab(self, event):
        if event.widget is self.dialog and self.dialog.winfo_viewable():
            self.dialog.grab_set()

    def _escape(self, _event):
        self.close()
        return "break"

    def close(self):
        if self.dialog is not None:
            dialog, self.dialog, self.form = self.dialog, None, None
            if dialog.grab_current() is dialog:
                dialog.grab_release()
            dialog.destroy()
        self.sync()

    def _saved(self, uid):
        self.close()
        self.view.refresh()
        if uid in self.view.row_by_id:
            self.view.table.selection_set(uid)
            self.view.table.see(uid)
            mode = "已保存至本地" if getattr(self._session,"auto_saved",False) else "仅本次演示有效"
            self._show(f"已更新 #{uid}  ·  {mode}")
        else:
            self._show(f"已更新 #{uid}  ·  当前筛选条件下不可见")
        self.sync()
