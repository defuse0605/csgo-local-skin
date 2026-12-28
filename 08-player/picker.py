# -*- coding: utf-8 -*-
"""本地涂装选择窗口。

只提供过滤函数和模态选择对话框，不创建 Tk、不进入 mainloop、
不读写涂装数据，也不启动任何外部程序。
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk


_BG = "#1b1d22"
_PANEL = "#23262d"
_FIELD = "#2a2e36"
_LINE = "#3a3f4b"
_FG = "#e7e9ee"
_MUTED = "#9aa3b2"
_ACCENT = "#3d7ec7"
_ACCENT_ACTIVE = "#4e90db"
_BUTTON = "#343842"
_BUTTON_ACTIVE = "#404654"
_SELECT = "#2f5984"
_DISABLED = "#6d7582"

__all__ = ["choose", "filter_rows"]


def filter_rows(rows, query):
    """按中文名、英文名、编号过滤，保持原有顺序。

    去掉 query 首尾空白；空白则返回全部行的新列表。
    英文不区分大小写。编号按字符串包含匹配，例如 "14" 命中 14 和 1141。
    不匹配 hint，不修改传入的序列。
    """
    if not rows:
        return []
    text = "" if query is None else str(query).strip()
    if text == "":
        return list(rows)
    needle = text.casefold()
    return [row for row in rows if _row_matches(row, needle)]


def choose(parent, title, rows, selected):
    """阻塞式模态选择。确认返回 paint_id 整数，取消返回 None。"""
    if parent is None:
        raise ValueError("parent 必须是已有的 Tk 或 Toplevel")
    return _PaintDialog(parent, title, rows, selected).run()


def _cell(value):
    if value is None:
        return ""
    return str(value)


def _row_matches(row, needle):
    if needle in _cell(row.get("finish")).casefold():
        return True
    if needle in _cell(row.get("finish_en")).casefold():
        return True
    return needle in _cell(row.get("paint_id")).casefold()


def _as_int(value):
    """把 paint_id 收成整数。无法识别时返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not value.is_integer():
            return None
        return int(value)
    text = _cell(value).strip()
    if text.startswith("+"):
        text = text[1:]
    if text.startswith("-"):
        digits = text[1:]
        sign = -1
    else:
        digits = text
        sign = 1
    if digits.isdigit():
        return sign * int(digits)
    return None


def _same_id(left, right):
    left_id = _as_int(left)
    right_id = _as_int(right)
    return left_id is not None and left_id == right_id


def _font_family(master):
    try:
        import tkinter.font as tkfont

        names = set(tkfont.families(master))
    except tk.TclError:
        return "TkDefaultFont"
    for candidate in ("Microsoft YaHei UI", "Microsoft YaHei", "微软雅黑", "SimSun"):
        if candidate in names:
            return candidate
    return "TkDefaultFont"


