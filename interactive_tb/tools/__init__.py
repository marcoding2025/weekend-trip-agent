#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
团建推荐系统工具包
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
import json

class Tool(ABC):
    """
    工具抽象基类，所有工具都应该继承自此类
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """工具名称"""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """工具描述"""
        pass
    
    @property
    def parameters(self) -> Dict[str, Dict[str, Any]]:
        """
        工具参数定义，遵循JSON Schema格式
        
        返回:
            Dict: 参数定义字典，格式为 {参数名: {type: 类型, description: 描述, ...}}
        """
        return {}
    
    @abstractmethod
    def execute(self, **kwargs) -> Any:
        """
        执行工具
        
        参数:
            kwargs: 工具参数
            
        返回:
            工具执行结果
        """
        pass
    
    def format_result(self, result: Any, result_id: Optional[str] = None, error: bool = False, message: Optional[str] = None) -> str:
        """
        格式化工具执行结果为统一的标准格式
        
        参数:
            result: 工具执行的原始结果
            result_id: 结果缓存ID（可选）
            error: 是否发生错误
            message: 自定义消息（可选）
            
        返回:
            str: 格式化后的结果，包含人类可读的文本和标准JSON格式
        """
        # 构建标准格式的结果字典
        result_dict = {
            "type": "tool_result",
            "tool": self.name,
            "error": error
        }
        
        # 添加结果ID（如果有），但不再自动添加提示信息
        if result_id:
            result_dict["result_id"] = result_id
        
        # 处理结果内容
        if isinstance(result, dict):
            # 如果结果已经是字典，直接作为result字段
            result_dict["result"] = result
        elif isinstance(result, (list, tuple)):
            # 如果是列表或元组，转换为列表
            result_dict["result"] = list(result)
        else:
            # 其他类型转换为字符串
            result_dict["result"] = str(result)
        
        # 添加消息
        result_dict["message"] = message if message else str(result)
        
        # 如果发生错误，确保消息中包含错误信息
        if error and not message:
            result_dict["message"] = f"执行出错: {str(result)}"
        
        # 返回格式化的字符串（包含可读文本和JSON）
        return f"{result_dict['message']}\n\n```json\n{json.dumps(result_dict, ensure_ascii=False, indent=2)}\n```"

# 导出工具类
from .xhs_search import XHSSearchTool
from .context_access import ContextAccessTool
from .weather import WeatherTool
from .baidu_route import BaiduRouteTool
from .baidu_poi import BaiduPOITool
from .planning_doc_tool import PlanningDocTool
from .plan_document import PlanDocumentTool