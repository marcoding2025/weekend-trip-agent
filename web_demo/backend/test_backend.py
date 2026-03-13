#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
后端测试工具
提供命令行方式测试后端的API和WebSocket功能
"""

import os
import sys
import json
import time
import logging
import argparse
import requests
import socketio
from pathlib import Path
from threading import Event
from datetime import datetime

# 添加项目根目录到系统路径
current_dir = Path(__file__).parent.parent.parent
sys.path.append(str(current_dir))

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BackendTester:
    """后端测试工具类"""
    
    def __init__(self, api_url=None, socket_url=None):
        """
        初始化后端测试工具
        
        参数:
            api_url: API基础URL
            socket_url: WebSocket URL
        """
        # 默认使用本地地址
        self.api_url = api_url or "http://127.0.0.1:8000/api"
        self.socket_url = socket_url or "http://127.0.0.1:8000"
        
        # 会话ID
        self.session_id = None
        
        # 是否使用WebSocket
        self.use_socket = False
        self.socket_client = None
        self.response_event = Event()
        self.response_text = []
        
        logger.info(f"后端测试工具初始化 - API: {self.api_url}, WebSocket: {self.socket_url}")
    
    def test_health(self):
        """测试健康检查接口"""
        try:
            response = requests.get(f"{self.api_url}/health")
            logger.info(f"健康检查响应: {response.status_code}")
            logger.info(json.dumps(response.json(), ensure_ascii=False, indent=2))
            return response.json()
        except Exception as e:
            logger.error(f"健康检查异常: {e}")
            return None
    
    def test_http_chat(self, message):
        """测试HTTP聊天接口"""
        try:
            payload = {
                "message": message
            }
            if self.session_id:
                payload["session_id"] = self.session_id
            
            logger.info(f"发送HTTP请求: {payload}")
            start_time = time.time()
            response = requests.post(f"{self.api_url}/process", json=payload)
            end_time = time.time()
            
            logger.info(f"HTTP响应: {response.status_code}, 耗时: {end_time - start_time:.2f}秒")
            result = response.json()
            logger.info(json.dumps(result, ensure_ascii=False, indent=2))
            
            # 保存会话ID
            if "session_id" in result:
                self.session_id = result["session_id"]
                logger.info(f"会话ID: {self.session_id}")
            
            return result
        except Exception as e:
            logger.error(f"HTTP聊天异常: {e}")
            return None
    
    def connect_socket(self):
        """连接WebSocket服务器"""
        if self.socket_client:
            # 如果已连接则断开
            self.disconnect_socket()
        
        try:
            self.socket_client = socketio.Client()
            
            # 注册事件处理器
            @self.socket_client.event
            def connect():
                logger.info("Socket连接成功")
            
            @self.socket_client.event
            def disconnect():
                logger.info("Socket断开连接")
            
            @self.socket_client.event
            def connection_established(data):
                logger.info(f"连接已建立: {data}")
                if "session_id" in data:
                    self.session_id = data["session_id"]
                    logger.info(f"会话ID: {self.session_id}")
            
            @self.socket_client.event
            def agent_thinking(data):
                logger.info(f"代理思考中: {data}")
            
            @self.socket_client.event
            def agent_response(data):
                text = data.get("text", "")
                finished = data.get("finished", False)
                
                # 打印流式输出
                print(text, end="", flush=True)
                
                # 收集完整响应
                self.response_text.append(text)
                
                # 如果已完成，设置事件
                if finished:
                    print()  # 换行
                    logger.info("响应完成")
                    self.response_event.set()
            
            # 连接服务器
            logger.info(f"连接到WebSocket服务器: {self.socket_url}")
            self.socket_client.connect(self.socket_url)
            self.use_socket = True
            return True
        except Exception as e:
            logger.error(f"Socket连接异常: {e}")
            self.socket_client = None
            return False
    
    def disconnect_socket(self):
        """断开WebSocket连接"""
        if self.socket_client:
            try:
                self.socket_client.disconnect()
                logger.info("已断开Socket连接")
            except Exception as e:
                logger.error(f"Socket断开异常: {e}")
            finally:
                self.socket_client = None
                self.use_socket = False
    
    def test_socket_chat(self, message):
        """测试WebSocket聊天"""
        if not self.socket_client:
            if not self.connect_socket():
                logger.error("Socket未连接，无法发送消息")
                return None
        
        try:
            # 重置响应
            self.response_text = []
            self.response_event.clear()
            
            # 发送消息
            logger.info(f"发送Socket消息: {message}")
            self.socket_client.emit("process_message", {"message": message})
            
            # 等待响应完成
            print("\n等待响应...")
            start_time = time.time()
            if self.response_event.wait(timeout=120):  # 最多等待2分钟
                end_time = time.time()
                logger.info(f"响应完成，耗时: {end_time - start_time:.2f}秒")
                full_response = "".join(self.response_text)
                return {
                    "success": True,
                    "response": full_response,
                    "session_id": self.session_id,
                    "processing_time": end_time - start_time
                }
            else:
                logger.warning("响应超时")
                return {
                    "success": False,
                    "error": "响应超时"
                }
        except Exception as e:
            logger.error(f"Socket聊天异常: {e}")
            return None
    
    def test_list_sessions(self):
        """测试会话列表接口"""
        try:
            response = requests.get(f"{self.api_url}/sessions")
            logger.info(f"会话列表响应: {response.status_code}")
            result = response.json()
            logger.info(json.dumps(result, ensure_ascii=False, indent=2))
            return result
        except Exception as e:
            logger.error(f"获取会话列表异常: {e}")
            return None
    
    def clear_socket_history(self):
        """清除WebSocket会话历史"""
        if not self.socket_client:
            logger.error("Socket未连接，无法清除历史")
            return False
        
        try:
            logger.info("发送清除历史请求")
            self.socket_client.emit("clear_history")
            # 简单等待一下服务器处理
            time.sleep(1)
            return True
        except Exception as e:
            logger.error(f"清除历史异常: {e}")
            return False
    
    def clear_http_history(self):
        """清除HTTP会话历史"""
        if not self.session_id:
            logger.error("未找到会话ID，无法清除历史")
            return False
        
        try:
            response = requests.post(f"{self.api_url}/sessions/{self.session_id}/clear")
            logger.info(f"清除历史响应: {response.status_code}")
            result = response.json()
            logger.info(json.dumps(result, ensure_ascii=False, indent=2))
            return result.get("status") == "success"
        except Exception as e:
            logger.error(f"清除历史异常: {e}")
            return False

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="后端测试工具")
    parser.add_argument("--api", default="http://127.0.0.1:8000/api", help="API基础URL")
    parser.add_argument("--socket", default="http://127.0.0.1:8000", help="WebSocket URL")
    parser.add_argument("--mode", choices=["http", "socket"], default="socket", help="通信模式")
    args = parser.parse_args()
    
    # 创建测试工具
    tester = BackendTester(api_url=args.api, socket_url=args.socket)
    
    # 测试健康检查
    health = tester.test_health()
    if not health or health.get("status") != "ok":
        logger.error("健康检查失败，服务可能未启动")
        sys.exit(1)
    
    # 如果使用WebSocket，先连接
    if args.mode == "socket":
        if not tester.connect_socket():
            logger.error("Socket连接失败，切换到HTTP模式")
            args.mode = "http"
    
    print("\n=== 团建助手测试客户端 ===")
    print(f"通信模式: {args.mode.upper()}")
    print("输入 'q' 或 'exit' 结束对话")
    print("输入 'clear' 清除历史记录")
    print("输入 'sessions' 查看会话列表")
    print("===========================\n")
    
    # 交互循环
    try:
        while True:
            user_input = input("\n请输入消息: ")
            
            # 检查特殊命令
            if user_input.lower() in ['q', 'exit', 'quit']:
                print("再见!")
                break
            elif user_input.lower() == 'clear':
                if args.mode == "socket":
                    tester.clear_socket_history()
                else:
                    tester.clear_http_history()
                continue
            elif user_input.lower() == 'sessions':
                tester.test_list_sessions()
                continue
            
            # 发送消息
            if args.mode == "socket":
                tester.test_socket_chat(user_input)
            else:
                result = tester.test_http_chat(user_input)
                if result and "response" in result:
                    print(f"\n{result['response']}")
    
    except KeyboardInterrupt:
        print("\n程序已中断")
    except Exception as e:
        logger.error(f"运行异常: {e}")
    finally:
        # 断开连接
        if args.mode == "socket":
            tester.disconnect_socket()

if __name__ == "__main__":
    main() 