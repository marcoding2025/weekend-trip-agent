#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
ReactAgent包装层
提供对ReactAgent的封装，实现流式输出和状态管理
"""

import os
import sys
import logging
import time
from pathlib import Path
from typing import Callable, Dict, Any, Optional, List

# 添加项目根目录到系统路径
current_dir = Path(__file__).parent.parent.parent
sys.path.append(str(current_dir))

# 获取logger实例但不配置
logger = logging.getLogger(__name__)

# 导入ReactAgent和工具
from interactive_tb.react.react_agent import ReactAgent
from interactive_tb.tools.xhs_search import XHSSearchTool
from interactive_tb.tools.planning_doc_tool import PlanningDocTool
from interactive_tb.tools.plan_document import PlanDocumentTool
from interactive_tb.tools.weather import WeatherTool
from interactive_tb.tools.baidu_route import BaiduRouteTool
from interactive_tb.tools.baidu_poi import BaiduPOITool

class AgentWrapper:
    """ReactAgent包装类"""
    
    def __init__(self, max_iterations=20, debug_mode=False):
        """
        初始化AgentWrapper
        
        参数:
            max_iterations: 最大工具调用次数
            debug_mode: 是否开启调试模式
        """
        self.debug_mode = debug_mode
        self._agent = None  # 将在_init_agent中实例化
        self._tool_history = []
        self._current_session_id = None
        self._tool_callback = None
        
        # 日志记录
        logger.info("AgentWrapper初始化")
        
        # 初始化ReactAgent和工具
        self._init_agent(max_iterations, debug_mode)
        self._register_tools()
    
    def _init_agent(self, max_iterations, debug_mode):
        """初始化ReactAgent"""
        try:
            self._agent = ReactAgent(max_iterations=max_iterations, debug_mode=debug_mode)
            logger.info("ReactAgent初始化成功")
        except Exception as e:
            logger.error(f"ReactAgent初始化失败: {e}")
            self._agent = None
    
    def _register_tools(self):
        """注册工具"""
        if not self._agent:
            logger.error("ReactAgent未初始化，无法注册工具")
            return
        
        try:
            # 注册所有工具
            tools = [
                XHSSearchTool(),
                PlanningDocTool(),
                PlanDocumentTool(),
                WeatherTool(),
                BaiduRouteTool(),
                BaiduPOITool()
            ]
            
            for tool in tools:
                if self._agent.register_tool(tool):
                    logger.info(f"{tool.name}注册成功")
                else:
                    logger.error(f"{tool.name}注册失败")
                    
            logger.info("所有工具注册完成")
        except Exception as e:
            logger.error(f"工具注册失败: {e}")
    
    def set_tool_callback(self, callback: Callable[[str, Any, Any, float], None]):
        """
        设置工具使用回调函数
        
        参数:
            callback: 回调函数，参数为(工具名称，输入，输出，耗时)
        """
        self._tool_callback = callback
        
        # 监控ReactAgent的工具调用
        # 暂时我们不能直接在ReactAgent中添加回调，所以通过工具历史记录实现
    
    def _capture_tool_usage(self, tool_name, tool_input, tool_output, duration):
        """记录工具使用信息"""
        tool_info = {
            "type": tool_name,
            "name": tool_name,
            "description": f"使用{tool_name}工具",
            "input": tool_input,
            "output": tool_output,
            "duration": duration,
            "timestamp": time.time()
        }
        self._tool_history.append(tool_info)
        
        # 如果设置了回调，则调用回调
        if self._tool_callback:
            self._tool_callback(tool_name, tool_input, tool_output, duration)
            
        return tool_info
    
    def process_message(self, message: str, session_id: str) -> Dict[str, Any]:
        """
        处理用户消息（同步方式）
        
        参数:
            message: 用户输入的消息
            session_id: 会话ID
            
        返回:
            包含处理结果的字典
        """
        # 使用省略号代替显示过长的消息
        if len(message) > 50:
            log_message = message[:47] + "..."
        else:
            log_message = message
            
        logger.info(f"处理用户消息: {log_message}")
        self._current_session_id = session_id
        self._tool_history = []  # 清空工具历史
        
        if not self._agent:
            logger.warning("ReactAgent未初始化，返回错误信息")
            return {
                "success": False,
                "response": "系统未初始化，请稍后再试",
                "session_id": session_id
            }
        
        try:
            # 实际调用ReactAgent处理消息
            start_time = time.time()
            result = self._agent.process_user_message(message)
            end_time = time.time()
            processing_time = end_time - start_time
            
            logger.info(f"处理完成，耗时: {processing_time:.2f}秒")
            return {
                "success": True,
                "response": result,
                "processing_time": processing_time,
                "session_id": session_id,
                "tool_history": self._tool_history
            }
        except Exception as e:
            logger.error(f"消息处理异常: {e}")
            return {
                "success": False,
                "response": f"处理过程中发生错误: {str(e)}",
                "session_id": session_id
            }
    
    def process_message_stream(self, message: str, session_id: str, callback: Callable[[Dict[str, Any], bool], None]):
        """
        处理用户消息（流式输出）
        
        参数:
            message: 用户输入的消息
            session_id: 会话ID
            callback: 流式回调函数，接收消息对象和是否完成标志
                      消息对象格式: {'type': 消息类型, 'content': 消息内容}
        """
        # 使用省略号代替显示过长的消息
        if len(message) > 50:
            log_message = message[:47] + "..."
        else:
            log_message = message
            
        logger.info(f"流式处理用户消息: {log_message}")
        self._current_session_id = session_id
        self._tool_history = []  # 清空工具历史
        
        if not self._agent:
            logger.warning("ReactAgent未初始化，返回错误信息")
            callback({"type": "error", "content": "系统未初始化，请稍后再试"}, True)
            return {
                "success": False,
                "completed": True,
                "session_id": session_id
            }
        
        try:
            # 实际调用ReactAgent处理消息，并使用流式回调
            start_time = time.time()
            self._agent.process_user_message(message, stream_callback=callback)
            end_time = time.time()
            processing_time = end_time - start_time
            
            logger.info(f"流式处理完成，耗时: {processing_time:.2f}秒")
            return {
                "success": True,
                "completed": True,
                "session_id": session_id,
                "processing_time": processing_time,
                "tool_history": self._tool_history
            }
        except Exception as e:
            logger.error(f"流式处理异常: {e}")
            callback({"type": "error", "content": f"处理过程中发生错误: {str(e)}"}, True)
            return {
                "success": False,
                "completed": True,
                "error": str(e),
                "session_id": session_id
            }
    
    def get_tool_history(self) -> List[Dict[str, Any]]:
        """获取工具调用历史"""
        return self._tool_history
    
    def clear_history(self, session_id: Optional[str] = None):
        """清除历史记录"""
        if session_id and session_id != self._current_session_id:
            logger.warning(f"尝试清除非当前会话的历史: {session_id}")
            return
        
        self._tool_history = []
        if self._agent:
            self._agent.clear_context()
            
        logger.info("历史记录已清除") 