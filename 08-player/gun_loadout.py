# -*- coding: utf-8 -*-
"""枪械换肤目录、阵营筛选和装备清单。

只读取调用方传入的目录与库存，不送枪、不补枪、不访问文件或网络。
"""

from __future__ import annotations

import copy


_TEAM_T = "T"
_TEAM_CT = "CT"
_TEAMS = (_TEAM_T, _TEAM_CT)
_GUN = "gun"
_MIN_GUN_ID = 1
_MAX_GUN_ID = 64
_MIN_SEED = 0
_MAX_SEED = 1000


def list_guns(models: dict, team: str) -> list[dict]:
    """返回指定阵营可用的枪械模型行，按 model_id 升序。"""
    _require_team(team)
    _require_dict(models, "models")
    selected: list[dict] = []
    for model in models.values():
        if type(model) is not dict:
            raise ValueError("model row must be a dict")
        if model.get("category") != _GUN:
            continue
        teams = model.get("teams")
        if type(teams) is not list:
            raise ValueError("gun teams must be a list")
        if team not in teams:
            continue
        model_id = model.get("model_id")
        if type(model_id) is not int:
            raise ValueError("model_id must be an int")
        selected.append(copy.deepcopy(model))
    selected.sort(key=lambda row: row["model_id"])
    return selected


def gun_options(pairs: dict, model_id: int) -> list[dict]:
    """返回一把枪的全部涂装行，按 paint_id 升序。"""
    if type(model_id) is not int or model_id < _MIN_GUN_ID or model_id > _MAX_GUN_ID:
        raise ValueError("model_id must be an int from 1 to 64")
    _require_dict(pairs, "pairs")
    matched: list[dict] = []
    for key, finish in pairs.items():
        if type(key) is not tuple or len(key) != 2 or key[0] != model_id:
            continue
        if type(finish) is not dict:
            raise ValueError("finish row must be a dict")
        paint_id = finish.get("paint_id")
        if type(paint_id) is not int:
            raise ValueError("paint_id must be an int")
        matched.append(copy.deepcopy(finish))
    if not matched:
        raise ValueError("no finishes for model_id")
    matched.sort(key=lambda row: row["paint_id"])
    return matched


def plan_guns(models: dict, pairs: dict, items: list[dict], team: str) -> list[dict]:
    """整理指定阵营已装备枪械的外观清单。"""
    _require_team(team)
    _require_dict(models, "models")
    _require_dict(pairs, "pairs")
    if type(items) is not list:
        raise ValueError("items must be a list")
    prepared: list[tuple[int, int, int, list[str], str]] = []
    for item in items:
        if type(item) is not dict:
            raise ValueError("item must be a dict")
        if "model_id" not in item:
            raise ValueError("model_id is required")
        model_id = item["model_id"]
        if type(model_id) is not int:
            raise ValueError("model_id must be an int")
        if model_id not in models:
            raise ValueError("unknown model_id")
        model = models[model_id]
        if type(model) is not dict:
            raise ValueError("model row must be a dict")
        if model.get("category") != _GUN:
            continue
        prepared.append(_validated_gun(item, model, model_id, pairs))
    _require_no_slot_conflict(prepared)
    selected = [
        {"model_id": model_id, "paint_id": paint_id, "seed": seed}
        for model_id, paint_id, seed, equipped, _slot in prepared
        if team in equipped
    ]
    selected.sort(key=lambda row: row["model_id"])
    return selected


def _require_team(team: object) -> None:
    if type(team) is not str or team not in _TEAMS:
        raise ValueError("team must be T or CT")


def _require_dict(value: object, label: str) -> None:
    if type(value) is not dict:
        raise ValueError(label + " must be a dict")


def _validated_gun(
    item: dict, model: dict, model_id: int, pairs: dict
) -> tuple[int, int, int, list[str], str]:
    for field in ("paint_id", "seed", "equipped"):
        if field not in item:
            raise ValueError("missing " + field)
    paint_id = item["paint_id"]
    seed = item["seed"]
    equipped = item["equipped"]
    if type(paint_id) is not int:
        raise ValueError("paint_id must be an int")
    if (model_id, paint_id) not in pairs:
        raise ValueError("unknown finish")
    if type(seed) is not int or seed < _MIN_SEED or seed > _MAX_SEED:
        raise ValueError("seed must be an int from 0 to 1000")
    if type(equipped) is not list:
        raise ValueError("equipped must be a list")
    teams = model.get("teams")
    slot = model.get("slot")
    if type(teams) is not list or type(slot) is not str:
        raise ValueError("gun model is missing teams or slot")
    seen: set[str] = set()
    for name in equipped:
        if type(name) is not str:
            raise ValueError("equipped team must be a string")
        if name in seen:
            raise ValueError("duplicate equipped team")
        if name not in teams:
            raise ValueError("equipped team is not allowed for this gun")
        seen.add(name)
    return model_id, paint_id, seed, list(equipped), slot


def _require_no_slot_conflict(
    rows: list[tuple[int, int, int, list[str], str]],
) -> None:
    occupied: set[tuple[str, str]] = set()
    for _model_id, _paint_id, _seed, equipped, slot in rows:
        for name in equipped:
            key = (name, slot)
            if key in occupied:
                raise ValueError("slot conflict")
            occupied.add(key)
