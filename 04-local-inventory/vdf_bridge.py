"""Quoted UTF-8 KeyValues used by the phase 2 fixtures. No game or account calls."""
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import re

from contract import LocalError
from service import Item

MAX_VDF = 4 * 1024 * 1024
# CS:GO loadout slot numbers written to VDF equipped_state / default_equips.
# Sources (do not guess a number that is not listed here):
# 1. Built-in sample 04-local-inventory/samples/final.vdf
#    - Karambit def_index 507, catalog slot "melee", equipped_state 2/3 -> "0"
#    - AK-47 def_index 7 and M4A1-S def_index 60, catalog slot "rifle1", -> "15"
# 2. CS:GO items_game.txt player_loadout_slots (item_sub_position names match
#    catalog.json "slot"): melee=0, secondary0=2 ... secondary4=6, smg0=8 ...
#    smg4=12, rifle0=14 ... rifle5=19, heavy0=20 ... heavy4=24.
#    Public dump used for the weapon rows:
#    https://gist.github.com/d-Rickyy-b/ce6edfd12788b821839305eaeb5b18ac
# 3. CS:GO C++ loadout_positions_t in cstrike15_item_constants.h:
#    LOADOUT_POSITION_MELEE=0, SECONDARY0=2, SMG0=8, RIFLE0=14, HEAVY0=20,
#    and LOADOUT_POSITION_CLOTHING_HANDS=41 ("ALREADY SHIPPED, idx must == 41").
#    Catalog gloves use slot "hands", which items_game maps as clothing_hands.
#    Header:
#    https://github.com/perilouswithadollarsign/cstrike15_src/blob/f82112a2388b841d72cb62ca48ab1846dfcc11c8/game/shared/cstrike15/cstrike15_item_constants.h
# items_game player_loadout_slots still labels index 41 as SPACER4; the shipped
# inventory slot for gloves is the C++ clothing_hands value 41, which this
# project already used. Unknown catalog slots stay unmapped.
SAMPLE_SLOTS = {
    "melee": "0",
    "secondary0": "2",
    "secondary1": "3",
    "secondary2": "4",
    "secondary3": "5",
    "secondary4": "6",
    "smg0": "8",
    "smg1": "9",
    "smg2": "10",
    "smg3": "11",
    "smg4": "12",
    "rifle0": "14",
    "rifle1": "15",
    "rifle2": "16",
    "rifle3": "17",
    "rifle4": "18",
    "rifle5": "19",
    "heavy0": "20",
    "heavy1": "21",
    "heavy2": "22",
    "heavy3": "23",
    "heavy4": "24",
    "hands": "41",
}
SIDES = {"2": "T", "3": "CT"}
SIDE_IDS = {value: key for key, value in SIDES.items()}


def fail(message):
    raise LocalError("VDF · " + message)


def parse(raw):
    if len(raw) > MAX_VDF:
        fail("文件超过 4 MiB。")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError:
        fail("文件应使用 UTF-8。")
    decoder = json.JSONDecoder()
    pos = 0

    def skip():
        nonlocal pos
        while pos < len(text) and text[pos] in " \t\r\n":
            pos += 1

    def quoted():
        nonlocal pos
        if text[pos:pos + 1] != '"':
            fail("只接受双引号键值，不支持指令或未加引号的内容。")
        try:
            result, pos = decoder.raw_decode(text, pos)
            result.encode("utf8")
        except (ValueError, UnicodeError):
            fail("引号或转义不完整。")
        if "\x00" in result:
            fail("字段包含空字符。")
        return result

    def section(depth):
        nonlocal pos
        if depth > 24:
            fail("数据嵌套过深。")
        obj, keys = {}, set()
        while True:
            skip()
            if pos == len(text):
                if depth:
                    fail("缺少右括号。")
                return obj
            if text[pos] == "}":
                if not depth:
                    fail("多余的右括号。")
                pos += 1
                return obj
            key = quoted()
            if not key or key.casefold() in keys:
                fail("存在重复或空字段名。")
            keys.add(key.casefold())
            skip()
            if text[pos:pos + 1] == "{":
                pos += 1
                obj[key] = section(depth + 1)
            else:
                obj[key] = quoted()
    return section(0)


def encode(doc):
    lines = []
    def emit(node, indent):
        for key, val in node.items():
            head = indent + json.dumps(key, ensure_ascii=False)
            if isinstance(val, dict):
                lines.extend([head, indent + "{"])
                emit(val, indent + "\t")
                lines.append(indent + "}")
            else:
                lines.append(head + "\t\t" + json.dumps(val, ensure_ascii=False))
    emit(doc, "")
    return ("\n".join(lines) + "\n").encode("utf8")


def group(value, label):
    if not isinstance(value, dict):
        fail(label + " 应为字段组。")
    return value


def integer(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,16}", value):
        fail(label + " 需要十进制整数。")
    return int(value)


