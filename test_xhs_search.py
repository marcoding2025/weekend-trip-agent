#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
测试小红书搜索工具
"""

import sys
import os
import asyncio
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.append(str(project_root))
sys.path.append(str(project_root / "interactive_tb"))

# 设置日志级别
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_xhs_search():
    """测试小红书搜索功能"""
    try:
        # 导入搜索工具
        from interactive_tb.tools.xhs_search import XHSSearchTool
        
        # 创建搜索工具实例
        search_tool = XHSSearchTool()
        logger.info("小红书搜索工具创建成功")
        
        # 执行搜索
        test_keywords = "北京咖啡馆"
        logger.info(f"开始搜索关键词: {test_keywords}")
        
        # 直接调用异步方法避免嵌套事件循环问题
        raw_result = await search_tool.search_async(test_keywords, 5)
        
        # 格式化结果
        formatted_results = search_tool._format_results(raw_result)
        result_count = len(raw_result) if isinstance(raw_result, list) else 0
        display_count = min(result_count, 5)
        header = f"已完成关键词\"{test_keywords}\"的搜索，找到{result_count}条相关结果，展示前{display_count}条:\n\n"
        result = header + formatted_results
        
        logger.info("搜索完成")
        logger.info(f"搜索结果类型: {type(result)}")
        
        if isinstance(result, str):
            logger.info(f"搜索结果长度: {len(result)}")
            logger.info(f"搜索结果前200字符: {result[:200]}")
        else:
            logger.info(f"搜索结果: {result}")
            
        return True
        
    except Exception as e:
        logger.error(f"测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """主函数"""
    logger.info("开始测试小红书搜索工具...")
    
    # 运行异步测试
    success = asyncio.run(test_xhs_search())
    
    if success:
        logger.info("测试成功！")
        return 0
    else:
        logger.error("测试失败！")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 