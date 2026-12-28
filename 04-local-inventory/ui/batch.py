"""批量管理当前筛选结果。只负责选择、确认和取消。"""

import tkinter as tk
from tkinter import font as tkfont, ttk

from contract import LocalError
from ui.board import ACCENT, BG, FG, FONT, LINE, MUTED, PANEL

_BUTTON = "#314151"
_BUTTON_ACTIVE = "#3d5166"
_DANGER = "#a65353"
_DANGER_ACTIVE = "#c46b6b"
_ERROR = "#ffb4b4"
_WARN = "#ffd7a8"
_BADGE = "#1b3935"
_IDLE = "#24303c"
_COLUMNS = (
    ("uid", "编号", 76),
    ("model", "款式", 148),
    ("finish", "涂装", 168),
    ("nickname", "自定义名称", 132),
    ("teams", "已装备阵营", 118),
)


def _batch_style(widget):
    style = ttk.Style(widget)
    style.configure(
        "Batch.Treeview",
        background=PANEL,
        fieldbackground=PANEL,
        foreground=FG,
        rowheight=32,
        borderwidth=0,
        font=(FONT, 10),
    )
    style.map(
        "Batch.Treeview",
        background=[("selected", "#214942")],
        foreground=[("selected", "#dafff2")],
    )
    style.configure(
        "Batch.Treeview.Heading",
        background="#233243",
        foreground=MUTED,
        borderwidth=0,
        relief="flat",
        padding=(8, 8),
        font=(FONT, 9, "bold"),
    )
    style.map("Batch.Treeview.Heading", background=[("active", "#2f4153")])


