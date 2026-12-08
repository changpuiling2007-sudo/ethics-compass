"""伦理决策报告生成：从案件档案、引用记录与对话记录拼装 Markdown 报告。"""
from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional

LENSES = ["功利主义", "自由主义", "社群主义", "儒家公正观", "马克思主义公正观"]
JUSTICE_DIMS = ["分配公正", "程序公正", "人际公正", "信息公正"]

DISCLAIMER = "本AI仅作为思考辅助工具，伦理层面的最终决策，需要由事件相关当事人共同做出。"


def _bullets(items: List[Any]) -> str:
    if not items:
        return "（尚无）"
    lines = []
    for item in items:
        if isinstance(item, dict):
            name = item.get("name") or "未命名"
            lines.append(f"- **{name}**")
        else:
            lines.append(f"- {item}")
    return "\n".join(lines)


def _stakeholder_table(items: List[Any]) -> str:
    if not items:
        return "（尚未梳理利益相关者）"
    rows = ["| 相关方 | 利益 | 权力 | 责任 |", "| --- | --- | --- | --- |"]
    for item in items:
        if isinstance(item, dict):
            rows.append(
                "| {name} | {interests} | {power} | {responsibility} |".format(
                    name=str(item.get("name", "—")),
                    interests=str(item.get("interests", "—")),
                    power=str(item.get("power", "—")),
                    responsibility=str(item.get("responsibility", "—")),
                )
            )
        else:
            rows.append(f"| {item} | — | — | — |")
    return "\n".join(rows)


def _find_finding(findings: Dict[str, str], label: str) -> Optional[str]:
    for key, value in (findings or {}).items():
        if not key or not isinstance(value, str):
            continue
        if key[:2] in label or label[:2] in key:
            return value
    return None


def _options_block(options: List[Any]) -> str:
    if not options:
        return "（尚未形成方案比较）"
    blocks = []
    for i, option in enumerate(options, start=1):
        if isinstance(option, dict):
            blocks.append(
                f"### 方案 {i}：{option.get('name', '未命名')}\n"
                f"- 收益：{option.get('benefits', '—')}\n"
                f"- 代价：{option.get('costs', '—')}\n"
                f"- 受损者：{option.get('affected', '—')}\n"
                f"- 可行性：{option.get('feasibility', '—')}\n"
                f"- 风险与不确定性：{option.get('risks', '—')}"
            )
        else:
            blocks.append(f"### 方案 {i}\n- {option}")
    return "\n\n".join(blocks)


def _citation_table(citations: List[Dict[str, Any]]) -> str:
    if not citations:
        return "（本轮对话未检索到知识库文献）"
    rows = ["| 轮次 | 检索词 | 来源 | 相关度 | 片段摘要 |", "| --- | --- | --- | --- | --- |"]
    for c in citations:
        snippet = str(c.get("snippet", "")).replace("|", "｜").replace("\n", " ")
        rows.append(
            f"| {c.get('turn', '—')} | {c.get('query', '—')} | {c.get('source', '—')} "
            f"| {c.get('score', '—')} | {snippet} |"
        )
    return "\n".join(rows)


def _transcript_block(transcript: Optional[List[Dict[str, str]]]) -> str:
    if not transcript:
        return "（无对话记录）"
    lines = []
    for message in transcript:
        role = "用户" if message.get("role") == "user" else "伦理罗盘"
        text = str(message.get("text", "")).strip()
        lines.append(f"**{role}：** {text}")
    return "\n\n".join(lines)


def generate_report(
    state: Dict[str, Any],
    citations: Optional[List[Dict[str, Any]]] = None,
    transcript: Optional[List[Dict[str, str]]] = None,
    model_name: str = "",
    created_at: Optional[str] = None,
) -> str:
    state = state or {}
    citations = citations or []
    now = created_at or datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    classification = state.get("classification") or "尚未完成分类（需与当事人确认）"
    screening = state.get("screening") or {}
    findings = state.get("lens_findings") or {}

    lens_lines = []
    for lens in LENSES:
        finding = _find_finding(findings, lens)
        lens_lines.append(f"- **{lens}**：{finding if finding else '本视角尚未展开。'}")

    dimension_lines = []
    dimensions = screening.get("dimensions") or {}
    if dimensions:
        for name, result in dimensions.items():
            dimension_lines.append(f"- {name}：{result}")
    else:
        dimension_lines.append("- （尚未完成 5 维度核对）")

    features = screening.get("features_met") or []

    parts = [
        "# Ethics Compass 伦理决策报告",
        f"- 生成时间：{now}\n- 生成模型：{model_name or '未标注'}\n- 案件档案阶段：{state.get('phase', 'P0')}",
        "## 一、事件事实梳理",
        _bullets(state.get("facts") or []),
        (
            "**仍缺失的关键事实：** " + "；".join(state["missing_facts"])
            if state.get("missing_facts")
            else ""
        ),
        "## 二、情绪与诉求",
        _bullets(state.get("emotions") or []),
        "## 三、利益相关者与权责",
        _stakeholder_table(state.get("stakeholders") or []),
        "## 四、多视角分析",
        "\n".join(lens_lines),
        "\n**组织公正四维：**",
        "\n".join(
            [
                f"- {dim}：{_find_finding(findings, dim) or '本维度尚未展开。'}"
                for dim in JUSTICE_DIMS
            ]
        ),
        "## 五、明显不公正筛查与分类",
        f"- 满足的 7 项特征：{'、'.join(features) if features else '（尚未核对）'}",
        "- 5 个识别维度核对：\n" + "\n".join(dimension_lines),
        f"- 筛查说明：{screening.get('notes') or '（无）'}",
        f"- **分类结论（引导性，待当事人确认）：{classification}**",
        "## 六、共识与分歧",
        "**跨立场共识点：**\n" + _bullets(state.get("consensus") or []),
        "\n**仍存在的价值分歧：**\n" + _bullets(state.get("disagreements") or []),
        "## 七、行动方案与代价",
        _options_block(state.get("options") or []),
        "## 八、风险与局限",
        (
            "- 本报告由 AI 辅助整理，事实与判断均以当事人确认为准。\n"
            "- 报告中的「明显不公正」分类是引导性判断，不是裁决；价值分歧部分不存在绝对对错。\n"
            "- 任何方案都有代价与不确定性，执行前应与相关当事人共同确认。\n"
            "- 若涉及人身安全风险，请优先寻求现实帮助（报警、可信任的成年人、专业机构）。"
        ),
        "## 九、参考文献与检索记录",
        _citation_table(citations),
        "## 十、附录：对话记录",
        _transcript_block(transcript),
        f"---\n\n*{DISCLAIMER}*",
    ]
    return "\n\n".join(part for part in parts if part and part.strip())
