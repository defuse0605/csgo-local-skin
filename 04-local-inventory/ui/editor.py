"""新增与编辑饰品的同一张表单。"""

import tkinter as tk
from tkinter import ttk

from contract import LocalError
from ui.board import ACCENT, BG, FG, FONT, LINE, MUTED, PANEL

_ERROR = "#ffb4b4"
_BADGE = "#1b3935"
_BUTTON = "#314151"


def _editor_style(widget):
    style = ttk.Style(widget)
    style.configure(
        "Editor.TCombobox",
        padding=(8, 6),
        arrowsize=12,
        arrowcolor=ACCENT,
        background=PANEL,
        bordercolor=LINE,
        lightcolor=LINE,
        darkcolor=LINE,
        foreground=FG,
    )
    style.map(
        "Editor.TCombobox",
        fieldbackground=[("readonly", PANEL), ("disabled", PANEL)],
        foreground=[("readonly", FG), ("disabled", FG)],
        selectbackground=[("readonly", PANEL), ("disabled", PANEL)],
        selectforeground=[("readonly", FG), ("disabled", FG)],
    )


class EditorForm(tk.Frame):
    """父窗口负责放置本框。这里只布局子控件、联动和提交。"""

    def __init__(self, parent, api, on_saved, on_cancel):
        super().__init__(parent, bg=BG)
        self._api = api
        self._on_saved = on_saved
        self._on_cancel = on_cancel
        draft = api.initial
        self.nickname = tk.StringVar(self, draft.nickname)
        self.wear = tk.StringVar(self, draft.wear)
        self.seed = tk.StringVar(self, draft.seed)
        self.limits = tk.StringVar(self, api.range_text(draft.model, draft.finish))
        self.error = tk.StringVar(self, "")
        self._model = tk.StringVar(self, draft.model)
        self._finish = tk.StringVar(self, draft.finish)
        _editor_style(self)
        self._build(api, draft)
        self.model_box.bind("<<ComboboxSelected>>", self._on_model, add="+")
        self.finish_box.bind("<<ComboboxSelected>>", self._on_finish, add="+")

    def _build(self, api, draft):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(8, weight=1)
        editing = api.editing
        self._header(
            "编辑饰品" if editing else "新增饰品",
            "款式已锁定，可修改涂装、名称、磨损和模板。" if editing
            else "选择款式和涂装，再填写名称、磨损和模板。",
            "编辑" if editing else "新增",
        )

        self._caption(1, "款式")
        self.model_box = self._combo(self._model, api.models)
        self.model_box.current(tuple(api.models).index(draft.model))
        if editing:
            self.model_box.configure(state="disabled")
        self.model_box.grid(row=1, column=1, sticky="ew", pady=6)

        self._caption(2, "涂装")
        finishes = api.finishes(draft.model)
        self.finish_box = self._combo(self._finish, finishes)
        self.finish_box.current(tuple(finishes).index(draft.finish))
        self.finish_box.grid(row=2, column=1, sticky="ew", pady=6)

        self._caption(3, "自定义名称")
        self._field(self.nickname).grid(row=3, column=1, sticky="ew", pady=6)

        self._caption(4, "磨损")
        self._field(self.wear).grid(row=4, column=1, sticky="ew", pady=(6, 0))
        tk.Label(
            self, textvariable=self.limits, bg=BG, fg=MUTED, font=(FONT, 9),
            anchor="w", justify="left", borderwidth=0, highlightthickness=0,
        ).grid(row=5, column=1, sticky="ew", pady=(4, 6))

        self._caption(6, "模板")
        self._field(self.seed).grid(row=6, column=1, sticky="ew", pady=6)

        tk.Label(
            self, textvariable=self.error, bg=BG, fg=_ERROR, font=(FONT, 10),
            anchor="w", justify="left", borderwidth=0, highlightthickness=0,
        ).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.rowconfigure(7, minsize=24)

        tk.Frame(self, bg=BG).grid(row=8, column=0, columnspan=2, sticky="nsew")
        tk.Frame(self, bg=LINE, height=1).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(8, 0),
        )

        actions = tk.Frame(self, bg=BG)
        actions.grid(row=10, column=0, columnspan=2, sticky="e", pady=(12, 2))
        common = dict(
            relief="flat", borderwidth=0, highlightthickness=0,
            font=(FONT, 10, "bold"), cursor="hand2", padx=16, pady=6,
        )
        self.cancel_button = tk.Button(
            actions, text="取消", command=self._cancel,
            bg=_BUTTON, fg=FG, activebackground="#3d5166", activeforeground=FG, **common,
        )
        self.submit_button = tk.Button(
            actions, text="提交", command=self._submit,
            bg=ACCENT, fg=BG, activebackground="#b0f5d8", activeforeground=BG, **common,
        )
        self.cancel_button.pack(side="left")
        self.submit_button.pack(side="left", padx=(8, 0))

    def _header(self, title, hint, badge):
        head = tk.Frame(self, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(2, 10))
        tk.Frame(head, bg=ACCENT, width=4, height=36).pack(side="left", padx=(0, 12))
        tk.Label(
            head, text=badge, bg=_BADGE, fg=ACCENT, font=(FONT, 9),
            padx=10, pady=4, borderwidth=0, highlightthickness=0,
        ).pack(side="right", anchor="n")
        text = tk.Frame(head, bg=BG)
        text.pack(side="left", fill="x", expand=True)
        tk.Label(
            text, text=title, bg=BG, fg=FG, font=(FONT, 16, "bold"),
            anchor="w", borderwidth=0, highlightthickness=0,
        ).pack(anchor="w")
        tk.Label(
            text, text=hint, bg=BG, fg=MUTED, font=(FONT, 9),
            anchor="w", borderwidth=0, highlightthickness=0,
        ).pack(anchor="w", pady=(3, 0))

    def _caption(self, row, text):
        tk.Label(
            self, text=text, bg=BG, fg=MUTED, font=(FONT, 9),
            anchor="w", borderwidth=0, highlightthickness=0,
        ).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=6)

    def _combo(self, variable, values):
        return ttk.Combobox(
            self,
            textvariable=variable,
            values=values,
            state="readonly",
            width=28,
            font=(FONT, 10),
            style="Editor.TCombobox",
        )

    def _field(self, variable):
        shell = tk.Frame(
            self, bg=PANEL, highlightthickness=1,
            highlightbackground=LINE, highlightcolor=ACCENT,
        )
        entry = tk.Entry(
            shell,
            textvariable=variable,
            fg=FG,
            bg=PANEL,
            insertbackground=ACCENT,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=(FONT, 11),
            exportselection=False,
        )
        entry.pack(fill="x", expand=True, padx=8, pady=5)
        entry.bind(
            "<FocusIn>",
            lambda _event, box=shell: box.configure(highlightbackground=ACCENT),
            add="+",
        )
        entry.bind(
            "<FocusOut>",
            lambda _event, box=shell: box.configure(highlightbackground=LINE),
            add="+",
        )
        return shell

    def _on_model(self, _event=None):
        model = self.model_box.get()
        try:
            options = self._api.finishes(model)
        except LocalError as exc:
            self.error.set(str(exc))
            return
        if not options:
            return
        self.finish_box.configure(values=options, state="readonly")
        self.finish_box.current(0)
        first = options[0]
        self._finish.set(first)
        self._use(model, first)

    def _on_finish(self, _event=None):
        model = self.model_box.get()
        finish = self.finish_box.get()
        if model and finish:
            self._use(model, finish)

    def _use(self, model, finish):
        try:
            text = self._api.range_text(model, finish)
            lowest = self._api.minimum(model, finish)
        except LocalError as exc:
            self.error.set(str(exc))
            return
        self.limits.set(text)
        self.wear.set(lowest)
        self.error.set("")

    def _submit(self):
        try:
            uid = self._api.commit(
                self.model_box.get(),
                self.finish_box.get(),
                self.nickname.get(),
                self.wear.get(),
                self.seed.get(),
            )
        except LocalError as exc:
            self.error.set(str(exc))
            return
        self._on_saved(uid)

    def _cancel(self):
        self._on_cancel()
