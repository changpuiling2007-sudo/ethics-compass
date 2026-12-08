"""Ethics Compass · 伦理罗盘 — Streamlit 入口。

运行：streamlit run app.py
配置：复制 .env.example 为 .env，填入 LLM_API_KEY（未配置时进入模拟模式）。
"""
from __future__ import annotations

import datetime
import os
import traceback
from pathlib import Path
from typing import Any, Dict

import streamlit as st
from dotenv import load_dotenv

from ethics_core.llm import DISCLAIMER, LLMError, get_client
from ethics_core.prompts import build_system_prompt, load_framework_text
from ethics_core.rag import KnowledgeBase
from ethics_core.report import generate_report
from ethics_core.session import PHASES, default_state, merge_state, parse_case_state, phase_index

BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR / "knowledge"
MAX_HISTORY_MESSAGES = 24

WELCOME = """你好，我是「伦理罗盘」，一个以苏格拉底式提问为核心的伦理决策辅助智能体。

我**不会**替你判断对错，而是帮助你：

1. 把**事实**与**情绪**分开，补齐缺失的关键事实；
2. 从功利、自由、社群、儒家、马克思主义等多重视角审视事件；
3. 用「明显不公正 7 项特征 / 5 个识别维度」区分**跨立场共识的明显不公正**与**普通价值分歧**；
4. 落脚到现实可行的行动，并列出每一步的代价与风险。

请描述你面临的伦理争议：发生了什么，你卡在哪里？

---

*本AI仅作为思考辅助工具，伦理层面的最终决策，需要由事件相关当事人共同做出。*"""

st.set_page_config(page_title="Ethics Compass · 伦理罗盘", layout="wide")


def _bridge_streamlit_secrets() -> None:
    """部署到 Streamlit Community Cloud 时，把 secrets 桥接到环境变量（仅服务端）。"""
    try:
        for key in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
            if key in st.secrets and not os.environ.get(key):
                os.environ[key] = str(st.secrets[key])
    except Exception:  # noqa: BLE001 - 本地无 secrets 文件属正常情况
        pass


@st.cache_resource(show_spinner="正在读取知识库…")
def load_kb(path: str) -> KnowledgeBase:
    return KnowledgeBase(Path(path))


def init_session() -> None:
    if "display" not in st.session_state:
        st.session_state.display = [{"role": "assistant", "text": WELCOME}]
    if "case_state" not in st.session_state:
        st.session_state.case_state = default_state()
    if "citations" not in st.session_state:
        st.session_state.citations = []
    if "report_md" not in st.session_state:
        st.session_state.report_md = ""


def _refresh_report(model_name: str) -> None:
    st.session_state.report_md = generate_report(
        st.session_state.case_state,
        st.session_state.citations,
        st.session_state.display,
        model_name=model_name,
    )


def handle_turn(user_text: str, kb: KnowledgeBase, client: Any) -> None:
    st.session_state.display.append({"role": "user", "text": user_text})
    with st.chat_message("user"):
        st.markdown(user_text)
    with st.chat_message("assistant"):
        with st.spinner("正在检索文献并思考…"):
            try:
                state = st.session_state.case_state
                query = f"{state.get('summary') or ''}\n{user_text}".strip()
                results = kb.search(query, top_k=3)
                system_prompt = build_system_prompt(
                    kb.format_passages(results),
                    state,
                    load_framework_text(),
                )
                history = [
                    {"role": m["role"], "content": m["text"]}
                    for m in st.session_state.display[-MAX_HISTORY_MESSAGES:]
                ]
                reply = client.chat(system_prompt, history)
                clean, new_state = parse_case_state(reply)
                if new_state:
                    st.session_state.case_state = merge_state(state, new_state)
                st.session_state.display.append({"role": "assistant", "text": clean})
                turn_no = sum(1 for m in st.session_state.display if m["role"] == "user")
                for chunk, score in results:
                    st.session_state.citations.append(
                        {
                            "turn": turn_no,
                            "query": user_text[:60],
                            "source": chunk.cite,
                            "score": f"{score:.2f}",
                            "snippet": chunk.text[:160].replace("\n", " "),
                        }
                    )
                _refresh_report(client.model)
                st.markdown(clean)
                st.rerun()
            except LLMError as exc:
                st.session_state.display.pop()
                st.error(str(exc))
            except Exception:  # noqa: BLE001 - 兜底，避免界面崩溃
                st.session_state.display.pop()
                traceback.print_exc()
                st.error("处理本轮对话时发生未知错误，请重试或查看终端日志。")


