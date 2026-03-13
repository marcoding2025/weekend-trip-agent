# 团建助手 Web Demo

团建助手Web版本，提供图形化界面展示团建推荐系统，采用React + Flask架构。

## 功能特点

- **图形化团建需求输入**：结构化表单，方便用户输入需求
- **实时方案生成**：流式输出团建方案，实时展示思考过程
- **工具执行可视化**：展示工具调用链和执行结果
- **GitHub风格界面**：采用GitHub设计语言，支持深色/浅色主题
- **百度地图集成**：展示团建地点和路线规划

## 目录结构

```
web_demo/
├── frontend/       # 前端React应用
├── backend/        # 后端Flask应用
└── README.md       # 说明文档
```

## 安装和使用

### 前端

```bash
# 进入前端目录
cd frontend

# 安装依赖
npm install

# 开发模式运行
npm run dev

# 打包构建
npm run build
```

### 后端

```bash
# 进入后端目录
cd backend

# 安装依赖
pip install -r requirements.txt

# 运行开发服务器
python app.py
```

## 技术栈

### 前端

- **React 18**
- **Primer React** (GitHub设计风格组件库)
- **Tailwind CSS**
- **Framer Motion** (动画效果)
- **Socket.IO Client** (WebSocket通信)
- **Axios** (HTTP请求)

### 后端

- **Flask**
- **Flask-SocketIO**
- **Flask-CORS**
- **ReactAgent** (CLI版本团建助手的核心组件)

## 开发说明

### 前端开发
- 组件位于 `frontend/src/components/` 目录
- API服务封装在 `frontend/src/utils/apiService.js`
- 上下文状态管理在 `frontend/src/context/` 目录

### 后端开发
- 主应用入口为 `backend/app.py`
- ReactAgent封装在 `backend/agent_wrapper.py`
- WebSocket处理在 `backend/socket_server.py`

## 跨域和安全性

本应用为Demo演示，跨域问题通过CORS处理。在生产环境中，应当添加：

- 用户认证
- 速率限制
- CSRF保护
- 输入验证

## 贡献与开发

欢迎提交PR和Issue，共同改进项目功能和用户体验。 