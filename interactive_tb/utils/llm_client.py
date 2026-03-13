#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import json
import requests
import logging
import re
import uuid
from datetime import datetime
from dotenv import load_dotenv
from typing import Dict, List, Any, Optional, Tuple, Callable

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 加载环境变量
load_dotenv()

class LLMClient:
    """
    LLM客户端类，负责与DeepSeek API进行通信
    """
    
    def __init__(self):
        """
        初始化LLM客户端
        """
        self.api_url = os.getenv("LLM_API_URL", "https://api.deepseek.com/v1")
        self.api_key = os.getenv("LLM_API_KEY")
        self.model = os.getenv("LLM_MODEL", "deepseek-chat")
        
        if not self.api_key:
            logger.warning("未设置LLM_API_KEY环境变量")
    
    def get_response(self, messages, temperature=0.5, max_tokens=3000):
        """
        发送请求给DeepSeek API并获取响应
        
        参数:
            messages: 对话历史列表，每项包含role和content
            temperature: 温度参数，控制随机性，越低越确定
            max_tokens: 最大生成token数
            
        返回:
            LLM生成的回复文本
        """
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
            
            # 简化：直接发送消息，不做格式验证
            # 移除了标准function-calling格式支持，将统一使用文本格式的工具调用
            data = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens
            }
            
            response = requests.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=data
            )
            
            if response.status_code != 200:
                logger.error(f"API请求失败: {response.status_code}, {response.text}")
                return f"API请求失败: {response.status_code}, {response.text}"
                
            result = response.json()
            return result["choices"][0]["message"]["content"]
            
        except Exception as e:
            logger.error(f"调用LLM API出错: {e}")
            return f"获取响应失败: {e}" 
            
    def get_stream_response(self, messages, temperature=0.5, max_tokens=3000, callback=None, interrupt_check=None):
        """
        以流式方式发送请求给DeepSeek API并实时获取响应
        
        参数:
            messages: 对话历史列表，每项包含role和content
            temperature: 温度参数，控制随机性，越低越确定
            max_tokens: 最大生成token数
            callback: 回调函数，用于处理每个token片段，接收(token, is_finished)两个参数
            interrupt_check: 可选的中断检查回调函数，返回True时中断流式处理
            
        返回:
            完整的LLM生成文本
        """
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
            
            # 简化：直接发送消息，不做格式验证
            # 移除了标准function-calling格式支持
            data = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": True  # 启用流式响应
            }
            
            # 发送流式请求
            response = requests.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=data,
                stream=True
            )
            
            if response.status_code != 200:
                error_msg = f"API请求失败: {response.status_code}, {response.text}"
                logger.error(error_msg)
                if callback:
                    callback(error_msg, True)
                return error_msg
            
            # 收集完整响应
            full_response = ""
            # 用于累积可能的JSON片段
            json_buffer = ""
            # 标记是否在JSON模式中
            in_json_mode = False
            # JSON开始和结束标记
            json_start_marker = "```json"
            json_end_marker = "```"
            
            # 处理流式响应
            for line in response.iter_lines():
                # 检查是否需要中断处理
                if interrupt_check and interrupt_check():
                    logger.info("检测到中断条件，主动终止流式请求")
                    if callback:
                        callback({"type": "interrupt", "content": ""}, True)  # 通知流结束
                    response.close()  # 主动关闭连接
                    break
                    
                if not line:
                    continue
                    
                # 移除 "data: " 前缀
                line = line.decode('utf-8')
                if not line.startswith('data: '):
                    continue
                    
                line = line[6:]  # 移除 "data: "
                
                # 处理结束标记
                if line == "[DONE]":
                    if callback:
                        callback({"type": "end", "content": ""}, True)  # 通知流结束
                    break
                
                try:
                    data = json.loads(line)
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    
                    if content:
                        full_response += content
                        
                        # 检查是否进入或退出JSON模式
                        if json_start_marker in content and not in_json_mode:
                            # 进入JSON模式
                            in_json_mode = True
                            json_buffer = ""
                            parts = content.split(json_start_marker)
                            
                            # 处理JSON开始前的内容
                            if parts[0]:
                                if callback:
                                    callback({"type": "thinking", "content": parts[0]}, False)
                            
                            # 开始收集JSON
                            if len(parts) > 1:
                                json_buffer += parts[1]
                        
                        elif in_json_mode:
                            # 已经在JSON模式中
                            if json_end_marker in content:
                                # 找到JSON结束标记
                                parts = content.split(json_end_marker)
                                json_buffer += parts[0]
                                
                                # 尝试解析完整的JSON
                                try:
                                    json_content = json_buffer.strip()
                                    tool_call = json.loads(json_content)
                                    
                                    # 发送工具调用消息
                                    if callback:
                                        callback({"type": "tool_call", "content": tool_call}, False)
                                    
                                except json.JSONDecodeError:
                                    # JSON解析失败，可能是不完整的
                                    logger.warning(f"无法解析工具调用JSON: {json_buffer}")
                                    if callback:
                                        callback({"type": "error", "content": f"无法解析工具调用: {json_buffer}"}, False)
                                
                                # 退出JSON模式
                                in_json_mode = False
                                
                                # 处理JSON结束后的内容
                                if len(parts) > 1 and parts[1]:
                                    if callback:
                                        callback({"type": "thinking", "content": parts[1]}, False)
                            else:
                                # 继续收集JSON
                                json_buffer += content
                        else:
                            # 普通内容
                            if callback:
                                # 检查是否是思考、回应等不同类型的内容
                                msg_type = self._detect_message_type(content, full_response)
                                callback({"type": msg_type, "content": content}, False)
                except Exception as e:
                    logger.warning(f"解析流式响应片段出错: {e}, line: {line}")
            
            return full_response
            
        except Exception as e:
            error_msg = f"调用流式LLM API出错: {e}"
            logger.error(error_msg)
            if callback:
                callback({"type": "error", "content": error_msg}, True)  # 通知出错
            return error_msg
    
    def _detect_message_type(self, content: str, full_text: str) -> str:
        """
        检测消息类型
        
        参数:
            content: 当前文本块
            full_text: 累积的完整文本
            
        返回:
            str: 消息类型 (thinking, response, tool_call, tool_result)
        """
        # 检查是否包含思考标记
        if "思考:" in content or "思考：" in content:
            return "thinking"
        
        # 检查是否包含回应标记
        if "回应:" in content or "回应：" in content:
            return "response"
        
        # 检查是否包含观察标记
        if "观察:" in content or "观察：" in content:
            return "tool_result"
            
        # 默认为思考类型
        return "thinking"
    
    def extract_tool_call(self, text: str) -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        从文本中提取工具调用
        
        参数:
            text: 要分析的文本
            
        返回:
            Optional[Tuple[str, Dict[str, Any]]]: (工具名称, 参数字典) 或 None
        """
        # 尝试查找JSON格式的工具调用
        json_pattern = r'```json\s*({.*?})\s*```'
        json_matches = re.findall(json_pattern, text, re.DOTALL)
        
        for json_str in json_matches:
            try:
                tool_call = json.loads(json_str)
                if isinstance(tool_call, dict) and 'tool' in tool_call and 'parameters' in tool_call:
                    return tool_call['tool'], tool_call['parameters']
            except json.JSONDecodeError:
                continue
        
        # 如果没有找到JSON格式，尝试查找旧格式
        old_pattern = r'【使用工具: ([^,]+), (.+?)】'
        old_match = re.search(old_pattern, text, re.DOTALL)
        
        if old_match:
            tool_name = old_match.group(1).strip()
            params_text = old_match.group(2).strip()
            
            # 尝试解析参数
            try:
                # 首先尝试作为JSON解析
                if params_text.startswith('{') and params_text.endswith('}'):
                    params = json.loads(params_text)
                else:
                    # 否则尝试解析键值对格式
                    params = {}
                    param_pairs = re.findall(r'([^:,]+): ([^,]+)(?:,|$)', params_text)
                    for key, value in param_pairs:
                        key = key.strip()
                        value = value.strip().strip('"\'')
                        params[key] = value
                
                return tool_name, params
                
            except Exception as e:
                logger.error(f"解析工具参数出错: {e}, 原始参数文本: {params_text}")
        
        return None
    
    def extract_references(self, generated_text, original_data):
        """
        提取并验证生成内容中的引用
        
        参数:
            generated_text: LLM生成的文本
            original_data: 原始小红书数据列表
            
        返回:
            验证后的文本，包含完整有效的引用
        """
        # 构建原始数据的URL映射，方便查找
        url_map = {}
        note_id_map = {}  # 添加note_id映射
        
        for item in original_data:
            if "note_url" in item and item["note_url"]:
                url_map[item["note_url"]] = item
                
                # 保存note_id到映射
                if "note_id" in item:
                    note_id_map[item["note_id"]] = item
                
                # 处理小红书URL的不同格式
                if "xiaohongshu.com/explore/" in item["note_url"]:
                    # 提取小红书note_id
                    try:
                        url_parts = item["note_url"].split("xiaohongshu.com/explore/")
                        if len(url_parts) > 1:
                            note_id = url_parts[1].split("?")[0]
                            note_id_map[note_id] = item
                    except Exception as e:
                        logger.warning(f"解析小红书URL出错: {e}")
                
                # 考虑URL可能被截断的情况
                for i in range(len(item["note_url"]) - 10):
                    partial_url = item["note_url"][:-(i+1)]
                    if len(partial_url) > 15:  # 确保部分URL有意义
                        url_map[partial_url] = item
        
        # 支持多种引用格式
        reference_patterns = [
            r'信息来源：\[(http[^\]]+)\]',
            r'信息来源：（(http[^）]+)）',
            r'信息来源：\((http[^\)]+)\)',
            r'来源：\[(http[^\]]+)\]',
            r'来源：（(http[^）]+)）',
            r'来源：\((http[^\)]+)\)',
            r'信息来源：([a-zA-Z0-9]+)',  # 针对仅有ID的情况
        ]
        
        # 遍历所有引用格式进行处理
        for pattern in reference_patterns:
            references = re.findall(pattern, generated_text)
            
            # 遍历找到的引用
            for ref_url in references:
                # 查找匹配的完整URL
                full_url = None
                matching_item = None
                
                # 直接匹配
                if ref_url in url_map:
                    full_url = ref_url
                    matching_item = url_map[ref_url]
                # 检查是否是note_id
                elif ref_url in note_id_map:
                    matching_item = note_id_map[ref_url]
                    full_url = matching_item.get("note_url", "")
                else:
                    # 尝试查找部分匹配
                    for url in url_map.keys():
                        if url in ref_url or ref_url in url:
                            full_url = url
                            matching_item = url_map[url]
                            break
                    
                    # 如果还没找到，尝试检查ref_url是否包含note_id
                    if not matching_item and "xiaohongshu.com/explore/" in ref_url:
                        try:
                            url_parts = ref_url.split("xiaohongshu.com/explore/")
                            if len(url_parts) > 1:
                                note_id = url_parts[1].split("?")[0]
                                if note_id in note_id_map:
                                    matching_item = note_id_map[note_id]
                                    full_url = matching_item.get("note_url", "")
                        except Exception as e:
                            logger.warning(f"解析引用URL中的note_id出错: {e}")
                
                # 替换为完整URL
                if matching_item:
                    complete_url = matching_item.get("note_url", full_url)
                    
                    # 根据不同的匹配格式替换
                    if "信息来源：[" in generated_text:
                        generated_text = generated_text.replace(
                            f"信息来源：[{ref_url}]", 
                            f"信息来源：[{complete_url}]"
                        )
                    elif "信息来源：（" in generated_text:
                        generated_text = generated_text.replace(
                            f"信息来源：（{ref_url}）", 
                            f"信息来源：（{complete_url}）"
                        )
                    elif "信息来源：(" in generated_text:
                        generated_text = generated_text.replace(
                            f"信息来源：({ref_url})", 
                            f"信息来源：({complete_url})"
                        )
                    elif "来源：[" in generated_text:
                        generated_text = generated_text.replace(
                            f"来源：[{ref_url}]", 
                            f"来源：[{complete_url}]"
                        )
                    elif "来源：（" in generated_text:
                        generated_text = generated_text.replace(
                            f"来源：（{ref_url}）", 
                            f"来源：（{complete_url}）"
                        )
                    elif "来源：(" in generated_text:
                        generated_text = generated_text.replace(
                            f"来源：({ref_url})", 
                            f"来源：({complete_url})"
                        )
                    else:
                        # 针对仅ID情况
                        generated_text = generated_text.replace(
                            f"信息来源：{ref_url}", 
                            f"信息来源：[{complete_url}]"
                        )
                    
                    logger.info(f"替换URL: {ref_url} -> {complete_url}")
        
        # 额外检查是否有包含小红书链接但未被检测到的情况
        additional_check = re.findall(r'(https?://www\.xiaohongshu\.com/explore/[a-zA-Z0-9]+)', generated_text)
        for url in additional_check:
            # 提取note_id
            try:
                url_parts = url.split("xiaohongshu.com/explore/")
                if len(url_parts) > 1:
                    note_id = url_parts[1].split("?")[0]
                    if note_id in note_id_map:
                        matching_item = note_id_map[note_id]
                        complete_url = matching_item.get("note_url", "")
                        if complete_url and url != complete_url:
                            generated_text = generated_text.replace(url, complete_url)
                            logger.info(f"额外检查替换URL: {url} -> {complete_url}")
            except Exception as e:
                logger.warning(f"额外检查解析URL出错: {e}")
        
        return generated_text 