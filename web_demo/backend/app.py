#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
团建助手Web API
提供RESTful API和WebSocket服务，封装ReactAgent
"""

# 在最开始就进行 monkey patch
import eventlet
eventlet.monkey_patch()

import os
import sys
import logging
import json
from pathlib import Path
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO
from dotenv import load_dotenv
import pprint
import argparse

# 添加项目根目录到系统路径
current_dir = Path(__file__).parent.parent.parent
sys.path.append(str(current_dir))

# 加载环境变量
load_dotenv(os.path.join(current_dir, '.env'))

# 配置日志 - 只在主模块配置一次
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 创建Flask应用
app = Flask(__name__)
CORS(app)  # 启用CORS
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet', async_handlers=True)  # 使用eventlet模式并启用异步处理

# 导入Agent包装层和Socket管理器
from web_demo.backend.agent_wrapper import AgentWrapper
from web_demo.backend.socket_server import SocketManager
from web_demo.backend.preference_manager import preference_manager

# 初始化Agent和SocketManager
agent = AgentWrapper()  # 移除 debug_mode 参数
socket_manager = SocketManager(socketio, agent)  # 传入已创建的agent实例

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({
        "status": "ok", 
        "message": "服务正常运行",
        "agent_ready": agent._agent is not None
    })

@app.route('/api/process', methods=['POST'])
def process_message():
    """处理用户输入接口(HTTP方式)"""
    data = request.json
    user_input = data.get('message', '')
    session_id = data.get('session_id', '')
    
    # 如果没有提供session_id则创建一个
    if not session_id:
        session_id = f"http_{os.urandom(8).hex()}"
    
    try:
        # 使用Agent处理用户输入
        result = agent.process_message(user_input, session_id)
        return jsonify({
            "status": "success",
            "response": result.get("response", ""),
            "session_id": result.get("session_id", session_id),
            "processing_time": result.get("processing_time", 0)
        })
    except Exception as e:
        logger.error(f"处理消息异常: {e}")
        return jsonify({
            "status": "error",
            "message": f"处理消息时出错: {str(e)}",
            "session_id": session_id
        }), 500

@app.route('/api/sessions', methods=['GET'])
def list_sessions():
    """获取当前活跃会话列表"""
    sessions = []
    for sid, session_data in socket_manager.sessions.items():
        sessions.append({
            "session_id": session_data.get("session_id"),
            "created_at": session_data.get("created_at"),
            "last_active": session_data.get("last_active"),
            "message_count": len(session_data.get("history", []))
        })
    
    return jsonify({
        "status": "success",
        "count": len(sessions),
        "sessions": sessions
    })

@app.route('/api/sessions/<session_id>/history', methods=['GET'])
def get_session_history(session_id):
    """获取指定会话的历史记录"""
    # 查找对应的会话
    for sid, session_data in socket_manager.sessions.items():
        if session_data.get("session_id") == session_id:
            return jsonify({
                "status": "success",
                "session_id": session_id,
                "history": session_data.get("history", [])
            })
    
    return jsonify({
        "status": "error",
        "message": f"未找到会话: {session_id}"
    }), 404

@app.route('/api/sessions/<session_id>/clear', methods=['POST'])
def clear_session_history(session_id):
    """清除指定会话的历史记录"""
    # 查找对应的会话
    for sid, session_data in socket_manager.sessions.items():
        if session_data.get("session_id") == session_id:
            session_data["history"] = []
            if agent:
                agent.clear_history(session_id)
            
            return jsonify({
                "status": "success",
                "message": f"已清除会话 {session_id} 的历史记录"
            })
    
    return jsonify({
        "status": "error",
        "message": f"未找到会话: {session_id}"
    }), 404

@app.route('/api/user-preferences', methods=['GET'])
def get_user_preferences():
    """获取用户偏好数据"""
    preferences_data = preference_manager.get_preferences()
    return jsonify(preferences_data)

@app.route('/api/user-preferences', methods=['POST'])
def save_user_preferences():
    """保存用户偏好数据"""
    data = request.json
    preferences_text = data.get('preferences', '')
    
    result = preference_manager.save_preferences(preferences_text)
    return jsonify(result)

@app.route('/api/config', methods=['GET'])
def get_config():
    """获取前端配置"""
    return jsonify({
        "skip_form": os.environ.get('SKIP_FORM', 'false').lower() == 'true'
    })

@socketio.on('connect')
def handle_connect():
    """WebSocket连接处理"""
    logger.info(f"客户端连接: {request.sid}")
    session_id = socket_manager.create_session(request.sid)
    socketio.emit('connection_established', {
        'message': '连接已建立',
        'session_id': session_id
    }, room=request.sid)

@socketio.on('disconnect')
def handle_disconnect():
    """WebSocket断开连接处理"""
    logger.info(f"客户端断开连接: {request.sid}")
    socket_manager.remove_session(request.sid)

@socketio.on('process_message')
def handle_process_message(data):
    """WebSocket消息处理"""
    user_input = data.get('message', '')
    
    # 使用省略号代替显示过长的消息
    if len(user_input) > 50:
        log_message = user_input[:47] + "..."
    else:
        log_message = user_input
        
    logger.info(f"收到WebSocket消息: {log_message}")
    
    # 使用SocketManager处理消息
    socket_manager.process_message(request.sid, user_input)

@socketio.on('clear_history')
def handle_clear_history():
    """清除历史记录"""
    logger.info(f"清除会话历史: {request.sid}")
    socket_manager.clear_session_history(request.sid)
    socketio.emit('history_cleared', {"message": "历史记录已清除"}, room=request.sid)

if __name__ == '__main__':
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="周末活动专家 Web 服务")
    parser.add_argument("--port", type=int, default=8000, help="服务端口号 (默认: 8000)")
    parser.add_argument("--debug", action="store_true", help="启用调试模式")
    parser.add_argument("--skip-form", action="store_true", help="跳过登陆表单页面")
    args = parser.parse_args()
    
    # 设置环境变量
    if args.skip_form:
        os.environ["SKIP_FORM"] = "true"
    
    # 使用命令行参数设置端口和调试模式
    port = args.port
    debug = args.debug
    
    logger.info(f"启动服务器 - 端口: {port}, 调试模式: {debug}")
    socketio.run(app, host='0.0.0.0', port=port, debug=debug) 