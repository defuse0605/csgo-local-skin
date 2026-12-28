"""双阵营装备面板。只读展示当前选择，装备与卸下交给现有服务。"""
import tkinter as tk
from tkinter import font as tkfont

from contract import LocalError
from ui.board import ACCENT, BG, FG, FONT, LINE, MUTED, PANEL

_TEAMS = ("T", "CT")
_IDLE_BG = "#24303c"
_IDLE_FG = "#7e90a3"
_EQUIP_BG = "#1b3935"
_DROP_BG = "#3c2c30"
_DROP_FG = "#ffd0cb"
_ERROR_FG = "#ffb4b4"
_TITLE_GAP = "    ·    "


class LoadoutPanel(tk.Frame):
    """放在列表下方的装备条。sync 只更新展示，不写库存。"""

    def __init__(self, parent, api, on_changed):
        super().__init__(parent, bg=BG)
        self.api = api
        self._on_changed = on_changed
        self._uid = None
        self._title_uid = ""
        self._title_model = ""
        self._title_nick = ""
        self._full_title = ""
        self._title_width = 0
        self._feedback_width = 0
        self._fitting = False
        self._tip = None
        self._tip_label = None
        self.status = tk.StringVar(self, "")
        self._headline = tk.StringVar(self, "装备")
        self._detail = tk.StringVar(self, "选择一件饰品后，可查看 T 与 CT 是否已装备。")

        self.columnconfigure(0, weight=1)
        card = tk.Frame(self, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        card.grid(row=0, column=0, sticky="ew")
        card.columnconfigure(1, weight=3, minsize=180)
        card.columnconfigure(2, weight=2, minsize=300)

        tk.Frame(card, bg=ACCENT, width=4).grid(row=0, column=0, rowspan=2, sticky="ns")

        info = tk.Frame(card, bg=PANEL)
        info.grid(row=0, column=1, sticky="nsew", padx=(14, 10), pady=(10, 4))
        info.columnconfigure(0, weight=1)
        self._headline_label = tk.Label(
            info, textvariable=self._headline, bg=PANEL, fg=FG,
            font=(FONT, 12, "bold"), anchor="w", justify="left",
            borderwidth=0, highlightthickness=0, padx=0, pady=0,
        )
        self._headline_label.grid(row=0, column=0, sticky="ew")
        self._detail_label = tk.Label(
            info, textvariable=self._detail, bg=PANEL, fg=MUTED,
            font=(FONT, 9), anchor="w", justify="left",
            borderwidth=0, highlightthickness=0, padx=0, pady=0,
        )
        self._detail_label.grid(row=1, column=0, sticky="ew", pady=(3, 0))
        self._title_font = tkfont.Font(self, font=self._headline_label.cget("font"))
        self._headline_label.bind("<Configure>", self._on_title_configure)
        self._headline_label.bind("<Enter>", self._show_full_name)
        self._headline_label.bind("<Leave>", self._hide_full_name)

        self._feedback = tk.Frame(card, bg=PANEL)
        self._feedback.grid(row=0, column=2, sticky="nsew", padx=(4, 14), pady=(10, 4))
        self._feedback.columnconfigure(0, weight=1)
        tk.Label(
            self._feedback, text="反馈", bg=PANEL, fg=MUTED,
            font=(FONT, 8), anchor="w", borderwidth=0, highlightthickness=0,
        ).grid(row=0, column=0, sticky="ew")
        self._status_label = tk.Label(
            self._feedback, textvariable=self.status, bg=PANEL, fg=ACCENT,
            font=(FONT, 9), anchor="nw", justify="left", wraplength=300,
            borderwidth=0, highlightthickness=0, padx=0, pady=1,
        )
        self._status_label.grid(row=1, column=0, sticky="ew")
        self._feedback.bind("<Configure>", self._on_feedback_configure)

        actions = tk.Frame(card, bg=PANEL)
        actions.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(14, 14), pady=(2, 12))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)

        self.buttons = {}
        for column, team in enumerate(_TEAMS):
            button = tk.Button(
                actions,
                text=f"{team} 未选择",
                command=lambda team=team: self._toggle(team),
                bg=_IDLE_BG,
                fg=_IDLE_FG,
                activebackground=ACCENT,
                activeforeground=BG,
                disabledforeground=_IDLE_FG,
                relief="flat",
                bd=0,
                font=(FONT, 11, "bold"),
                padx=12,
                pady=8,
                cursor="arrow",
            )
            button.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 10, 0))
            self.buttons[team] = button
        self.sync(None)

    def sync(self, uid):
        self._hide_full_name()
        self._uid = uid if isinstance(uid, str) and uid else None
        item = None
        info = None
        if self._uid is not None:
            try:
                item = self.api.get(self._uid)
                info = self.api.model(item.model_id)
            except LocalError:
                item = None
                info = None
                self._uid = None
        if item is None or info is None:
            self._title_uid = ""
            self._title_model = ""
            self._title_nick = ""
            self._apply_title()
            self._detail.set("选择一件饰品后，可查看 T 与 CT 是否已装备。")
            for team in _TEAMS:
                self._paint(team, "idle")
            return
        allowed = info["teams"]
        equipped = item.equipped
        self._title_uid = item.uid
        self._title_model = info["name"]
        self._title_nick = item.nickname or ""
        self._apply_title()
        self._detail.set("      ".join(self._side_text(team, team in equipped, team in allowed)
                                        for team in _TEAMS))
        for team in _TEAMS:
            if team not in allowed:
                self._paint(team, "blocked")
            elif team in equipped:
                self._paint(team, "unequip")
            else:
                self._paint(team, "equip")

    def _on_title_configure(self, event):
        if self._fitting or event.widget is not self._headline_label or event.width < 2:
            return
        if event.width == self._title_width:
            return
        self._title_width = event.width
        self._fitting = True
        try:
            self._detail_label.configure(wraplength=max(40, event.width))
            self._apply_title()
        finally:
            self._fitting = False

    def _on_feedback_configure(self, event):
        if event.widget is not self._feedback or event.width < 20:
            return
        if event.width == self._feedback_width:
            return
        self._feedback_width = event.width
        self._status_label.configure(wraplength=max(40, event.width - 6))

    def _apply_title(self):
        if not self._title_uid:
            self._full_title = ""
            self._headline.set("装备")
            self._headline_label.configure(cursor="arrow")
            return
        prefix = f"#{self._title_uid}    {self._title_model}"
        if self._title_nick:
            self._full_title = f"{prefix}{_TITLE_GAP}{self._title_nick}"
        else:
            self._full_title = prefix
        shown = self._fit_title(prefix, self._title_nick, self._title_width)
        self._headline.set(shown)
        self._headline_label.configure(cursor="hand2" if shown != self._full_title else "arrow")

    def _fit_title(self, prefix, nickname, width):
        if not nickname or width < 2:
            return prefix
        font = self._title_font
        limit = max(0, width - 4)
        full = f"{prefix}{_TITLE_GAP}{nickname}"
        if font.measure(full) <= limit:
            return full
        if font.measure(prefix) > limit:
            return prefix
        ellipsis = "…"
        budget = limit - font.measure(f"{prefix}{_TITLE_GAP}{ellipsis}")
        if budget <= 0:
            return prefix
        best = 0
        low, high = 0, len(nickname)
        while low <= high:
            mid = (low + high) // 2
            if font.measure(nickname[:mid]) <= budget:
                best = mid
                low = mid + 1
            else:
                high = mid - 1
        while best > 0 and font.measure(f"{prefix}{_TITLE_GAP}{nickname[:best]}{ellipsis}") > limit:
            best -= 1
        if best <= 0:
            return prefix
        return f"{prefix}{_TITLE_GAP}{nickname[:best]}{ellipsis}"

    def _show_full_name(self, _event=None):
        if not self._full_title or self._headline.get() == self._full_title:
            return
        self._ensure_tip()
        parts = [f"#{self._title_uid}    {self._title_model}"]
        if self._title_nick:
            parts.append(self._title_nick)
        self._tip_label.configure(text="\n".join(parts))
        self._tip.update_idletasks()
        width = self._tip.winfo_reqwidth()
        height = self._tip.winfo_reqheight()
        origin_x = self._headline_label.winfo_rootx()
        origin_y = self._headline_label.winfo_rooty()
        y = origin_y - height - 8
        if y < 0:
            y = origin_y + self._headline_label.winfo_height() + 6
        x = origin_x
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        if x + width > screen_w:
            x = max(0, screen_w - width - 8)
        if y + height > screen_h:
            y = max(0, screen_h - height - 8)
        self._tip.geometry(f"+{int(x)}+{int(y)}")
        self._tip.deiconify()
        self._tip.lift()

    def _hide_full_name(self, _event=None):
        if self._tip is not None:
            self._tip.withdraw()

    def _ensure_tip(self):
        if self._tip is not None:
            return
        tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        tip.withdraw()
        tip.configure(bg=LINE)
        try:
            tip.attributes("-topmost", True)
        except tk.TclError:
            pass
        label = tk.Label(
            tip, bg="#243244", fg=FG, font=(FONT, 9), justify="left", anchor="w",
            wraplength=480, padx=10, pady=8, borderwidth=0, highlightthickness=0,
        )
        label.pack(padx=1, pady=1)
        self._tip = tip
        self._tip_label = label

    def _side_text(self, team, equipped, allowed):
        if not allowed:
            return f"{team} 不适用"
        if equipped:
            return f"{team} 已装备"
        return f"{team} 未装备"

    def _paint(self, team, mode):
        button = self.buttons[team]
        if mode == "equip":
            button.configure(text=f"为 {team} 装备", state="normal", bg=_EQUIP_BG, fg=ACCENT,
                             activebackground=ACCENT, activeforeground=BG, cursor="hand2")
        elif mode == "unequip":
            button.configure(text=f"从 {team} 卸下", state="normal", bg=_DROP_BG, fg=_DROP_FG,
                             activebackground=_DROP_FG, activeforeground=_DROP_BG, cursor="hand2")
        elif mode == "blocked":
            button.configure(text=f"{team} 不适用", state="disabled", bg=_IDLE_BG, fg=_IDLE_FG,
                             cursor="arrow")
        else:
            button.configure(text=f"{team} 未选择", state="disabled", bg=_IDLE_BG, fg=_IDLE_FG,
                             cursor="arrow")

    def _toggle(self, team):
        uid = self._uid
        if not uid:
            return
        try:
            item = self.api.get(uid)
            enabled = team not in item.equipped
            replaced = self.api.equip(uid, team, enabled)
        except LocalError as error:
            self.status.set(str(error))
            self._status_label.configure(fg=_ERROR_FG)
            return
        if enabled and replaced:
            self.status.set(f"已为 {team} 阵营装备 {uid}，替换了 {replaced}")
        elif enabled:
            self.status.set(f"已为 {team} 阵营装备 {uid}")
        else:
            self.status.set(f"已为 {team} 阵营卸下 {uid}")
        self._status_label.configure(fg=ACCENT)
        self._on_changed()
        self._follow_selection()

    def _follow_selection(self):
        view = self.master
        table = getattr(view, "table", None)
        rows = getattr(view, "row_by_id", None)
        if table is None or rows is None:
            return
        selected = table.selection()
        uid = selected[0] if selected and selected[0] in rows else None
        self.sync(uid)
