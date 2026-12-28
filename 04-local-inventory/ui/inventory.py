"""任务 A。只改这个文件。控件和数据查询已在底层实现。"""
from ui.board import InventoryBase


class InventoryView(InventoryBase):
    def __init__(self, parent, api):
        super().__init__(parent, api)
        self.keyword.trace_add("write", self.refresh)
        self.kind.trace_add("write", self.refresh)
        self.team.trace_add("write", self.refresh)
        self.reset_button.configure(command=self.reset)
        self.refresh()

    def refresh(self, *_):
        query = self.keyword.get()
        kind = self.kind.get()
        team = self.team.get()
        self.render(self.api.rows(query, kind, team))

    def reset(self):
        self.keyword.set("")
        self.kind.set("全部")
        self.team.set("全部")
        self.entry.focus_set()
