#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
工具结果缓存管理器
负责临时存储和检索工具执行结果
"""

import os
import json
import tempfile
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

# 配置日志
logger = logging.getLogger(__name__)

class ToolResultCache:
    """工具结果缓存管理器"""
    
    def __init__(self):
        """初始化缓存管理器"""
        # 获取当前文件的上级（即项目根目录）
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
        self.base_dir = os.path.join(project_root, "cache")
        self.templates_dir = os.path.join(self.base_dir, "templates")
        self.results_dir = os.path.join(self.base_dir, "tool_results")
        
        # 确保目录存在
        os.makedirs(self.templates_dir, exist_ok=True)
        os.makedirs(os.path.join(self.results_dir, "xhs_search"), exist_ok=True)
        os.makedirs(os.path.join(self.results_dir, "other_tools"), exist_ok=True)
        
        # 初始化模板
        self._init_templates()
        
        logger.info(f"工具结果缓存初始化完成，基础目录: {self.base_dir}")
    
    def _init_templates(self):
        """初始化模板文件"""
        templates = {
            "output_format": {
                "name": "output_format",
                "content": """# 方案输出模板
```
## 【场所名称】

- **类别**：餐饮/娱乐/餐饮&娱乐
- **活动类型**：[颗粒度适中的关键词，如"重庆火锅"、"室内攀岩"，避免过于宽泛的描述如"晚餐"、"室内活动"]
- **场地类型**：室内/户外
- **适合人数**：[数字范围]（确定信息，原文表述为"XXXX"）/（推断信息，基于XXXX推测）
- **人均价格**：[具体金额]（确定信息，原文表述为"XXXX"）/（推断信息，基于XXXX推测）
- **活动时长**：[小时数]（确定信息，原文表述为"XXXX"）/（推断信息，基于XXXX推测）
- **地理位置**：[具体地点]（确定信息，原文表述为"XXXX"）/（推断信息，基于XXXX推测）
- **特色描述**：[如餐饮类的菜式、娱乐活动的玩法、环境的亮点等]（确定信息，原文表述为"XXXX"）/（推断信息，基于XXXX推测）
- **推荐理由**：[说明为何推荐此场所/活动，可基于普世标准（如受欢迎、有特色、评价好）或与用户需求的匹配度]
- **注意事项**：[如场地限制、预定信息、特殊要求等]（确定信息，原文表述为"XXXX"）/（推断信息，基于XXXX推测）
- **信息来源**：[完整小红书链接，格式为 https://www.xiaohongshu.com/explore/xxxxxxx?xsec_token=xxxxx]
```
"""
            }
        }
        
        # 检查并创建模板文件
        for name, template in templates.items():
            template_file = os.path.join(self.templates_dir, f"{name}.json")
            if not os.path.exists(template_file):
                with open(template_file, "w", encoding="utf-8") as f:
                    json.dump(template, f, ensure_ascii=False, indent=2)
                logger.info(f"创建模板文件: {name}")
            else:
                logger.debug(f"模板文件已存在: {name}")
    
    def save_tool_result(self, tool_name: str, result_data: Dict, result_id: Optional[str] = None) -> str:
        """
        保存工具执行结果
        
        参数:
            tool_name: 工具名称
            result_data: 结果数据
            result_id: 可选的结果ID，如果为None则自动生成
            
        返回:
            str: 结果ID
        """
        # 确定工具结果目录
        if tool_name.lower() == "小红书搜索工具" or tool_name.lower() == "xhs_search":
            tool_dir = os.path.join(self.results_dir, "xhs_search")
        else:
            tool_dir = os.path.join(self.results_dir, "other_tools")
        
        # 确保目录存在
        os.makedirs(tool_dir, exist_ok=True)
        
        # 生成结果ID (如果未提供)
        if result_id is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            result_id = f"{timestamp}_{tool_name.lower().replace(' ', '_')}"
        
        # 保存结果
        result_file = os.path.join(tool_dir, f"{result_id}.json")
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"保存工具结果: {tool_name}, ID: {result_id}")
        return result_id
    
    def load_tool_result(self, tool_name: str, result_id: str) -> Optional[Dict]:
        """
        加载工具执行结果
        
        参数:
            tool_name: 工具名称
            result_id: 结果ID
            
        返回:
            Optional[Dict]: 结果数据，如果不存在则返回None
        """
        # 确定工具结果目录
        if tool_name.lower() == "小红书搜索工具" or tool_name.lower() == "xhs_search":
            tool_dir = os.path.join(self.results_dir, "xhs_search")
        else:
            tool_dir = os.path.join(self.results_dir, "other_tools")
        
        # 尝试加载结果
        result_file = os.path.join(tool_dir, f"{result_id}.json")
        if os.path.exists(result_file):
            try:
                with open(result_file, "r", encoding="utf-8") as f:
                    result_data = json.load(f)
                logger.info(f"加载工具结果: {tool_name}, ID: {result_id}")
                return result_data
            except Exception as e:
                logger.error(f"加载工具结果出错: {e}")
                return None
        else:
            logger.warning(f"工具结果不存在: {tool_name}, ID: {result_id}")
            return None
    
    def get_template(self, template_name: str) -> Optional[str]:
        """
        获取模板内容
        
        参数:
            template_name: 模板名称
            
        返回:
            Optional[str]: 模板内容，如果不存在则返回None
        """
        template_file = os.path.join(self.templates_dir, f"{template_name}.json")
        if os.path.exists(template_file):
            try:
                with open(template_file, "r", encoding="utf-8") as f:
                    template_data = json.load(f)
                content = template_data.get("content", "")
                verification_tips = template_data.get("verification_tips", "")
                
                # 如果存在校验提示，追加到内容后
                if verification_tips:
                    return f"{content}\n\n{verification_tips}"
                else:
                    return content
            except Exception as e:
                logger.error(f"读取模板文件出错: {e}")
                return None
        else:
            logger.warning(f"模板不存在: {template_name}")
            return None
    
    def list_templates(self) -> List[str]:
        """列出所有可用模板名称"""
        templates = []
        for file in os.listdir(self.templates_dir):
            if file.endswith('.json'):
                templates.append(file.replace('.json', ''))
        return templates
    
    def list_tool_results(self, tool_name: Optional[str] = None, limit: int = 5) -> List[str]:
        """
        列出最近的工具执行结果ID
        
        参数:
            tool_name: 可选的工具名称过滤
            limit: 最大结果数量
            
        返回:
            List[str]: 结果ID列表
        """
        results = []
        
        # 确定要搜索的目录
        if tool_name and (tool_name.lower() == "小红书搜索工具" or tool_name.lower() == "xhs_search"):
            dirs_to_search = [os.path.join(self.results_dir, "xhs_search")]
        elif tool_name:
            dirs_to_search = [os.path.join(self.results_dir, "other_tools")]
        else:
            dirs_to_search = [
                os.path.join(self.results_dir, "xhs_search"),
                os.path.join(self.results_dir, "other_tools")
            ]
        
        # 搜索文件
        for dir_path in dirs_to_search:
            if os.path.exists(dir_path):
                # 按修改时间排序
                files = sorted(
                    [f for f in os.listdir(dir_path) if f.endswith('.json')],
                    key=lambda x: os.path.getmtime(os.path.join(dir_path, x)),
                    reverse=True
                )
                
                # 添加结果ID
                for file in files[:limit]:
                    results.append(file.replace('.json', ''))
        
        return results[:limit]  # 确保不超过limit

# 测试代码
if __name__ == "__main__":
    # 设置日志级别
    logging.basicConfig(level=logging.DEBUG)
    
    # 创建缓存管理器
    cache = ToolResultCache()
    
    # 测试保存结果
    test_data = {"test": "data", "items": [1, 2, 3]}
    result_id = cache.save_tool_result("test_tool", test_data)
    
    # 测试加载结果
    loaded_data = cache.load_tool_result("test_tool", result_id)
    print(f"加载的数据: {loaded_data}")
    
    # 测试列出模板
    templates = cache.list_templates()
    print(f"可用模板: {templates}")
    
    # 测试获取模板
    template = cache.get_template("output_format")
    print(f"模板内容: {template[:50]}...")  # 只打印前50个字符
    
    # 测试列出结果
    results = cache.list_tool_results()
    print(f"最近结果: {results}") 