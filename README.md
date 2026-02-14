# Deep Research Academic Assistant (MVP)

面向个人开发者的低成本深度学术助手工程实现。

## 项目目标

- 构建一个可运行的网页应用（前端 + 后端）
- 聚焦高端信息技术（雷达/通信/导航/芯片）学术检索
- 优先控制 Token 与 API 成本，支持“无 LLM 退化模式”

## 目录结构

```text
code/
├── backend/                  # FastAPI 后端
│   ├── app/
│   ├── tests/
│   ├── requirements.txt
│   ├── run.sh
│   └── .env.example
├── frontend/                 # 纯静态前端（零构建）
│   ├── index.html
│   ├── styles.css
│   └── app.js
└── docs/
    ├── development-plan.md   # 分阶段开发计划
    ├── review-log.md         # 每阶段审查记录
    ├── api-contract.md       # 接口契约
    ├── cost-control.md       # 成本控制设计
    └── run-and-verify.md     # 启动与验证说明
```

## 核心特性（MVP）

- 多模式搜索：极速 / 深入 / 全面
- 学术源接入：ArXiv（开放 API）
- 查询增强：同义词扩展、领域识别、参数解析
- 结果结构化：摘要、关键点、大纲、思维导图、来源列表
- 文件分析：TXT/MD/PDF/CSV/Excel/Word（依赖可选）
- 成本控制：缓存、模式预算、异常降级

## 快速启动

### 1) 后端

```bash
cd backend
./run.sh
```

### 2) 前端

```bash
cd ../frontend
python -m http.server 5173
```

前端默认请求 `http://127.0.0.1:8000`。

## 开发流程与审查

你要求的“每个主要步骤后进行代码审查”，已记录在：

- `docs/review-log.md`

详细分阶段计划见：

- `docs/development-plan.md`
