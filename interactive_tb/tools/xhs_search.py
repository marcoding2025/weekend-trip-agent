#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
小红书搜索工具
封装MediaCrawler的搜索功能，提供简单的搜索接口
"""

import sys
import os
import json
import asyncio
import logging
import tempfile
import subprocess
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# 添加MediaCrawler到路径
MEDIA_CRAWLER_PATH = str(Path(__file__).parent.parent.parent / "MediaCrawler")
sys.path.append(MEDIA_CRAWLER_PATH)

# 导入工具基类
from . import Tool

# 配置日志
logger = logging.getLogger(__name__)
# 将日志级别设置为WARNING，只输出警告和错误信息
logger.setLevel(logging.WARNING)

class XHSSearchTool(Tool):
    """小红书搜索工具，封装MediaCrawler的搜索功能"""
    
    @property
    def name(self) -> str:
        return "小红书搜索工具"
    
    @property
    def description(self) -> str:
        return "搜索小红书平台上的内容，查找相关笔记和推荐"
    
    def __init__(self, output_dir=None, venv_path=None):
        """
        初始化搜索工具
        
        参数:
            output_dir: 输出目录，默认为仓库根目录的results/xhs_search
            venv_path: 虚拟环境路径，默认为仓库根目录下的venv
        """
        # 设置数据源目录
        self.data_dir = os.path.join(MEDIA_CRAWLER_PATH, "data", "xhs", "json")
        
        # 设置输出目录（仅用于保存formatted结果）
        if output_dir:
            self.output_dir = output_dir
        else:
            project_root = Path(__file__).parent.parent.parent
            self.output_dir = os.path.join(project_root, "results", "xhs_search")
        
        # 确定虚拟环境路径
        if venv_path is None:
            # 默认使用仓库根目录下的venv或MediaCrawler目录下的venv
            root_venv = Path(__file__).parent.parent.parent / "venv"
            mc_venv = Path(MEDIA_CRAWLER_PATH) / "venv"
            if root_venv.exists():
                self.venv_path = str(root_venv)
            elif mc_venv.exists():
                self.venv_path = str(mc_venv)
            else:
                self.venv_path = None
                logger.warning("未找到虚拟环境，将尝试直接导入MediaCrawler")
        else:
            self.venv_path = venv_path
            
        # 确保输出目录存在
        os.makedirs(self.output_dir, exist_ok=True)
        
        logger.debug("小红书搜索工具初始化完成")
        logger.debug(f"数据源目录: {self.data_dir}")
        logger.debug(f"结果输出目录: {self.output_dir}")
        if self.venv_path:
            logger.debug(f"将使用虚拟环境: {self.venv_path}")
    
    def execute(self, keywords: str = None, limit: int = 10, **kwargs) -> str:
        """
        执行小红书搜索（Tool接口实现）
        
        参数:
            keywords: 搜索关键词
            limit: 最大结果数量
            **kwargs: 兼容query/keyword等不同参数名
            
        返回:
            str: 格式化的搜索结果摘要
        """
        # 兼容多种参数名(query/keyword/keywords)
        if keywords is None:
            keywords = kwargs.get('query') or kwargs.get('keyword') or kwargs.get('keywords')
        if keywords is None:
            return self.format_result(
                "必须提供搜索关键词（可以是keywords/query/keyword参数）",
                error=True
            )
            
        # 执行搜索
        raw_result = self.search(keywords, limit)
        
        # 格式化搜索结果为可读文本
        formatted_results = self._format_results(raw_result)
        
        # 生成消息头
        result_count = len(raw_result) if isinstance(raw_result, list) else 0
        display_count = min(result_count, 5)  # 最多显示5条
        header = f"已完成关键词\"{keywords}\"的搜索，找到{result_count}条相关结果，展示前{display_count}条:\n\n"
        
        # 保存结果到临时文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sanitized_keywords = keywords.replace(" ", "_").replace("/", "_")[:50]
        file_id = f"{timestamp}_{sanitized_keywords}"
        
        # 使用tool_cache保存结果
        try:
            from ..utils.tool_cache import ToolResultCache
            tool_cache = ToolResultCache()
            tool_cache.save_tool_result("小红书搜索工具", raw_result, file_id)
            logger.debug(f"搜索结果已保存到临时文件，ID: {file_id}")
            
            # 创建格式化消息(不添加ID提示，保持与其他工具一致)
            formatted_message = header + formatted_results
            
            return self.format_result(
                raw_result,
                result_id=file_id,
                message=formatted_message
            )
        except Exception as e:
            logger.warning(f"保存搜索结果到临时文件时出错: {e}")
            # 如果工具缓存不可用，仍然返回格式化结果，但不包含ID
            formatted_message = header + formatted_results
            return self.format_result(
                raw_result,
                message=formatted_message
            )
    
    def search(self, keywords, limit=10):
        """
        执行小红书搜索 (同步版本)
        
        参数:
            keywords: 搜索关键词
            limit: 最大结果数量
            
        返回:
            str: 格式化后的搜索结果
        """
        logger.debug(f"开始搜索关键词: {keywords}, 限制数量: {limit}")
        
        # 检查是否已经在事件循环中
        try:
            loop = asyncio.get_running_loop()
            # 如果已经在事件循环中，创建一个任务
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, self.search_async(keywords, limit))
                return future.result()
        except RuntimeError:
            # 没有运行的事件循环，可以直接使用asyncio.run
            return asyncio.run(self.search_async(keywords, limit))
    
    async def search_async(self, keywords, limit=10):
        """
        执行小红书搜索 (异步版本)
        
        参数:
            keywords: 搜索关键词
            limit: 最大结果数量
            
        返回:
            dict: 搜索结果
        """
        # 如果虚拟环境存在，使用subprocess调用MediaCrawler
        if self.venv_path and os.path.exists(self.venv_path):
            return await self._search_with_venv(keywords, limit)
        else:
            # 否则尝试直接导入MediaCrawler并使用
            return await self._search_with_import(keywords, limit)
    
    async def _search_with_venv(self, keywords, limit):
        """
        使用虚拟环境执行搜索
        
        参数:
            keywords: 搜索关键词
            limit: 最大结果数量
            
        返回:
            dict: 搜索结果
        """
        try:
            logger.debug(f"使用虚拟环境搜索关键词: {keywords}")
            
            # 创建临时目录用于保存搜索结果
            temp_dir = tempfile.mkdtemp()
            
            # 确定python解释器路径
            if sys.platform == 'win32':
                python_path = os.path.join(self.venv_path, "Scripts", "python.exe")
            else:
                python_path = os.path.join(self.venv_path, "bin", "python")
            
            if not os.path.exists(python_path):
                logger.warning(f"在虚拟环境中未找到Python解释器: {python_path}")
                logger.debug("尝试使用系统默认Python")
                python_path = "python"
            
            # 创建临时环境变量配置文件
            env_file = os.path.join(temp_dir, "search_env.py")
            with open(env_file, "w", encoding="utf-8") as f:
                f.write(f"""
