#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
WebSocket服务器模块
提供独立的WebSocket服务
"""

import os
import sys
import logging
from pathlib import Path
import uuid
import threading
import json
import time
from datetime import datetime
from typing import Dict, Any, List

# 添加项目根目录到系统路径
current_dir = Path(__file__).parent.parent.parent
sys.path.append(str(current_dir))

# 导入Agent包装层 - 不再在这里配置日志
from web_demo.backend.agent_wrapper import AgentWrapper

# 获取logger实例但不配置
logger = logging.getLogger(__name__)

class SocketManager:
    """Socket连接管理器"""
    
    def __init__(self, socketio, agent=None):
        """
        初始化Socket管理器
        
        参数:
            socketio: SocketIO实例
            agent: 已初始化的AgentWrapper实例，如果为None则会创建新实例
        """
        self.socketio = socketio
        self.sessions = {}  # 存储会话信息
        self._lock = threading.Lock()  # 线程锁
        self.agent = agent  # 使用传入的Agent实例
        
        # 日志记录
        logger.info("SocketManager初始化")
        
        # 只有当没有传入agent实例时才初始化
        if self.agent is None:
            self.init_agent()
        else:
            # 设置工具使用回调
            def tool_callback(tool_name, tool_input, tool_output, duration):
                # 格式化工具输入，避免过长显示
                if isinstance(tool_input, str) and len(tool_input) > 30:
                    tool_input_str = tool_input[:27] + "..."
                elif isinstance(tool_input, dict):
                    tool_input_str = str({k: v[:27] + "..." if isinstance(v, str) and len(v) > 30 else v 
                                        for k, v in list(tool_input.items())[:3]})
                    if len(tool_input) > 3:
                        tool_input_str = tool_input_str[:-1] + ", ...}"
                else:
                    tool_input_str = str(tool_input)
                
                logger.info(f"工具使用: {tool_name}, 输入: {tool_input_str}, 耗时: {duration:.2f}ms")
            
            self.agent.set_tool_callback(tool_callback)
    
    def init_agent(self, max_iterations=20, debug_mode=False):
        """初始化Agent"""
        try:
            self.agent = AgentWrapper(max_iterations=max_iterations, debug_mode=debug_mode)
            
            # 设置工具使用回调
            def tool_callback(tool_name, tool_input, tool_output, duration):
                # 格式化工具输入，避免过长显示
                if isinstance(tool_input, str) and len(tool_input) > 30:
                    tool_input_str = tool_input[:27] + "..."
                elif isinstance(tool_input, dict):
                    tool_input_str = str({k: v[:27] + "..." if isinstance(v, str) and len(v) > 30 else v 
                                        for k, v in list(tool_input.items())[:3]})
                    if len(tool_input) > 3:
                        tool_input_str = tool_input_str[:-1] + ", ...}"
                else:
                    tool_input_str = str(tool_input)
                
                logger.info(f"工具使用: {tool_name}, 输入: {tool_input_str}, 耗时: {duration:.2f}ms")
            
            self.agent.set_tool_callback(tool_callback)
            logger.info("Agent已初始化")
            return True
        except Exception as e:
            logger.error(f"Agent初始化失败: {e}")
            return False
    
    def create_session(self, sid: str) -> str:
        """
        创建新会话
        
        参数:
            sid: Socket连接ID
            
        返回:
            会话ID
        """
        with self._lock:
            session_id = str(uuid.uuid4())
            current_time = datetime.now().isoformat()
            self.sessions[sid] = {
                "session_id": session_id,
                "created_at": current_time,
                "last_active": current_time,
                "history": []
            }
            logger.info(f"创建会话: {session_id} for socket {sid}")
            return session_id
    
    def get_session(self, sid: str) -> Dict[str, Any]:
        """
        获取会话信息
        
        参数:
            sid: Socket连接ID
            
        返回:
            会话信息字典
        """
        with self._lock:
            if sid not in self.sessions:
                self.create_session(sid)
            return self.sessions[sid]
    
    def remove_session(self, sid: str):
        """
        移除会话
        
        参数:
            sid: Socket连接ID
        """
        with self._lock:
            if sid in self.sessions:
                session_id = self.sessions[sid].get("session_id")
                del self.sessions[sid]
                logger.info(f"移除会话: {session_id} for socket {sid}")
    
    def process_message(self, sid: str, message: str):
        """
        处理用户消息
        
        参数:
            sid: Socket连接ID
            message: 用户消息
        """
        session = self.get_session(sid)
        session_id = session["session_id"]
        
        # 更新会话最后活动时间
        session["last_active"] = datetime.now().isoformat()
        
        # 存储消息到历史
        session["history"].append({
            "role": "user",
            "content": message,
            "timestamp": datetime.now().isoformat()
        })
        
        # 发送正在思考的通知
        try:
            self.socketio.emit('agent_thinking', {'text': '正在思考...'}, room=sid)
        except Exception as e:
            logger.error(f"发送思考通知失败: {e}")
            return
        
        # 使用省略号代替显示过长的消息
        if len(message) > 50:
            log_message = message[:47] + "..."
        else:
            log_message = message
        
        logger.info(f"收到WebSocket消息: {log_message}")
        
        if not self.agent:
            logger.error("Agent未初始化，尝试重新初始化")
            if not self.init_agent():
                error_msg = "系统初始化失败，请联系管理员"
                try:
                    self.socketio.emit('agent_response', {
                        'text': error_msg, 
                        'finished': True,
                        'error': True
                    }, room=sid)
                except Exception as e:
                    logger.error(f"发送错误消息失败: {e}")
                return
        
        # 处理消息并通过Socket发送流式响应
        def stream_callback(message, finished):
            try:
                # 检查会话是否仍然存在
                if sid not in self.sessions:
                    logger.warning(f"会话 {sid} 已不存在，停止发送响应")
                    return False  # 返回False表示停止继续处理
                
                # 发送响应
                self.socketio.emit('agent_response', {
                    'message': message,  # 完整的消息对象，包含类型和内容
                    'finished': finished
                }, room=sid)
                return True  # 返回True表示继续处理
            except Exception as e:
                logger.error(f"发送响应失败: {e}")
                return False  # 发送失败时停止继续处理
        
        try:
            # 使用AgentWrapper处理消息
            self.agent.process_message_stream(message, session_id, stream_callback)
        except Exception as e:
            logger.error(f"处理消息异常: {e}")
            try:
                self.socketio.emit('agent_response', {
                    'message': {
                        'type': 'error',
                        'content': f"处理您的请求时出现错误: {str(e)}"
                    },
                    'finished': True
                }, room=sid)
            except Exception as emit_error:
                logger.error(f"发送错误响应失败: {emit_error}")
    
    def get_session_history(self, sid: str) -> List[Dict[str, Any]]:
        """获取会话历史"""
        session = self.get_session(sid)
        return session.get("history", [])
    
    def clear_session_history(self, sid: str):
        """清除会话历史"""
        session = self.get_session(sid)
        session["history"] = []
        
        # 同时清除Agent的历史
        if self.agent:
            self.agent.clear_history(session.get("session_id"))
        
        logger.info(f"已清除会话 {session.get('session_id')} 的历史记录")
        return True 