#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import json
import logging
import uuid
from datetime import datetime
from pathlib import Path

# 导入工具基类
from . import Tool

# 配置日志
logger = logging.getLogger(__name__)

class PlanningDocTool(Tool):
    """
    规划文档工具，用于管理周末活动需求和规划进度的外部记忆
    提供创建、读取、更新和标记任务完成的功能
    """
    
    @property
    def name(self) -> str:
        return "规划文档工具"
    
    @property
    def description(self) -> str:
        return "维护周末活动需求和规划进度的工具"
    
    def __init__(self):
        """初始化规划文档工具"""
        # 创建存储目录
        self.storage_dir = Path("cache/planning_docs")
        self.storage_dir.mkdir(exist_ok=True, parents=True)
        self.doc_path = self.storage_dir / "planning.md"
        self.doc_id_path = self.storage_dir / "doc_id.txt"
    
    def execute(self, **kwargs):
        """
        执行工具操作
        
        参数:
            action: 操作类型 (create/read/update/mark_completed)
            content: 文档内容（create/update时需要）
            task_number: 任务序号（mark_completed时需要，支持单个或批量）
            session_id: 文档ID（非create操作时可选）
            
        返回:
            执行结果
        """
        action = kwargs.get("action")
        
        try:
            if action == "create":
                # 只在创建时生成唯一 ID
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                doc_id = f"{timestamp}_planning_doc"  # 创建永久文档 ID
                
                content = kwargs.get("content", "")
                self._create_doc(content)
                
                # 保存文档ID
                with open(self.doc_id_path, "w", encoding="utf-8") as f:
                    f.write(doc_id)
                
                return self.format_result(
                    {"content": content},
                    result_id=doc_id,  # 使用永久文档 ID
                    message="规划文档创建成功"
                )
            else:
                # 其他操作（read/update/mark_completed）
                # 尝试获取文档ID
                result_id = kwargs.get("session_id")
                
                # 如果没有提供ID，尝试从文件中读取
                if not result_id and self.doc_id_path.exists():
                    try:
                        with open(self.doc_id_path, "r", encoding="utf-8") as f:
                            result_id = f.read().strip()
                    except Exception as e:
                        logger.error(f"读取文档ID出错: {e}")
                
                # 如果仍然没有ID，使用文件修改时间
                if not result_id:
                    if not self.doc_path.exists():
                        return self.format_result(
                            "规划文档不存在，请先创建文档",
                            error=True
                        )
                    mod_time = datetime.fromtimestamp(self.doc_path.stat().st_mtime)
                    result_id = f"{mod_time.strftime('%Y%m%d_%H%M%S')}_planning_doc"
                
                # 执行相应的操作
                if action == "read":
                    content = self._read_doc()
                    return self.format_result(
                        {"content": content},
                        result_id=result_id,  # 使用一致的文档 ID
                        message="读取规划文档成功"
                    )
                elif action == "update":
                    content = kwargs.get("content", "")
                    self._update_doc(content)
                    return self.format_result(
                        {"content": content},
                        result_id=result_id,  # 使用一致的文档 ID
                        message="规划文档更新成功"
                    )
                elif action == "mark_completed":
                    task_number = kwargs.get("task_number")
                    result, updated_content = self._mark_completed(task_number)
                    return self.format_result(
                        {"task_number": task_number, "content": updated_content},
                        result_id=result_id,  # 使用一致的文档 ID
                        message=result
                    )
                else:
                    return self.format_result(
                        f"未知的操作类型 '{action}'",
                        error=True
                    )
            
        except Exception as e:
            logger.error(f"规划文档工具执行出错: {e}")
            return self.format_result(
                str(e),
                error=True,
                message=f"规划文档工具执行失败: {str(e)}"
            )
    
    def _create_doc(self, content):
        """创建新的规划文档"""
        with open(self.doc_path, "w", encoding="utf-8") as f:
            f.write(content)
        return content
    
    def _read_doc(self):
        """读取规划文档内容"""
        if not self.doc_path.exists():
            raise ValueError("规划文档不存在，请先创建文档")
        
        with open(self.doc_path, "r", encoding="utf-8") as f:
            content = f.read()
        return content
    
    def _update_doc(self, content):
        """更新规划文档内容"""
        if not self.doc_path.exists():
            return self._create_doc(content)
        
        with open(self.doc_path, "w", encoding="utf-8") as f:
            f.write(content)
        return content
    
    def _mark_completed(self, task_number):
        """批量标记任务完成，按任务列表顺序定位，无需原文档带编号"""
        if not self.doc_path.exists():
            raise ValueError("规划文档不存在，请先创建文档")
        
        if not task_number:
            raise ValueError("错误: 未提供任务序号")
        
        # 读取文档内容
        with open(self.doc_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        lines = content.splitlines()
        # 找出所有任务行的索引
        task_line_indices = [i for i, line in enumerate(lines) if line.strip().startswith("- [ ]") or line.strip().startswith("- [x]")]
        
        # 解析 task_number 支持多种格式
        if isinstance(task_number, str):
            # 允许逗号分隔或单个数字
            task_numbers = [int(x.strip()) for x in task_number.split(",") if x.strip().isdigit()]
        elif isinstance(task_number, int):
            task_numbers = [task_number]
        elif isinstance(task_number, list):
            task_numbers = [int(x) for x in task_number if isinstance(x, int) or (isinstance(x, str) and x.isdigit())]
        else:
            raise ValueError("错误: 任务序号格式不支持")
        
        updated = False
        completed_tasks = []
        for num in task_numbers:
            idx = num - 1  # 任务序号从1开始
            if 0 <= idx < len(task_line_indices):
                line_idx = task_line_indices[idx]
                line = lines[line_idx]
                if line.strip().startswith("- [ ]"):
                    lines[line_idx] = line.replace("- [ ]", "- [x]", 1)
                    updated = True
                    completed_tasks.append(num)
                elif line.strip().startswith("- [x]"):
                    # 已完成无需重复标记
                    completed_tasks.append(num)
            else:
                continue  # 序号超出范围，忽略
        
        if not updated:
            return f"未找到可标记的任务序号: {task_numbers}", content
        
        # 写入更新后的内容
        updated_content = "\n".join(lines)
        with open(self.doc_path, "w", encoding="utf-8") as f:
            f.write(updated_content)
        
        return f"任务 {completed_tasks} 已标记为完成", updated_content 