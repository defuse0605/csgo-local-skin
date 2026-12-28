"""Versioned local-only inventory. All changes pass through the same commit path."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
import json
import os
import tempfile

from contract import Conflict, LocalError
from service import BASE, Item, Session
import vdf_bridge as bridge

MAX_FILE = 32 * 1024 * 1024
FOLDERS = ("backups","exports","inbox","recovery")
READABLE = ("backups","exports","inbox","samples")


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def digest(raw):
    return sha256(raw).hexdigest() if raw is not None else None


def strict_fields(entries):
    record = {}
    for key, value in entries:
        if key in record:
            raise LocalError("库存含重复字段。")
        record[key] = value
    return record


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False,
                      sort_keys=True, separators=(",", ":")).encode("utf-8")


def checked(path):
    if path.resolve() != path or path.is_symlink() or path.is_junction():
        raise LocalError("仅支持本地普通文件和目录。")
    if path.is_file() and path.stat().st_nlink != 1:
        raise LocalError("不支持链接文件。")
    return path


def bounded(path, limit=MAX_FILE):
    with checked(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise LocalError("文件过大，已停止读取。")
    return raw


def atomic_write(path, raw):
    if len(raw) > MAX_FILE:
        raise LocalError("库存超过 32 MiB，未写入。")
    checked(path)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".writing-", delete=False) as out:
            temp = Path(out.name)
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
        temp = None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


@contextmanager
def io_errors():
    try:
        yield
    except OSError as exc:
        raise LocalError("本地读写失败，请检查空间、文件占用和目录权限。") from exc


@contextmanager
def locked(home):
    # The OS releases this advisory lock even after a process crash.
    path = checked(home / "inventory.lock")
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Conflict("另一个窗口正在写入，请稍后再试。") from exc
        yield


@dataclass(frozen=True)
class Preview:
    folder: str
    name: str
    checksum: str
    revision: str | None
    summary: str


class LocalSession(Session):
    auto_saved = True

    def __init__(self, home=None):
        super().__init__()
        self.home = Path(home) if home is not None else BASE / "local"
        self.path = self.home / "inventory.json"
        self.problem = None
        self._token = None
        self.source = None
        self.description = ""
        with io_errors():
            checked(self.home).mkdir(exist_ok=True)
            for sub in FOLDERS:
                checked(self.home / sub).mkdir(exist_ok=True)
            with locked(self.home):
                data = self._current()
                if data is None and not self.files("backups"):
                    origin = bridge.read(bounded(BASE / "samples/final.vdf"), self)
                    self._commit_locked(origin, origin.items, "建立本地库存", None)
                else:
                    self._token = digest(data)
                    try:
                        self._adopt(data)
                    except LocalError as exc:
                        # Never show demo data as if recovery succeeded.
                        self._items = {}
                        self.problem = str(exc)

    def _current(self):
        return bounded(self.path) if checked(self.path).exists() else None

    def _expected(self):
        raw = self._current()
        if digest(raw) != self._token:
            raise Conflict("库存已被其他窗口更改，请在数据管理中重新载入。")
        return raw

    def _usable(self):
        if self.problem is not None:
            raise LocalError("请先从有效备份中恢复本地库存。")

    def _pack(self, source, items, action):
        self._validate(items)
        if len(items) > 20000:
            raise LocalError("单份库存最多支持 20000 件。")
        body = {"schema": 1, "revision": uuid4().hex, "created": stamp(), "action": action,
                "original": source.raw.decode("utf8"), "items": [asdict(i) for i in items.values()]}
        return canonical({"data": body, "sha256": digest(canonical(body))})

    def _unpack(self, raw):
        if raw is None:
            raise LocalError("本地库存文件缺失。")
        try:
            doc = json.loads(raw.decode("utf8"), object_pairs_hook=strict_fields)
            body = doc["data"]
            if doc["sha256"] != digest(canonical(body)):
                raise LocalError("库存校验失败，文件可能已损坏。")
            if type(body["schema"]) is not int or body["schema"] != 1:
                raise LocalError("库存版本不受支持。")
            for key in ("created", "action", "original", "revision"):
                if not isinstance(body[key], str):
                    raise LocalError("库存字段不完整。")
            origin = bridge.read(body["original"].encode("utf8"), self)
            if not isinstance(body["items"],list) or len(body["items"]) > 20000:
                raise LocalError("库存列表无效。")
            entries = {}
            for row in body["items"]:
                teams = row["equipped"]
                if not isinstance(teams,list) or teams != [t for t in ("T","CT") if t in teams]:
                    raise LocalError("装备记录无效。")
                item = Item(**{**row, "equipped": tuple(teams)})
                if item.uid in entries:
                    raise LocalError("编号重复。")
                old = origin.items.get(item.uid)
                if old is not None and (item.model_id, item.rarity) != (old.model_id, old.rarity):
                    raise LocalError("原始款式或稀有度不匹配。")
                entries[item.uid] = item
            self._validate(entries)
            return origin, entries, body["created"] + " · " + body["action"]
        except LocalError:
            raise
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError) as exc:
            raise LocalError("无法读取这份库存，请检查文件或选择备份。") from exc

    def _adopt(self, raw):
        self.source, self._items, self.description = self._unpack(raw)
        self._token = digest(raw)
        self.problem = None

    def _new(self, folder, label, ext, raw):
        name = datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + label + "-" + uuid4().hex[:8] + ext
        path = checked(self.home / folder / name)
        if path.exists():
            raise LocalError("文件重名，请重试。")
        atomic_write(path, raw)
        if digest(bounded(path)) != digest(raw):
            raise LocalError("写入后的文件校验未通过。")
        return name

    def _commit_locked(self, source, items, action, previous):
        raw = self._pack(source,items,action)
        origin, entries, description = self._unpack(raw)
        if entries != items:
            raise LocalError("保存前回读校验未通过。")
        if previous is not None:
            if self.problem:
                self._new("recovery","damaged",".bin",previous)
            else:
                self._new("backups","auto",".json",previous)
        self._expected()
        atomic_write(self.path,raw)
        self._token = digest(raw)
        self.source, self._items, self.description = origin, entries, description
        self.problem = None

    def _apply(self, updated):
        self._usable()
        self._validate(updated)
        with io_errors(), locked(self.home):
            previous = self._expected()
            if updated == self._items:
                return
            if len(updated) > len(self._items):
                reason = "新增饰品"
            elif len(updated) < len(self._items):
                reason = "移除饰品"
            elif any(self._items[k].equipped != v.equipped for k,v in updated.items()):
                reason = "调整装备"
            else:
                reason = "编辑饰品"
            self._commit_locked(self.source, updated, reason, previous)

    def add(self, model_id, paint_id, *, nickname="", wear, seed=0):
        self._usable()
        # Do not reattach unknown attributes from a removed source record.
        used = set(self._items) | set(self.source.items)
        uid = max([9000, *map(int,used)]) + 1
        if uid > 9999999999999999:
            uid = next(i for i in range(9001, 9002 + len(used)) if str(i) not in used)
        key = str(uid)
        self._apply({**self._items,key:Item(key,model_id,paint_id,nickname,wear,seed,None,())})
        return key

    def reload(self):
        if not hasattr(self,"home"):
            return super().reload()
        with io_errors(), locked(self.home):
            self._adopt(self._current())

    def backup(self):
        self._usable()
        with io_errors(), locked(self.home):
            raw = self._expected()
            self._unpack(raw)
            return self._new("backups","manual",".json",raw)

    def save(self):
        return self.backup()

    def export(self):
        self._usable()
        with io_errors(), locked(self.home):
            self._expected()
            raw = bridge.write(self.source,self._items,self)
            return self._new("exports","offline",".vdf",raw)

    def files(self, folder):
        if folder not in READABLE:
            raise LocalError("请选择库存目录。")
        path = BASE / "samples" if folder == "samples" else self.home / folder
        suffix = ".json" if folder == "backups" else ".vdf"
        with io_errors():
            return sorted((p.name for p in checked(path).iterdir()
                           if p.suffix.lower() == suffix and p.is_file()
                           and not p.is_symlink() and not p.is_junction()), reverse=True)

    def _input(self, folder, name):
        if name not in self.files(folder):
            raise LocalError("找不到所选文件，请刷新。")
        base = BASE / "samples" if folder == "samples" else self.home / folder
        if folder == "backups":
            raw = bounded(base / name)
            origin, items, label = self._unpack(raw)
        else:
            raw = bounded(base / name, bridge.MAX_VDF)
            origin = bridge.read(raw, self)
            items, label = origin.items, "本地 VDF"
        return digest(raw), origin, items, label

    def preview(self, folder, name):
        with io_errors():
            checksum, origin, items, label = self._input(folder, name)
        before = self._items
        common = before.keys() & items.keys()
        changed = sum(items[k] != before[k] for k in common)
        rarities = [k for k in common if before[k].rarity != items[k].rarity]
        summary = (f"{label}\n{len(items)} 件 · 已装备 {sum(bool(i.equipped) for i in items.values())} 件"
                   f" · 默认装备 {len(origin.defaults)} 条\n"
                   f"新增 {len(items.keys()-before.keys())} · 移除 {len(before.keys()-items.keys())} · 更新 {changed}")
        if rarities:
            summary += f"\n稀有度变化 {len(rarities)} 件，涉及 " + "、".join(sorted(rarities)[:3])
        return Preview(folder,name,checksum,self._token,summary)

    def replace_from(self, preview):
        if self.problem and preview.folder != "backups":
            raise LocalError("恢复时请使用通过校验的备份。")
        with io_errors(), locked(self.home):
            previous = self._expected()
            checksum, origin, items, _ = self._input(preview.folder, preview.name)
            if preview.revision != self._token or preview.checksum != checksum:
                raise Conflict("预览已过期，请重新预览。")
            reason = "恢复备份" if preview.folder == "backups" else "导入 VDF"
            self._commit_locked(origin, items, reason, previous)

    def latest_valid(self):
        for name in self.files("backups"):
            try:
                return self.preview("backups", name)
            except LocalError:
                continue
        raise LocalError("没有可用的备份，未覆盖现有文件。")
