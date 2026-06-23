# Qlearner

基于课程资料的 AI 学习助手。用户可以上传课程 PDF 课件，系统会抽取文本、切分知识片段、写入 PostgreSQL + PGVector 知识库；提问时先检索最相关的课件内容，再调用 DeepSeek API 生成带引用来源的回答。

![FastAPI](https://img.shields.io/badge/FastAPI-0.116-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-3-42B883?style=for-the-badge&logo=vuedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-7-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![PGVector](https://img.shields.io/badge/PGVector-Enabled-7C3AED?style=for-the-badge)
![DeepSeek](https://img.shields.io/badge/DeepSeek-Chat_API-111827?style=for-the-badge)
![Ollama](https://img.shields.io/badge/Ollama-Embedding-0F172A?style=for-the-badge)

## 功能展示

| 模块 | 功能 |
| --- | --- |
| 用户系统 | 注册、登录、JWT 鉴权、受保护路由 |
| 课程资料 | 创建课程、上传 PDF、查看处理状态、删除资料 |
| 资料问答 | 选择课程后基于课件问答，回答下方展示文件名、页码和片段摘要 |
| AI 对话 | 支持不同学习模式，使用 DeepSeek Chat Completions 生成回答 |
| 错题本 | 记录错题、查看错题、配合复习流程使用 |
| AI 出题 | 根据主题生成练习题，提交答案后得到判题和解析 |
| 复习中心 | 今日复习、复习任务、学习记录回顾 |
| 学习历史 | 汇总历史问答、错题和复习行为 |
| 思维导图 | 将学习内容转换成结构化知识导图 |
| 前端 UI | 粉色玻璃拟态风格，统一字体系统、字号层级、按钮和阅读排版 |

## 页面功能说明

### 资料问答

资料问答是当前项目的核心功能。先在“课程资料”页创建课程并上传 PDF，等待资料状态变为可用后，在“资料问答”页选择课程并开启“基于课程资料回答”。系统会先检索课程知识库，再让 DeepSeek 基于检索片段生成回答，回答下方会展示引用来源。

### 课程资料

课程资料页支持创建课程、上传 PDF、查看处理状态和删除资料。PDF 处理流程包括文本抽取、内容分块、Ollama embedding 生成和 PGVector 写入。扫描版 PDF 暂不做 OCR，如果没有可复制文本，会提示未提取到可用内容。

### 错题本

错题页支持手动录入错题，系统会保存题目、学科、可选图片地址，并调用 AI 生成错题分析。错题可以按学科、关键词和掌握度筛选；调整掌握度后，系统会重新计算下一次复习日期。

### AI 出题

AI 出题页可以根据学科和知识点生成练习题。提交答案后系统会计算得分和正确率，答错的题目会自动沉淀到错题本，方便后续复习。

### 复习中心

复习中心根据错题、问答和做题记录生成今日复习建议，包括今日任务、到期复习、薄弱学科和接下来几天的复习路线。完成复习后会提升掌握度，并安排下一次复习。

### 学习历史

历史页按业务时区 `APP_TIMEZONE` 汇总最近 7 / 14 / 30 天学习行为，展示问答、错题、复习次数以及每天的学习条目。默认时区为 `Asia/Shanghai`，避免凌晨学习记录被归到 UTC 前一天。

### 思维导图

思维导图页可以把学习内容转换为结构化树形内容，适合把问答结论、错题分析或主题知识整理成复习提纲。

典型使用流程：

```text
注册/登录
  -> 创建课程
  -> 上传 PDF 课件
  -> 系统抽取文本并生成 embedding
  -> 在资料问答页选择课程
  -> 提问
  -> 检索 PGVector 知识片段
  -> DeepSeek 基于课件上下文生成回答
  -> 展示答案和引用来源
```

## 技术架构

```mermaid
flowchart LR
    A[Vue3 + Vite 前端] --> B[FastAPI 后端]
    B --> C[PostgreSQL + PGVector]
    B --> D[Ollama Embedding]
    B --> E[DeepSeek Chat API]
    F[PDF 课件] --> B
    B --> G[答案 + 引用来源]
```

核心技术栈：

- 前端：Vue 3、Vue Router、Vite、原生 CSS 变量主题系统
- 后端：FastAPI、SQLAlchemy、Alembic、JWT
- 数据库：PostgreSQL 16、PGVector
- PDF 解析：PyMuPDF
- Embedding：Ollama `nomic-embed-text`
- 生成模型：DeepSeek OpenAI-compatible Chat Completions
- 本地部署：Docker Compose 启动 PGVector 数据库

后端处理链路：

1. 上传 PDF 到 `backend/uploads/`
2. 使用 PyMuPDF 抽取页面文本
3. 按长度切分为知识片段
4. 调用本地 Ollama `nomic-embed-text` 生成向量
5. 将课程、文档、分块、向量写入 PostgreSQL + PGVector
6. 用户提问时在当前用户、当前课程范围内做向量检索
7. 将检索片段作为上下文传给 DeepSeek `/chat/completions`
8. 返回回答和引用来源

## 项目结构

```text
Qlearner/
├─ backend/
│  ├─ app/
│  │  ├─ routers/          # FastAPI 路由
│  │  ├─ services/         # AI、知识库、模式等服务
│  │  ├─ config.py         # 环境变量配置
│  │  ├─ database.py       # SQLAlchemy 数据库连接
│  │  └─ models.py         # 数据模型
│  ├─ alembic/             # 数据库迁移
│  ├─ tests/               # 后端测试
│  ├─ .env.example         # 环境变量示例
│  ├─ requirements.txt
│  └─ run.py
├─ frontend/
│  ├─ src/
│  │  ├─ pages/            # 页面组件
│  │  ├─ api.js            # 前端请求封装
│  │  ├─ router.js
│  │  └─ main.js
│  ├─ styles.css
│  ├─ package.json
│  └─ vite.config.js
├─ docker-compose.yml      # PostgreSQL + PGVector
└─ README.md
```

## 环境要求

- Python 3.10 或更高版本
- Node.js 18 或更高版本
- npm 9 或更高版本
- Docker Desktop，建议启用 WSL 2 后端
- Ollama
- DeepSeek API Key

建议开发环境：

- Windows 10/11 + Docker Desktop + WSL 2
- Conda 或 Python venv 管理后端依赖
- PowerShell 或 CMD 均可，README 中会分别标注部分命令差异

## 快速启动

以下命令以 Windows 本地开发为主，默认项目目录为 `D:\ws\qq\Qlearner`。

### 1. 启动 PostgreSQL + PGVector

在项目根目录执行：

```powershell
docker compose up -d postgres
docker compose ps
```

验证数据库：

```powershell
docker exec -it qlearner-postgres psql -U qlearner -d qlearner -c "SELECT version();"
```

默认连接信息：

```text
host: 127.0.0.1
port: 5432
database: qlearner
user: qlearner
password: qlearner
```

### 2. 准备 Ollama Embedding 模型

安装 Ollama 后执行：

```powershell
ollama pull nomic-embed-text
ollama list
```

如果你在 CMD 中测试 embedding 接口，使用这一行：

```cmd
curl http://127.0.0.1:11434/api/embeddings -H "Content-Type: application/json" -d "{\"model\":\"nomic-embed-text\",\"prompt\":\"进程调度是什么\"}"
```

如果你在 PowerShell 中测试，可以使用：

```powershell
$body = @{ model = "nomic-embed-text"; prompt = "进程调度是什么" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/embeddings" -Method Post -Body $body -ContentType "application/json"
```

### 3. 配置并启动后端

进入后端目录：

```powershell
cd D:\ws\qq\Qlearner\backend
```

如果使用 conda，且命令行已经显示类似 `(qq) D:\ws\qq\Qlearner\backend>`，说明环境已经激活，可以直接安装依赖：

```powershell
python -m pip install -r requirements.txt
```

如果不使用 conda，可以创建虚拟环境：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

复制环境变量文件：

```powershell
Copy-Item .env.example .env
```

如果你使用 CMD：

```cmd
copy .env.example .env
```

编辑 `backend/.env`，至少填写：

```env
DEEPSEEK_API_KEY=your_deepseek_api_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
DATABASE_URL=postgresql+psycopg://qlearner:qlearner@127.0.0.1:5432/qlearner
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_EMBED_MODEL=nomic-embed-text
EMBEDDING_DIMENSIONS=768
JWT_SECRET_KEY=replace_with_a_long_random_secret
APP_TIMEZONE=Asia/Shanghai
```

执行数据库迁移：

```powershell
python -m alembic upgrade head
```

启动后端：

```powershell
python run.py
```

后端默认地址：

```text
http://127.0.0.1:8001
```

健康检查：

```text
http://127.0.0.1:8001/api/health
```

### 4. 启动前端

打开新的终端窗口：

```powershell
cd D:\ws\qq\Qlearner\frontend
npm.cmd install
npm.cmd run dev
```

前端默认地址：

```text
http://127.0.0.1:5173
```

Vite 已配置 `/api` 代理到 `http://127.0.0.1:8001`，本地开发时不需要手动修改接口地址。

## 常用命令

后端检查：

```powershell
cd D:\ws\qq\Qlearner\backend
python -m compileall app
python -m unittest discover tests
```

前端构建：

```powershell
cd D:\ws\qq\Qlearner\frontend
npm.cmd run build
```

预览前端构建产物：

```powershell
npm.cmd run preview
```

检查当前数据库迁移版本：

```powershell
cd D:\ws\qq\Qlearner\backend
python -m alembic current
python -m alembic heads
```

停止数据库容器：

```powershell
docker compose down
```

如果需要连同数据库数据一起删除：

```powershell
docker compose down -v
```

## 主要接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/health` | 服务健康检查 |
| `POST` | `/api/auth/register` | 注册 |
| `POST` | `/api/auth/login` | 登录 |
| `GET` | `/api/courses` | 获取课程列表 |
| `POST` | `/api/courses` | 创建课程 |
| `POST` | `/api/documents/upload` | 上传 PDF 资料 |
| `GET` | `/api/documents?course_id=...` | 获取课程资料列表 |
| `GET` | `/api/documents/{id}/status` | 获取资料处理状态 |
| `DELETE` | `/api/documents/{id}` | 删除资料 |
| `POST` | `/api/chat/stream` | 流式问答，支持 `course_id` 和 `use_knowledge` |
| `GET` | `/api/wrong-book` | 获取错题列表 |
| `POST` | `/api/wrong-book` | 新增错题并生成分析 |
| `GET` | `/api/review` | 获取复习中心数据 |
| `POST` | `/api/review/complete` | 完成复习任务 |
| `GET` | `/api/history/daily` | 获取按天聚合的学习历史 |
| `POST` | `/api/quiz/generate` | AI 生成练习题 |
| `POST` | `/api/quiz/submit` | 提交练习题答案 |

## 环境变量说明

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 空 | DeepSeek API Key，问答生成必填 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | DeepSeek OpenAI-compatible API 地址 |
| `DEEPSEEK_MODEL` | `deepseek-v4-flash` | 默认问答模型，可改为其他可用模型 |
| `JWT_SECRET_KEY` | 开发默认值 | JWT 签名密钥，部署时必须改成强随机字符串 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Token 有效期 |
| `DATABASE_URL` | SQLite fallback | 推荐使用 PostgreSQL + PGVector |
| `UPLOAD_DIR` | `./uploads` | PDF 上传目录 |
| `MAX_UPLOAD_MB` | `50` | 单个 PDF 最大体积 |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama 服务地址 |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Embedding 模型 |
| `EMBEDDING_DIMENSIONS` | `768` | 向量维度，需要与 embedding 模型一致 |
| `RETRIEVAL_TOP_K` | `6` | 每次问答检索的知识片段数量 |
| `APP_TIMEZONE` | `Asia/Shanghai` | 页面展示、历史归档、今日统计使用的业务时区 |

## 注意事项

- 扫描版 PDF 第一版不做 OCR。如果上传后提示未提取到可用文本，请换成可复制文本的 PDF。
- 使用资料问答时，必须先创建课程并上传已处理成功的 PDF。
- DeepSeek 只负责最终回答生成；embedding 当前由本地 Ollama 提供。
- 不要将真实的 `backend/.env`、DeepSeek API Key、`backend/uploads/`、`frontend/node_modules/`、`frontend/dist/` 提交到 GitHub。
- 如果 `conda activate qq` 报错，但命令行前面已经显示 `(qq)`，可以跳过激活步骤继续执行后续命令。
- 如果 `python -m alembic upgrade head` 报 `MissingSectionHeaderError`，请确认 `backend/alembic.ini` 第一行是 `[alembic]`，且文件没有 BOM 或乱码前缀。
- 如果学习历史在日期上出现偏差，请确认 `APP_TIMEZONE=Asia/Shanghai`，并重启后端。

## 当前实现状态

- 已完成：用户登录注册、资料上传、PDF-RAG 问答、DeepSeek 流式回答、错题本、AI 出题、复习中心、学习历史、思维导图、粉色玻璃拟态 UI。
- 已完成：PostgreSQL + PGVector Docker 本地化部署，Ollama embedding 接入，Alembic 数据库迁移。
- 待扩展：扫描版 PDF OCR、后台异步队列处理大文件、多用户管理后台、线上对象存储、生产环境部署脚本。
