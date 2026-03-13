#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
周末活动策划助手
基于ReAct代理架构，支持用户通过命令行进行实时交互
"""

import os
import sys
import logging
import argparse
import re
from pathlib import Path
import warnings

# 添加项目根目录到系统路径
current_dir = Path(__file__).parent
sys.path.append(str(current_dir))

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
# 过滤掉MediaCrawler和相关模块的日志（包括错误）
for log_name in ['media_platform', 'MediaCrawler', 'playwright', 'urllib3', 'asyncio', 
                'selenium', 'requests', 'urllib3', 'chardet', 
                'interactive_tb.tools.baidu_route', 'interactive_tb.tools.baidu_poi',
                'interactive_tb.tools.weather', 'interactive_tb.tools.context_access',
                'interactive_tb.tools.xhs_search', 'interactive_tb.react', 
                'interactive_tb.utils']:
    logging.getLogger(log_name).setLevel(logging.CRITICAL)

# 屏蔽RuntimeWarning
warnings.filterwarnings("ignore", category=RuntimeWarning)

# 导入ReactAgent和工具
from interactive_tb.react.react_agent import ReactAgent
from interactive_tb.tools.xhs_search import XHSSearchTool
from interactive_tb.tools.planning_doc_tool import PlanningDocTool

def print_color(text, color="blue", bold=False):
    """
    带颜色打印文本
    
    参数:
        text: 要打印的文本
        color: 颜色，可选值：blue, green, red, yellow等
        bold: 是否使用粗体
    """
    # ANSI颜色代码
    colors = {
        "blue": "\033[94m",
        "green": "\033[92m",
        "red": "\033[91m",
        "yellow": "\033[93m",
        "reset": "\033[0m",
        "bold": "\033[1m"
    }
    
    # 如果color不在预定义颜色中，默认使用蓝色
    color_code = colors.get(color.lower(), colors["blue"])
    bold_code = colors["bold"] if bold else ""
    reset_code = colors["reset"]
    
    print(f"{bold_code}{color_code}{text}{reset_code}")

def get_multiline_input():
    """
    获取用户的多行输入，直到输入空行为止
    
    返回:
        str: 合并后的输入文本
    """
    print_color("请输入您的周末活动需求 (输入空行完成):")
    lines = []
    while True:
        line = input("> ")
        if not line:  # 如果是空行则结束输入
            break
        lines.append(line)
    
    return "\n".join(lines)

def clear_screen():
    """清除屏幕"""
    os.system('cls' if os.name == 'nt' else 'clear')

def print_welcome():
    """打印欢迎信息"""
    clear_screen()
    print_color("🏢 欢迎使用周末活动策划助手！")

def stream_callback(message, finished):
    """
    流式回调函数，处理LLM输出的文本块
    
    参数:
        message: 消息字典，包含type和content字段
        finished: 是否完成
    """
    # 根据消息类型处理不同的输出
    if isinstance(message, dict):
        msg_type = message.get("type", "")
        content = message.get("content", "")
        
        # 根据消息类型使用不同颜色
        if msg_type == "thinking":
            # 思考过程使用蓝色
            print_color(content, color="blue", bold=False)
        elif msg_type == "tool_call":
            # 工具调用使用黄色
            print_color("正在调用工具...", color="yellow", bold=True)
            # 不显示工具调用的具体参数
        elif msg_type == "tool_execution":
            # 工具执行使用黄色
            print_color(content, color="yellow", bold=False)
        elif msg_type == "tool_result":
            # 工具结果使用绿色
            print_color(content, color="green", bold=False)
        elif msg_type == "response":
            # 最终回复使用默认颜色
            print(content, end='', flush=True)
        elif msg_type == "error":
            # 错误信息使用红色
            print_color(content, color="red", bold=True)
        else:
            # 其他类型消息使用默认方式显示
            print(content, end='', flush=True)
    else:
        # 兼容旧格式，直接显示文本
        print(message, end='', flush=True)
    
    # 如果一个输出块结束，添加换行符
    if finished:
        print()

def main():
    """主程序入口"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="周末活动专家交互式助手")
    parser.add_argument("--debug", action="store_true", help="启用调试模式")
    parser.add_argument("--max-iterations", type=int, default=20, 
                       help="单次对话中最大工具调用次数 (默认: 20)")
    parser.add_argument("--test-tool", action="store_true", help="(已废弃，无需使用)")
    parser.add_argument("--no-color", action="store_true", help="禁用彩色输出")
    parser.add_argument("--skip-form", action="store_true", help="跳过登陆表单页面")
    args = parser.parse_args()
    
    # 设置环境变量，用于前端检测是否跳过表单
    if args.skip_form:
        os.environ["SKIP_FORM"] = "true"
    
    # 打印欢迎信息
    print_welcome()
    
    try:
        # 创建ReAct代理
        print_color("\n正在初始化周末活动专家...", color="blue")
        agent = ReactAgent(max_iterations=args.max_iterations, debug_mode=args.debug)
        
        # 注册小红书搜索工具
        print_color("正在连接信息来源...", color="blue")
        xhs_tool = XHSSearchTool()
        if agent.register_tool(xhs_tool):
            print_color("✓ 小红书搜索工具注册成功！", color="green")
        else:
            print_color("⚠ 小红书搜索工具注册失败", color="red")
        
        # 注册规划文档工具
        print_color("正在初始化规划文档工具...", color="blue")
        planning_tool = PlanningDocTool()
        if agent.register_tool(planning_tool):
            print_color("✓ 规划文档工具注册成功！", color="green")
        else:
            print_color("⚠ 规划文档工具注册失败", color="red")
        
        print_color("✓ 系统准备就绪！", color="green", bold=True)
        
        # 交互循环
        conversation_count = 0
        while True:
            conversation_count += 1
            print_color("\n" + "-"*50)
            print_color(f"对话 #{conversation_count}")
            
            # 提示用户输入，可能是单行或多行
            print_color("\n输入消息:")
            
            # 获取第一行输入
            first_line = input("> ")
            
            # 检查是否退出
            if first_line.lower() in ['q', 'exit', 'quit']:
                print_color("\n感谢使用周末活动策划助手，再见！")
                break
            
            # 如果第一行有内容，开始收集多行输入
            if first_line:
                lines = [first_line]
                while True:
                    # 后续行不使用">"提示符，使用空白提示符便于复制粘贴
                    line = input()
                    if not line:  # 空行表示输入完成
                        break
                    lines.append(line)
                
                user_input = "\n".join(lines)
            else:
                # 空输入，提示重新输入
                print_color("请输入您的需求")
                continue
            
            print_color("正在思考...")
            
            # 启用流式输出
            agent.process_user_message(user_input, stream_callback=stream_callback)
    
    except KeyboardInterrupt:
        print_color("\n\n程序被用户中断")
    except Exception as e:
        logger.error(f"程序运行出错: {e}", exc_info=True)
        print_color(f"\n很抱歉，程序遇到错误: {e}", color="red")
    finally:
        print_color("\n感谢使用周末活动专家交互式助手！")

if __name__ == "__main__":
    main()