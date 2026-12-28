"""D 轮窗口与模拟库存边界。仅管理当前筛选结果。"""
from pathlib import Path
import tkinter as tk
from contract import LocalError
from ui.board import BG, FG, FONT, ACCENT


class BatchSelection:
    def __init__(self, session, rows):
        self.session = session
        self.rows = tuple(rows)
        self._visible = {r.uid: session.get(r.uid) for r in self.rows}
        self._done = False

    def remove(self, uids):
        if self._done:
            raise LocalError("本次操作已完成。")
        if (not isinstance(uids, (tuple, list)) or not uids
                or not all(isinstance(i, str) and i in self._visible for i in uids)
                or len(set(uids)) != len(uids)):
            raise LocalError("请在本次列表中选择有效且不重复的物品。")
        self.session.remove_many({uid: self._visible[uid] for uid in uids})
        self._done = True
        return len(uids)


class BatchHost:
    def __init__(self, view, session):
        self.view = view
        self.session = session
        self.dialog = self.form = self.snapshot = None
        available = Path(__file__).with_name("batch.py").is_file()
        self.button = tk.Button(view.header, text="批量管理", command=self.open,
                                state="normal" if available else "disabled",
                                font=(FONT,10,"bold"), bg="#314151", fg=FG,
                                activebackground=ACCENT, activeforeground=BG,
                                relief="flat", bd=0, padx=12, pady=6)
        self.button.pack(side="right", padx=(0, 8))

    def open(self):
        if self.dialog is not None:
            return
        from ui.batch import BatchForm
        self.snapshot = BatchSelection(self.session, self.view.row_by_id.values())
        win = self.dialog = tk.Toplevel(self.view)
        win.withdraw()
        win.title("批量管理 · 当前筛选结果")
        win.configure(bg=BG)
        win.geometry("740x460")
        win.minsize(740,460)
        win.transient(self.view.winfo_toplevel())
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Escape>", lambda e: self.close())
        try:
            self.form = BatchForm(win, self.snapshot.rows, self._remove, self.close)
            self.form.pack(expand=True, fill="both", padx=20, pady=16)
            win.bind("<Map>", self._grab, add="+")
            win.deiconify()
        except Exception:
            self.close()
            raise

    def _grab(self, event):
        if event.widget is self.dialog and self.dialog.winfo_viewable():
            self.dialog.grab_set()

    def close(self):
        win = self.dialog
        self.form = self.dialog = self.snapshot = None
        if win is not None:
            if win.grab_current() is win:
                win.grab_release()
            win.destroy()

    def _remove(self, uids):
        count = self.snapshot.remove(uids)
        self.close()
        self.view.refresh()
        self.view.editor_host.sync()
        if hasattr(self.view, "panel"):
            self.view.panel.status.set("")
            selected = self.view.table.selection()
            self.view.panel.sync(selected[0] if selected else None)
        message = f"已移除 {count} 件饰品"
        if getattr(self.session, "auto_saved", False):
            message += "  ·  已自动备份，可在数据管理中恢复"
        self.view.editor_host._show(message)
