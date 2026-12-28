"""表单的数据接口。只对当前演示会话生效，所有输入均为字符串。"""
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite
import re

from contract import LocalError
from service import KINDS_BY_ID


@dataclass(frozen=True, slots=True)
class Draft:
    model: str
    finish: str
    nickname: str
    wear: str
    seed: str


class EditorAPI:
    def __init__(self, session, uid=None):
        self._session = session
        self._uid = uid
        self.editing = uid is not None
        self._done = False
        self._ids = {
            f"{KINDS_BY_ID[m['category']]} · {m['name']}  #{m['model_id']}": m['model_id']
            for m in session.models()
        }
        self.models = tuple(self._ids)
        self._options = {}
        if self.editing:
            item = session.get(uid)
            model = next(k for k, v in self._ids.items() if v == item.model_id)
            finish = next(k for k, v in self._paints(model).items() if v["paint_id"] == item.paint_id)
            # 数字输入框只接受十进制小数。保留原有精度，避免把 0.00001 回填为 1e-05。
            wear = format(Decimal(str(item.wear)), "f")
            self.initial = Draft(model, finish, item.nickname, wear, str(item.seed))
        else:
            model = self.models[0]
            finish = self.finishes(model)[0]
            self.initial = Draft(model, finish, "", self.minimum(model, finish), "0")

    def _paints(self, model):
        if model not in self._ids:
            raise LocalError("请选择有效款式。")
        if model not in self._options:
            self._options[model] = {
                f"{p['finish']}  #{p['paint_id']}": p
                for p in self._session.finishes(self._ids[model])
            }
        return self._options[model]

    def _choice(self, model, finish):
        option = self._paints(model).get(finish)
        if option is None:
            raise LocalError("请选择该款式支持的涂装。")
        return option

    def finishes(self, model):
        return tuple(self._paints(model))

    def minimum(self, model, finish):
        return str(self._choice(model, finish)["minimum"])

    def range_text(self, model, finish):
        p = self._choice(model, finish)
        return f"允许磨损范围  {p['minimum']} 至 {p['maximum']}"

    def commit(self, model, finish, nickname, wear, seed):
        if self._done:
            raise LocalError("本次编辑已经完成。")
        if not all(isinstance(x,str) for x in (model, finish, nickname, wear, seed)):
            raise LocalError("请使用文本输入。")
        p = self._choice(model, finish)
        if self.editing and model != self.initial.model:
            raise LocalError("编辑时不能更换款式。")
        if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", wear.strip()):
            raise LocalError("磨损请输入 0 至 1 之间的数字。")
        number = float(wear)
        if not isfinite(number) or not p["minimum"] <= number <= p["maximum"]:
            raise LocalError(self.range_text(model, finish))
        if not re.fullmatch(r"[0-9]{1,4}", seed.strip()) or int(seed) > 1000:
            raise LocalError("模板请输入 0 至 1000 的整数。")
        fields = dict(paint_id=p["paint_id"], nickname=nickname, wear=number, seed=int(seed))
        if self.editing:
            self._session.edit(self._uid, **fields)
            uid = self._uid
        else:
            uid = self._session.add(self._ids[model], **fields)
        self._done = True
        return uid
