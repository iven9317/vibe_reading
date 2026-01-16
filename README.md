# 学习资料解析与学习成果生成工具

一个自动化的学习资料处理工具，支持多种格式的学习资料解析，自动生成结构化学习笔记和思维导图。

## 功能特性

### 已实现功能

- **多格式资料支持**
  - 视频：MP4、MOV、MKV、AVI、WebM
  - 音频：MP3、WAV、M4A
  - 文档：PDF、Word（DOC/DOCX）、TXT、Markdown
  - 在线：YouTube 链接（自动获取字幕）

- **智能内容处理**
  - 超长内容分块处理，支持电子书和长视频
  - 分层摘要策略（块级 → 章节级 → 全局）
  - 保留引用位置（页码/时间戳）

- **学习成果生成**
  - `summary.md`：结构化学习笔记，包含要点速览、框架模型、章节笔记、行动清单等
  - `mindmap.mmd`：Mermaid 格式思维导图

- **Web 界面**
  - 文件拖拽上传
  - 任务状态实时显示
  - 结果在线预览
  - 一键复制/下载

### MVP 限制

- 任务存储使用内存，重启后任务记录丢失
- 音视频转写使用 Whisper base 模型，长音频处理较慢
- 单文件上传，暂不支持批量处理
- YouTube 仅支持有字幕的视频

### 后续可增强方向

- 持久化存储（数据库/Redis）
- 分布式任务队列（Celery）
- 用户认证与多租户
- 批量文件处理
- 自定义输出模板
- 更多 AI 模型支持（Claude、Gemini 等）
- OCR 支持扫描版 PDF

## 快速开始

### 环境要求

- Python 3.10+
- FFmpeg（音视频处理需要）
- OpenAI API Key

### 方式一：一键启动（推荐）

```bash
# 克隆项目
git clone <repository-url>
cd vibe_reading

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入你的 OpenAI API Key

# 启动服务
./start.sh
```

### 方式二：Docker 启动

```bash
# 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入你的 OpenAI API Key

# 使用 Docker Compose 启动
docker-compose up --build -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 方式三：手动启动

```bash
# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r backend/requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件

# 启动服务
cd backend
PYTHONPATH=. uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后访问：http://localhost:8000

## 配置说明

主要配置项（在 `.env` 文件中设置）：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_KEY` | OpenAI API 密钥（必填） | - |
| `OPENAI_API_BASE` | API 基础地址 | https://api.openai.com/v1 |
| `OPENAI_MODEL` | 使用的模型 | gpt-4o-mini |
| `WHISPER_MODEL` | Whisper 模型大小 | base |
| `MAX_FILE_SIZE_MB` | 最大文件大小（MB） | 500 |
| `CHUNK_SIZE` | 文本块大小 | 4000 |
| `LLM_TIMEOUT` | LLM 调用超时（秒） | 120 |

## 项目结构

```
vibe_reading/
├── backend/                    # 后端代码
│   ├── app/
│   │   ├── main.py            # FastAPI 主入口
│   │   ├── config.py          # 配置管理
│   │   ├── models.py          # 数据模型
│   │   ├── task_store.py      # 任务存储
│   │   ├── task_processor.py  # 任务处理器
│   │   ├── parsers/           # 资料解析器
│   │   │   ├── pdf_parser.py      # PDF 解析
│   │   │   ├── document_parser.py # Word/TXT/MD 解析
│   │   │   ├── media_parser.py    # 音视频解析
│   │   │   └── youtube_parser.py  # YouTube 解析
│   │   ├── processors/        # 内容处理器
│   │   │   ├── chunker.py     # 内容分块
│   │   │   └── summarizer.py  # 分层摘要
│   │   ├── generators/        # 输出生成器
│   │   │   ├── summary_generator.py   # 学习笔记生成
│   │   │   └── mindmap_generator.py   # 思维导图生成
│   │   └── utils/
│   │       └── llm_client.py  # LLM 客户端
│   └── requirements.txt       # Python 依赖
├── frontend/                   # 前端代码
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── uploads/                    # 上传文件目录
├── outputs/                    # 输出文件目录
├── .env.example               # 环境变量示例
├── Dockerfile                 # Docker 镜像配置
├── docker-compose.yml         # Docker Compose 配置
├── start.sh                   # 一键启动脚本
└── README.md                  # 说明文档
```

## API 接口

### 健康检查
```
GET /api/health
```

### 上传文件
```
POST /api/tasks/upload
Content-Type: multipart/form-data

file: <文件>
```

### 提交 YouTube 链接
```
POST /api/tasks/youtube
Content-Type: multipart/form-data

youtube_url: <YouTube链接>
```

### 获取任务列表
```
GET /api/tasks
```

### 获取任务详情
```
GET /api/tasks/{task_id}
```

### 获取学习笔记内容
```
GET /api/tasks/{task_id}/summary
```

### 获取思维导图内容
```
GET /api/tasks/{task_id}/mindmap
```

### 下载学习笔记
```
GET /api/tasks/{task_id}/download/summary
```

### 下载思维导图
```
GET /api/tasks/{task_id}/download/mindmap
```

### 删除任务
```
DELETE /api/tasks/{task_id}
```

## 学习笔记输出格式

生成的 `summary.md` 包含以下结构：

1. **TL;DR｜要点速览** - 10-15 条核心要点
2. **核心框架与思维模型** - 重要方法论解析
3. **按章节/按主题学习笔记** - 分章节详细笔记
4. **常见误解与澄清** - 易错点说明
5. **自我检验问题** - 8-12 个理解检验问题
6. **可执行行动清单（Marketing Manager 视角）** - 实践行动建议

## 常见问题

### Q: 音视频处理很慢怎么办？
A: 可以在 `.env` 中将 `WHISPER_MODEL` 改为 `tiny` 加快速度（会牺牲一些准确性），或使用 GPU 加速。

### Q: YouTube 视频无法处理？
A: 确保视频有字幕（可以是自动生成的）。如果没有字幕，建议下载视频后上传处理。

### Q: PDF 解析不完整？
A: 如果是扫描版 PDF，当前版本可能无法完整提取文本。建议使用文本版 PDF 或 OCR 预处理。

### Q: OpenAI API 调用失败？
A: 检查 API Key 是否正确，网络是否可访问 OpenAI API。可以配置 `OPENAI_API_BASE` 使用代理。

## 技术栈

- **后端**：Python 3.11 + FastAPI
- **前端**：原生 HTML/CSS/JavaScript + Mermaid.js
- **AI**：OpenAI GPT-4o + Whisper
- **PDF 解析**：PyMuPDF
- **Word 解析**：python-docx
- **YouTube**：youtube-transcript-api
- **容器化**：Docker

## 许可证

MIT License
