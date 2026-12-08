"""LLM 客户端：OpenAI 兼容协议（DeepSeek / 通义千问 / OpenAI），含无 Key 时的模拟客户端。"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DISCLAIMER = "本AI仅作为思考辅助工具，伦理层面的最终决策，需要由事件相关当事人共同做出。"


class LLMError(RuntimeError):
    """模型调用失败时抛出的用户可读异常。"""


@dataclass
class LLMConfig:
    api_key: str
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    temperature: float = 0.4
    max_tokens: int = 1200


def load_config() -> Optional[LLMConfig]:
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.environ.get("LLM_BASE_URL", "").strip() or DEFAULT_BASE_URL
    model = os.environ.get("LLM_MODEL", "").strip() or DEFAULT_MODEL
    return LLMConfig(api_key=api_key, base_url=base_url, model=model)


class LLMClient:
    def __init__(self, config: LLMConfig):
        from openai import OpenAI

        self.config = config
        self.model = config.model
        self._client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=90,
        )

    def chat(self, system_prompt: str, messages: List[Dict[str, str]]) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self.config.model,
                messages=[{"role": "system", "content": system_prompt}] + messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as exc:  # noqa: BLE001 - 统一转换为用户可读错误
            raise LLMError(
                f"模型调用失败（{type(exc).__name__}）。请检查网络、API Key 与账户余额后重试。"
            ) from exc


_MOCK_SCRIPT = [
    (
        "【共情/确认】谢谢你愿意把这件事说出来。面对伦理争议时感到为难、拿不定主意，是很正常的。\n\n"
        "【阶段小结】我已了解事件的初步轮廓。在深入分析前，需要先把「发生了什么」（事实）与「你感到什么」（感受）分开，以免带着情绪下判断。\n\n"
        "【提问】\n"
        "1. 请具体描述事情的经过：何时、何地、涉及哪些人？各方分别做了什么、说了什么？\n"
        "2. 这件事里，最让你困扰或受伤的是哪一点？你希望最终得到一个什么样的结果？\n\n"
        "【文献参考】模拟模式不生成真实文献引用。",
        {
            "phase": "P1",
            "summary": "用户正在描述一起尚未明确的伦理争议。",
            "emotions": ["用户在事件中感到困扰"],
            "missing_facts": ["事件经过与各方具体行为", "用户的核心诉求"],
        },
    ),
    (
        "【阶段小结】根据你的描述，我先记录已确认的事实。接下来需要看清「谁受影响、谁有权、谁担责」。\n\n"
        "【提问】\n"
        "1. 这件事里还有哪些没有被提到、但可能受到影响的人（包括不方便发声的人）？\n"
        "2. 各方在这个局面中的权力与依赖关系如何——谁掌握决定权？谁更输不起、更难退出？\n\n"
        "【文献参考】模拟模式不生成真实文献引用。",
        {
            "phase": "P2",
            "stakeholders": [
                {"name": "当事各方（待用户补充）", "interests": "待澄清", "power": "待评估", "responsibility": "待澄清"}
            ],
            "missing_facts": ["各方权力与依赖关系", "沉默第三方的处境"],
        },
    ),
    (
        "【阶段小结】事实与相关方已比较清楚。下面引入两个视角，看同一件事在不同框架里呈现出什么。\n\n"
        "【提问】（功利主义视角）如果按「总收益 − 总代价」来算，各种选择分别怎么算？少数一方要承担多少代价？\n"
        "【提问】（自由主义视角）有没有谁的基本权利或真实同意被忽视？有人能自由拒绝或退出吗？\n\n"
        "【文献参考】模拟模式不生成真实文献引用。",
        {
            "phase": "P3",
            "lenses_used": ["功利主义", "自由主义"],
            "lens_findings": {
                "功利主义": "需比较各方案的总收益与少数一方承担的代价（待用户补充数据）。",
                "自由主义": "需核对是否存在真实同意缺失或基本权利受损（待核实）。",
            },
        },
    ),
    (
        "【阶段小结】再补充两个视角，并开始按「明显不公正」的筛查标准逐项核对。\n\n"
        "【提问】（社群主义视角）各方属于哪些共同体？彼此的相互责任是否被辜负？\n"
        "【提问】（儒家视角）各方的角色本分是什么？是否有人未尽本分，或上位者未以身作则？\n\n"
        "【文献参考】模拟模式不生成真实文献引用。",
        {
            "phase": "P3",
            "lenses_used": ["功利主义", "自由主义", "社群主义", "儒家公正观"],
            "lens_findings": {
                "社群主义": "需确认共同体的相互责任是否被破坏（待核实）。",
                "儒家公正观": "需核对各方本分与是否存在双重标准（待核实）。",
            },
        },
    ),
    (
        "【阶段小结】我已按 7 项特征与 5 个维度做了初步核对（当前为模拟模式，仅演示流程，不代表真实分析）。初步看，事件可能同时包含跨立场都能指认的问题与纯粹的价值排序分歧。\n\n"
        "【提问】\n"
        "1. 你是否认可「其中某部分属于明显不公正」的初步判断？哪一项你不同意？\n"
        "2. 如果先就共识部分止损，你希望最先改变的一件事是什么？\n\n"
        "【文献参考】模拟模式不生成真实文献引用。",
        {
            "phase": "P4",
            "classification": "混合",
            "screening": {
                "features_met": ["程序缺失（待核实）"],
                "dimensions": {"跨立场可指认性": "部分满足（模拟示例）"},
                "notes": "模拟模式示例输出；真实运行将由模型结合对话逐项核对。",
            },
            "consensus": ["避免对当事人造成持续伤害（示例）"],
            "disagreements": ["效率与公平的优先顺序（示例）"],
        },
    ),
    (
        "【阶段小结】下面比较两个可行方案及其代价。现实中很少有零牺牲的方案。\n\n"
        "【方案 A】先止损、再补救：先停止正在发生的伤害，再协商修复或补偿。\n"
        "【方案 B】走正式程序：整理事实与证据，向有权限的第三方（管理者/教师/机构）提出申诉。\n\n"
        "【提问】\n"
        "1. 这两个方案各自的主要代价与可能的反噬是什么？你最能承受哪一种代价？\n"
        "2. 是否需要为受影响更大的一方设计补偿或支持机制？\n\n"
        "【文献参考】模拟模式不生成真实文献引用。",
        {
            "phase": "P5",
            "options": [
                {
                    "name": "方案 A：先止损再补救",
                    "benefits": "尽快降低持续伤害",
                    "costs": "可能暂时激化关系",
                    "affected": "对方与旁观者",
                    "feasibility": "较高",
                    "risks": "协商可能被拖延",
                },
                {
                    "name": "方案 B：走正式程序",
                    "benefits": "程序更可复核，结论更有约束力",
                    "costs": "时间与关系成本高",
                    "affected": "提出申诉者承担举证压力",
                    "feasibility": "取决于机构态度",
                    "risks": "结果不确定，可能反噬",
                },
            ],
        },
    ),
    (
        "【阶段小结】信息已足够形成一份初步的决策报告。可在「决策报告」页查看并导出完整的 Markdown 报告。\n\n"
        "【提问】\n"
        "1. 报告中有哪些判断你不同意，或需要补充的事实？\n"
        "2. 你准备先执行哪一个行动？需要谁与你一起确认？\n\n"
        "【文献参考】模拟模式不生成真实文献引用。",
        {
            "phase": "P6",
            "summary": "已形成初步行动方向，待当事人确认与执行。",
        },
    ),
]


class MockLLMClient:
    """无 API Key 时的演示客户端：按轮次返回脚本化回复，仅供界面演示与自动化测试。"""

    model = "mock-socratic-v1"

    def chat(self, system_prompt: str, messages: List[Dict[str, str]]) -> str:
        user_turns = sum(1 for m in messages if m.get("role") == "user")
        index = max(0, min(user_turns - 1, len(_MOCK_SCRIPT) - 1))
        text, state = _MOCK_SCRIPT[index]
        state_json = json.dumps(state, ensure_ascii=False, indent=2)
        return f"{text}\n\n{DISCLAIMER}\n\n<case_state>\n{state_json}\n</case_state>"


def get_client() -> Tuple[object, bool, str]:
    """返回 (client, is_mock, model_name)。未配置 Key 时进入模拟模式。"""
    config = load_config()
    if config is None:
        return MockLLMClient(), True, MockLLMClient.model
    return LLMClient(config), False, config.model
