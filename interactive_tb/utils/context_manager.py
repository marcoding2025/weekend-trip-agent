#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
from .llm_client import LLMClient
import re
import sys
from pathlib import Path
import uuid

# 添加项目根目录到系统路径，确保可以导入react模块
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
sys.path.append(str(project_root))

# 配置日志
logger = logging.getLogger(__name__)

class ContextManager:
    """
    上下文管理器类，负责维护对话历史并进行摘要压缩
    支持工具注册和工具调用结果记录
    """
    
    def __init__(self, max_history_length=24, debug_prompts=True, recent_messages_to_keep=6):
        """
        初始化上下文管理器
        
        参数:
            max_history_length: 触发摘要的历史长度阈值，表示非系统消息的数量
            debug_prompts: 是否记录prompt信息
            recent_messages_to_keep: 摘要压缩时保留的最近消息数量
        """
        self.history = []
        self.max_history_length = max_history_length
        self.debug_prompts = debug_prompts
        self.recent_messages_to_keep = recent_messages_to_keep
        self.llm_client = LLMClient()
        
        # 工具注册表
        self.tools = {}
        
        # 规划文档相关
        self.planning_doc_active = False  # 标记是否已激活规划文档
        self.planning_doc_id = None       # 当前活跃的规划文档ID
    
    def register_planning_doc_tool(self):
        """
        注册规划文档工具
        
        返回:
            bool: 是否注册成功
        """
        try:
            # 导入规划文档工具
            from ..tools.planning_doc_tool import PlanningDocTool
            
            # 创建实例
            planning_tool = PlanningDocTool()
            
            # 注册工具
            success = self.register_tool(planning_tool)
            
            if success:
                logger.info("规划文档工具注册成功")
                self.planning_doc_active = True
            else:
                logger.error("规划文档工具注册失败")
            
            return success
        except Exception as e:
            logger.error(f"注册规划文档工具出错: {e}")
            return False
    
    def set_active_planning_doc(self, doc_id):
        """
        设置当前活跃的规划文档ID
        
        参数:
            doc_id: 文档ID
        """
        self.planning_doc_id = doc_id
        self.planning_doc_active = True
        logger.info(f"设置活跃规划文档: {doc_id}")
    
    def register_tool(self, tool):
        """
        注册工具
        
        参数:
            tool: 工具实例，需实现Tool接口
        
        返回:
            bool: 是否注册成功
        """
        try:
            # 检查工具实现了必要接口
            if not hasattr(tool, 'name') or not hasattr(tool, 'description') or not hasattr(tool, 'execute'):
                logger.error(f"工具 {tool} 没有实现必要的接口")
                return False
            
            # 添加到工具注册表
            self.tools[tool.name] = tool
            logger.info(f"工具 '{tool.name}' 注册成功")
            
            # 如果是规划文档工具，设置标志
            if tool.name == "规划文档工具":
                self.planning_doc_active = True
                if hasattr(tool, 'active_doc_id') and tool.active_doc_id:
                    self.planning_doc_id = tool.active_doc_id
            
            return True
        except Exception as e:
            logger.error(f"注册工具出错: {e}")
            return False
    
    def record_tool_call(self, tool_name, tool_input, tool_output):
        """
        记录工具调用
        
        参数:
            tool_name: 工具名称
            tool_input: 工具输入参数
            tool_output: 工具输出结果
        """
        # 使用结构化格式记录工具调用
        
        # 1. 添加助手消息（表明使用了工具）
        tool_call = {
            "type": "tool_call",
            "tool": tool_name,
            "parameters": tool_input
        }
        
        # 创建包含思考和工具调用的消息
        assistant_message = {
            "role": "assistant",
            "content": f"思考: 我需要获取更多信息来回答这个问题。\n```json{json.dumps(tool_call, ensure_ascii=False, indent=2)}```"
        }
        self.history.append(assistant_message)
        
        # 2. 添加工具结果消息
        # 尝试将工具结果格式化为结构化数据
        try:
            if isinstance(tool_output, str) and tool_output.strip().startswith('{') and tool_output.strip().endswith('}'):
                # 尝试解析JSON
                result_obj = json.loads(tool_output)
                # 确保有type字段
                if "type" not in result_obj:
                    result_obj["type"] = "tool_result"
                tool_result_content = f"观察: {json.dumps(result_obj, ensure_ascii=False, indent=2)}"
            else:
                # 字符串结果
                tool_result_content = f"观察: {tool_output}"
        except:
            # 解析失败，使用原始字符串
            tool_result_content = f"观察: {tool_output}"
            
        tool_message = {
            "role": "assistant",
            "content": tool_result_content
        }
        self.history.append(tool_message)
        
        logger.info(f"记录工具 '{tool_name}' 调用")
    
    def execute_tool(self, tool_name, **kwargs):
        """
        执行工具并记录结果
        
        参数:
            tool_name: 工具名称
            kwargs: 工具参数
            
        返回:
            工具执行结果
        """
        if tool_name not in self.tools:
            error_msg = f"工具 '{tool_name}' 未注册"
            logger.error(error_msg)
            self.add_message("system", f"错误: {error_msg}")
            return None
        
        try:
            # 第1步：创建工具调用的JSON格式
            tool_call = {
                "type": "tool_call",
                "tool": tool_name,
                "parameters": kwargs
            }
            
            # 第2步：添加工具调用消息
            assistant_message = {
                "role": "assistant",
                "content": f"```json\n{json.dumps(tool_call, ensure_ascii=False, indent=2)}\n```"
            }
            self.history.append(assistant_message)
            
            # 第3步：执行工具
            tool = self.tools[tool_name]
            
            # 如果是规划文档工具且没有提供session_id，使用当前活跃文档ID
            if tool_name == "规划文档工具" and "session_id" not in kwargs and self.planning_doc_id:
                kwargs["session_id"] = self.planning_doc_id
                
            result = tool.execute(**kwargs)
            
            # 如果是规划文档工具的create操作，记录文档ID
            if (tool_name == "规划文档工具" and 
                kwargs.get("action") == "create" and 
                isinstance(result, str)):
                # 从结果中提取ID
                result_obj = None
                if "```json" in result:
                    json_match = re.search(r'```json\s*(\{.*?\})\s*```', result, re.DOTALL)
                    if json_match:
                        try:
                            result_obj = json.loads(json_match.group(1))
                        except:
                            pass
                
                if result_obj and "result_id" in result_obj:
                    doc_id = result_obj["result_id"]
                    self.set_active_planning_doc(doc_id)
                    logger.info(f"从创建结果中提取到规划文档ID: {doc_id}")
            
            # 第4步：处理工具结果
            # 尝试解析结果为标准格式
            try:
                if isinstance(result, str):
                    # 尝试提取JSON部分
                    json_match = re.search(r'```json\s*(\{.*?\})\s*```', result, re.DOTALL)
                    if json_match:
                        result_obj = json.loads(json_match.group(1))
                    elif result.strip().startswith('{') and result.strip().endswith('}'):
                        result_obj = json.loads(result)
                    else:
                        # 非JSON格式，创建基本对象
                        result_obj = {
                            "type": "tool_result",
                            "tool": tool_name,
                            "message": result,
                            "error": False
                        }
                else:
                    # 非字符串结果
                    result_obj = {
                        "type": "tool_result",
                        "tool": tool_name,
                        "message": str(result),
                        "error": False
                    }
                
                # 获取结果ID
                result_id = None
                if isinstance(result_obj, dict):
                    result_id = result_obj.get("result_id")
                
                # 第5步：添加观察结果
                # 规划文档工具和方案文档工具的特殊处理
                if tool_name in ["规划文档工具", "方案文档工具"]:
                    if kwargs.get("action") == "read":
                        # 提取文档实际内容
                        doc_content = None
                        try:
                            if isinstance(result, str):
                                # 尝试提取JSON部分
                                json_match = re.search(r'```json\s*(\{.*?\})\s*```', result, re.DOTALL)
                                if json_match:
                                    result_obj = json.loads(json_match.group(1))
                                    if "result" in result_obj:
                                        if isinstance(result_obj["result"], dict) and "content" in result_obj["result"]:
                                            doc_content = result_obj["result"]["content"]
                                        elif isinstance(result_obj["result"], str):
                                            doc_content = result_obj["result"]
                        
                            if doc_content is None:
                                # 如果无法提取，使用原始结果
                                doc_content = str(result)
                        
                            # 如果是读取操作，不显示完整内容，只提示已读取
                            observation_content = f"观察: 已成功读取{tool_name.replace('工具', '')}。\n\n{tool_name.replace('工具', '')}内容如下:\n\n{doc_content}"
                        except Exception as e:
                            logger.warning(f"提取文档内容时出错: {e}")
                            observation_content = f"观察: 已成功读取{tool_name.replace('工具', '')}。\n\n{tool_name.replace('工具', '')}内容如下:\n\n{result}"
                    else:
                        # 其他操作使用标准格式
                        action_desc = {
                            "create": "创建",
                            "update": "更新",
                            "mark_completed": "标记任务完成",
                        }.get(kwargs.get("action"), "操作")
                        observation_content = f"观察: 已完成{tool_name.replace('工具', '')}{action_desc}。"
                        if result_id:
                            observation_content = f"观察: 已完成{tool_name.replace('工具', '')}{action_desc}（ID: {result_id}）。"
                elif tool_name == "上下文访问工具" and kwargs.get("action") == "read_tool_result":
                    # 对于读取工具结果的操作，直接展示详细内容
                    detailed_result = result_obj.get("message", str(result))
                    if not detailed_result.startswith("观察:"):
                        detailed_result = f"观察: {detailed_result}"
                    observation_content = detailed_result
                else:
                    # 非文档类工具使用标准格式
                    # 获取工具的详细结果
                    detailed_result = result_obj.get("message", str(result))
                    
                    # 如果结果不是以标准格式开头的，构建标准格式
                    if not detailed_result.startswith("观察:"):
                        if tool_name == "小红书搜索工具":
                            tool_desc = f"已完成关键词\"{kwargs.get('keywords', '')}\"的搜索"
                        elif tool_name == "POI查询工具":
                            tool_desc = f"已完成关键词\"{kwargs.get('query', '')}\"的POI查询"
                        elif tool_name == "路线规划工具":
                            tool_desc = f"已完成从\"{kwargs.get('origin', '')}\"到\"{kwargs.get('destination', '')}\"的路线规划"
                        elif tool_name == "天气预报工具":
                            tool_desc = f"已完成\"{kwargs.get('location', '')}\"的天气预报查询"
                        else:
                            tool_desc = "已完成工具调用"
                        
                        # 如果有结果ID，添加到工具描述的开头
                        if result_id and "工具结果ID" not in detailed_result:
                            tool_desc = f"{tool_desc}（ID: {result_id}）"
                        
                        detailed_result = f"观察: {tool_desc}\n\n{detailed_result}"
                    else:
                        # 对于已包含"观察:"开头的结果，检查是否需要添加ID提示
                        if result_id and "工具结果ID" not in detailed_result and "ID:" not in detailed_result:
                            # 在观察后面添加ID提示
                            detailed_result = detailed_result.replace("观察:", f"观察:（ID: {result_id}）", 1)
                    
                    # 不再在末尾添加ID提示，因为已经添加在开头
                    observation_content = detailed_result
                
                # 如果有结果ID，记录它
                if result_id:
                    self.record_tool_result_id(tool_name, result_id)
                
            except Exception as e:
                logger.warning(f"解析工具结果出错: {e}")
                observation_content = f"观察: 工具执行完成，但结果解析出错: {e}"
            
            # 添加观察结果
            assistant_observation = {
                "role": "assistant",
                "content": observation_content
            }
            self.history.append(assistant_observation)
            
            return result
            
        except Exception as e:
            error_msg = f"执行工具 '{tool_name}' 出错: {str(e)}"
            logger.error(error_msg, exc_info=True)
            
            # 只记录错误消息，不记录完整错误对象
            self.add_message("assistant", f"观察: 工具执行失败: {str(e)}")
            return f"工具执行失败: {str(e)}"
    
    def add_message(self, role, content, type_: str = None):
        """
        添加消息到对话历史
        
        参数:
            role: 消息角色 (system/user/assistant/system-tool)
            content: 消息内容
            type_: system消息类型（如instruction/tool_id_hint/planning_doc），非system消息可为None
        """
        msg = {"role": role, "content": content}
        if role == "system":
            # 默认type为instruction，除非指定
            msg["type"] = type_ if type_ else "instruction"
        self.history.append(msg)
        logger.debug(f"添加{role}消息: {content[:50]}... type: {msg.get('type')}")
        
        # 添加前检查一下当前非系统消息的数量
        user_assistant_count = sum(1 for msg in self.history 
                                if msg["role"] in ["user", "assistant"])
        logger.debug(f"添加消息后，当前非系统消息数量: {user_assistant_count}")
        
        # 检查是否需要摘要压缩
        if self._need_summarization():
            logger.info(f"历史对话过长(非系统消息数量: {user_assistant_count}，阈值: {self.max_history_length})，进行摘要压缩")
            self._summarize_history()
    
    def _need_summarization(self):
        """检查是否需要对历史进行摘要压缩"""
        # 统计非系统消息的数量
        user_assistant_count = sum(1 for msg in self.history 
                                if msg["role"] in ["user", "assistant"])
        
        # 添加更详细的日志
        logger.debug(f"当前非系统消息数量: {user_assistant_count}, 阈值: {self.max_history_length}")
        
        return user_assistant_count > self.max_history_length
    
    def _summarize_history(self):
        """对历史对话进行摘要压缩 - 改进版，支持工具调用结果简化，并保留最近消息和规划文档信息"""
        # 保留原始系统提示（非摘要系统消息）
        original_system_messages = [msg for msg in self.history 
                                   if msg["role"] == "system" and not msg["content"].startswith("以下是之前对话的摘要")]
        
        # 提取所有非系统消息
        non_system_messages = [msg for msg in self.history if msg["role"] in ["user", "assistant"]]
        
        # 计算需要保留的最近消息
        # 确保recent_messages_to_keep不超过可用消息数量
        messages_to_keep = min(self.recent_messages_to_keep, len(non_system_messages))
        recent_messages = non_system_messages[-messages_to_keep:] if messages_to_keep > 0 else []
        
        # 找出需要摘要的消息（除了最近要保留的消息）
        messages_to_summarize_indices = set()
        for i, msg in enumerate(self.history):
            if msg["role"] in ["user", "assistant"] and msg not in recent_messages:
                messages_to_summarize_indices.add(i)
        
        # 查找现有摘要
        existing_summary = None
        for msg in self.history:
            if msg["role"] == "system" and msg["content"].startswith("以下是之前对话的摘要"):
                existing_summary = msg["content"].replace("以下是之前对话的摘要: ", "")
                break
        
        # 准备要发送到LLM做摘要的对话部分
        # 新增：添加更智能的过滤，特别是简化工具调用结果
        dialogue_for_summary = []
        tool_messages = []  # 用于存储工具消息
        
        for i, msg in enumerate(self.history):
            # 跳过不需要摘要的消息（系统消息和最近保留的消息）
            if msg["role"] == "system" or i not in messages_to_summarize_indices:
                continue
                
            if msg["role"] == "user":
                # 用户消息直接添加
                dialogue_for_summary.append(msg)
            elif msg["role"] == "assistant":
                # 检查是否包含工具调用
                if "[使用工具:" in msg["content"]:
                    # 提取工具调用内容
                    tool_match = re.search(r'\[使用工具: ([^,]+), (.+?)\]', msg["content"])
                    if tool_match:
                        tool_name = tool_match.group(1)
                        params = json.loads(tool_match.group(2))
                        # 对规划文档工具的调用进行特殊处理
                        if tool_name == "规划文档工具":
                            action = params.get("action", "")
                            doc_id = params.get("session_id")
                            # 针对create操作，从后续消息中提取ID
                            if action == "create":
                                next_idx = i + 1
                                doc_id = None
                                
                                # 优先从工具结果缓存中获取
                                if i > 0 and self.history[i-1]["role"] == "assistant" and "```json" in self.history[i-1]["content"]:
                                    json_match = re.search(r'```json\s*(\{.*?\})\s*```', self.history[i-1]["content"], re.DOTALL)
                                    if json_match:
                                        try:
                                            tool_call = json.loads(json_match.group(1))
                                            if tool_call.get("type") == "tool_call" and tool_call.get("tool") == "规划文档工具" and tool_call.get("parameters", {}).get("action") == "create":
                                                if next_idx < len(self.history):
                                                    next_msg = self.history[next_idx]
                                                    if next_msg["role"] == "assistant" and "观察:" in next_msg["content"]:
                                                        # 查找 JSON 块中的 result_id
                                                        json_match = re.search(r'```json\s*(\{.*?\})\s*```', next_msg["content"], re.DOTALL)
                                                        if json_match:
                                                            try:
                                                                result_obj = json.loads(json_match.group(1))
                                                                if "result_id" in result_obj:
                                                                    doc_id = result_obj["result_id"]
                                                                    logger.info(f"从观察结果JSON中提取到规划文档ID: {doc_id}")
                                                            except:
                                                                pass
                                                        
                                                        # 如果上面方法没找到，尝试从文本中匹配 ID
                                                        if not doc_id:
                                                            # 针对"（ID: xxxx）"格式
                                                            id_match = re.search(r"[\(（]ID:?\s*([^\s,，.。\)）]+)[\)）]", next_msg["content"])
                                                            if not id_match:
                                                                # 尝试其他可能的格式
                                                                id_match = re.search(r"ID[:：]\s*([^\s,，.。]+)", next_msg["content"])
                                                            if id_match:
                                                                doc_id = id_match.group(1)
                                                                logger.info(f"从观察结果文本中提取到规划文档ID: {doc_id}")
                                        except:
                                            pass
                                
                                if doc_id:
                                    simplified = f"助手创建了团建规划文档（ID: {doc_id}）。参数: {json.dumps(params, ensure_ascii=False)}"
                                else:
                                    simplified = f"助手创建了团建规划文档。参数: {json.dumps(params, ensure_ascii=False)}"
                            elif action == "update":
                                simplified = f"助手更新了团建规划文档。参数: {json.dumps(params, ensure_ascii=False)}"
                            elif action == "mark_completed":
                                simplified = f"助手标记了任务 {params.get('task_number')} 为已完成。参数: {json.dumps(params, ensure_ascii=False)}"
                            elif action == "read":
                                simplified = f"助手查看了团建规划文档。参数: {json.dumps(params, ensure_ascii=False)}"
                            else:
                                simplified = f"助手操作了规划文档工具：{action}。参数: {json.dumps(params, ensure_ascii=False)}"
                            dialogue_for_summary.append({"role": "assistant", "content": simplified})
                        else:
                            # 其他工具简化为工具调用摘要，保留参数
                            param_str = ', '.join([f'{k}: {v}' for k, v in params.items()])
                            simplified = f"助手使用了{tool_name}工具，参数为: {param_str}。"
                            dialogue_for_summary.append({"role": "assistant", "content": simplified})
                    else:
                        dialogue_for_summary.append(msg)
                # 检查是否包含观察结果
                elif msg["content"].startswith("观察:"):
                    # 保存到工具消息列表
                    tool_messages.append(msg)
                    # 提取主要工具内容和ID
                    tool_name = "工具"
                    result_id = None
                    
                    # 检查上下文访问工具
                    is_template_request = False
                    
                    # 检查是否关联上文的工具调用
                    if i > 0 and self.history[i-1]["role"] == "assistant" and "[使用工具:" in self.history[i-1]["content"]:
                        prev_tool_match = re.search(r'\[使用工具: ([^,]+), (.+?)\]', self.history[i-1]["content"])
                        if prev_tool_match:
                            prev_tool_name = prev_tool_match.group(1)
                            prev_params = json.loads(prev_tool_match.group(2))
                            
                            # 处理上下文访问工具的特殊情况
                            if prev_tool_name == "上下文访问工具":
                                tool_name = prev_tool_name
                                if prev_params.get("action") == "get_template":
                                    is_template_request = True
                    
                    # 针对特定格式提取ID
                    if "规划文档创建成功，ID:" in msg["content"]:
                        id_match = re.search(r"规划文档创建成功，ID[:：]\s*([^\s,，.。]+)", msg["content"])
                        if id_match:
                            result_id = id_match.group(1)
                            tool_name = "规划文档工具"
                    # 其他通用格式
                    elif "ID是" in msg["content"]:
                        id_match = re.search(r"ID是\s+([^\s,，.。]+)", msg["content"])
                        if id_match:
                            result_id = id_match.group(1)
                    # 简单匹配任何形式的ID: xxx格式
                    elif "ID:" in msg["content"]:
                        id_match = re.search(r"ID[:：]\s*([^\s,，.。]+)", msg["content"])
                        if id_match:
                            result_id = id_match.group(1)
                    
                    if "小红书搜索" in msg["content"]:
                        tool_name = "小红书搜索工具"
                    
                    # 为不同类型的工具输出自定义简化信息
                    if is_template_request:
                        simplified = "助手收到了模板信息。"
                    elif result_id:
                        simplified = f"助手收到了{tool_name}的结果（ID: {result_id}）并进行分析。"
                    else:
                        simplified = f"助手收到了{tool_name}的结果并进行分析。"
                    dialogue_for_summary.append({"role": "assistant", "content": simplified})
                else:
                    # 其他助手消息直接添加
                    dialogue_for_summary.append(msg)
            elif msg["role"] == "tool":
                # 旧的工具返回的结果，简化处理
                tool_messages.append(msg)
            elif msg["role"] == "system" and not msg["content"].startswith("以下是之前对话的摘要"):
                # 保留原始系统提示
                dialogue_for_summary.append(msg)
        
        # 对工具消息进行特殊处理，只保留关键信息
        if tool_messages:
            # 合并并简化所有工具结果为一条简短信息
            tool_summary = "系统返回了工具搜索结果。"
            if any("小红书搜索工具" in msg["content"] for msg in tool_messages):
                tool_summary = "系统返回了小红书搜索结果，包含相关团建场所和活动信息。"
            
            # 不再需要单独添加工具消息摘要，因为已经在上面的循环中添加了简化版本
        
        # 构建用于生成摘要的提示
        summary_prompt = []
        
        # 如果已经有摘要，提供作为上下文
        if existing_summary:
            summary_prompt.append({
                "role": "system",
                "content": (
                    f"以下是之前对话的摘要:\n{existing_summary}\n\n"
                    "请将最新的对话内容整合到摘要中，并严格按照以下模板格式输出完整摘要。\n"
                    "只包含对话中确实存在的信息，不要添加任何不在原始对话中的内容。\n\n"
                    "```模板\n"
                    "### 1. 用户核心需求与约束条件：\n\n"
                    "* **人数**：[填写人数]\n"
                    "* **人均预算**：[填写预算]\n"
                    "* **时间**：[填写日期和时间]\n"
                    "* **出发地点**：[填写出发地]\n"
                    "* **活动区域**：[填写区域]\n"
                    "* **需求内容**：\n"
                    "  * [列出用户提到的具体需求]\n"
                    "* **排除项**：[列出用户明确不需要的项目]\n\n"
                    "---\n\n"
                    "### 2. 已完成的关键步骤与工具调用：\n\n"
                    "* ✅ 使用 **[工具名称]** [执行的操作]\n"
                    "  * 参数：[填写主要参数]\n"
                    "  * 工具ID：[填写工具返回的ID，如有]\n"
                    "* ✅ [添加更多已完成步骤...]\n\n"
                    "---\n\n"
                    "### 3. 整体任务进展总结：\n\n"
                    "* [概括已完成的主要阶段]\n"
                    "* [概括已获得的关键信息]\n"
                    "* [概括任何重要的方向调整]\n\n"
                    "---\n\n"
                    "### 4. 当前进展及正在执行的步骤：\n\n"
                    "* [描述当前正在进行的步骤]\n"
                    "* 下一步需执行：\n"
                    "  * [列出下一步计划执行的任务]\n"
                    "```\n\n"
                    "注意事项：\n"
                    "1. 严格遵循模板的格式和标题\n"
                    "2. 只填入原始对话中确实提到过的信息\n"
                    "3. 保留所有工具调用的精确ID和参数\n"
                    "4. 对于未提及的选项，使用\"未提及\"或跳过该条目\n"
                    "5. 不要添加对话中不存在的信息，如未实际使用过的工具、未出现过的地点名称等"
                )
            })
        else:
            summary_prompt.append({
                "role": "system",
                "content": (
                    "请对以下对话内容生成一个摘要，并严格按照以下模板格式输出。\n"
                    "只包含对话中确实存在的信息，不要添加任何不在原始对话中的内容。\n\n"
                    "```模板\n"
                    "### 1. 用户核心需求与约束条件：\n\n"
                    "* **人数**：[填写人数]\n"
                    "* **人均预算**：[填写预算]\n"
                    "* **时间**：[填写日期和时间]\n"
                    "* **出发地点**：[填写出发地]\n"
                    "* **活动区域**：[填写区域]\n"
                    "* **需求内容**：\n"
                    "  * [列出用户提到的具体需求]\n"
                    "* **排除项**：[列出用户明确不需要的项目]\n\n"
                    "---\n\n"
                    "### 2. 已完成的关键步骤与工具调用：\n\n"
                    "* ✅ 使用 **[工具名称]** [执行的操作]\n"
                    "  * 参数：[填写主要参数]\n"
                    "  * 工具ID：[填写工具返回的ID，如有]\n"
                    "* ✅ [添加更多已完成步骤...]\n\n"
                    "---\n\n"
                    "### 3. 整体任务进展总结：\n\n"
                    "* [概括已完成的主要阶段]\n"
                    "* [概括已获得的关键信息]\n"
                    "* [概括任何重要的方向调整]\n\n"
                    "---\n\n"
                    "### 4. 当前进展及正在执行的步骤：\n\n"
                    "* [描述当前正在进行的步骤]\n"
                    "* 下一步需执行：\n"
                    "  * [列出下一步计划执行的任务]\n"
                    "```\n\n"
                    "注意事项：\n"
                    "1. 严格遵循模板的格式和标题\n"
                    "2. 只填入原始对话中确实提到过的信息\n"
                    "3. 保留所有工具调用的精确ID和参数\n"
                    "4. 对于未提及的选项，使用\"未提及\"或跳过该条目\n"
                    "5. 不要添加对话中不存在的信息，如未实际使用过的工具、未出现过的地点名称等"
                )
            })
        
        # 添加需要摘要的对话
        for msg in dialogue_for_summary:
            # 不要包含系统消息到摘要提示中
            if msg["role"] not in ["system"]:
                summary_prompt.append(msg)
        
        logger.debug(f"发送摘要请求，包含 {len(summary_prompt)} 条消息")
        
        # 仅在调试模式下保存摘要提示
        if self.debug_prompts:
            self._save_context_to_file(summary_prompt, "summary_prompt")
        
        # 请求摘要
        try:
            summary = self.llm_client.get_response(summary_prompt)
            
            if summary:
                logger.info("摘要生成成功")
                
                # 清除旧的对话历史和摘要，但保留最近的消息
                self.history = [
                    # 保留所有原始系统提示
                    *original_system_messages,
                    # 添加新摘要作为系统消息
                    {"role": "system", "content": f"以下是之前对话的摘要: {summary}"},
                    # 添加保留的最近消息
                    *recent_messages
                ]
                
                logger.info(f"历史对话压缩完成，当前消息数量: {len(self.history)}，其中保留最近 {len(recent_messages)} 条非系统消息")
                return True
            else:
                logger.error("摘要生成失败，返回空字符串")
                return False
        except Exception as e:
            logger.error(f"摘要生成出错: {e}")
            return False
    
    def _save_context_to_file(self, context, prefix):
        """
        保存上下文到文件
        
        参数:
            context: 要保存的上下文
            prefix: 文件名前缀
        """
        try:
            # 获取项目根目录
            project_root = Path(__file__).parent.parent.parent
            prompts_log_dir = project_root / "prompts_log"
            
            # 创建prompts_log目录（如果不存在）
            prompts_log_dir.mkdir(exist_ok=True)
            
            # 生成时间戳
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # 保存文件
            filename = prompts_log_dir / f"{prefix}_{timestamp}.json"
            
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(context, f, ensure_ascii=False, indent=2)
                
            logger.info(f"已保存{prefix}上下文到文件: {filename}")
            
        except Exception as e:
            logger.error(f"保存上下文到文件出错: {e}")
    
    def get_context_for_llm(self):
        """
        获取用于LLM的上下文，包括历史消息和系统提示
        
        返回:
            List[Dict]: 格式化为LLM输入的上下文列表
        """
        # 创建上下文副本，避免修改原始历史
        context = []
        
        # 查找摘要消息的位置
        summary_index = -1
        for i, msg in enumerate(self.history):
            if msg["role"] == "system" and msg["content"].startswith("以下是之前对话的摘要"):
                summary_index = i
                break
        
        # 按照以下顺序添加消息：
        # 1. 先添加系统指令消息
        # 2. 再添加摘要消息(如果有)
        # 3. 最后添加摘要后的消息(如果有摘要)或所有 user/assistant 消息(如果没有摘要)
        
        # 第一步：提取系统指令消息
        system_instruction_messages = []
        for msg in self.history:
            if (
                msg["role"] == "system"
                and (msg.get("type") == "instruction" or ("type" not in msg and not msg["content"].startswith("注意：上述") and not "工具结果ID是" in msg["content"] and not msg["content"].startswith("以下是之前对话的摘要")))
            ):
                system_instruction_messages.append({"role": "system", "content": msg["content"]})
        
        # 添加系统指令
        context.extend(system_instruction_messages)
        
        # 第二步：如果有摘要，添加摘要消息，然后只添加摘要后的消息
        if summary_index >= 0:
            # 添加摘要消息（只添加一次）
            context.append(self.history[summary_index])
            
            # 只添加摘要之后的用户和助手消息
            for msg in self.history[summary_index+1:]:
                if msg["role"] in ["user", "assistant"]:
                    context.append(msg)
        else:
            # 没有摘要，添加所有用户和助手消息
            for msg in self.history:
                if msg["role"] in ["user", "assistant"]:
                    context.append(msg)
        
        # 不再单独处理规划文档消息
        
        # 保存上下文到文件
        if self.debug_prompts:
            self._save_context_to_file(context, "llm_context")
            
        return context
    
    def clear(self):
        """清空历史记录，仅保留系统消息"""
        self.history = [msg for msg in self.history if msg["role"] == "system"]
        
    def record_tool_result_id(self, tool_name: str, result_id: str):
        """
        记录工具结果ID - 此方法用于直接添加ID，不再由execute_tool调用
        用于其他地方需要单独记录工具结果ID的情况
        
        参数:
            tool_name: 工具名称
            result_id: 结果ID
        """
        logger.info(f"直接记录工具结果ID: {tool_name}, {result_id}")
        
        message_content = f"注意：上述{tool_name}查询结果的ID是 {result_id}"
        
        # 检查是否已经存在相同的工具结果ID消息
        for msg in self.history:
            if msg["role"] == "system" and result_id in msg["content"]:
                return
                
        # 添加工具结果ID消息到历史记录
        self.history.append({
            "role": "system",
            "content": message_content
        })

    def get_tool_result_ids(self) -> List[Dict[str, str]]:
        """
        获取所有工具结果ID
        
        返回:
            List[Dict[str, str]]: 工具结果ID列表，每项包含tool_name和result_id
        """
        result_ids = []
        
        for msg in self.history:
            if msg["role"] == "system" and msg["content"].startswith("注意：上述") and "工具结果ID是" in msg["content"]:
                # 提取工具名称和结果ID
                tool_name_match = re.search(r"上述(.*?)查询结果的ID是", msg["content"])
                result_id_match = re.search(r"ID是 (.*?)，", msg["content"])
                
                if tool_name_match and result_id_match:
                    tool_name = tool_name_match.group(1)
                    result_id = result_id_match.group(1)
                    
                    result_ids.append({
                        "tool_name": tool_name,
                        "result_id": result_id
                    })
        
        return result_ids 