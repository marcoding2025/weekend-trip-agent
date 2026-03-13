# 团建助手前端

基于React和shadcn/ui构建的现代化交互式团建助手前端界面。

## 特性

- 极简现代化聊天界面（类似最新版ChatGPT）
- 简洁有效的UI设计
  - 无头像和用户名标识
  - 右侧浅灰气泡显示用户消息
  - 纯文本形式显示AI回复
- 响应式设计
- 基于shadcn/ui组件库
- 深色/浅色模式自适应

## 安装步骤

1. 确保已安装Node.js (推荐v18+)

2. 安装依赖:

```bash
cd web_demo/frontend
npm install
```

3. 启动开发服务器:

```bash
npm run dev
```

服务器将在 http://localhost:3000 启动

## 开发指南

- `src/components/chat/` - 包含聊天相关组件
- `src/components/ui/` - 包含shadcn/ui基础组件
- `src/lib/` - 包含工具函数
- `/public` - 静态资源

## 连接后端

当前版本已配置代理到http://localhost:5000的后端。如需修改，请更新`vite.config.js`中的代理设置。

## 设计说明

该界面采用了极简主义设计理念，消除了不必要的视觉元素：
- 去除了头像和名称标识，使对话更加简洁
- 移除了头部导航栏，增加有效内容区域
- 用户消息采用右侧浅色气泡显示
- AI回复使用纯文本形式，不使用气泡，更加清爽

## 注意事项

这是一个演示项目，实际生产环境中应根据业务需求进行适当调整。

## 添加新功能

要添加新的shadcn/ui组件，可以参考官方文档: https://ui.shadcn.com/docs/components 