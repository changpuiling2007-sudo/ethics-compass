"""对话状态：六阶段定义、case_state 解析与合并。"""
from __future__ import annotations

import copy
import json
import re
from typing import Any, Dict, Optional, Tuple

PHASES = [
    {"key": "P0", "name": "共情与情绪标注", "goal": "接住情绪，区分事实与感受"},
    {"key": "P1", "name": "事实澄清", "goal": "补齐时间、行为、言语、结果等关键事实"},
    {"key": "P2", "name": "相关方与立场", "goal": "识别利益相关者、权责与依赖关系"},
    {"key": "P3", "name": "多视角扫描", "goal": "功利/自由/社群/儒家/马克思主义 + 组织公正四维"},
    {"key": "P4", "name": "筛查与分类", "goal": "明显不公筛查（7特征/5维度）vs 价值分歧"},
    {"key": "P5", "name": "方案与代价", "goal": "止损、补救或分歧下的方案比较与补偿机制"},
    {"key": "P6", "name": "决策报告", "goal": "固化结论与行动建议"},
]
PHASE_INDEX = {p["key"]: i for i, p in enumerate(PHASES)}

VALID_CLASSIFICATIONS = {"明显的不公正", "价值分歧", "混合"}

_CASE_STATE_RE = re.compile(r"<case_state>\s*(.*?)\s*</case_state>", re.S)


def default_state() -> Dict[str, Any]:
    return {
        "phase": "P0",
        "classification": None,
        "summary": "",
        "facts": [],
        "emotions": [],
        "stakeholders": [],
        "missing_facts": [],
        "lenses_used": [],
        "lens_findings": {},
        "screening": {"features_met": [], "dimensions": {}, "notes": ""},
        "consensus": [],
        "disagreements": [],
        "options": [],
    }


def _strip_code_fence(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[\w-]*\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    return raw.strip()


def parse_case_state(reply: str) -> Tuple[str, Optional[Dict[str, Any]]]:
    """从模型回复中剥离 <case_state> 块，返回（可见文本，档案字典或 None）。"""
    match = _CASE_STATE_RE.search(reply)
    if not match:
        return reply.strip(), None
    clean = (reply[: match.start()] + reply[match.end():]).strip()
    raw = _strip_code_fence(match.group(1))
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return clean, None
    if not isinstance(data, dict):
        return clean, None
    return clean, data


def merge_state(old: Dict[str, Any], new: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """把模型返回的增量档案合并到旧档案；非法字段被忽略，缺失字段保持旧值。"""
    merged = copy.deepcopy(old) if old else default_state()
    if not isinstance(new, dict):
        return merged
    for key, value in new.items():
        if key not in merged or value is None:
            continue
        if key == "phase" and value not in PHASE_INDEX:
            continue
        if key == "classification" and value not in VALID_CLASSIFICATIONS:
            continue
        merged[key] = value
    return merged


def phase_index(state: Dict[str, Any]) -> int:
    if not isinstance(state, dict):
        return 0
    return PHASE_INDEX.get(state.get("phase", "P0"), 0)