import os
import sys
import asyncio
import json
import logging
from pathlib import Path

# 设置MediaCrawler搜索参数
os.environ["XHS_SEARCH_KEYWORDS"] = "{keywords}"
os.environ["CRAWLER_TYPE"] = "search"
os.environ["CRAWLER_MAX_NOTES_COUNT"] = "{limit}"
os.environ["SAVE_DATA_OPTION"] = "json"
os.environ["HEADLESS"] = "True"  # 设置为True避免弹出浏览器

# 设置日志级别，只显示严重错误
logging.basicConfig(level=logging.WARNING)
# 禁用各种可能输出大量信息的日志
for logger_name in ['playwright', 'urllib3', 'asyncio', 'media_platform']:
    logging.getLogger(logger_name).setLevel(logging.CRITICAL)

# 设置路径
MEDIA_CRAWLER_PATH = "{MEDIA_CRAWLER_PATH}"
sys.path.append(MEDIA_CRAWLER_PATH)

# 导入MediaCrawler
try:
    from media_platform.xhs import XiaoHongShuCrawler
    import config
    
    # 覆盖MediaCrawler配置
    config.KEYWORDS = "{keywords}"
    config.CRAWLER_TYPE = "search"
    config.CRAWLER_MAX_NOTES_COUNT = {limit}
    config.SAVE_DATA_OPTION = "json"
    config.HEADLESS = True
    config.ENABLE_GET_COMMENTS = False  # 禁用评论获取加快速度
    config.ENABLE_GET_IMAGES = False   # 禁用图片获取加快速度
    
    async def main():
        crawler = None
        try:
            print("正在搜索关键词: {keywords}...")
            
            crawler = XiaoHongShuCrawler()
            await crawler.start()
            
            print("搜索完成")
            sys.exit(0)
        except Exception as e:
            print(f"搜索失败: {{str(e)}}")
            sys.exit(1)
        finally:
            if crawler:
                try:
                    await crawler.close()
                except:
                    pass
    
    if __name__ == "__main__":
        asyncio.run(main())
