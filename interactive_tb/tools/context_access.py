#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
上下文访问工具
用于获取模板和历史工具执行结果
"""

import os
import json
import tempfile
import logging
from typing import Dict, Any, List, Optional

from . import Tool
from ..utils.tool_cache import ToolResultCache
from .xhs_search import XHSSearchTool

# 配置日志
logger = logging.getLogger(__name__)
# 将日志级别设置为WARNING，只输出警告和错误信息
logger.setLevel(logging.WARNING)

class ContextAccessTool(Tool):
    """上下文访问工具，用于获取模板和历史工具结果"""
    
    @property
    def name(self) -> str:
        return "上下文访问工具"
    
    @property
    def description(self) -> str:
        return "获取模板或历史工具执行结果，补充当前上下文"
    
    def __init__(self):
        """初始化上下文访问工具"""
        self.tool_cache = ToolResultCache()
        logger.debug("上下文访问工具初始化完成")
    
    def execute(self, action: str = None, resource_type: str = None, 
                resource_id: str = None, **kwargs) -> str:
        """
        执行上下文访问
        
        参数:
            action: 操作类型 (get_template/read_tool_result/list_resources)
            resource_type: 资源类型 (template_name或tool_name)
            resource_id: 资源ID (template_id或execution_id)
        """
        try:
            if action == "get_template":
                # 获取模板内容
                result = self._get_template(resource_type)
                # 改为返回标准格式，同时保留原始参数信息
                # 将参数信息放入result字段而不是parameters
                return self.format_result(
                    {
                        "content": result,
                        "action": action,
                        "resource_type": resource_type
                    },
                    message=result
                )
            elif action == "read_tool_result":
                # 直接返回工具结果，不再包装
                result = self._read_tool_result(resource_type, resource_id)
                return result
            elif action == "list_resources":
                result = self._list_available_resources()
                return self.format_result(
                    result,
                    message="可用资源列表"
                )
            else:
                return self.format_result(
                    "未知操作类型，可用操作: get_template, read_tool_result, list_resources",
                    error=True
                )
        except Exception as e:
            logger.error(f"上下文访问出错: {e}")
            return self.format_result(
                str(e),
                error=True,
                message=f"上下文访问失败: {str(e)}"
            )
    
    def _get_template(self, template_name: str) -> str:
        """获取指定模板"""
        # 获取模板内容
        template_content = self.tool_cache.get_template(template_name)
        
        if template_content:
            return template_content
        else:
            # 列出可用模板
            available_templates = self.tool_cache.list_templates()
            raise ValueError(f"模板 '{template_name}' 不存在。可用模板: {', '.join(available_templates)}")
    
    def _read_tool_result(self, tool_name: str, result_id: str) -> Any:
        """读取工具执行结果"""
        # 加载工具结果
        result_data = self.tool_cache.load_tool_result(tool_name, result_id)
        
        if result_data:
            # 如果是小红书搜索结果，使用专用格式化方法
            if tool_name.lower() == "小红书搜索工具" or tool_name.lower() == "xhs_search":
                try:
                    # 创建XHSSearchTool实例格式化结果
                    xhs_tool = XHSSearchTool()
                    return xhs_tool._format_results(result_data)
                except Exception as e:
                    logger.error(f"格式化小红书搜索结果出错: {e}")
                    # 如果格式化失败，返回原始JSON
                    return result_data
            # 如果是POI查询工具结果，使用专用格式化方法
            elif tool_name.lower() == "poi查询工具" or tool_name.lower() == "baidupoi":
                try:
                    from .baidu_poi import BaiduPOITool
                    poi_tool = BaiduPOITool()
                    # 判断是否是模糊搜索结果
                    is_suggestion = result_data.get("fuzzy", False)
                    return poi_tool.format_poi_info(result_data["result"], is_suggestion=is_suggestion)
                except Exception as e:
                    logger.error(f"格式化POI查询结果出错: {e}")
                    # 如果格式化失败，返回原始JSON
                    return result_data
            # 如果是路线规划工具结果，使用专用格式化方法
            elif tool_name.lower() == "路线规划工具" or tool_name.lower() == "baiduroute":
                try:
                    from .baidu_route import BaiduRouteTool
                    route_tool = BaiduRouteTool()
                    # 获取所有交通方式的结果
                    results = []
                    for mode, route_info in result_data["results"].items():
                        formatted_route = route_tool.format_route(route_info)
                        results.append(formatted_route)
                    return "\n\n".join(results)
                except Exception as e:
                    logger.error(f"格式化路线规划结果出错: {e}")
                    # 如果格式化失败，返回原始JSON
                    return result_data
            # 如果是天气预报工具结果，使用专用格式化方法
            elif tool_name.lower() == "天气预报工具" or tool_name.lower() == "weather":
                try:
                    from .weather import WeatherTool
                    weather_tool = WeatherTool()
                    return weather_tool._format_forecast_weather(result_data)
                except Exception as e:
                    logger.error(f"格式化天气预报结果出错: {e}")
                    # 如果格式化失败，返回原始JSON
                    return result_data
            else:
                # 其他工具结果直接返回
                return result_data
        else:
            raise ValueError(f"找不到执行ID为 '{result_id}' 的{tool_name}结果")
    
    def _list_available_resources(self) -> Dict[str, List[str]]:
        """列出所有可用资源"""
        templates = self.tool_cache.list_templates()
        tool_results = self.tool_cache.list_tool_results()
        
        return {
            "templates": templates,
            "tool_results": tool_results
        }

# 测试代码
if __name__ == "__main__":
    # 设置日志级别
    logging.basicConfig(level=logging.DEBUG)
    
    # 创建工具
    tool = ContextAccessTool()
    
    # 测试列出资源
    print(tool.execute(action="list_resources"))
    
    # 测试获取模板
    print(tool.execute(action="get_template", resource_type="output_format")) 