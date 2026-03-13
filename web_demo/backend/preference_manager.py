#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
用户偏好管理模块
负责用户偏好数据的加载和处理
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

class PreferenceManager:
    """用户偏好管理器，负责从文件系统读取和处理用户偏好数据"""
    
    def __init__(self, root_dir: Optional[str] = None):
        """
        初始化偏好管理器
        
        Args:
            root_dir: 项目根目录，如果为None则自动检测
        """
        if root_dir is None:
            # 尝试自动检测项目根目录
            current_file = Path(__file__)
            # web_demo/backend 的上上级目录是项目根目录
            self.root_dir = current_file.parent.parent.parent
        else:
            self.root_dir = Path(root_dir)
            
        # 用户偏好目录
        self.preferences_dir = self.root_dir / "results" / "user_preferences"
        
    def get_preferences(self) -> Dict[str, Any]:
        """
        获取用户偏好数据
        
        Returns:
            包含用户偏好的字典
        """
        try:
            # 首先尝试读取汇总文件
            summary_file = self.preferences_dir / "preferences_summary.json"
            
            if summary_file.exists():
                with open(summary_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            
            # 如果没有汇总文件，尝试读取最新的偏好文件
            preference_files = [
                f for f in self.preferences_dir.glob("preferences_*.json") 
                if f.name != "preferences_index.json"
            ]
            
            if not preference_files:
                return {
                    "status": "error", 
                    "message": "未找到用户偏好数据",
                    "preferences": []
                }
            
            # 按修改时间排序，获取最新的文件
            latest_file = sorted(
                preference_files,
                key=lambda f: f.stat().st_mtime,
                reverse=True
            )[0]
            
            with open(latest_file, 'r', encoding='utf-8') as f:
                return json.load(f)
                
        except Exception as e:
            logger.error(f"获取用户偏好时出错: {str(e)}")
            return {
                "status": "error",
                "message": f"获取用户偏好时出错: {str(e)}",
                "preferences": []
            }
    
    def get_preferences_text(self) -> str:
        """
        获取用户偏好的文本形式，每行一个偏好
        
        Returns:
            包含所有偏好的文本，每行一个
        """
        preferences_data = self.get_preferences()
        preferences = preferences_data.get("preferences", [])
        
        # 提取偏好文本并以换行符连接
        return "\n".join([pref.get("preference", "") for pref in preferences if pref.get("preference")])
    
    def save_preferences(self, preferences_text: str) -> Dict[str, Any]:
        """
        保存用户输入的偏好文本
        
        Args:
            preferences_text: 用户输入的偏好文本，每行一个偏好
            
        Returns:
            操作结果
        """
        try:
            # 将文本分割为多个偏好
            preference_lines = [line.strip() for line in preferences_text.split("\n") if line.strip()]
            
            # 构建偏好数据结构
            preferences = []
            for i, pref in enumerate(preference_lines, 1):
                preferences.append({
                    "preference_id": str(i),
                    "type": "自定义",  # 用户手动输入的默认为自定义类型
                    "preference": pref,
                    "source": "用户输入"
                })
            
            # 获取当前时间作为更新时间
            from datetime import datetime
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # 构建完整的偏好数据
            preferences_data = {
                "last_updated": now,
                "preferences": preferences
            }
            
            # 确保目录存在
            os.makedirs(self.preferences_dir, exist_ok=True)
            
            # 生成新的偏好文件名，使用时间戳和随机字符串
            import random
            import string
            random_str = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # 保存到新文件
            new_file = self.preferences_dir / f"preferences_user_{random_str}_{timestamp}.json"
            with open(new_file, 'w', encoding='utf-8') as f:
                json.dump(preferences_data, f, ensure_ascii=False, indent=2)
                
            # 更新汇总文件
            summary_file = self.preferences_dir / "preferences_summary.json"
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(preferences_data, f, ensure_ascii=False, indent=2)
                
            return {
                "status": "success",
                "message": "用户偏好已保存",
                "preferences": preferences
            }
            
        except Exception as e:
            logger.error(f"保存用户偏好时出错: {str(e)}")
            return {
                "status": "error",
                "message": f"保存用户偏好时出错: {str(e)}",
                "preferences": []
            }

# 创建一个全局实例，方便导入使用
preference_manager = PreferenceManager() 