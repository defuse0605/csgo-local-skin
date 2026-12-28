"""独立演示数据服务。只读目录文件。持久化只用项目内的 sandbox 文件。"""
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import tempfile
import unicodedata

from contract import Conflict, KINDS, LocalError, Row, TEAMS, VERSION

BASE = Path(__file__).resolve().parent
KINDS_BY_ID = dict(zip(("gun","knife","glove"),KINDS[1:]))


def _key(s):
    return unicodedata.normalize("NFKC",s).strip().casefold()


@dataclass(frozen=True)
class Item:
    uid: str
    model_id: int
    paint_id: int
    nickname: str
    wear: float
    seed: int
    rarity: int | None
    equipped: tuple[str,...]


def _local(name):
    p=BASE/name
    if p.resolve()!=p or p.is_symlink() or p.is_junction():
        raise LocalError("仅允许使用独立演示目录。")
    return p


class Session:
    def __init__(self, *, persistent=False):
        self._file = _local("sandbox/inventory.json") if persistent else None
        catalog=json.loads(_local("data/catalog.json").read_text("utf-8"))
        if catalog["version"]!=VERSION:
            raise LocalError("目录版本不符。")
        self._models={m["model_id"]:m for m in catalog["models"]}
        self._pairs={(p["model_id"],p["paint_id"]):p for p in catalog["finishes"]}
        self.reload()

    def _bytes(self):
        if self._file is None:
            return None
        file=_local("sandbox/inventory.json")
        return file.read_bytes() if file.exists() else None

    def reload(self):
        b=self._bytes()
        try:
            doc=json.loads(b if b is not None else _local("data/demo.json").read_bytes())
            if doc["version"]!=VERSION:raise LocalError("库存版本不符。")
            records=[Item(**{**d,"equipped":tuple(d["equipped"])}) for d in doc["items"]]
            collection={i.uid:i for i in records}
            if len(collection)!=len(records):raise LocalError("物品编号重复。")
            self._validate(collection)
        except (KeyError,TypeError,AttributeError,UnicodeError,json.JSONDecodeError) as exc:
            raise LocalError("库存格式不正确，原文件已保留。") from exc
        self._items=collection
        self._etag=sha256(b).digest() if b is not None else None

    def _validate(self, items):
        slots=set()
        for i in items.values():
            if not isinstance(i.uid,str) or not i.uid.isascii() or not i.uid.isdecimal() or not 1<=len(i.uid)<=16:
                raise LocalError("物品编号无效。")
            if type(i.model_id)!=int or type(i.paint_id)!=int:
                raise LocalError("款式和涂装编号必须是整数。")
            p=self._pairs.get((i.model_id,i.paint_id))
            if p is None:raise LocalError("该涂装不适用于当前款式。")
            if type(i.wear) not in (int,float) or not math.isfinite(i.wear) or not p["minimum"]<=i.wear<=p["maximum"]:
                raise LocalError("磨损超出这款涂装的范围。")
            if type(i.seed)!=int or not 0<=i.seed<=1000:
                raise LocalError("演示模板编号需为 0 至 1000 的整数。")
            if not isinstance(i.nickname,str) or len(i.nickname)>64 or not i.nickname.isprintable():
                raise LocalError("名称不能包含控制字符，最长 64 个字符。")
            if i.rarity is not None and (type(i.rarity)!=int or not 0<=i.rarity<=255):
                raise LocalError("稀有度字段无效。")
            m=self._models[i.model_id]
            for team in i.equipped:
                if team not in m["teams"]:raise LocalError("阵营不支持当前款式。")
                slot=team,m["slot"]
                if slot in slots:raise LocalError("同一阵营的同一栏位不能重复装备。")
                slots.add(slot)

    def rows(self, query="", kind="全部", team="全部"):
        if kind not in KINDS or team not in TEAMS:
            raise LocalError("筛选条件无效。")
        key=_key(query)
        out=[]
        for i in sorted(self._items.values(),key=lambda v:int(v.uid)):
            m=self._models[i.model_id]
            p=self._pairs[i.model_id,i.paint_id]
            label=KINDS_BY_ID[m["category"]]
            if kind!="全部" and label!=kind:continue
            if team=="未装备" and i.equipped:continue
            if team in ("T","CT") and team not in i.equipped:continue
            fields=(i.uid,m["name"],m["english"],p["finish"],p["finish_en"],i.nickname)
            if key and not any(key in _key(v) for v in fields):continue
            out.append(Row(i.uid,label,m["name"],p["finish"],i.nickname,i.wear,i.seed,i.equipped))
        return tuple(out)

    def models(self):
        """获取有序的款式副本。"""
        return tuple(self.model(key) for key in self._models)

    def model(self, model_id):
        m=self._models[model_id]
        return {**m,"teams":tuple(m["teams"])}

    def finishes(self, model_id):
        return tuple(p.copy() for (m,_),p in self._pairs.items() if m==model_id)

    def get(self, uid):
        if uid not in self._items:raise LocalError("此物品不存在。")
        return self._items[uid]

    def _apply(self, updated):
        self._validate(updated)
        self._items=updated

    def edit(self, uid, *, paint_id, nickname, wear, seed):
        i=self.get(uid)
        new=replace(i,paint_id=paint_id,nickname=nickname,wear=wear,seed=seed)
        self._apply({**self._items,uid:new})
        return new

    def add(self, model_id, paint_id, *, nickname="", wear, seed=0):
        uid=str(max([9000]+[int(x) for x in self._items])+1)
        self._apply({**self._items,uid:Item(uid,model_id,paint_id,nickname,wear,seed,None,())})
        return uid

    def remove(self, uid):
        self.get(uid)
        self._apply({k:i for k,i in self._items.items() if k!=uid})

    def remove_many(self, expected):
        """先核对全批物品，再让当前会话一次性提交。"""
        if not isinstance(expected,dict) or not expected or any(
                not isinstance(item,Item) or item.uid!=key or self._items.get(key)!=item
                for key,item in expected.items()):
            raise LocalError("库存已变化，请关闭后重新打开批量管理。")
        self._apply({key:value for key,value in self._items.items() if key not in expected})

    def equip(self, uid, team, enabled=True):
        target=self.get(uid)
        if team not in self._models[target.model_id]["teams"] or type(enabled)!=bool:
            raise LocalError("不支持该阵营或装备动作。")
        slot=self._models[target.model_id]["slot"]
        out=dict(self._items)
        displaced=None
        for k,item in self._items.items():
            sides=set(item.equipped)
            if k==uid:
                if enabled:sides.add(team)
                else:sides.discard(team)
            elif enabled and team in sides and self._models[item.model_id]["slot"]==slot:
                sides.remove(team)
                displaced=k
            else:continue
            out[k]=replace(item,equipped=tuple(t for t in ("T","CT") if t in sides))
        self._apply(out)
        return displaced

    def save(self):
        if self._file is None:raise LocalError("内存演示不写入磁盘。")
        self._validate(self._items)
        path=_local("sandbox/inventory.json")
        path.parent.mkdir(exist_ok=True)
        payload=json.dumps({"version":VERSION,"items":[asdict(x) for x in self._items.values()]},
                           allow_nan=False,ensure_ascii=False,indent=2).encode("utf-8")
        lock=_local("sandbox/save.lock")
        try:
            handle=lock.open("xb")
        except FileExistsError as exc:
            raise Conflict("另一窗口正在保存，请稍后重试。") from exc
        temp=None
        try:
            with handle:
                with tempfile.NamedTemporaryFile("wb",dir=path.parent,delete=False) as f:
                    temp=Path(f.name)
                    f.write(payload)
                    f.flush()
                    os.fsync(f.fileno())
                last=self._bytes()
                observed=sha256(last).digest() if last is not None else None
                if observed!=self._etag:raise Conflict("库存已更新，请重新载入后再操作。")
                os.replace(temp,path)
                temp=None
                self._etag=sha256(payload).digest()
        finally:
            if temp is not None:temp.unlink(missing_ok=True)
            lock.unlink(missing_ok=True)
