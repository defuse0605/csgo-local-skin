# -*- coding: utf-8 -*-
"""把已实测的爪子刀脚本定点换成其余刀型。

只生成一份完整脚本字节。不读文件，不访问网络，不启动进程。
"""

from __future__ import annotations

import hashlib
from typing import NamedTuple


_TEMPLATE_SHA256 = "eadd3a1d5e58b8a579befa77b626273aa6e3895b8b9693a79340e23bf20db2a5"
_BASELINE_ID = 507
_ENTITY_MARK = b"weapon_knife_karambit"
_VIEW_MARK = b"models/weapons/v_knife_karam.mdl"
_DROP_MARK = b"models/weapons/w_knife_karam_dropped.mdl"
_LOG_MARK = b" karambit"


class _Knife(NamedTuple):
    entity: bytes
    view_model: bytes
    drop_model: bytes
    log_label: bytes


# 中文名只作对照。500 的类名不是 weapon_knife*；508、512 的模型不能由实体名拼接。
_KNIVES: dict[int, _Knife] = {
    500: _Knife(  # 刺刀
        b"weapon_bayonet",
        b"models/weapons/v_knife_bayonet.mdl",
        b"models/weapons/w_knife_bayonet_dropped.mdl",
        b"knife_500",
    ),
    503: _Knife(  # 海豹短刀
        b"weapon_knife_css",
        b"models/weapons/v_knife_css.mdl",
        b"models/weapons/w_knife_css_dropped.mdl",
        b"knife_503",
    ),
    505: _Knife(  # 折叠刀
        b"weapon_knife_flip",
        b"models/weapons/v_knife_flip.mdl",
        b"models/weapons/w_knife_flip_dropped.mdl",
        b"knife_505",
    ),
    506: _Knife(  # 穿肠刀
        b"weapon_knife_gut",
        b"models/weapons/v_knife_gut.mdl",
        b"models/weapons/w_knife_gut_dropped.mdl",
        b"knife_506",
    ),
    507: _Knife(  # 爪子刀
        b"weapon_knife_karambit",
        b"models/weapons/v_knife_karam.mdl",
        b"models/weapons/w_knife_karam_dropped.mdl",
        b"karambit",
    ),
    508: _Knife(  # M9 刺刀
        b"weapon_knife_m9_bayonet",
        b"models/weapons/v_knife_m9_bay.mdl",
        b"models/weapons/w_knife_m9_bay_dropped.mdl",
        b"knife_508",
    ),
    509: _Knife(  # 猎杀者匕首
        b"weapon_knife_tactical",
        b"models/weapons/v_knife_tactical.mdl",
        b"models/weapons/w_knife_tactical_dropped.mdl",
        b"knife_509",
    ),
    512: _Knife(  # 弯刀
        b"weapon_knife_falchion",
        b"models/weapons/v_knife_falchion_advanced.mdl",
        b"models/weapons/w_knife_falchion_advanced_dropped.mdl",
        b"knife_512",
    ),
    514: _Knife(  # 鲍伊猎刀
        b"weapon_knife_survival_bowie",
        b"models/weapons/v_knife_survival_bowie.mdl",
        b"models/weapons/w_knife_survival_bowie_dropped.mdl",
        b"knife_514",
    ),
    515: _Knife(  # 蝴蝶刀
        b"weapon_knife_butterfly",
        b"models/weapons/v_knife_butterfly.mdl",
        b"models/weapons/w_knife_butterfly_dropped.mdl",
        b"knife_515",
    ),
    516: _Knife(  # 暗影双匕
        b"weapon_knife_push",
        b"models/weapons/v_knife_push.mdl",
        b"models/weapons/w_knife_push_dropped.mdl",
        b"knife_516",
    ),
    517: _Knife(  # 系绳匕首
        b"weapon_knife_cord",
        b"models/weapons/v_knife_cord.mdl",
        b"models/weapons/w_knife_cord_dropped.mdl",
        b"knife_517",
    ),
    518: _Knife(  # 求生匕首
        b"weapon_knife_canis",
        b"models/weapons/v_knife_canis.mdl",
        b"models/weapons/w_knife_canis_dropped.mdl",
        b"knife_518",
    ),
    519: _Knife(  # 熊刀
        b"weapon_knife_ursus",
        b"models/weapons/v_knife_ursus.mdl",
        b"models/weapons/w_knife_ursus_dropped.mdl",
        b"knife_519",
    ),
    520: _Knife(  # 折刀
        b"weapon_knife_gypsy_jackknife",
        b"models/weapons/v_knife_gypsy_jackknife.mdl",
        b"models/weapons/w_knife_gypsy_jackknife_dropped.mdl",
        b"knife_520",
    ),
    521: _Knife(  # 流浪者匕首
        b"weapon_knife_outdoor",
        b"models/weapons/v_knife_outdoor.mdl",
        b"models/weapons/w_knife_outdoor_dropped.mdl",
        b"knife_521",
    ),
    522: _Knife(  # 短剑
        b"weapon_knife_stiletto",
        b"models/weapons/v_knife_stiletto.mdl",
        b"models/weapons/w_knife_stiletto_dropped.mdl",
        b"knife_522",
    ),
    523: _Knife(  # 锯齿爪刀
        b"weapon_knife_widowmaker",
        b"models/weapons/v_knife_widowmaker.mdl",
        b"models/weapons/w_knife_widowmaker_dropped.mdl",
        b"knife_523",
    ),
    525: _Knife(  # 骷髅匕首
        b"weapon_knife_skeleton",
        b"models/weapons/v_knife_skeleton.mdl",
        b"models/weapons/w_knife_skeleton_dropped.mdl",
        b"knife_525",
    ),
}


def render_knife(model_id: int, template: bytes) -> bytes:
    """生成一把刀的完整 Squirrel 脚本。507 返回原模板字节。"""
    if type(model_id) is not int or model_id not in _KNIVES:
        raise ValueError("model_id must be an int id from the 19-knife whitelist")
    if type(template) is not bytes:
        raise ValueError("template must be bytes")
    digest = hashlib.sha256(template).hexdigest()
    if digest != _TEMPLATE_SHA256:
        raise ValueError("template checksum mismatch")
    if model_id == _BASELINE_ID:
        return template
    spec = _KNIVES[model_id]
    rendered = _replace_exact(template, _ENTITY_MARK, spec.entity, 1)
    rendered = _replace_exact(rendered, _VIEW_MARK, spec.view_model, 1)
    rendered = _replace_exact(rendered, _DROP_MARK, spec.drop_model, 1)
    rendered = _replace_exact(rendered, _LOG_MARK, b" " + spec.log_label, 3)
    return rendered


def _replace_exact(blob: bytes, old: bytes, new: bytes, count: int) -> bytes:
    if count < 1 or blob.count(old) != count:
        raise ValueError("template marker mismatch")
    return blob.replace(old, new, count)
