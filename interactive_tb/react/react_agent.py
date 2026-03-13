#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
ReAct代理实现，协调思考-行动-观察-回应流程
"""

import re
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional, Callable, Tuple, Union

from ..utils.context_manager import ContextManager
from ..utils.llm_client import LLMClient
from ..tools import Tool
from .prompts import create_system_prompt

# 配置日志
logger = logging.getLogger(__name__)


class ReactAgent:
    """
    ReAct代理类，实现思考-行动-观察-回应循环
    """
    
    def __init__(self, 
                 context_manager: Optional[ContextManager] = None,
                 max_iterations: int = 12,
                 debug_mode: bool = False):
        """
        初始化ReAct代理
        
        参数:
            context_manager: 上下文管理器实例，如果为None则创建新实例
            max_iterations: 单次对话中最大工具调用次数，防止无限循环
            debug_mode: 是否启用调试模式
        """
        # 初始化上下文管理器
        self.context_manager = context_manager or ContextManager()
        self.llm_client = LLMClient()
        self.max_iterations = max_iterations
        self.debug_mode = debug_mode
        
        # 添加首次交互标志
        self.is_first_interaction = True
        
        # 初始化系统提示词和ReAct流程提示词
        self._init_prompts()
        
        # 自动注册上下文访问工具
        try:
            from ..tools.context_access import ContextAccessTool
            context_access_tool = ContextAccessTool()
            if self.register_tool(context_access_tool):
                logger.info("上下文访问工具注册成功")
            else:
                logger.warning("上下文访问工具注册失败")
        except Exception as e:
            logger.error(f"注册上下文访问工具时出错: {e}")
        
        # 自动注册天气查询工具
        try:
            from ..tools.weather import WeatherTool
            weather_tool = WeatherTool()
            if self.register_tool(weather_tool):
                logger.info("天气查询工具注册成功")
            else:
                logger.warning("天气查询工具注册失败")
        except Exception as e:
            logger.error(f"注册天气查询工具时出错: {e}")
            
        # 自动注册路线规划工具
        try:
            from ..tools.baidu_route import BaiduRouteTool
            baidu_route_tool = BaiduRouteTool()
            if self.register_tool(baidu_route_tool):
                logger.info("路线规划工具注册成功")
            else:
                logger.warning("路线规划工具注册失败")
        except Exception as e:
            logger.error(f"注册路线规划工具时出错: {e}")
            
        # 自动注册POI查询工具
        try:
            from ..tools.baidu_poi import BaiduPOITool
            baidu_poi_tool = BaiduPOITool()
            if self.register_tool(baidu_poi_tool):
                logger.info("POI查询工具注册成功")
            else:
                logger.warning("POI查询工具注册失败")
        except Exception as e:
            logger.error(f"注册POI查询工具时出错: {e}")
            
        # 自动注册方案文档工具
        try:
            from ..tools.plan_document import PlanDocumentTool
            plan_document_tool = PlanDocumentTool()
            if self.register_tool(plan_document_tool):
                logger.info("方案文档工具注册成功")
            else:
                logger.warning("方案文档工具注册失败")
        except Exception as e:
            logger.error(f"注册方案文档工具时出错: {e}")
    
    def _init_prompts(self):
        """
        初始化系统提示词和ReAct流程提示词
        按照逻辑顺序先添加角色使命相关提示，再添加ReAct流程和工具提示
        """
        # 检查是否已经存在系统提示
        has_system_prompt = False
        
        for msg in self.context_manager.history:
            if msg["role"] == "system" and "你的职责与使命" in msg["content"]:
                has_system_prompt = True
        
        # 添加角色定位与使命提示（如果不存在）
        if not has_system_prompt:
            system_prompt = create_system_prompt()
            self.context_manager.add_message("system", system_prompt)
            logger.info("已添加角色定位与使命及工具说明提示")
    
    def register_tool(self, tool: Tool) -> bool:
        """
        注册工具到代理
        
        参数:
            tool: 实现Tool接口的工具实例
            
        返回:
            bool: 是否注册成功
        """
        return self.context_manager.register_tool(tool)
    
    def process_user_message(self, user_message: str, 
                            stream_callback: Optional[Callable[[Dict[str, Any], bool], None]] = None) -> str:
        """
        处理用户消息，执行ReAct流程
        
        参数:
            user_message: 用户输入的消息
            stream_callback: 流式回调函数，用于实时显示生成内容，接收(message_dict, is_finished)
            
        返回:
            str: 最终回复内容
        """
        # 清除临时上下文 - 移除标记为临时的工具结果
        self.context_manager.history = [msg for msg in self.context_manager.history 
                                      if not (isinstance(msg.get("content"), str) and 
                                              "[临时上下文，仅当前轮次有效]" in msg.get("content", ""))]
        
        # 添加用户消息到上下文
        self.context_manager.add_message("user", user_message)
        
        # 根据是否是首次交互，添加不同的思考提示
        if self.is_first_interaction:
            # 只更新首次交互标志，不再插入任何 system 指令
            self.is_first_interaction = False
        
        # 初始化迭代计数和最终回复
        iteration = 0
        final_response = ""
        
        # 创建流处理器
        stream_handler = None
        if stream_callback:
            stream_handler = StreamHandler(stream_callback)
        
        # ReAct状态机循环
        while iteration < self.max_iterations:
            # 获取当前上下文
            context = self.context_manager.get_context_for_llm()
            
            # 生成LLM响应
            response = self._get_llm_response(context, iteration, stream_callback, stream_handler)
            
            # 提取工具调用
            try:
                tool_call = self.llm_client.extract_tool_call(response)
            except Exception as e:
                logger.error(f"解析工具调用异常: {e}", exc_info=True)
                tool_call = None
            
            # 如果没有工具调用，提取最终回复并结束循环
            if not tool_call:
                final_response = response  # 直接使用原始响应
                
                # 添加到上下文（如果有效）
                if final_response and final_response.strip():
                    self.context_manager.add_message("assistant", final_response)
                
                # 确保发送流结束信号，通知UI切换到用户输入状态
                if stream_callback:
                    # 发送一个空字符串并设置finished=True，通知流处理结束
                    stream_callback({"type": "end", "content": ""}, True)
                
                break
            
            # 发现了工具调用，执行工具并继续循环
            tool_name, tool_params = tool_call
            
            # 提取思考内容
            thought = self._extract_thinking(response)
            
            # 执行工具调用
            param_info = json.dumps(tool_params, ensure_ascii=False)[:50] + "..." if len(json.dumps(tool_params, ensure_ascii=False)) > 50 else json.dumps(tool_params, ensure_ascii=False)
            logger.info(f"[工具] {tool_name}: {param_info}")
            
            try:
                result = self._execute_tool(tool_name, tool_params, stream_callback)
                
            except Exception as e:
                logger.error(f"工具执行异常: {e}", exc_info=True)
                if stream_callback:
                    stream_callback({"type": "error", "content": f"工具执行失败: {str(e)}"}, False)
            
            # 增加迭代计数
            iteration += 1
        
        # 确保返回有效的最终回复
        if not final_response:
            logger.warning("没有生成有效的最终回复")
            final_response = "很抱歉，我处理您的请求时遇到了问题。"
        
        # 新增：如果达到最大工具调用次数，记录warning日志
        if iteration >= self.max_iterations:
            logger.warning(f"已达到最大工具调用次数上限（{self.max_iterations}次）")
        
        # 只在完成所有工具调用后记录一次
        if iteration > 0:
            logger.info(f"完成 {iteration} 次工具调用")
        
        return final_response
    
    def _get_llm_response(self, context, iteration, stream_callback, stream_handler):
        """获取LLM响应，支持流式处理"""
        if stream_callback and stream_handler:
            # 重置流处理器，并设置是否显示思考过程
            stream_handler.reset(show_thinking=(iteration==0 or iteration>0))
            
            # 如果不是第一次迭代，设置after_observation为True
            if iteration > 0:
                stream_handler.after_observation = True
                
            return self.llm_client.get_stream_response(
                context,
                callback=stream_handler.handle_chunk,
                interrupt_check=stream_handler.should_interrupt
            )
        else:
            # 使用非流式API
            return self.llm_client.get_response(context)
    
    def _execute_tool(self, tool_name, tool_params, stream_callback):
        """执行工具调用，添加引导消息"""
        # 通知用户正在执行工具（如果使用流式回调）
        if stream_callback:
            execution_msg = {
                "type": "tool_execution", 
                "content": f"正在使用{tool_name}查询，请稍候..."
            }
            stream_callback(execution_msg, False)
        
        # 执行工具调用并获取结果
        tool_result = self.context_manager.execute_tool(tool_name, **tool_params)
        
        # 显示完整结果（如果使用流式回调）
        if stream_callback:
            try:
                # 尝试解析结果
                if isinstance(tool_result, str):
                    # 尝试提取 JSON 代码块
                    json_match = re.search(r'```json\s*(\{.*?\})\s*```', tool_result, re.DOTALL)
                    if json_match:
                        result_dict = json.loads(json_match.group(1))
                        # 发送工具结果
                        result_msg = {
                            "type": "tool_result",
                            "content": tool_result,
                            "tool": tool_name
                        }
                        stream_callback(result_msg, False)
                    else:
                        # 不是 JSON 格式，直接发送
                        result_msg = {
                            "type": "tool_result",
                            "content": tool_result,
                            "tool": tool_name
                        }
                        stream_callback(result_msg, False)
                else:
                    # 非字符串结果，转换为字符串
                    preview = str(tool_result)
                    result_msg = {
                        "type": "tool_result",
                        "content": preview,
                        "tool": tool_name
                    }
                    stream_callback(result_msg, False)
            except Exception as e:
                logger.error(f"格式化工具结果出错: {e}")
                preview = str(tool_result)
                result_msg = {
                    "type": "tool_result",
                    "content": preview,
                    "tool": tool_name
                }
                stream_callback(result_msg, False)
        
        # 返回工具结果
        try:
            # 如果是字符串且包含 JSON，尝试提取 JSON 部分
            if isinstance(tool_result, str):
                json_match = re.search(r'```json\s*(\{.*?\})\s*```', tool_result, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group(1))
        except:
            pass
        
        return tool_result
    
    # ==================== 文本解析方法 ====================
    
    def _extract_thinking(self, text: str) -> Optional[str]:
        """
        从响应中提取思考部分
        
        参数:
            text: LLM响应文本
            
        返回:
            Optional[str]: 思考文本，如果没有则返回None
        """
        # 使用正则表达式匹配以"思考:"开头的部分
        thought_pattern = r'思考:(.+?)(?=```json|观察:|回应:|$)'
        thought_match = re.search(thought_pattern, text, re.DOTALL)
        
        if thought_match:
            return thought_match.group(1).strip()
        
        # 检查中文冒号格式
        thought_pattern_alt = r'思考：(.+?)(?=```json|观察：|回应：|$)'
        thought_match_alt = re.search(thought_pattern_alt, text, re.DOTALL)
        
        if thought_match_alt:
            return thought_match_alt.group(1).strip()
            
        return None
    
    def clear_context(self):
        """
        清空上下文历史，保留系统消息
        """
        self.context_manager.clear()
        
        # 确保ReAct流程提示仍然存在
        self._init_prompts()
    
    async def process_user_message_async(self, user_message: str, 
                                        stream_callback: Optional[Callable[[Dict[str, Any], bool], None]] = None) -> str:
        """
        异步处理用户消息，执行ReAct流程
        
        参数:
            user_message: 用户输入的消息
            stream_callback: 流式回调函数，用于实时显示生成内容
            
        返回:
            str: 最终回复内容
        """
        # 创建一个执行同步方法的任务
        return await asyncio.get_event_loop().run_in_executor(
            None, self.process_user_message, user_message, stream_callback)


# ==================== 流处理器 ====================

class StreamHandler:
    """流式处理器，用于处理LLM的流式输出"""
    
    def __init__(self, callback: Callable[[Dict[str, Any], bool], None]):
        """
        初始化流式处理器
        
        参数:
            callback: 回调函数，用于处理文本块，接收(message_dict, is_finished)
        """
        self.callback = callback
        self.full_text = ""
        self.show_thinking = True
        self.only_show_response = False
        self.stop_at_tool_call = True
        self.tool_call_found = False
        self.after_observation = False  # 添加状态标记，表示是否在观察之后
        self.last_chunk_was_observation = False  # 跟踪上一个块是否是"观察:"
        self.last_result_shown = False  # 添加状态标记，表示是否已经显示结果
        self.final_response_shown = False  # 跟踪是否已经显示了最终回复
        self.partial_tool_call = False  # 新增：标记是否检测到部分工具调用
    
    def reset(self, show_thinking: bool = True, only_show_response: bool = False):
        """
        重置处理器状态
        
        参数:
            show_thinking: 是否显示思考过程
            only_show_response: 是否只显示回应部分
        """
        # 重置所有状态变量
        self.full_text = ""
        self.show_thinking = show_thinking
        self.only_show_response = only_show_response
        self.tool_call_found = False
        self.last_chunk_was_observation = False  # 重置观察标记
        self.last_result_shown = False  # 重置结果显示标记
        self.partial_tool_call = False  # 重置部分工具调用标记
        # 保持after_observation状态，仅在指定时重置
        if not show_thinking:
            # 如果不显示思考过程，表示是新的回合，重置observation状态
            self.after_observation = False
    
    def _is_complete_tool_call(self, text: str) -> bool:
        """
        检查文本是否包含完整的工具调用
        
        参数:
            text: 要检查的文本
            
        返回:
            bool: 如果包含完整的工具调用则返回True
        """
        # 匹配标准格式的工具调用，确保开始和结束标记都存在
        tool_call_pattern = r'```json\s*{\s*"type":\s*"tool_call".*?}\s*```'
        
        # 首先检查是否存在标准格式的完整工具调用
        if re.search(tool_call_pattern, text, re.DOTALL):
            # 提取出来并验证工具调用的完整性
            match = re.search(r'```json\s*({.*?})\s*```', text, re.DOTALL)
            if match:
                try:
                    tool_call = json.loads(match.group(1))
                    # 验证必要字段是否存在
                    if all(key in tool_call for key in ["type", "tool", "parameters"]):
                        return True
                except json.JSONDecodeError:
                    # JSON解析失败，说明不是完整的JSON
                    return False
        
        # 显式输出调试信息
        logger.debug(f"工具调用检测：未找到完整的工具调用格式: {text[-50:]}")
        return False
    
    def should_interrupt(self):
        """
        检查是否应该中断流处理
        
        返回:
            bool: 当发现工具调用且设置为需要在工具调用时停止时返回True
        """
        return self.tool_call_found and self.stop_at_tool_call
    
    def handle_chunk(self, message: Dict[str, Any], finished: bool):
        """
        处理流式文本块
        
        参数:
            message: 消息字典，包含type和content
            finished: 是否完成
        """
        text = message.get("content", "")
        
        # 更新完整文本，先更新再检查，确保不会漏掉分散在多个块的工具调用
        self.full_text += text
        
        # 检查是否包含部分工具调用标记
        if self.stop_at_tool_call and not self.tool_call_found and "```json" in self.full_text:
            self.partial_tool_call = True
            logger.debug("检测到部分工具调用开始标记")
            
        # 只有当检测到完整的工具调用时才中断
        if self.stop_at_tool_call and not self.tool_call_found and self.partial_tool_call:
            complete_tool_call = self._is_complete_tool_call(self.full_text)
            if complete_tool_call:
                self.tool_call_found = True
                logger.info("检测到完整工具调用，中断流处理")
                # 立即标记为完成，终止流处理
                finished = True
                # 确保回调获得终止信号，但在回调前先完整显示当前块
                self.callback(message, False)  # 先显示当前块内容
                self.callback({"type": "interrupt", "content": ""}, True)  # 再发送结束信号
                return
        
        # 直接将消息传递给回调函数
        self.callback(message, finished)