except Exception as e:
    print(f"初始化失败: {{str(e)}}")
    sys.exit(1)
""")
            
            # 运行搜索 - 使用subprocess.run而不是Popen
            logger.debug(f"执行搜索脚本: {env_file}")
            logger.debug("开始搜索，请耐心等待...")
            
            try:
                # 设置超时时间为300秒
                result = subprocess.run(
                    [python_path, env_file],
                    cwd=MEDIA_CRAWLER_PATH,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=300,
                    errors="ignore"  # 忽略无法解码的字符，防止emoji等导致报错
                )
                
                # 输出结果 - 只记录关键信息，避免大量日志
                if result.returncode != 0:
                    # 只有在出错时才打印stderr
                    logger.error(f"MediaCrawler运行出错: {result.returncode}")
                    # 只打印最后200个字符，避免大量日志
                    if result.stderr:
                        error_msg = result.stderr[-200:] if len(result.stderr) > 200 else result.stderr
                        logger.error(f"错误信息: {error_msg}")
                    # 即使出错也尝试读取可能的结果
                    logger.warning("尽管出现错误，仍尝试读取可能的搜索结果...")
                else:
                    logger.debug("MediaCrawler搜索已完成")
                    if result.stdout:
                        logger.debug(f"输出信息: {result.stdout[-100:]}")
                    
            except subprocess.TimeoutExpired:
                logger.warning("搜索进程执行超时，但将继续处理结果")
            
            # 无论子进程是否正常结束，都直接从MediaCrawler数据目录读取结果
            filtered = await self._find_and_format_latest_results(keywords)
            return filtered
            
        except Exception as e:
            logger.error(f"使用虚拟环境搜索时发生错误: {str(e)}", exc_info=True)
            # 即使发生错误，仍然尝试获取结果
            return await self._find_and_format_latest_results(keywords)
    
    async def _find_and_format_latest_results(self, keywords=None):
        """
        从MediaCrawler数据目录直接获取最新的搜索结果，只返回本次关键词相关内容
        返回:
            list: 结构化搜索结果
        """
        logger.debug("从MediaCrawler数据目录获取最新搜索结果...")

        # 等待一会儿，让MediaCrawler有时间写入文件
        await asyncio.sleep(2)
        
        # 直接查找目录下最新的json文件
        if os.path.exists(self.data_dir):
            json_files = [f for f in os.listdir(self.data_dir) if f.endswith('.json')]
            if json_files:
                # 按修改时间排序，取最新的几个文件
                json_files.sort(key=lambda x: os.path.getmtime(os.path.join(self.data_dir, x)), reverse=True)
                
                # 尝试读取最新的几个文件，以防某个文件损坏
                for i, newest_file in enumerate(json_files[:3]):  # 最多检查3个最新文件
                    file_path = os.path.join(self.data_dir, newest_file)
                    file_time = os.path.getmtime(file_path)
                    current_time = time.time()
                    
                    # 只考虑最近10分钟内的文件
                    if current_time - file_time > 600:  # 10分钟
                        logger.debug(f"文件 {newest_file} 太旧，跳过")
                        continue
                        
                    logger.debug(f"尝试读取搜索结果文件: {file_path}")
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            raw_results = json.load(f)
                        
                        if not raw_results:
                            logger.debug(f"文件 {newest_file} 为空，尝试下一个")
                            continue
                            
                        # 只保留本次关键词相关内容
                        if keywords:
                            filtered = [item for item in raw_results if item.get('source_keyword') == keywords]
                            if not filtered:
                                # 如果没有找到匹配的关键词，尝试模糊匹配
                                filtered = [item for item in raw_results if keywords in str(item.get('source_keyword', ''))]
                        else:
                            filtered = raw_results
                            
                        if filtered:
                            logger.debug(f"从文件 {newest_file} 找到 {len(filtered)} 条结果")
                            return filtered  # 只返回结构化数据
                        else:
                            logger.debug(f"文件 {newest_file} 中没有找到匹配的结果")
                            
                    except Exception as e:
                        logger.warning(f"读取文件 {newest_file} 出错: {str(e)}")
                        continue
                        
        # 如果所有尝试都失败，返回空结果
        logger.error("无法找到有效的搜索结果文件")
        return []
    
    async def _search_with_import(self, keywords, limit):
        """
        通过直接导入MediaCrawler模块执行搜索
        
        参数:
            keywords: 搜索关键词
            limit: 最大结果数量
            
        返回:
            dict: 搜索结果
        """
        try:
            logger.debug(f"通过导入模块搜索关键词: {keywords}")
            
            # 导入MediaCrawler组件
            from media_platform.xhs import XiaoHongShuCrawler
            import config
            
            # 设置MediaCrawler参数
            # 保存原始配置
            original_keywords = os.environ.get("XHS_SEARCH_KEYWORDS", "")
            original_limit = os.environ.get("XHS_SEARCH_LIMIT", "")
            original_crawler_type = os.environ.get("CRAWLER_TYPE", "")
            original_max_notes = os.environ.get("CRAWLER_MAX_NOTES_COUNT", "")
            original_save_option = os.environ.get("SAVE_DATA_OPTION", "")
            
            # 设置新配置
            os.environ["XHS_SEARCH_KEYWORDS"] = keywords
            os.environ["CRAWLER_TYPE"] = "search"
            os.environ["CRAWLER_MAX_NOTES_COUNT"] = str(limit)
            os.environ["SAVE_DATA_OPTION"] = "json"
            
            # 覆盖MediaCrawler配置
            config.KEYWORDS = keywords
            config.CRAWLER_TYPE = "search"
            config.CRAWLER_MAX_NOTES_COUNT = limit
            config.SAVE_DATA_OPTION = "json"
            
            # 创建临时目录用于保存搜索结果
            temp_dir = tempfile.mkdtemp()
            os.environ["XHS_OUTPUT_DIR"] = temp_dir
            
            # 创建爬虫实例
            crawler = XiaoHongShuCrawler()
            
            # 执行搜索
            logger.debug("开始执行小红书搜索...")
            await crawler.start()
            
            # 关闭浏览器
            await crawler.close()
            
            # 读取搜索结果
            results = await self._collect_search_results(temp_dir, keywords)
            
            # 恢复原始配置
            if original_keywords:
                os.environ["XHS_SEARCH_KEYWORDS"] = original_keywords
            if original_limit:
                os.environ["XHS_SEARCH_LIMIT"] = original_limit
            if original_crawler_type:
                os.environ["CRAWLER_TYPE"] = original_crawler_type
            if original_max_notes:
                os.environ["CRAWLER_MAX_NOTES_COUNT"] = original_max_notes
            if original_save_option:
                os.environ["SAVE_DATA_OPTION"] = original_save_option
            
            # 保存结果到输出目录
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            output_file = os.path.join(self.output_dir, f"search_results_{timestamp}.json")
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"搜索结果已保存到: {output_file}")
            
            # 保存为latest_search_results.json，便于其他工具使用
            latest_file_path = os.path.join(self.output_dir, "latest_search_results.json")
            with open(latest_file_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"最新搜索结果已保存到: {latest_file_path}")
            
            # 只返回本次关键词相关内容
            return results
            
        except Exception as e:
            logger.error(f"通过导入模块搜索时发生错误: {str(e)}", exc_info=True)
            return []
        
    async def _collect_search_results(self, result_dir, keywords=None):
        """
        收集搜索结果，只保留本次关键词相关内容
        参数:
            result_dir: 结果目录
            keywords: 搜索关键词
        返回:
            list: 搜索结果列表
        """
        results = []
        # 读取所有json文件
        for filename in os.listdir(result_dir):
            if filename.endswith('.json'):
                file_path = os.path.join(result_dir, filename)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        if isinstance(data, dict):
                            results.append(data)
                        elif isinstance(data, list):
                            results.extend(data)
                except Exception as e:
                    logger.error(f"读取结果文件出错: {file_path}, 错误: {str(e)}")
        # 只保留本次关键词相关内容
        if keywords:
            filtered = [item for item in results if item.get('source_keyword') == keywords]
        else:
            filtered = results
        return filtered
    
    def _format_results(self, raw_results):
        """
        格式化搜索结果，直接输出为适合LLM的纯文本格式
        参数:
            raw_results: 原始搜索结果，可以是字典、列表或已格式化的字符串
        返回:
            str: 适合LLM的纯文本格式
        """
        # 如果已经是字符串，直接返回
        if isinstance(raw_results, str):
            return raw_results
            
        # 确保raw_results是列表
        if isinstance(raw_results, dict):
            raw_results = [raw_results]
        elif not isinstance(raw_results, list):
            logger.error(f"不支持的搜索结果类型: {type(raw_results)}")
            return "无法解析搜索结果"
            
        # 处理空结果
        if not raw_results:
            return "未找到任何结果"
        
        # 限制只展示前5条结果
        display_results = raw_results[:5]
        total_results = len(raw_results)
        
        # 按照小红书结果字段进行格式化 - 展示限制后的结果
        result = ""
        for i, item in enumerate(display_results, 1):
            title = item.get("title", "无标题")
            
            # 处理描述文本，确保显示完整
            desc = item.get("desc", "无描述")
            # 对描述进行初步处理，去除过长的换行符序列但保留基本格式
            desc = desc.replace("\n\n\n", "\n\n").replace("\n\n\n\n", "\n\n")
                
            # 简单获取链接
            url = item.get("note_url", "无链接")
            
            # 仅显示标题、描述和链接
            result += f"### {i}. {title}\n"
            result += f"描述: {desc}\n"
            result += f"链接: {url}\n\n"
        
        # 如果实际结果超过了显示限制，添加提示信息
        if total_results > 5:
            result += f"注：搜索实际返回了 {total_results} 条结果，以上仅展示前 5 条。\n"
            
        return result


def main():
    """主函数，用于测试"""
    import argparse
    
    parser = argparse.ArgumentParser(description="小红书搜索工具")
    parser.add_argument("keywords", nargs="*", help="搜索关键词")
    parser.add_argument("--limit", "-l", type=int, default=5, help="搜索结果数量限制 (默认: 5)")
    parser.add_argument("--output", "-o", help="输出目录")
    parser.add_argument("--venv", "-v", help="虚拟环境路径")
    parser.add_argument("--verbose", action="store_true", help="显示详细日志")
    
    args = parser.parse_args()
    
    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # 组合关键词或使用默认值
    keywords = " ".join(args.keywords) if args.keywords else "上海 团建 室内活动"
    
    # 创建搜索工具
    tool = XHSSearchTool(output_dir=args.output, venv_path=args.venv)
    
    # 执行搜索
    print(f"开始搜索: {keywords}")
    print(f"结果限制: {args.limit}条")
    print("-" * 50)
    
    results = tool.search(keywords, args.limit)
    
    # 输出结果
    if "error" in results:
        print(f"搜索出错: {results['error']}")
    else:
        print(f"\n搜索完成! 找到 {results['total']} 条相关结果:")
        
        for i, item in enumerate(results["items"]):
            print(f"\n--- 结果 {i+1} ---")
            print(f"标题: {item['title']}")
            print(f"描述: {item['desc'][:100]}{'...' if len(item['desc']) > 100 else ''}")
            print(f"链接: {item['note_url']}")
            print("-" * 50)


if __name__ == "__main__":
    main() 