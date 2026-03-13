#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
方案文档管理工具，用于创建、读取、更新和列出方案文档
"""

import os
import json
import uuid
import time
import re
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from diff_match_patch import diff_match_patch

from ..tools import Tool


class PlanDocumentTool(Tool):
    """
    方案文档管理工具，用于创建和管理团建方案文档
    """
    
    @property
    def name(self) -> str:
        """工具名称"""
        return "方案文档工具"
    
    @property
    def description(self) -> str:
        """工具描述"""
        return "用于创建、读取、更新和管理团建方案文档"
    
    def __init__(self):
        """初始化方案文档管理工具"""
        # 创建存储目录
        self.base_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "results", "plans")
        if not os.path.exists(self.base_dir):
            os.makedirs(self.base_dir)
        
        # 元数据文件路径
        self.metadata_file = os.path.join(self.base_dir, "metadata.json")
        if not os.path.exists(self.metadata_file):
            self._create_metadata_file()
            
        # 初始化diff算法实例
        self.diff_tool = diff_match_patch()
            
        super().__init__()
    
    def _create_metadata_file(self):
        """创建元数据文件"""
        with open(self.metadata_file, "w", encoding="utf-8") as f:
            json.dump({"plans": []}, f, ensure_ascii=False, indent=2)
    
    def _load_metadata(self) -> Dict:
        """加载元数据文件"""
        try:
            with open(self.metadata_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            # 如果文件不存在或格式错误，则创建一个新的
            self._create_metadata_file()
            return {"plans": []}
    
    def _save_metadata(self, metadata: Dict):
        """保存元数据文件"""
        with open(self.metadata_file, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    def _create_plan_id(self) -> str:
        """创建唯一的方案ID"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{timestamp}_plan"
    
    def create_plan(self, title: str, content: str, source_query: str = "") -> str:
        """
        创建新的方案文档
        
        参数:
            title: 方案标题
            content: 方案内容
            source_query: 来源查询（可选）
            
        返回:
            str: 格式化的创建结果
        """
        # 生成唯一ID
        plan_id = self._create_plan_id()
        version = 1
        
        # 创建文件名 - 使用plan_id中已有的时间戳
        file_name = f"{plan_id}_v{version}.md"
        file_path = os.path.join(self.base_dir, file_name)
        
        # 写入文件内容
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        
        # 更新元数据
        metadata = self._load_metadata()
        plan_meta = {
            "id": plan_id,
            "title": title,
            "created_at": datetime.now().isoformat(),
            "current_version": version,
            "source_query": source_query,
            "versions": [{
                "version": version,
                "filename": file_name,
                "created_at": datetime.now().isoformat()
            }]
        }
        metadata["plans"].append(plan_meta)
        
        # 保存元数据
        with open(self.metadata_file, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        # 构建结果信息，包含文档内容
        result = {
            "id": plan_id,
            "title": title,
            "version": version,
            "content": content,  # 直接包含文档内容
            "file_path": file_path,
        }
        
        return self.format_result(
            result,
            result_id=plan_id,
            message=f"成功创建{title} (ID: {plan_id})"
        )
    
    def read_plan(self, plan_id: str, version: Optional[int] = None) -> str:
        """
        读取方案文档
        
        参数:
            plan_id: 方案ID
            version: 版本号，如果为None则读取最新版本
            
        返回:
            str: 格式化的方案内容
        """
        metadata = self._load_metadata()
        
        # 查找指定ID的方案
        plan_meta = None
        for plan in metadata["plans"]:
            if plan["id"] == plan_id:
                plan_meta = plan
                break
        
        if not plan_meta:
            return self.format_result(
                f"未找到ID为{plan_id}的方案",
                error=True
            )
        
        # 确定版本
        if version is None:
            version = plan_meta["current_version"]
        
        # 查找版本文件
        version_file = None
        for ver in plan_meta["versions"]:
            if ver["version"] == version:
                version_file = ver["filename"]
                break
        
        if not version_file:
            return self.format_result(
                f"未找到方案{plan_id}的版本{version}",
                error=True
            )
        
        # 读取文件内容
        file_path = os.path.join(self.base_dir, version_file)
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                
            result = {
                "id": plan_id,
                "title": plan_meta["title"],
                "version": version,
                "content": content
            }
            
            formatted_result = self.format_result(
                result,
                result_id=plan_id,
                message=f"成功读取到{plan_meta['title']} (ID: {plan_id}, 版本: v{version})"
            )
            return formatted_result
            
        except Exception as e:
            return self.format_result(
                str(e),
                error=True,
                message=f"读取方案文档失败: {str(e)}"
            )
    
    def update_plan(self, plan_id: str, content: str) -> str:
        """
        更新方案文档
        
        参数:
            plan_id: 方案ID
            content: 新的内容
            
        返回:
            str: 格式化的更新结果
        """
        metadata = self._load_metadata()
        
        # 查找指定ID的方案
        plan_meta = None
        for plan in metadata["plans"]:
            if plan["id"] == plan_id:
                plan_meta = plan
                break
        
        if not plan_meta:
            return self.format_result(
                f"未找到ID为{plan_id}的方案",
                error=True
            )
        
        # 获取当前版本的文件内容
        current_version = plan_meta["current_version"]
        current_file = None
        for ver in plan_meta["versions"]:
            if ver["version"] == current_version:
                current_file = ver["filename"]
                break
        
        if not current_file:
            return self.format_result(
                f"未找到方案{plan_id}的当前版本文件",
                error=True
            )
        
        # 读取当前文件内容
        current_path = os.path.join(self.base_dir, current_file)
        try:
            with open(current_path, "r", encoding="utf-8") as f:
                old_content = f.read()
        except Exception as e:
            return self.format_result(
                str(e),
                error=True,
                message=f"读取当前版本失败: {str(e)}"
            )
        
        # 如果内容没有变化，不创建新版本
        if old_content == content:
            return self.format_result(
                {
                    "id": plan_id,
                    "title": plan_meta["title"],
                    "version": current_version,
                    "content": content  # 返回当前内容
                },
                result_id=plan_id,
                message="方案文档未变化"
            )
        
        # 创建新版本
        new_version = current_version + 1
        new_file = f"{plan_id}_v{new_version}.md"
        new_path = os.path.join(self.base_dir, new_file)
        
        # 写入新文件
        try:
            with open(new_path, "w", encoding="utf-8") as f:
                f.write(content)
        except Exception as e:
            return self.format_result(
                str(e),
                error=True,
                message=f"创建新版本失败: {str(e)}"
            )
        
        # 更新元数据
        plan_meta["current_version"] = new_version
        plan_meta["versions"].append({
            "version": new_version,
            "filename": new_file,
            "created_at": datetime.now().isoformat()
        })
        
        # 保存元数据
        with open(self.metadata_file, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        # 计算差异
        diffs = self.diff_tool.diff_main(old_content, content)
        self.diff_tool.diff_cleanupSemantic(diffs)
        
        result = {
            "id": plan_id,
            "title": plan_meta["title"],
            "old_version": current_version,
            "new_version": new_version,
            "content": content,  # 返回新内容
            "changes": len(diffs)
        }
        
        return self.format_result(
            result,
            result_id=plan_id,
            message=f"已更新方案文档: {plan_meta['title']} (ID: {plan_id}, 版本: v{new_version})"
        )
    
    def _extract_document_sections(self, content: str) -> Dict[str, str]:
        """
        从文档内容中提取各个章节
        
        参数:
            content: 文档内容
            
        返回:
            Dict[str, str]: 章节名称到章节内容的映射
        """
        sections = {}
        
        # 首先尝试提取文档标题（如果有）
        title_match = re.match(r'^# ([^\n]+)', content)
        if title_match:
            sections["_metadata"] = {"title": title_match.group(1)}
            content = content[title_match.end():].strip()
        
        # 提取大章节 (## 章节名)
        chapter_pattern = r'(?:^|\n)## ([^\n]+)\n(.*?)(?=\n## |$)'
        chapter_matches = re.findall(chapter_pattern, content, re.DOTALL)
        
        for chapter_title, chapter_content in chapter_matches:
            chapter_key = chapter_title.strip()
            sections[chapter_key] = chapter_content.strip()
            
            # 对于推荐场所详情章节，进一步提取各场所
            if "推荐场所详情" in chapter_key:
                venue_pattern = r'### ([^\n]+)\n(.*?)(?=\n### |$)'
                venue_matches = re.findall(venue_pattern, chapter_content, re.DOTALL)
                
                for venue_name, venue_content in venue_matches:
                    venue_key = f"场所_{venue_name.strip()}"
                    sections[venue_key] = f"### {venue_name}\n{venue_content.strip()}"
        
        # 如果内容本身就是一个场所片段，直接提取
        if not sections and content.lstrip().startswith('### '):
            venue_pattern = r'### ([^\n]+)\n(.*?)(?=\n### |$)'
            venue_matches = re.findall(venue_pattern, content, re.DOTALL)
            
            for venue_name, venue_content in venue_matches:
                venue_key = f"场所_{venue_name.strip()}"
                sections[venue_key] = f"### {venue_name}\n{venue_content.strip()}"
        
        return sections
    
    def _replace_section_in_content(self, original_content: str, section_key: str, new_section_content: str) -> str:
        """
        在原内容中替换指定章节
        
        参数:
            original_content: 原始内容
            section_key: 章节标识
            new_section_content: 新的章节内容
            
        返回:
            str: 替换后的内容
        """
        if section_key.startswith("场所_"):
            # 处理场所部分
            venue_name = section_key[3:]  # 移除"场所_"前缀
            venue_pattern = f'### {re.escape(venue_name)}\\n.*?(?=\\n### |\\n## |$)'
            if re.search(venue_pattern, original_content, re.DOTALL):
                # 如果场所已存在，替换它
                return re.sub(venue_pattern, new_section_content, original_content, flags=re.DOTALL)
            else:
                # 如果场所不存在，添加到推荐场所详情章节
                venue_section_pattern = r'(## 推荐场所详情\n.*?)(?=\n## |$)'
                venue_section_match = re.search(venue_section_pattern, original_content, re.DOTALL)
                if venue_section_match:
                    # 如果找到推荐场所详情章节，在其末尾添加新场所
                    venue_section = venue_section_match.group(1)
                    new_venue_section = venue_section.rstrip() + "\n\n" + new_section_content
                    return re.sub(venue_section_pattern, new_venue_section, original_content, flags=re.DOTALL)
                else:
                    # 如果没有找到推荐场所详情章节，创建一个新的
                    return original_content.rstrip() + "\n\n## 推荐场所详情\n\n" + new_section_content
        else:
            # 处理普通章节
            chapter_pattern = f'## {re.escape(section_key)}\\n\\n.*?(?=\\n## |$)'
            replacement = f"## {section_key}\n\n{new_section_content}"
            return re.sub(chapter_pattern, replacement, original_content, flags=re.DOTALL)
    
    def update_plan_with_diff(self, plan_id: str, new_content: str, change_description: str = "") -> Dict:
        """
        使用差异比较方法更新方案文档的部分内容
        
        参数:
            plan_id: 方案ID
            new_content: 包含更新部分的内容片段
            change_description: 变更描述
            
        返回:
            Dict: 操作结果
        """
        # 读取原始方案
        plan_result = self.read_plan(plan_id)
        
        # 从结果中提取内容
        try:
            # 首先找到 JSON 部分
            json_start = plan_result.find('```json\n') + 8
            json_end = plan_result.rfind('\n```')
            if json_start == -1 or json_end == -1:
                return self.format_result(
                    "无法从结果中提取 JSON",
                    error=True,
                    message="返回结果格式错误"
                )
            
            json_str = plan_result[json_start:json_end]
            
            # 解析 JSON
            result_dict = json.loads(json_str)
            if not isinstance(result_dict, dict) or 'result' not in result_dict:
                return self.format_result(
                    "无法从 JSON 中提取结果",
                    error=True,
                    message="JSON 格式错误"
                )
            
            # 获取原始内容
            result = result_dict['result']
            if not isinstance(result, dict) or 'content' not in result:
                return self.format_result(
                    "无法从结果中提取内容",
                    error=True,
                    message="结果格式错误"
                )
            
            original_content = result['content']
            
        except Exception as e:
            return self.format_result(
                str(e),
                error=True,
                message=f"提取内容时出错: {str(e)}"
            )
        
        # 提取原始文档的各章节
        original_sections = self._extract_document_sections(original_content)
        
        # 提取新内容的各章节
        new_sections = self._extract_document_sections(new_content)
        
        # 记录修改的章节
        modified_sections = []
        updated_content = original_content
        changes_made = False
        
        # 遍历新内容中的章节，检查是否需要更新
        for section_key, section_content in new_sections.items():
            # 跳过元数据部分
            if section_key == "_metadata":
                continue
            
            # 检查章节是否在原文档中存在且内容有变化
            if section_key in original_sections:
                # 规范化内容（移除多余的空白字符）
                orig_content = "\n".join(line.strip() for line in original_sections[section_key].strip().splitlines())
                new_content_norm = "\n".join(line.strip() for line in section_content.strip().splitlines())
                
                # 使用diff工具生成变更详情
                diffs = self.diff_tool.diff_main(orig_content, new_content_norm)
                self.diff_tool.diff_cleanupSemantic(diffs)
                
                # 只有确实有变化时才更新
                if any(diff[0] != 0 for diff in diffs):
                    # 更新内容
                    updated_content = self._replace_section_in_content(
                        updated_content, section_key, section_content
                    )
                    modified_sections.append(section_key)
                    changes_made = True
            else:
                # 处理新增章节的情况
                if section_key.startswith("场所_"):
                    # 新场所应该添加到"推荐场所详情"章节中
                    venue_name = section_key[3:]  # 移除"场所_"前缀
                    venue_pattern = f'### {re.escape(venue_name)}\\n.*?(?=\\n### |\\n## |$)'
                    if re.search(venue_pattern, updated_content, re.DOTALL):
                        # 如果场所已存在，替换它
                        updated_content = re.sub(venue_pattern, section_content, updated_content, flags=re.DOTALL)
                    else:
                        # 如果场所不存在，添加到推荐场所详情章节或创建新章节
                        venue_section_pattern = r'(## 推荐场所详情\n.*?)(?=\n## |$)'
                        venue_section_match = re.search(venue_section_pattern, updated_content, re.DOTALL)
                        if venue_section_match:
                            # 如果找到推荐场所详情章节，在其末尾添加新场所
                            venue_section = venue_section_match.group(1)
                            new_venue_section = venue_section.rstrip() + "\n\n" + section_content
                            updated_content = re.sub(venue_section_pattern, new_venue_section, updated_content, flags=re.DOTALL)
                        else:
                            # 如果没有找到推荐场所详情章节，创建一个新的
                            updated_content = updated_content.rstrip() + "\n\n## 推荐场所详情\n\n" + section_content
                    modified_sections.append(section_key)
                    changes_made = True
                else:
                    # 对于其他类型的新章节，追加到文档末尾
                    updated_content += f"\n\n## {section_key}\n\n{section_content}"
                    modified_sections.append(section_key)
                    changes_made = True
        
        # 如果内容有变化，创建新版本
        if changes_made:
            # 更新变更描述，加入修改的章节信息
            detailed_description = f"{change_description} (修改章节: {', '.join(modified_sections)})"
            
            return self.update_plan(
                plan_id=plan_id,
                content=updated_content.strip()
            )
        else:
            return self.format_result(
                "未检测到内容变化",
                error=True,
                message="未检测到内容变化，方案未更新"
            )
    
    def execute(self, action: str, **kwargs) -> Dict:
        """
        执行方案文档管理操作
        
        参数:
            action: 操作类型（create, read, update, update_with_diff）
            **kwargs: 其他参数
            
        返回:
            Dict: 操作结果
        """
        if action == "create":
            return self.create_plan(
                title=kwargs.get("title", "无标题方案"),
                content=kwargs.get("content", ""),
                source_query=kwargs.get("source_query", "")
            )
        elif action == "read":
            return self.read_plan(
                plan_id=kwargs.get("plan_id", ""),
                version=kwargs.get("version")
            )
        elif action == "update":
            return self.update_plan(
                plan_id=kwargs.get("plan_id", ""),
                content=kwargs.get("content", "")
            )
        elif action == "update_with_diff":
            return self.update_plan_with_diff(
                plan_id=kwargs.get("plan_id", ""),
                new_content=kwargs.get("new_content", ""),
                change_description=kwargs.get("change_description", "")
            )
        else:
            return {"error": f"未知的操作类型: {action}"}