class _PaintDialog:
    def __init__(self, parent, title, rows, selected):
        self.parent = parent
        self.title = "" if title is None else str(title)
        self.source = list(rows) if rows else []
        self.preferred = selected
        self.result = None
        self._closed = False
        self._filling = False
        self._alive = True
        self._theme_changed = False
        self._previous_theme = None
        self._rows_by_iid = {}
        self.win = None
        self.entry = None
        self.tree = None
        self.ok_btn = None
        self.empty_label = None
        self.status = None
        self._style = None

    def run(self):
        self._prepare_theme()
        try:
            self._build()
            self._reload()
            self._center()
            self._bind_keys()
            self.win.deiconify()
            self.win.lift()
            self.win.update_idletasks()
            try:
                self.win.grab_set()
            except tk.TclError:
                pass
            self._focus_entry()
            self.win.after_idle(self._focus_entry)
            self.win.wait_window()
            return self.result
        finally:
            self._cleanup()

    def _prepare_theme(self):
        self._style = ttk.Style(self.parent)
        current = self._style.theme_use()
        try:
            self._style.theme_use("clam")
        except tk.TclError:
            return
        self._previous_theme = current
        self._theme_changed = True

    def _build(self):
        family = _font_family(self.parent)
        font_ui = (family, 10)
        font_title = (family, 14)
        font_empty = (family, 12)

        win = tk.Toplevel(self.parent)
        self.win = win
        win.withdraw()
        win.title(self.title)
        win.configure(bg=_BG)
        win.minsize(700, 420)
        try:
            win.transient(self.parent)
        except tk.TclError:
            pass
        win.protocol("WM_DELETE_WINDOW", self._cancel)

        style = self._style
        style.configure(
            "Picker.Treeview",
            background=_PANEL,
            fieldbackground=_PANEL,
            foreground=_FG,
            borderwidth=0,
            relief="flat",
            rowheight=30,
            font=font_ui,
        )
        style.configure(
            "Picker.Treeview.Heading",
            background="#2c313a",
            foreground=_MUTED,
            relief="flat",
            borderwidth=0,
            font=font_ui,
            padding=(8, 6),
        )
        style.map(
            "Picker.Treeview",
            background=[
                ("selected", "!focus", _SELECT),
                ("selected", _SELECT),
            ],
            foreground=[
                ("selected", "!focus", "#ffffff"),
                ("selected", "#ffffff"),
            ],
        )
        style.map(
            "Picker.Treeview.Heading",
            background=[("active", "#2c313a")],
            foreground=[("active", _FG)],
        )

        outer = tk.Frame(win, bg=_BG)
        outer.pack(fill="both", expand=True, padx=18, pady=16)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(2, weight=1)

        title_label = tk.Label(
            outer,
            text=self.title,
            bg=_BG,
            fg=_FG,
            font=font_title,
            anchor="w",
            justify="left",
        )
        title_label.grid(row=0, column=0, sticky="ew")
        win.bind("<Configure>", lambda event: self._wrap_title(event, title_label), add="+")

        filter_box = tk.Frame(outer, bg=_BG)
        filter_box.grid(row=1, column=0, sticky="ew", pady=(12, 10))
        tk.Label(
            filter_box,
            text="筛选",
            bg=_BG,
            fg=_MUTED,
            font=font_ui,
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            filter_box,
            text="中文、英文或编号",
            bg=_BG,
            fg="#6f7785",
            font=(family, 9),
            anchor="w",
        ).pack(anchor="w", pady=(1, 4))

        self.query = tk.StringVar()
        self.entry = tk.Entry(
            filter_box,
            textvariable=self.query,
            bg=_FIELD,
            fg=_FG,
            insertbackground=_FG,
            insertwidth=2,
            relief="flat",
            highlightthickness=1,
            highlightbackground=_LINE,
            highlightcolor=_ACCENT,
            font=font_ui,
            borderwidth=0,
        )
        self.entry.pack(fill="x", ipady=6, ipadx=8)
        self.query.trace_add("write", self._on_query)

        list_frame = tk.Frame(outer, bg=_PANEL, highlightthickness=1, highlightbackground=_LINE)
        list_frame.grid(row=2, column=0, sticky="nsew")
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            list_frame,
            columns=("name", "en", "pid", "hint"),
            show="headings",
            selectmode="browse",
            style="Picker.Treeview",
        )
        self.tree.heading("name", text="名称", anchor="w")
        self.tree.heading("en", text="英文", anchor="w")
        self.tree.heading("pid", text="编号", anchor="center")
        self.tree.heading("hint", text="提示", anchor="w")
        self.tree.column("name", width=220, minwidth=120, anchor="w", stretch=True)
        self.tree.column("en", width=200, minwidth=120, anchor="w", stretch=True)
        self.tree.column("pid", width=84, minwidth=64, anchor="center", stretch=False)
        self.tree.column("hint", width=140, minwidth=80, anchor="w", stretch=True)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scroll = tk.Scrollbar(
            list_frame,
            orient="vertical",
            command=self.tree.yview,
            bg=_FIELD,
            troughcolor=_BG,
            activebackground=_LINE,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            width=12,
        )
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        self.empty_label = tk.Label(
            list_frame,
            text="无匹配结果",
            bg=_PANEL,
            fg=_MUTED,
            font=font_empty,
        )

        bottom = tk.Frame(outer, bg=_BG)
        bottom.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.status = tk.Label(
            bottom,
            text="",
            bg=_BG,
            fg=_MUTED,
            font=font_ui,
            anchor="w",
        )
        self.status.pack(side="left")

        self.ok_btn = tk.Button(
            bottom,
            text="选用",
            command=self._confirm,
            bg="#2c313a",
            fg=_DISABLED,
            activebackground=_ACCENT_ACTIVE,
            activeforeground="#ffffff",
            disabledforeground=_DISABLED,
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=font_ui,
            cursor="hand2",
            state="disabled",
        )
        self.cancel_btn = tk.Button(
            bottom,
            text="取消",
            command=self._cancel,
            bg=_BUTTON,
            fg=_FG,
            activebackground=_BUTTON_ACTIVE,
            activeforeground=_FG,
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=font_ui,
            cursor="hand2",
        )
        self.ok_btn.pack(side="right")
        self.cancel_btn.pack(side="right", padx=(0, 8))

        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<Return>", self._on_return)
        self.tree.bind("<KP_Enter>", self._on_return)
        self.tree.bind("<MouseWheel>", self._on_wheel)
        self.entry.bind("<Return>", self._on_return)
        self.entry.bind("<KP_Enter>", self._on_return)
        self.entry.bind("<Down>", lambda _event: self._move_selection(1))
        self.entry.bind("<Up>", lambda _event: self._move_selection(-1))

    def _wrap_title(self, event, title_label):
        if self.win is not None and event.widget is self.win:
            title_label.configure(wraplength=max(240, event.width - 48))

    def _bind_keys(self):
        self._bind_escape(self.win)

    def _bind_escape(self, widget):
        widget.bind("<Escape>", self._on_escape, add="+")
        for child in widget.winfo_children():
            self._bind_escape(child)

    def _focus_entry(self):
        if not self._alive or self.entry is None or self.win is None:
            return
        try:
            if not self.win.winfo_exists():
                return
            self.win.lift()
            self.entry.focus_force()
        except tk.TclError:
            try:
                self.entry.focus_set()
            except tk.TclError:
                return

    def _on_query(self, *_args):
        if self._alive and not self._filling:
            self._reload()

    def _reload(self):
        if self.tree is None:
            return
        self._filling = True
        try:
            visible = filter_rows(self.source, self.query.get())
            children = self.tree.get_children()
            if children:
                self.tree.delete(*children)
            self._rows_by_iid = {}
            target = None
            for index, row in enumerate(visible):
                iid = f"row-{index}"
                self._rows_by_iid[iid] = row
                self.tree.insert(
                    "",
                    "end",
                    iid=iid,
                    values=(
                        _cell(row.get("finish")),
                        _cell(row.get("finish_en")),
                        _cell(row.get("paint_id")),
                        _cell(row.get("hint")),
                    ),
                )
                if target is None and _same_id(row.get("paint_id"), self.preferred):
                    target = iid
            if target is not None:
                self.tree.selection_set(target)
                self.tree.focus(target)
                self.tree.see(target)
                self._see_later(target)
            else:
                current = self.tree.selection()
                if current:
                    self.tree.selection_remove(*current)
            self._show_empty(not visible)
            if visible:
                self.status.configure(text=f"共 {len(visible)} 条")
            else:
                self.status.configure(text="无匹配结果")
        finally:
            self._filling = False
        self._sync_confirm()

    def _see_later(self, iid):
        def _go(target=iid):
            if not self._alive or self.tree is None:
                return
            try:
                if self.tree.exists(target) and target in self._rows_by_iid:
                    self.tree.see(target)
            except tk.TclError:
                return

        self.win.after_idle(_go)

    def _show_empty(self, is_empty):
        if is_empty:
            self.empty_label.place(relx=0.5, rely=0.58, anchor="center")
            self.empty_label.lift()
        else:
            self.empty_label.place_forget()

    def _selected_row(self):
        if self.tree is None:
            return None
        try:
            selected = self.tree.selection()
        except tk.TclError:
            return None
        if len(selected) != 1:
            return None
        return self._rows_by_iid.get(selected[0])

    def _sync_confirm(self):
        if self.ok_btn is None:
            return
        enabled = self._selected_row() is not None
        if enabled:
            self.ok_btn.configure(state="normal", bg=_ACCENT, fg="#ffffff")
        else:
            self.ok_btn.configure(state="disabled", bg="#2c313a", fg=_DISABLED)

    def _on_tree_select(self, _event=None):
        if self._filling:
            return
        row = self._selected_row()
        if row is not None:
            self.preferred = row.get("paint_id")
        self._sync_confirm()

    def _move_selection(self, delta):
        children = self.tree.get_children()
        if not children:
            return "break"
        current = self.tree.selection()
        if current and current[0] in children:
            index = children.index(current[0]) + delta
            index = max(0, min(len(children) - 1, index))
        else:
            index = 0 if delta > 0 else len(children) - 1
        iid = children[index]
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.tree.see(iid)
        self._on_tree_select()
        return "break"

    def _on_double(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region not in ("cell", "tree"):
            return "break"
        iid = self.tree.identify_row(event.y)
        if not iid or iid not in self._rows_by_iid:
            return "break"
        self.tree.selection_set(iid)
        self._on_tree_select()
        self._confirm()
        return "break"

    def _on_return(self, _event=None):
        if self._selected_row() is None:
            return "break"
        self._confirm()
        return "break"

    def _on_escape(self, _event=None):
        self._cancel()
        return "break"

    def _on_wheel(self, event):
        if event.delta:
            self.tree.yview_scroll(int(-event.delta / 120), "units")
            return "break"
        return None

    def _confirm(self):
        row = self._selected_row()
        if row is None:
            return
        paint_id = _as_int(row.get("paint_id"))
        if paint_id is None:
            return
        self._finish(paint_id)

    def _cancel(self):
        self._finish(None)

    def _finish(self, value):
        if self._closed:
            return
        self._closed = True
        self.result = value
        self._alive = False
        if self.win is not None:
            try:
                if self.win.winfo_exists():
                    self.win.destroy()
            except tk.TclError:
                pass

    def _center(self):
        win = self.win
        win.update_idletasks()
        screen_w = win.winfo_screenwidth()
        screen_h = win.winfo_screenheight()
        width = min(900, max(700, screen_w - 80))
        height = min(540, max(420, screen_h - 160))
        try:
            parent_w = self.parent.winfo_width()
            parent_h = self.parent.winfo_height()
            parent_x = self.parent.winfo_rootx()
            parent_y = self.parent.winfo_rooty()
        except tk.TclError:
            parent_w = parent_h = 0
            parent_x = parent_y = 0
        if parent_w > 1 and parent_h > 1:
            x = parent_x + (parent_w - width) // 2
            y = parent_y + (parent_h - height) // 2
        else:
            x = (screen_w - width) // 2
            y = (screen_h - height) // 2
        x = max(0, min(x, max(0, screen_w - width)))
        y = max(0, min(y, max(0, screen_h - height)))
        win.geometry(f"{width}x{height}+{x}+{y}")

    def _cleanup(self):
        self._alive = False
        if self.win is not None:
            try:
                if self.win.winfo_exists():
                    self.win.destroy()
            except tk.TclError:
                pass
        if self._theme_changed and self._style is not None and self._previous_theme:
            try:
                self._style.theme_use(self._previous_theme)
            except tk.TclError:
                pass
            self._theme_changed = False
