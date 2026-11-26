# Agentic RAG 电商智能客服

面向商品咨询、参数对比及售后政策问答的 AI 应用项目。结合 RAG 文档检索与 LangGraph 工具调用，展示从资料入库到流式回答、引用溯源和执行追踪的完整链路。

## 功能与技术栈

- **任务编排**：LangGraph 条件路由、RAG 快速路径与 Agent 工具循环；包含知识检索、商品参数、商品对比、演示订单、售后政策及转人工等工具。
- **文档处理**：PDF、Word、Markdown、TXT、CSV、Excel 解析，按商品行、FAQ 问答对及文案标题分块。
- **检索**：BM25、BGE Embedding、Chroma、RRF 融合、BGE Reranker；提供 BM25 离线模式。
- **交互与观测**：Vue 3、SSE 流式输出、来源引用、执行轨迹和管理端统计。
- **后端**：Python、FastAPI、LangChain、SQLAlchemy；完整配置使用 MySQL，离线验证使用 SQLite。

## 项目来源与实践范围

项目基于 [JaJum/agentic-rag-ecommerce](https://github.com/JaJum/agentic-rag-ecommerce) 整理，保留其 MIT 许可证与上游源码。`source/` 包含原项目，`tools/` 与 `evaluation/` 提供本地运行和检索基线入口。上游已有功能不表示全部为个人原创。

本地已有验证记录：3 份演示资料、164 个文本块、12 条 FAQ 的 BM25 入门基线；Mock 模式下验证问答接口与 SSE 事件。小规模检索结果不代表真实模型回答准确率。

## 目录

```text
source/backend/      FastAPI 后端、RAG 与 Agent 实现及测试
source/frontend/     Vue 3 前端
source/sample_data/  演示商品与 FAQ
tools/               本地运行、接口验证与基线评测工具
evaluation/          本地 FAQ 评测用例
reports/             BM25 基线结果
```

## 快速开始 运行离线问答

在仓库根目录执行（Python 3.12 或兼容环境）：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r source/backend/requirements.txt
.\.venv\Scripts\python.exe tools/qa.py --mode mock
```

离线模式不需要模型 API Key、MySQL 或本地 BGE 模型；自动初始化独立 SQLite 数据与演示资料。服务默认位于 `http://127.0.0.1:8000`。Mock 输出用于流程验证。

前端另开终端：

```powershell
cd source/frontend
npm ci
npm run dev
```

完整 Agent 和真实模型配置见 [上游运行说明](source/README.md)。先复制 `source/.env.example` 为 `source/.env`，自行设置模型接口、数据库和随机 JWT 密钥。真实模型调用可能产生所选供应商费用。不要提交 `.env`。

## 评测与测试

```powershell
.\.venv\Scripts\python.exe tools/eval_bm25.py
.\tools\run.ps1 -Mode test
```

FAQ 用例与演示语料高度相关，仅用于检索入门验证。工具调用任务完成率、答案事实正确性和端到端时延需要另行测试。基线文件见 [reports/bm25-baseline.json](reports/bm25-baseline.json)。

## 分享与部署说明

本仓库提供源码与运行说明；GitHub 仓库链接可用于简历分享。它不等同于已上线的聊天服务，FastAPI、数据库和模型接口需要独立运行环境。

## 许可证

上游代码遵循 MIT，原版权声明见 [LICENSE](LICENSE)。
