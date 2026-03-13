#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
偏好监视器
监视方案文件变化并提取用户偏好，完全独立工作，不需要修改现有代码
"""

import os
import time
import json
import glob
import re
import logging
import signal
import platform
from datetime import datetime, timedelta
import sys
from pathlib import Path

# 添加项目根目录到系统路径
current_dir = Path(__file__).parent
sys.path.append(str(current_dir))

# 确保日志目录存在
logs_dir = os.path.join(current_dir, "logs")
os.makedirs(logs_dir, exist_ok=True)

# 配置日志
log_file = os.path.join(logs_dir, f"preference_monitor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

from interactive_tb.utils.preference_extractor import PreferenceExtractor

# 全局变量，用于信号处理
running = True

def signal_handler(sig, frame):
    """处理终止信号"""
    global running
    logger.info(f"收到信号 {sig}，准备终止...")
    running = False

# 注册信号处理器
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

class PreferenceMonitor:
    """
    监视方案文件变化并提取用户偏好
    完全独立工作，不需要修改现有代码
    """
    
    def __init__(self):
        """初始化监视器"""
        self.extractor = PreferenceExtractor()
        self.plans_dir = os.path.join("results", "plans")
        self.context_dir = "prompts_log"
        self.processed_plans_file = os.path.join("results", "processed_plans.json")
        self.processed_plans = self._load_processed_plans()
        
        # 确保目录存在
        os.makedirs(self.plans_dir, exist_ok=True)
        
        logger.info(f"偏好提取监视器已初始化 (运行平台: {platform.system()})")
    
    def _load_processed_plans(self):
        """加载已处理过的方案列表"""
        if os.path.exists(self.processed_plans_file):
            try:
                with open(self.processed_plans_file, "r", encoding="utf-8") as f:
                    return set(json.load(f))
            except Exception as e:
                logger.error(f"读取已处理方案列表出错: {e}")
        
        return set()
    
    def _save_processed_plans(self):
        """保存已处理过的方案列表"""
        try:
            with open(self.processed_plans_file, "w", encoding="utf-8") as f:
                json.dump(list(self.processed_plans), f)
        except Exception as e:
            logger.error(f"保存已处理方案列表出错: {e}")
    
    def start(self):
        """启动监视器"""
        logger.info("偏好提取监视器已启动...")
        global running
        
        try:
            # 首次启动时执行一次扫描
            self._check_new_plans()
            
            # 持续监视
            while running:
                # 每10秒检查一次
                time.sleep(10)
                self._check_new_plans()
                
        except KeyboardInterrupt:
            logger.info("监视器已手动停止")
        except Exception as e:
            logger.error(f"监视器异常: {e}")
        finally:
            logger.info("监视器已停止运行")
    
    def _check_new_plans(self):
        """检查新的方案文件"""
        # 获取所有方案文件
        plan_files = glob.glob(os.path.join(self.plans_dir, "plan_*_v*.md"))
        
        for plan_file in plan_files:
            # 提取方案ID和版本
            match = re.search(r'plan_([a-z0-9]+)_v(\d+)\.md', os.path.basename(plan_file))
            if not match:
                continue
                
            plan_id, version = match.groups()
            file_key = f"{plan_id}_v{version}"
            
            # 如果已处理过则跳过
            if file_key in self.processed_plans:
                continue
            
            logger.info(f"发现新方案: {file_key}")
            
            # 读取方案文件，提取创建时间
            try:
                with open(plan_file, "r", encoding="utf-8") as f:
                    content = f.read()
                    time_match = re.search(r'\*\*创建时间\*\*: (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})', content)
                    if not time_match:
                        logger.warning(f"无法从方案 {file_key} 提取创建时间，使用文件修改时间")
                        plan_time = datetime.fromtimestamp(os.path.getmtime(plan_file))
                    else:
                        plan_time_str = time_match.group(1)
                        plan_time = datetime.strptime(plan_time_str, "%Y-%m-%d %H:%M:%S")
            except Exception as e:
                logger.error(f"读取方案 {file_key} 出错: {e}")
                continue
            
            # 查找相近时间的上下文文件
            context_data = self._find_context_for_plan(plan_time)
            
            # 提取偏好和活动类型
            try:
                logger.info(f"为方案 {plan_id} 提取偏好和活动类型")
                result = self.extractor.extract_from_plan(plan_id, content, context_data or [])
                
                if result["success"]:
                    preferences_count = len(result.get("preferences", []))
                    activities_count = len(result.get("activities", []))
                    logger.info(f"方案 {plan_id} 提取成功: {preferences_count} 项偏好, {activities_count} 项活动类型")
                    
                    # 标记为已处理
                    self.processed_plans.add(file_key)
                    self._save_processed_plans()
                else:
                    logger.warning(f"方案 {plan_id} 提取失败: {result.get('error')}")
            except Exception as e:
                logger.error(f"提取方案 {plan_id} 偏好时出错: {e}")
    
    def _find_context_for_plan(self, plan_time):
        """查找与方案时间相近的上下文文件"""
        # 查找时间窗口 (前后10分钟)
        time_window = 10  # 分钟
        start_time = plan_time - timedelta(minutes=time_window)
        end_time = plan_time + timedelta(minutes=time_window)
        
        logger.debug(f"查找时间范围: {start_time} ~ {end_time}")
        
        # 获取所有上下文文件
        context_files = glob.glob(os.path.join(self.context_dir, "llm_context_*.json"))
        closest_file = None
        min_time_diff = timedelta(days=999)
        
        for context_file in context_files:
            # 从文件名提取时间
            time_match = re.search(r'llm_context_(\d{8}_\d{6})\.json', os.path.basename(context_file))
            if not time_match:
                continue
                
            file_time_str = time_match.group(1)
            try:
                file_time = datetime.strptime(file_time_str, "%Y%m%d_%H%M%S")
            except ValueError:
                continue
            
            # 计算时间差
            time_diff = abs(file_time - plan_time)
            
            # 检查是否在窗口内且更接近
            if start_time <= file_time <= end_time and time_diff < min_time_diff:
                min_time_diff = time_diff
                closest_file = context_file
        
        if closest_file:
            logger.info(f"找到匹配的上下文文件: {os.path.basename(closest_file)} (时间差: {min_time_diff})")
            try:
                with open(closest_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"读取上下文文件 {closest_file} 出错: {e}")
        else:
            logger.warning(f"未找到与方案时间 {plan_time} 匹配的上下文文件")
        
        return None
    
    def process_specific_plan(self, plan_id):
        """处理指定的方案文件（用于手动触发）"""
        # 查找方案文件
        plan_files = glob.glob(os.path.join(self.plans_dir, f"plan_{plan_id}_v*.md"))
        if not plan_files:
            logger.error(f"找不到方案 {plan_id} 的文件")
            return False
        
        # 使用最新版本
        plan_file = sorted(
            plan_files, 
            key=lambda x: int(re.search(r'_v(\d+)', x).group(1))
        )[-1]
        
        file_key = os.path.basename(plan_file).replace(".md", "")
        logger.info(f"处理方案: {file_key}")
        
        # 读取方案内容
        try:
            with open(plan_file, "r", encoding="utf-8") as f:
                content = f.read()
                
            # 提取创建时间
            time_match = re.search(r'\*\*创建时间\*\*: (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})', content)
            if time_match:
                plan_time_str = time_match.group(1)
                plan_time = datetime.strptime(plan_time_str, "%Y-%m-%d %H:%M:%S")
            else:
                plan_time = datetime.fromtimestamp(os.path.getmtime(plan_file))
        except Exception as e:
            logger.error(f"读取方案 {plan_id} 出错: {e}")
            return False
        
        # 查找上下文文件
        context_data = self._find_context_for_plan(plan_time)
        
        # 提取偏好
        try:
            logger.info(f"为方案 {plan_id} 提取偏好和活动类型")
            result = self.extractor.extract_from_plan(plan_id, content, context_data or [])
            
            if result["success"]:
                preferences_count = len(result.get("preferences", []))
                activities_count = len(result.get("activities", []))
                logger.info(f"方案 {plan_id} 提取成功: {preferences_count} 项偏好, {activities_count} 项活动类型")
                
                # 标记为已处理
                self.processed_plans.add(file_key)
                self._save_processed_plans()
                return True
            else:
                logger.warning(f"方案 {plan_id} 提取失败: {result.get('error')}")
                return False
        except Exception as e:
            logger.error(f"提取方案 {plan_id} 偏好时出错: {e}")
            return False


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="偏好提取监视器")
    parser.add_argument("--daemon", action="store_true", help="以守护进程模式运行")
    parser.add_argument("--process", type=str, help="处理指定ID的方案")
    parser.add_argument("--scan", action="store_true", help="扫描所有未处理的方案")
    args = parser.parse_args()
    
    monitor = PreferenceMonitor()
    
    if args.process:
        # 处理单个方案
        success = monitor.process_specific_plan(args.process)
        sys.exit(0 if success else 1)
    elif args.daemon:
        # 守护进程模式
        try:
            # 记录PID到文件
            pid = os.getpid()
            with open("preference_monitor.pid", "w") as f:
                f.write(str(pid))
            logger.info(f"偏好监视器守护进程已启动，PID: {pid}")
            
            monitor.start()
        except KeyboardInterrupt:
            logger.info("监视器已停止")
        finally:
            # 移除PID文件
            if os.path.exists("preference_monitor.pid"):
                os.remove("preference_monitor.pid")
    elif args.scan:
        # 只运行一次扫描
        logger.info("执行一次完整扫描...")
        monitor._check_new_plans()
        logger.info("扫描完成")
    else:
        # 默认：显示帮助信息
        parser.print_help()


if __name__ == "__main__":
    main() 