#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
用户偏好提取器
用于从方案文档和对话上下文中提取用户偏好和活动类型信息，并持久化存储
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import re
from pathlib import Path
import uuid

from .llm_client import LLMClient

# 配置日志
logger = logging.getLogger(__name__)

class PreferenceExtractor:
    """
    用户偏好提取器类，负责从方案文档和对话上下文中提取用户偏好和活动类型
    信息，并将其持久化存储，用于后续推荐
    """
    
    def __init__(self):
        """初始化偏好提取器"""
        self.llm_client = LLMClient()
        
        # 创建存储目录
        root_dir = Path(__file__).parent.parent.parent
        self.preferences_dir = os.path.join(root_dir, "results", "user_preferences")
        self.activities_dir = os.path.join(root_dir, "results", "activity_types")
        
        # 确保目录存在
        os.makedirs(self.preferences_dir, exist_ok=True)
        os.makedirs(self.activities_dir, exist_ok=True)
        
        # 索引文件路径
        self.preferences_index = os.path.join(self.preferences_dir, "preferences_index.json")
        self.activities_index = os.path.join(self.activities_dir, "activities_index.json")
        
        # 初始化索引文件
        self._init_index_files()
    
    def _init_index_files(self):
        """初始化索引文件"""
        # 初始化偏好索引
        if not os.path.exists(self.preferences_index):
            with open(self.preferences_index, "w", encoding="utf-8") as f:
                json.dump({"preferences": []}, f, ensure_ascii=False, indent=2)
        
        # 初始化活动类型索引
        if not os.path.exists(self.activities_index):
            with open(self.activities_index, "w", encoding="utf-8") as f:
                json.dump({"activities": []}, f, ensure_ascii=False, indent=2)
    
    def extract_from_plan(self, plan_id: str, plan_content: str, context_data: List) -> Dict[str, Any]:
        """
        从方案内容和对话上下文中提取用户偏好和活动类型
        
        参数:
            plan_id: 方案ID
            plan_content: 方案文档内容
            context_data: 相关的对话上下文数据
        
        返回:
            包含提取结果的字典
        """
        try:
            logger.info(f"开始为方案 {plan_id} 提取用户偏好和活动类型")
            
            # 构造提取提示
            prompt = self._build_extraction_prompt(plan_id, plan_content, context_data)
            
            # 调用LLM提取
            extraction_result = self.llm_client.get_response(
                messages=[
                    {"role": "system", "content": "你是一个专业的用户偏好和活动类型提取助手。根据提供的方案文档和对话上下文，提取用户的偏好信息和活动类型。按照指定格式返回JSON结果。"},
                    {"role": "user", "content": prompt}
                ]
            )
            
            # 解析LLM返回结果
            result = self._parse_extraction_result(extraction_result)
            
            if result["success"]:
                # 保存提取结果
                self._save_preferences(plan_id, result.get("preferences", []))
                self._save_activities(plan_id, result.get("activities", []))
                logger.info(f"方案 {plan_id} 的偏好和活动类型提取成功")
            else:
                logger.warning(f"方案 {plan_id} 的偏好和活动类型提取失败: {result.get('error')}")
            
            return result
        except Exception as e:
            logger.error(f"提取方案 {plan_id} 偏好时出错: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _build_extraction_prompt(self, plan_id: str, plan_content: str, context_data: List) -> str:
        """构造提取提示"""
        # 从上下文数据中提取用户消息
        user_messages = []
        if context_data:
            for msg in context_data:
                if isinstance(msg, dict) and msg.get("role") == "user":
                    user_messages.append(msg.get("content", ""))
        
        user_context = "\n\n".join(user_messages) if user_messages else "无可用的用户对话内容"
        
        prompt = f"""# 任务：从团建方案和对话内容中提取用户偏好和活动类型

## 方案ID
{plan_id}

## 方案内容
{plan_content}

## 用户对话上下文
{user_context}

## 指令
请从以上内容中提取以下两类信息：

1. **用户的偏好信息**：包括但不限于餐饮偏好、活动偏好、交通偏好、住宿偏好、风险承受度等。
   - 应具体明确（如"不喜欢辣食"，而非"有饮食禁忌"）
   - 应包含用户明确表达或从对话中推断出的各类偏好

2. **活动类型**：提取方案中包含的活动类型，颗粒度适中，如"重庆火锅"、"室内攀岩"，避免过于宽泛的描述如"晚餐"、"室内活动"。
   - 为每个活动类型添加适当的分类
   - 可能的场地类型（室内/室外/线上等）

## 输出格式
请以JSON格式返回结果，结构如下：

```json
{{
  "preferences": [
    {{
      "preference_id": "唯一ID",
      "type": "偏好类型，如'饮食'、'活动'、'交通'等",
      "preference": "具体偏好内容",
      "source": "来源（'明确表达'或'推断得出'）"
    }}
  ],
  "activities": [
    {{
      "activity_id": "唯一ID",
      "category": "活动类别，如'餐饮'、'运动'、'休闲'等",
      "activity_type": "具体活动类型，如'重庆火锅'、'室内攀岩'",
      "location_type": "活动场地类型，如'室内'、'室外'、'线上'"
    }}
  ]
}}
```

请确保：
1. 返回的JSON格式正确，可被解析
2. 每个偏好和活动类型都有唯一ID
3. 提取的内容真实反映用户偏好和方案活动，不要生成不存在的内容
4. 仅保留JSON对象，不要包含其他说明文字
"""
        return prompt
    
    def _parse_extraction_result(self, extraction_result: str) -> Dict[str, Any]:
        """解析LLM返回的提取结果"""
        try:
            # 尝试找到并提取JSON部分
            json_match = re.search(r'```json\s*(.*?)\s*```', extraction_result, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                # 如果没有Markdown代码块，尝试直接解析整个字符串
                json_str = extraction_result
            
            # 去除可能存在的非JSON内容
            json_str = self._clean_json_string(json_str)
            
            # 解析JSON
            extracted_data = json.loads(json_str)
            
            # 验证结果格式
            if not isinstance(extracted_data, dict):
                return {
                    "success": False,
                    "error": "返回结果不是有效的JSON对象"
                }
            
            preferences = extracted_data.get("preferences", [])
            activities = extracted_data.get("activities", [])
            
            # 确保每个偏好和活动都有唯一ID
            for pref in preferences:
                if "preference_id" not in pref or not pref["preference_id"]:
                    pref["preference_id"] = str(uuid.uuid4())
            
            for act in activities:
                if "activity_id" not in act or not act["activity_id"]:
                    act["activity_id"] = str(uuid.uuid4())
            
            return {
                "success": True,
                "preferences": preferences,
                "activities": activities
            }
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}\n原始内容: {extraction_result}")
            return {
                "success": False,
                "error": f"提取结果不是有效的JSON: {str(e)}"
            }
        except Exception as e:
            logger.error(f"解析提取结果时出错: {e}")
            return {
                "success": False,
                "error": f"解析提取结果时出错: {str(e)}"
            }
    
    def _clean_json_string(self, json_str: str) -> str:
        """清理JSON字符串，去除非JSON内容"""
        # 尝试查找JSON对象的起始和结束
        start_pos = json_str.find('{')
        end_pos = json_str.rfind('}')
        
        if start_pos != -1 and end_pos != -1 and end_pos > start_pos:
            return json_str[start_pos:end_pos+1]
        
        return json_str
    
    def _save_preferences(self, plan_id: str, preferences: List[Dict[str, Any]]) -> None:
        """保存提取的用户偏好"""
        if not preferences:
            logger.info(f"方案 {plan_id} 没有提取到用户偏好")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(self.preferences_dir, f"preferences_{plan_id}_{timestamp}.json")
        
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump({
                    "plan_id": plan_id,
                    "extraction_time": timestamp,
                    "preferences": preferences
                }, f, ensure_ascii=False, indent=2)
            
            logger.info(f"用户偏好已保存到 {file_path}")
            
            # 更新汇总文件
            self._update_preferences_summary(preferences)
        except Exception as e:
            logger.error(f"保存用户偏好出错: {e}")
    
    def _save_activities(self, plan_id: str, activities: List[Dict[str, Any]]) -> None:
        """保存提取的活动类型"""
        if not activities:
            logger.info(f"方案 {plan_id} 没有提取到活动类型")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(self.activities_dir, f"activities_{plan_id}_{timestamp}.json")
        
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump({
                    "plan_id": plan_id,
                    "extraction_time": timestamp,
                    "activities": activities
                }, f, ensure_ascii=False, indent=2)
            
            logger.info(f"活动类型已保存到 {file_path}")
            
            # 更新汇总文件
            self._update_activities_summary(activities)
        except Exception as e:
            logger.error(f"保存活动类型出错: {e}")
    
    def _update_preferences_summary(self, new_preferences: List[Dict[str, Any]]) -> None:
        """更新用户偏好汇总文件"""
        summary_file = os.path.join(self.preferences_dir, "preferences_summary.json")
        
        try:
            # 读取现有汇总
            existing_preferences = []
            if os.path.exists(summary_file):
                with open(summary_file, "r", encoding="utf-8") as f:
                    try:
                        data = json.load(f)
                        existing_preferences = data.get("preferences", [])
                    except json.JSONDecodeError:
                        logger.warning(f"偏好汇总文件格式错误，将创建新文件")
            
            # 合并偏好，避免重复
            preference_map = {p.get("preference_id"): p for p in existing_preferences}
            
            for pref in new_preferences:
                pref_id = pref.get("preference_id")
                pref_content = pref.get("preference", "").lower()
                
                # 检查是否有内容重复的偏好
                duplicate = False
                for existing_id, existing_pref in preference_map.items():
                    if existing_pref.get("preference", "").lower() == pref_content:
                        duplicate = True
                        break
                
                if not duplicate:
                    preference_map[pref_id] = pref
            
            # 保存更新后的汇总
            with open(summary_file, "w", encoding="utf-8") as f:
                json.dump({
                    "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "preferences": list(preference_map.values())
                }, f, ensure_ascii=False, indent=2)
            
            logger.info(f"用户偏好汇总已更新，共 {len(preference_map)} 项")
        except Exception as e:
            logger.error(f"更新用户偏好汇总出错: {e}")
    
    def _update_activities_summary(self, new_activities: List[Dict[str, Any]]) -> None:
        """更新活动类型汇总文件"""
        summary_file = os.path.join(self.activities_dir, "activities_summary.json")
        
        try:
            # 读取现有汇总
            existing_activities = []
            if os.path.exists(summary_file):
                with open(summary_file, "r", encoding="utf-8") as f:
                    try:
                        data = json.load(f)
                        existing_activities = data.get("activities", [])
                    except json.JSONDecodeError:
                        logger.warning(f"活动汇总文件格式错误，将创建新文件")
            
            # 合并活动类型，避免重复
            activity_map = {a.get("activity_id"): a for a in existing_activities}
            
            for act in new_activities:
                act_id = act.get("activity_id")
                act_content = act.get("activity_type", "").lower()
                
                # 检查是否有内容重复的活动类型
                duplicate = False
                for existing_id, existing_act in activity_map.items():
                    if existing_act.get("activity_type", "").lower() == act_content:
                        duplicate = True
                        break
                
                if not duplicate:
                    activity_map[act_id] = act
            
            # 保存更新后的汇总
            with open(summary_file, "w", encoding="utf-8") as f:
                json.dump({
                    "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "activities": list(activity_map.values())
                }, f, ensure_ascii=False, indent=2)
            
            logger.info(f"活动类型汇总已更新，共 {len(activity_map)} 项")
        except Exception as e:
            logger.error(f"更新活动类型汇总出错: {e}")
    
    def get_all_preferences(self) -> List[Dict[str, Any]]:
        """获取所有用户偏好"""
        summary_file = os.path.join(self.preferences_dir, "preferences_summary.json")
        
        if not os.path.exists(summary_file):
            return []
        
        try:
            with open(summary_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("preferences", [])
        except Exception as e:
            logger.error(f"读取用户偏好汇总出错: {e}")
            return []
    
    def get_all_activities(self) -> List[Dict[str, Any]]:
        """获取所有活动类型"""
        summary_file = os.path.join(self.activities_dir, "activities_summary.json")
        
        if not os.path.exists(summary_file):
            return []
        
        try:
            with open(summary_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("activities", [])
        except Exception as e:
            logger.error(f"读取活动类型汇总出错: {e}")
            return []
    
    def get_preferences_by_type(self, preference_type: str) -> List[Dict[str, Any]]:
        """获取指定类型的用户偏好"""
        all_preferences = self.get_all_preferences()
        return [p for p in all_preferences if p.get("type", "").lower() == preference_type.lower()]
    
    def get_activities_by_category(self, category: str) -> List[Dict[str, Any]]:
        """获取指定类别的活动类型"""
        all_activities = self.get_all_activities()
        return [a for a in all_activities if a.get("category", "").lower() == category.lower()] 