# Ethics Compass（伦理罗盘）

> 大学伦理学课程作业：一个具有独立网页界面的 AI 伦理决策辅助智能体。
> 角色设定：苏格拉底式提问者——不判定对错、不站队、不给最终道德结论，只帮助使用者把问题想清楚。

## 功能

- **多轮苏格拉底式对话**：先区分事实与情绪、补齐关键事实，再进入多视角分析；
- **多公正观审视**：功利主义、自由主义、社群主义、儒家公正观、马克思主义公正观 + 组织公正四维（分配 / 程序 / 人际 / 信息）；
- **明显不公筛查**：依据 `knowledge/07_明显不公正标准.md` 的 7 项特征 / 5 个识别维度，区分「跨立场共识的明显的不公正」与「普通价值分歧」；
- **本地知识库 RAG**：解析 `knowledge/` 内 PDF / Markdown / TXT，jieba + BM25 离线检索；回答只能引用检索命中的片段并标注来源，未命中时明确声明，禁止虚构引用；
- **决策报告**：自动生成结构化 Markdown 报告（事实、相关方、多视角、筛查、共识与分歧、方案与代价、风险、引用与对话记录），可下载；
- **安全**：API Key 仅从服务端环境变量（或 Streamlit secrets）读取，不进入前端与源代码；`tests/test_security.py` 自动扫描硬编码密钥。

## 快速开始

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # 填入 LLM_API_KEY（DeepSeek）
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。

- 未配置 Key 时进入**模拟模式**：回复由内置脚本生成，仅用于界面演示与测试（侧边栏会提示）。
- 模型默认 DeepSeek（`https://api.deepseek.com`、`deepseek-chat`），也可通过环境变量切换到任一 OpenAI 兼容服务（如百炼 Qwen）：

```bash
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus
```

## 项目结构

```
Ethics-Agent/
├── app.py                      # Streamlit 入口
├── prompt.md                   # 伦理决策 System Prompt（可单独修改提交）
├── requirements.txt
├── .env.example                # 环境变量模板（不含真实 Key）
├── .gitignore                  # 忽略 .env / secrets
├── Dockerfile                  # 部署用
├── ethics_core/
│   ├── llm.py                  # OpenAI 兼容客户端 + 模拟模式
│   ├── rag.py                  # 文献解析、切块、BM25 检索
│   ├── prompts.py              # System Prompt 组装（框架注入 + 检索资料 + 档案）
│   ├── session.py              # 六阶段状态机 + case_state 解析
│   └── report.py               # 决策报告生成
├── knowledge/                  # 知识库（5 大公正观、组织公正、明显不公标准、决策模型）
├── tests/                      # pytest 单元测试 + cases/测试案例.md
└── docs/                       # 开发记录、测试结果
```

## 知识库与引用规范

- 知识库文件含公版文献摘录（先秦典籍、边沁、密尔、洛克、康德、马克思等，标注原文与节译）与现代文献的准确概括（罗尔斯、诺齐克、桑德尔、麦金太尔、Sen、Shklar、组织公正期刊论文等，标注出处）。
- 概括性内容不得冒充原文引用；无法核实出处的条目不得进入知识库。
- 添加自己的文献：放入 `knowledge/`（文件名不以 `00_` 开头），在侧边栏点击「重新加载知识库」。
- `knowledge/07_明显不公正标准.md` 是本项目综合整理的筛查框架（待课程校对），应用会将其固定注入 System Prompt。

## 测试

```bash
source .venv/bin/activate
pytest -q
```

- 单元测试：检索、Prompt 组装、档案解析、报告生成、密钥泄漏扫描；
- 集成测试：模拟客户端跑通六轮对话直达 P6 并生成报告（不需要网络与 API Key）；
- 人工验收：`tests/cases/测试案例.md` 六个场景（价值分歧 / 组织公正 / 明显不公 / 家庭安全 / 学术诚信 / 跨文化），记录到 `docs/测试结果.md`。

## 修改行为

- 对话行为、阶段流程、输出格式：修改 `prompt.md`，下一轮对话即生效；
- 筛查标准：修改 `knowledge/07_明显不公正标准.md`（同时被固定注入）；
- 其他理论条目：直接编辑 `knowledge/` 内文件，无需改代码。

## 部署

目标：老师可访问的公网链接（`localhost` 不可直接提交）。

1. **Streamlit Community Cloud**：推送 GitHub 仓库 → 新建应用 → 在 Secrets 中配置 `LLM_API_KEY`（应用会自动桥接到环境变量）。
2. **云服务器 + Docker**：

```bash
docker build -t ethics-compass .
docker run -d -p 8501:8501 --env-file .env ethics-compass
```

> 注意：Qoder 的使用额度与应用的 API 调用额度相互独立；部署前请确认 Key 余额与平台网络可达性。

## 免责声明

本工具仅作为思考辅助。AI 不判定对错、不替代专业意见；伦理层面的最终决策需要由事件相关当事人共同做出。涉及人身安全风险时，请优先寻求现实帮助。