class BatchForm(tk.Frame):
    """父窗口负责放置本框。选择变化后，旧的确认立即失效。"""

    def __init__(self, parent, rows, on_remove, on_cancel):
        super().__init__(parent, bg=BG)
        self._on_remove = on_remove
        self._on_cancel = on_cancel
        self._rows = tuple(rows)
        self._equipped = {row.uid for row in self._rows if row.equipped}
        self._confirming = False
        self._pending = ()
        self.status = tk.StringVar(self, "")
        _batch_style(self)
        self._build()
        self.table.bind("<<TreeviewSelect>>", self._on_select, add="+")
        self._show_counts()
        self._sync_buttons()

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._build_header()
        self._build_table()
        tk.Frame(self, bg=LINE, height=1, borderwidth=0, highlightthickness=0).grid(
            row=2, column=0, sticky="ew", pady=(10, 0),
        )
        self._build_status()
        self._build_actions()

    def _build_header(self):
        head = tk.Frame(self, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        tk.Frame(head, bg=ACCENT, width=4, height=36).pack(side="left", padx=(0, 12))
        tk.Label(
            head, text="当前筛选", bg=_BADGE, fg=ACCENT, font=(FONT, 9),
            padx=10, pady=4, borderwidth=0, highlightthickness=0,
        ).pack(side="right", anchor="n")
        text = tk.Frame(head, bg=BG)
        text.pack(side="left", fill="x", expand=True)
        tk.Label(
            text, text="批量管理", bg=BG, fg=FG, font=(FONT, 16, "bold"),
            anchor="w", borderwidth=0, highlightthickness=0,
        ).pack(anchor="w")
        tk.Label(
            text,
            text="按住 Ctrl 点选多件，按住 Shift 连续选择。移除前需要再次确认。",
            bg=BG, fg=MUTED, font=(FONT, 9),
            anchor="w", borderwidth=0, highlightthickness=0,
        ).pack(anchor="w", pady=(3, 0))

    def _build_table(self):
        pane = tk.Frame(self, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        pane.grid(row=1, column=0, sticky="nsew")
        pane.columnconfigure(0, weight=1)
        pane.rowconfigure(0, weight=1)
        self.table = ttk.Treeview(
            pane,
            columns=tuple(item[0] for item in _COLUMNS),
            show="headings",
            selectmode="extended",
            height=6,
            style="Batch.Treeview",
        )
        digit_font = tkfont.Font(self, font=(FONT, 10))
        digits = max((len(row.uid) for row in self._rows), default=0)
        id_width = max(digit_font.measure(str(d)) for d in range(10)) * digits + 16
        for key, caption, width in _COLUMNS:
            self.table.heading(key, text=caption, anchor="w")
            minimum = max(width, id_width) if key == "uid" else 48
            self.table.column(key, width=max(width, minimum), minwidth=minimum,
                              anchor="w", stretch=True)
        scroll = ttk.Scrollbar(pane, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self._empty = tk.Label(
            pane,
            text="当前筛选没有可管理的饰品。",
            fg=MUTED,
            bg=PANEL,
            font=(FONT, 11),
            borderwidth=0,
            highlightthickness=0,
        )
        for row in self._rows:
            self.table.insert("", "end", iid=row.uid, values=(
                row.uid,
                row.model,
                row.finish,
                row.nickname or "—",
                self._team_text(row),
            ))
        if self._rows:
            self._empty.place_forget()
        else:
            self._empty.place(relx=0.5, rely=0.55, anchor="center")
            self._empty.lift()

    def _build_status(self):
        self._status_label = tk.Label(
            self,
            textvariable=self.status,
            bg=BG,
            fg=MUTED,
            font=(FONT, 10),
            anchor="w",
            justify="left",
            wraplength=620,
            padx=0,
            pady=0,
            borderwidth=0,
            highlightthickness=0,
        )
        self._status_label.grid(row=3, column=0, sticky="ew", pady=(8, 0))

    def _build_actions(self):
        actions = tk.Frame(self, bg=BG)
        actions.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        left = tk.Frame(actions, bg=BG)
        left.pack(side="left")
        right = tk.Frame(actions, bg=BG)
        right.pack(side="right")
        self.all_button = self._button(left, "全选", self._select_all)
        self.clear_button = self._button(left, "清空", self._clear, gap=True)
        self.remove_button = self._button(right, "移除", self._ask_remove)
        self.confirm_button = self._button(right, "确认移除", self._commit, gap=True)
        self.back_button = self._button(right, "返回", self._back, gap=True)
        self.cancel_button = self._button(right, "取消", self._cancel, gap=True)

    def _button(self, parent, text, command, gap=False):
        button = tk.Button(
            parent,
            text=text,
            command=command,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            overrelief="flat",
            font=(FONT, 10, "bold"),
            cursor="hand2",
            padx=14,
            pady=6,
            bg=_BUTTON,
            fg=FG,
            activebackground=_BUTTON_ACTIVE,
            activeforeground=FG,
            disabledforeground=MUTED,
        )
        button.pack(side="left", padx=(8 if gap else 0, 0))
        return button

    def _team_text(self, row):
        if not row.equipped:
            return "未装备"
        return " / ".join(row.equipped)

    def _count_text(self):
        selected = self.table.selection()
        equipped = sum(1 for uid in selected if uid in self._equipped)
        return f"已选 {len(selected)} 件，已装备 {equipped} 件"

    def _show_counts(self):
        self._status_label.configure(fg=ACCENT if self.table.selection() else MUTED)
        self.status.set(self._count_text())

    def _show_confirm(self):
        self._status_label.configure(fg=_WARN)
        warning = "移除将同时解除这些饰品的装备。" if self._equipped.intersection(self._pending) else ""
        self.status.set(f"{self._count_text()}。{warning}确认移除所选饰品？")

    def _show_error(self, text):
        self._status_label.configure(fg=_ERROR)
        self.status.set(text)

    def _paint(self, button, enabled, bg, active):
        button.configure(
            state="normal" if enabled else "disabled",
            bg=bg if enabled else _IDLE,
            fg=FG if enabled else MUTED,
            activebackground=active,
            activeforeground=FG,
            cursor="hand2" if enabled else "arrow",
        )

    def _sync_buttons(self):
        selected = bool(self.table.selection())
        self._paint(self.all_button, bool(self.table.get_children()), _BUTTON, _BUTTON_ACTIVE)
        self._paint(self.clear_button, selected, _BUTTON, _BUTTON_ACTIVE)
        self._paint(
            self.remove_button,
            selected and not self._confirming,
            _BUTTON,
            _BUTTON_ACTIVE,
        )
        self._paint(self.confirm_button, self._confirming, _DANGER, _DANGER_ACTIVE)
        self._paint(self.back_button, self._confirming, _BUTTON, _BUTTON_ACTIVE)
        self._paint(self.cancel_button, True, _BUTTON, _BUTTON_ACTIVE)

    def _on_select(self, _event=None):
        try:
            selected = self.table.selection()
            if self._confirming and selected != self._pending:
                self._confirming = False
                self._pending = ()
            if self._confirming:
                self._show_confirm()
            else:
                self._show_counts()
            self._sync_buttons()
        except tk.TclError:
            return

    def _select_all(self):
        children = self.table.get_children()
        if children:
            self.table.selection_set(children)

    def _clear(self):
        selected = self.table.selection()
        if selected:
            self.table.selection_remove(*selected)

    def _ask_remove(self):
        selected = self.table.selection()
        if not selected or self._confirming:
            return
        self._pending = selected
        self._confirming = True
        self._show_confirm()
        self._sync_buttons()

    def _back(self):
        if not self._confirming:
            return
        self._confirming = False
        self._pending = ()
        self._show_counts()
        self._sync_buttons()

    def _commit(self):
        if not self._confirming:
            return
        current = self.table.selection()
        if current != self._pending or not current:
            self._confirming = False
            self._pending = ()
            self._show_counts()
            self._sync_buttons()
            return
        try:
            self._on_remove(current)
        except LocalError as exc:
            self._confirming = False
            self._pending = ()
            self._show_error(str(exc))
            self._sync_buttons()

    def _cancel(self):
        self._on_cancel()
