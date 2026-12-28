"""离线界面接口 v1。A 轮只需要 InventoryAPI.rows()。"""
from dataclasses import dataclass
from typing import Protocol

VERSION = 1
KINDS = ("全部", "枪械", "刀具", "手套")
TEAMS = ("全部", "T", "CT", "未装备")


@dataclass(frozen=True, slots=True)
class Row:
    uid: str
    kind: str
    model: str
    finish: str
    nickname: str
    wear: float
    seed: int
    equipped: tuple[str, ...]


class InventoryAPI(Protocol):
    def rows(self, query: str = "", kind: str = "全部", team: str = "全部") -> tuple[Row, ...]:
        """查询结果按 uid 排序。team 表示已经装备在哪一方。"""
        ...


class LocalError(ValueError):
    """可直接展示的输入或本地存储错误。"""


class Conflict(LocalError):
    """版本冲突。需重新载入，不应自动覆盖。"""
