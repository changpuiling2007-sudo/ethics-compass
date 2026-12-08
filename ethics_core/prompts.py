"""System Prompt 组装：prompt.md + 筛查框架固定注入 + 本轮检索资料 + 案件档案。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parent.parent
PROMPT_PATH = BASE_DIR / "prompt.md"
FRAMEWORK_PATH = BASE_DIR / "knowledge" / "07_明显不公正标准.md"

_KB_SECTION = """## 本轮检索资料（知识库命中片段）

以下片段是本轮从本地知识库检索到的文献内容。你只能引用这些片段并按其来源标注；资料与本轮问题无关时可以不用；若显示「本轮无检索结果」，不得引用任何文献，不得虚构书名、作者、页码或引文。

{passages}

引用格式要求：引用时注明【来源：《文件名》第N页】或【来源：《文件名》】。
"""

_FRAMEWORK_SECTION = """## 明显不公正筛查框架（固定注入，逐项核对时使用）

{framework}
"""

_STATE_SECTION = """## 当前案件档案（内部状态；不要在正文中提及此块）

```json
{state_json}
```

请在此基础上增量更新案件档案，并在回复末尾用 <case_state> 输出更新后的完整档案。
"""


def load_base_prompt() -> str:
    if not PROMPT_PATH.exists():
        return ""
    return PROMPT_PATH.read_text(encoding="utf-8")


def load_framework_text() -> str:
    if not FRAMEWORK_PATH.exists():
        return ""
    return FRAMEWORK_PATH.read_text(encoding="utf-8")[:6000]


def build_system_prompt(
    passages: str,
    state: Dict[str, Any],
    framework_text: str = "",
) -> str:
    parts = [load_base_prompt()]
    if framework_text:
        parts.append(_FRAMEWORK_SECTION.format(framework=framework_text))
    parts.append(_KB_SECTION.format(passages=passages.strip() or "（本轮无检索结果）"))
    parts.append(
        _STATE_SECTION.format(state_json=json.dumps(state or {}, ensure_ascii=False, indent=2))
    )
    return "\n\n".join(parts)
