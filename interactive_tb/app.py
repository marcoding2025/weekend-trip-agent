#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import logging
import time
import argparse
from datetime import datetime
from pathlib import Path

# 添加父目录到系统路径，确保可以导入utils模块
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
sys.path.append(str(parent_dir))

# 导入工具类
from interactive_tb.utils.llm_client import LLMClient
from interactive_tb.utils.context_manager import ContextManager
from interactive_tb.utils.data_loader import DataLoader
from interactive_tb.utils.prompt_manager import PromptManager

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TeamBuildingApp:
    """
    团建活动推荐系统主应用类
    实现对话式交互和团建方案推荐
    """
    
    def __init__(self, data_file="search_contents_2025-05-05.json", use_full_data=True, debug_prompts=False, stream_output=False):
        """
        初始化应用
        
        参数:
            data_file: 小红书数据文件路径
            use_full_data: 是否使用完整数据作为上下文
            debug_prompts: 是否记录prompt信息
            stream_output: 是否使用流式输出
        """
        logger.info("初始化团建活动推荐系统...")
        self.use_full_data = use_full_data
        self.debug_prompts = debug_prompts
        self.stream_output = stream_output
        
        # 初始化各个组件
        self.llm_client = LLMClient(debug_prompts=debug_prompts)
        self.context_manager = ContextManager(max_history_length=24, debug_prompts=debug_prompts)
        self.data_loader = DataLoader(data_file)
        self.prompt_manager = PromptManager()
        
        # 加载小红书数据
        self.data_loader.load_data()
        logger.info("数据加载完成")
        
        # 准备数据上下文
        if self.use_full_data:
            logger.info("使用完整数据作为上下文")
            data_context = self.data_loader.prepare_full_data_context()
            # 保存上下文到文件以便检查
            with open("full_context.txt", "w", encoding="utf-8") as f:
                f.write(data_context)
            logger.info("完整数据上下文已保存到 full_context.txt")
        else:
            logger.info("使用数据摘要作为上下文")
            data_context = self.data_loader.get_data_summary()
            
        # 设置系统提示
        system_prompt = self.prompt_manager.get_system_prompt(data_context, use_full_data=self.use_full_data)
        self.context_manager.add_message("system", system_prompt)
        
        # 保存结果的目录
        self.save_dir = os.path.join(os.getcwd(), "results")
        os.makedirs(self.save_dir, exist_ok=True)
    
    def _get_requirements_from_user(self):
        """从用户获取团建需求"""
        requirements = {}
        
        print("\n" + "-"*50)
        print("欢迎使用团建活动推荐系统!")
        print("-"*50)
        print("请按照提示输入您的团建需求")
        print("(直接按回车可使用默认值)\n")
        
        # 获取人数和预算
        try:
            people_count = input("参与人数 (默认: 20人): ").strip()
            requirements["people_count"] = int(people_count) if people_count else 20
            
            budget_per_person = input("人均预算 (默认: 500元): ").strip()
            requirements["budget_per_person"] = int(budget_per_person) if budget_per_person else 500
            
            total_budget = requirements["people_count"] * requirements["budget_per_person"]
            requirements["total_budget"] = total_budget
            print(f"总预算: {total_budget}元")
        except ValueError:
            print("输入无效，使用默认值")
            requirements["people_count"] = 20
            requirements["budget_per_person"] = 500
            requirements["total_budget"] = 10000
        
        # 获取日期和时间
        date = input("\n活动日期 (默认: 2025/5/6): ").strip()
        requirements["date"] = date if date else "2025/5/6"
        
        start_time = input("开始时间 (默认: 14:00): ").strip()
        requirements["start_time"] = start_time if start_time else "14:00"
        
        end_time = input("结束时间 (默认: 21:00): ").strip()
        requirements["end_time"] = end_time if end_time else "21:00"
        
        try:
            # 简单计算时长(假设时间格式为HH:MM)
            if start_time and end_time:
                start_hour = int(requirements["start_time"].split(":")[0])
                end_hour = int(requirements["end_time"].split(":")[0])
                duration = end_hour - start_hour
            else:
                duration = 7
            requirements["duration"] = duration
            print(f"活动时长: {duration}小时")
        except:
            requirements["duration"] = 7
        
        # 获取地点信息
        start_location = input("\n出发地点 (默认: 三里屯): ").strip()
        requirements["start_location"] = start_location if start_location else "三里屯"
        
        activity_area = input("活动区域 (默认: 北京): ").strip()
        requirements["activity_area"] = activity_area if activity_area else "北京"
        
        # 获取活动需求
        activity_requirements = input("\n活动需求 (默认: 包含餐饮活动和娱乐活动): ").strip()
        requirements["activity_requirements"] = activity_requirements if activity_requirements else "包含餐饮活动和娱乐活动"
        
        # 获取排除活动类型
        exclude_activities = input("\n排除活动类型 (默认: 卡丁车、日料): ").strip()
        requirements["exclude_activities"] = exclude_activities if exclude_activities else "卡丁车、日料"
        
        # 获取团队偏好
        print("\n团队偏好 (多行输入，输入空行结束): ")
        team_preferences = []
        while True:
            preference = input()
            if not preference:
                break
            team_preferences.append(preference)
        
        if not team_preferences:
            team_preferences = ["明星打卡餐厅、室内活动", "不喜欢辣食 (80%)", "团队对烤全羊没兴趣 (75%)"]
        
        requirements["team_preferences"] = "\n".join(team_preferences)
        
        print("\n您的需求已保存，正在生成团建方案...")
        return requirements
    
    def start_initial_conversation(self):
        """开始初始对话，获取用户需求并生成第一轮推荐"""
        requirements = self._get_requirements_from_user()
        
        # 构建初始用户提示词
        initial_prompt = self.prompt_manager.get_initial_user_prompt(requirements)
        self.context_manager.add_message("user", initial_prompt)
        
        # 开始生成回复
        print("\n正在生成团建方案，请稍候...\n")
        
        response = self._get_llm_response()
        
        # 保存此轮对话结果
        self._save_results(requirements, initial_prompt, response)
        
        return requirements
    
    def _get_llm_response(self):
        """获取LLM响应并处理"""
        messages = self.context_manager.get_context_for_llm()
        
        if not self.stream_output:
            # 非流式输出模式 - 使用加载动画
            done = False
            def loading_animation():
                animation = "|/-\\"
                idx = 0
                while not done:
                    print(f"\r生成中 {animation[idx % len(animation)]}", end="")
                    idx += 1
                    time.sleep(0.1)
            
            # 开始发送请求，同时显示加载动画
            import threading
            t = threading.Thread(target=loading_animation)
            t.start()
            
            try:
                # 获取LLM原始响应
                response = self.llm_client.get_response(messages, temperature=0.5)
                
                # 处理响应中的引用，确保链接完整性
                if self.data_loader.data:
                    logger.info("开始验证和修复引用链接...")
                    response = self.llm_client.extract_references(response, self.data_loader.data)
                    logger.info("引用链接处理完成")
                
            finally:
                done = True
                t.join()
                print("\r" + " " * 20 + "\r", end="")  # 清除加载动画
            
            # 保存助手回复
            self.context_manager.add_message("assistant", response)
            
            # 打印响应
            print("-" * 80)
            print(response)
            print("-" * 80)
        
        else:
            # 流式输出模式
            print("-" * 80)
            
            # 收集完整响应
            full_response = ""
            
            # 回调函数处理每个流式响应片段
            def handle_stream(chunk, is_finished):
                nonlocal full_response
                if not is_finished:
                    print(chunk, end="", flush=True)
                    full_response += chunk
            
            # 获取流式响应
            self.llm_client.get_stream_response(
                messages, 
                temperature=0.5,
                callback=handle_stream
            )
            
            # 处理响应中的引用，确保链接完整性
            if self.data_loader.data:
                logger.info("\n开始验证和修复引用链接...")
                full_response = self.llm_client.extract_references(full_response, self.data_loader.data)
                logger.info("引用链接处理完成")
                
                # 如果链接被修复，重新打印完整响应
                print("\n\n修正链接后的完整回复:")
                print(full_response)
            
            # 保存助手回复
            self.context_manager.add_message("assistant", full_response)
            
            print("\n" + "-" * 80)
            response = full_response
        
        return response
    
    def _save_results(self, requirements, prompt, response):
        """保存对话结果到文件"""
        now = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(self.save_dir, f"team_building_plan_{now}.txt")
        
        with open(filename, "w", encoding="utf-8") as f:
            f.write("=" * 50 + "\n")
            f.write("团建活动方案\n")
            f.write("=" * 50 + "\n\n")
            
            f.write("需求概要:\n")
            f.write("-" * 30 + "\n")
            f.write(f"使用数据模式: {'完整数据' if self.use_full_data else '数据摘要'}\n")
            f.write(f"参与人数: {requirements.get('people_count', '未指定')} 人\n")
            f.write(f"人均预算: {requirements.get('budget_per_person', '未指定')} 元\n")
            f.write(f"总预算: {requirements.get('total_budget', '未指定')} 元\n")
            f.write(f"活动日期: {requirements.get('date', '未指定')}\n")
            f.write(f"时间: {requirements.get('start_time', '未指定')} - {requirements.get('end_time', '未指定')}\n")
            f.write(f"地点: {requirements.get('start_location', '未指定')} - {requirements.get('activity_area', '未指定')}\n\n")
            
            f.write("用户输入:\n")
            f.write("-" * 30 + "\n")
            f.write(prompt + "\n\n")
            
            f.write("生成的方案:\n")
            f.write("-" * 30 + "\n")
            f.write(response + "\n\n")
            
            f.write("=" * 50 + "\n")
            f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        logger.info(f"结果已保存到: {filename}")
        print(f"\n方案已保存到: {filename}")
        return filename
    
    def continue_conversation(self):
        """继续对话，让用户与系统进行交互"""
        print("\n" + "-"*50)
        print("现在您可以继续与系统交流，调整方案需求")
        print("输入'quit'或'exit'结束对话")
        print("-"*50)
        
        while True:
            # 获取用户输入
            user_input = input("\n您: ").strip()
            
            # 检查是否退出
            if user_input.lower() in ["quit", "exit", "退出", "结束"]:
                print("\n感谢使用团建活动推荐系统，再见！")
                break
                
            # 如果输入为空，提示重新输入
            if not user_input:
                print("请输入您的问题或需求")
                continue
                
            # 添加用户消息到上下文
            self.context_manager.add_message("user", user_input)
            
            # 获取回复
            print("\n正在生成回复，请稍候...\n")
            response = self._get_llm_response()
            
            # 这里不保存结果，因为是连续对话

def main():
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="团建活动推荐系统")
    parser.add_argument("--data-file", default="search_contents_2025-05-05.json",
                        help="小红书数据文件路径")
    parser.add_argument("--use-summary", action="store_true",
                        help="使用数据摘要而非完整数据作为上下文")
    parser.add_argument("--debug-prompts", action="store_true",
                        help="记录完整prompt及上下文信息")
    parser.add_argument("--stream", action="store_true",
                        help="使用流式输出模式实时显示生成内容")
    args = parser.parse_args()
    
    # 初始化应用
    app = TeamBuildingApp(
        data_file=args.data_file, 
        use_full_data=not args.use_summary,
        debug_prompts=args.debug_prompts,
        stream_output=args.stream
    )
    
    try:
        # 开始初始对话
        app.start_initial_conversation()
        
        # 继续交互对话
        app.continue_conversation()
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        logger.error(f"程序运行出错: {e}")
        import traceback
        logger.error(traceback.format_exc())
        print(f"\n程序运行出错: {e}")
    finally:
        print("\n感谢使用团建活动推荐系统，再见！")

if __name__ == "__main__":
    main()