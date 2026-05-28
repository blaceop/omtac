# 启动前端和后端服务

本文档说明如何在本地启动 Omniflow Mini Agent Workflow Builder 的后端服务和前端服务。

## 1. 启动后端服务

后端使用 FastAPI，默认端口是 `8000`。

### 首次启动

在项目根目录执行：

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export OMNIFLOW_LLM_PROVIDER=dashscope
export DASHSCOPE_API_KEY=your_dashscope_api_key
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

启动成功后，可以访问：

```text
http://127.0.0.1:8000/api/health
```

如果返回以下内容，说明后端服务正常：

```json
{"ok": true}
```

### 后续启动

如果已经安装过依赖，后续只需要：

```bash
cd backend
source .venv/bin/activate
export OMNIFLOW_LLM_PROVIDER=dashscope
export DASHSCOPE_API_KEY=your_dashscope_api_key
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

也可以切换回 Anthropic：

```bash
cd backend
source .venv/bin/activate
export OMNIFLOW_LLM_PROVIDER=anthropic
export ANTHROPIC_API_KEY=your_anthropic_api_key
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 停止后端服务

如果后端是在前台运行的，在后端终端里按：

```text
Ctrl + C
```

如果后端是在后台运行，或者忘记了在哪个终端启动，可以按端口查找并停止：

```bash
lsof -i :8000
kill <PID>
```

如果你使用的是 `8010` 等其他端口，把命令里的 `8000` 换成对应端口。

## 2. 后端离线 Mock 模式

如果只是想本地验证流程，不想真实调用百炼或 Anthropic API，可以开启 mock 模式：

```bash
cd backend
source .venv/bin/activate
OMNIFLOW_MOCK_LLM=1 uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

mock 模式下：

- 不需要 `DASHSCOPE_API_KEY` 或 `ANTHROPIC_API_KEY`
- 工作流执行不会发起真实 LLM 请求
- 适合本地冒烟测试和 UI 调试

正式演示或提交前，建议关闭 `OMNIFLOW_MOCK_LLM`，使用真实 LLM API 调用。

### 百炼 / DashScope 可选配置

默认百炼模型是 `qwen-plus`。如需修改：

```bash
export OMNIFLOW_DASHSCOPE_MODEL=qwen-plus
export DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
```

如果 API key 曾经出现在聊天记录、日志或截图中，请先在阿里云控制台轮换或撤销旧 key，再用于正式演示。

## 3. 启动前端服务

前端使用 Vite + React，默认端口是 `5173`。

### 首次启动

打开一个新的终端窗口，在项目根目录执行：

```bash
cd frontend
npm install
npm run dev
```

启动成功后，访问：

```text
http://localhost:5173
```

### 后续启动

如果已经安装过依赖，后续只需要：

```bash
cd frontend
npm run dev
```

### 停止前端服务

如果前端是在前台运行的，在前端终端里按：

```text
Ctrl + C
```

如果前端是在后台运行，或者忘记了在哪个终端启动，可以按端口查找并停止：

```bash
lsof -i :5173
kill <PID>
```

如果你使用的是 `5174` 等其他端口，把命令里的 `5173` 换成对应端口。

## 4. 前端连接非默认后端端口

默认情况下，前端会连接：

```text
http://localhost:8000/api
```

如果后端改用了其他端口，例如 `8010`，启动前端时需要设置 `VITE_API_BASE`：

```bash
cd frontend
VITE_API_BASE=http://localhost:8010/api npm run dev
```

如果想修改新建 step 的默认 provider/model，可以设置：

```bash
cd frontend
VITE_DEFAULT_LLM_PROVIDER=dashscope VITE_DEFAULT_LLM_MODEL=qwen-plus npm run dev
```

## 5. 推荐的本地开发启动顺序

建议开两个终端窗口。

### 终端 1：后端

百炼 / DashScope 模式：

```bash
cd backend
source .venv/bin/activate
export OMNIFLOW_LLM_PROVIDER=dashscope
export DASHSCOPE_API_KEY=your_dashscope_api_key
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Anthropic 模式：

```bash
cd backend
source .venv/bin/activate
export OMNIFLOW_LLM_PROVIDER=anthropic
export ANTHROPIC_API_KEY=your_anthropic_api_key
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

本地 mock 模式：

```bash
cd backend
source .venv/bin/activate
OMNIFLOW_MOCK_LLM=1 uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 终端 2：前端

```bash
cd frontend
npm run dev
```

然后打开：

```text
http://localhost:5173
```

### 停止本地开发服务

分别在两个终端中按 `Ctrl + C`：

- 后端终端：停止 FastAPI / Uvicorn
- 前端终端：停止 Vite dev server

如果终端已经关闭，可以按端口停止：

```bash
lsof -i :8000
kill <BACKEND_PID>

lsof -i :5173
kill <FRONTEND_PID>
```

## 6. 常见问题

### 端口 8000 被占用

换一个后端端口，例如 `8010`：

```bash
cd backend
source .venv/bin/activate
OMNIFLOW_MOCK_LLM=1 uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

同时前端也要指定新的 API 地址：

```bash
cd frontend
VITE_API_BASE=http://localhost:8010/api npm run dev
```

### 端口 5173 被占用

指定前端端口，例如 `5174`：

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5174
```

访问：

```text
http://127.0.0.1:5174
```

### Python 依赖安装失败

推荐使用 Python 3.13。如果系统默认 `python3` 是较新的版本导致依赖安装失败，可以明确使用：

```bash
python3.13 -m venv .venv
```

### 前端请求后端失败

检查三件事：

1. 后端是否已经启动。
2. 前端的 `VITE_API_BASE` 是否指向正确后端地址。
3. 浏览器控制台是否有 CORS 或网络错误。