def wear_value(value):
    if not isinstance(value, str) or len(value) > 50 or not re.fullmatch(
            r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?",value):
        fail("磨损字段不正确。")
    try:
        number = Decimal(value)
        if not 0 <= number <= 1 or (number != 0 and float(number) == 0):
            fail("磨损超出范围。")
        return float(number)
    except (InvalidOperation, OverflowError):
        fail("磨损字段不正确。")


@dataclass(frozen=True)
class Source:
    raw: bytes
    tree: dict
    items: dict
    slots: dict
    defaults: frozenset


def read(raw, session):
    doc = parse(raw)
    if doc.get("format_version") != "1":
        fail("缺少格式版本或版本不受支持。")
    records = group(doc.get("items"), "items")
    if len(records) > 20000:
        fail("单份库存最多支持 20000 件。")
    slots = SAMPLE_SLOTS.copy()
    occupied = set()
    indexes = set()
    items = {}

    def take(side, raw_slot, model=None):
        if not isinstance(side, str) or side not in SIDES:
            fail("装备阵营不受支持。")
        slot = str(integer(raw_slot, "装备栏位"))
        key = (side, slot)
        if key in occupied:
            fail("装备记录与其他物品或默认装备冲突。")
        if model is not None:
            logical = model["slot"]
            if SIDES[side] not in model["teams"]:
                fail("饰品不适用于该阵营。")
            if logical in slots and slots[logical] != slot:
                fail("同一装备栏位的编号不一致。")
            if logical not in slots and slot in slots.values():
                fail("同一编号对应不同装备栏位。")
            slots[logical] = slot
        occupied.add(key)

    for raw_model, record in group(doc.get("default_equips", {}), "default_equips").items():
        group(record, "默认装备")
        model_id = integer(raw_model, "默认款式")
        model = session.model(model_id) if model_id in session._models else None
        take(record.get("class_id"), record.get("slot_id"), model)
    defaults = frozenset(occupied)
    for uid, row in records.items():
        if str(integer(uid,"编号")) != uid:
            fail("编号不能有前导零。")
        group(row, "物品")
        index = integer(row.get("inventory"),"物品位置")
        if index in indexes:
            fail("物品位置重复。")
        indexes.add(index)
        mid = integer(row.get("def_index"),"款式")
        if mid not in session._models:
            fail("本地目录中没有此款式。")
        attrs = group(row.get("attributes"), "attributes")
        paint = integer(attrs.get("6"), "涂装")
        seed = integer(attrs.get("7"), "模板")
        wear = wear_value(attrs.get("8"))
        rarity = integer(row["rarity"], "稀有度") if "rarity" in row else None
        equipped = group(row.get("equipped_state", {}), "equipped_state")
        for side, slot in equipped.items():
            take(side,slot,session.model(mid))
        items[uid] = Item(uid,mid,paint,attrs.get("111",""),wear,seed,rarity,
                          tuple(team for number,team in SIDES.items() if number in equipped))
    session._validate(items)
    return Source(raw, doc, items, slots, defaults)


def write(source, items, session):
    """Patch changed known fields only. Return original bytes for an unchanged import."""
    session._validate(items)
    if items == source.items:
        return source.raw
    doc = deepcopy(source.tree)
    old = doc["items"]
    index = max((int(row["inventory"]) for row in old.values()), default=0)
    result = {}
    for uid, item in items.items():
        prior = source.items.get(uid)
        model = session.model(item.model_id)
        if prior is not None:
            if prior.model_id != item.model_id:
                fail("物品款式与原记录不一致。")
            row = old[uid]
        else:
            # These are local fixture conventions, never inferred account metadata.
            index += 1
            row = {"inventory": str(index), "def_index": str(item.model_id),
                   "level": "1", "quality": "4" if model["category"] == "gun" else "3",
                   "flags": "0", "origin": "24", "in_use": "0", "attributes": {}}
        result[uid] = row
        attrs = row["attributes"]
        for key, attr in (("6","paint_id"), ("7","seed"), ("8","wear"), ("111","nickname")):
            val = getattr(item,attr)
            if prior is None or val != getattr(prior,attr):
                attrs[key] = format(Decimal(str(val)), "f") if key == "8" else str(val)
        if item.rarity is not None and (prior is None or item.rarity != prior.rarity):
            row["rarity"] = str(item.rarity)
        if prior is None or item.equipped != prior.equipped:
            state = {}
            for team in item.equipped:
                slot = source.slots.get(model["slot"])
                if slot is None:
                    fail(
                        f"#{uid} 的装备栏位缺少样本，无法无损导出。"
                        f"未知栏位「{model['slot']}」没有带来源的编号映射，未写入猜测值。"
                        "可先卸下该物品，或导入一份已包含该栏位装备记录的 VDF。"
                    )
                side = SIDE_IDS[team]
                if (side,slot) in source.defaults:
                    fail(f"#{uid} 与默认装备冲突。请先卸下该物品。")
                state[side] = slot
            if state:
                row["equipped_state"] = state
            else:
                row.pop("equipped_state", None)
    doc["items"] = result
    raw = encode(doc)
    check = read(raw, session)
    if check.items != items or check.tree != doc:
        fail("写出后复核失败，未生成文件。")
    return raw