def render_sidebar(kb: KnowledgeBase, is_mock: bool, model_name: str) -> None:
    with st.sidebar:
        st.header("运行状态")
        if is_mock:
            st.warning(
                "模拟模式：未检测到 LLM_API_KEY。回复由内置脚本生成，"
                "仅用于界面演示与测试，不代表真实伦理分析。"
            )
        else:
            st.success(f"模型配置：{model_name}")
        st.caption("API Key 仅通过服务端环境变量读取，不会出现在页面或源代码中。")

        st.divider()
        st.subheader("知识库")
        stats = kb.stats()
        col1, col2 = st.columns(2)
        col1.metric("文献文件", stats["files"])
        col2.metric("检索片段", stats["chunks"])
        if kb.is_empty:
            st.info("knowledge/ 暂无可用文献。可将公版摘录或参考 PDF 放入后重新加载。")
        if st.button("重新加载知识库", use_container_width=True):
            load_kb.clear()
            st.rerun()

        st.divider()
        st.subheader("对话阶段")
        idx = phase_index(st.session_state.case_state)
        st.progress((idx + 1) / len(PHASES), text=f"{PHASES[idx]['key']} · {PHASES[idx]['name']}")
        st.caption(PHASES[idx]["goal"])

        st.divider()
        st.subheader("操作")
        if st.button("刷新决策报告", use_container_width=True):
            _refresh_report(model_name)
        st.download_button(
            "下载决策报告（Markdown）",
            data=st.session_state.report_md or "# 尚未生成报告",
            file_name=f"ethics_compass_report_{datetime.datetime.now():%Y%m%d_%H%M}.md",
            mime="text/markdown",
            use_container_width=True,
            disabled=not st.session_state.report_md,
            key="dl_sidebar",
        )
        if st.button("开始新的对话", use_container_width=True):
            for key in ("display", "case_state", "citations", "report_md"):
                st.session_state.pop(key, None)
            st.rerun()

        st.divider()
        st.caption(DISCLAIMER)


def main() -> None:
    _bridge_streamlit_secrets()
    kb = load_kb(str(KB_DIR))
    client, is_mock, model_name = get_client()
    init_session()
    render_sidebar(kb, is_mock, model_name)

    st.title("Ethics Compass · 伦理罗盘")
    st.caption("AI 伦理决策辅助智能体 · 苏格拉底式提问 · 多公正观审视 · 明显不公筛查")

    tab_chat, tab_report, tab_refs = st.tabs(["对话", "决策报告", "引用记录"])

    with tab_chat:
        if kb.is_empty:
            st.warning("知识库为空：回答将不会引用任何文献。请向 knowledge/ 放入文献后重新加载。")
        for message in st.session_state.display:
            with st.chat_message(message["role"]):
                st.markdown(message["text"])
        user_input = st.chat_input("描述你面临的伦理争议，或回答上一轮的问题…")
        if user_input:
            handle_turn(user_input, kb, client)

    with tab_report:
        st.subheader("伦理决策报告")
        if st.session_state.report_md:
            st.download_button(
                "下载报告（Markdown）",
                data=st.session_state.report_md,
                file_name=f"ethics_compass_report_{datetime.datetime.now():%Y%m%d_%H%M}.md",
                mime="text/markdown",
                key="dl_tab",
            )
            st.markdown(st.session_state.report_md)
        else:
            st.info("完成至少一轮对话后，这里会生成结构化的伦理决策报告。")

    with tab_refs:
        st.subheader("知识库引用记录")
        st.caption("每轮对话从本地知识库检索到的文献片段；回答中的引用均来自这里。")
        if st.session_state.citations:
            st.dataframe(st.session_state.citations, use_container_width=True)
        else:
            st.info("尚未检索到知识库内容。")


main()
