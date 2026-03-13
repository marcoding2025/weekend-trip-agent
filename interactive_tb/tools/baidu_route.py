#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
百度地图路线规划工具
提供基于百度地图的路径规划功能，支持查询不同交通方式（步行、驾车、公交）的耗时
直接使用百度地图Web API接口
"""

import os
import json
import logging
import requests
import traceback
from datetime import datetime
from typing import Dict, Any, Optional, List
from pathlib import Path
from dotenv import load_dotenv
from urllib.parse import urlencode

# 使用绝对导入
from interactive_tb.tools import Tool

# 配置日志
logger = logging.getLogger(__name__)
# 将日志级别设置为WARNING，只输出警告和错误信息
logger.setLevel(logging.WARNING)
logging.basicConfig(
    level=logging.WARNING,  # 改为WARNING级别
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# 加载环境变量
project_root = Path(__file__).parent.parent.parent
env_path = project_root / ".env"
load_dotenv(env_path)

class BaiduRouteTool(Tool):
    """百度地图路线规划工具"""

    @property
    def name(self) -> str:
        return "路线规划工具"
        
    @property
    def description(self) -> str:
        return "查询从A地点到B地点的不同交通方式（步行、驾车、公交）的路线规划和耗时"

    def __init__(self):
        """初始化百度地图路线规划工具"""
        # 从环境变量获取百度地图API密钥
        self.ak = os.environ.get('BAIDU_MAP_AK', 'Bu4NbTuDPKQUmDUL7MbV3TmJ8ieGvMUn')
        self.geo_url = "http://api.map.baidu.com/geocoding/v3/"
        self.direction_url = "http://api.map.baidu.com/direction/v2/"
        logger.debug(f"百度地图路线规划工具初始化完成")
    
    def geocode(self, address):
        """
        地理编码：将地址转换为经纬度坐标
        """
        params = {
            'address': address,
            'output': 'json',
            'ak': self.ak,
            'city': self.current_city  # 添加城市参数，确保在指定城市内搜索
        }
        
        try:
            response = requests.get(self.geo_url, params=params)
            # 改回DEBUG级别
            logger.debug(f"地理编码请求: {address}, 城市: {self.current_city}")
            result = response.json()
            
            if result['status'] == 0:
                location = result['result']['location']
                # 改回DEBUG级别
                logger.debug(f"地理编码结果: {address} -> 经度={location['lng']}, 纬度={location['lat']}")
                return {
                    'lng': location['lng'],
                    'lat': location['lat']
                }
            else:
                logger.warning(f"地理编码失败: {result.get('message', '未知错误')}")
                return None
        except Exception as e:
            logger.error(f"地理编码请求错误: {e}")
            logger.error(traceback.format_exc())
            return None
    
    def plan_route(self, origin, destination, mode='driving'):
        """
        规划路线
        
        参数:
        origin: 起点地址
        destination: 终点地址
        mode: 出行方式, 可选值: driving(驾车), walking(步行), transit(公交)
        
        返回:
        路线规划结果字典
        """
        # 先将地址转换为经纬度
        origin_location = self.geocode(origin)
        destination_location = self.geocode(destination)
        
        if not origin_location or not destination_location:
            error_msg = f"地址解析失败: 起点={origin}, 终点={destination}"
            logger.debug(error_msg)
            return {"status": "error", "message": error_msg}
        
        # 增加日志，记录地理编码后的坐标，改为DEBUG级别
        logger.debug(f"路线规划: {mode}, 起点坐标: {origin_location}, 终点坐标: {destination_location}")
        
        return self._plan_route_by_location(
            f"{origin_location['lat']},{origin_location['lng']}",
            f"{destination_location['lat']},{destination_location['lng']}",
            mode
        )
    
    def _plan_route_by_location(self, origin, destination, mode='driving'):
        """
        根据经纬度规划路线
        
        参数:
        origin: 起点经纬度 "纬度,经度"
        destination: 终点经纬度 "纬度,经度"
        mode: 出行方式
        """
        if mode == 'driving':
            url = f"{self.direction_url}driving"
            params = {
                'origin': origin,
                'destination': destination,
                'ak': self.ak,
                'output': 'json'
            }
        elif mode == 'walking':
            url = f"{self.direction_url}walking"
            params = {
                'origin': origin,
                'destination': destination,
                'ak': self.ak,
                'output': 'json'
            }
        elif mode == 'transit':
            url = f"{self.direction_url}transit/integrated"
            # 公交需要城市参数
            params = {
                'origin': origin,
                'destination': destination,
                'ak': self.ak,
                'output': 'json',
                'city': self.current_city
            }
        else:
            return {"status": "error", "message": f"不支持的出行方式: {mode}"}
        
        try:
            # 记录更详细的请求日志，改为DEBUG级别
            logger.debug(f"路线规划请求: {mode}, URL: {url}?{urlencode(params)}")
            response = requests.get(url, params=params)
            result = response.json()
            
            # 记录响应状态和基本信息，改为DEBUG级别
            logger.debug(f"路线规划响应: {mode}, 状态: {result.get('status')}")
            
            if result['status'] == 0:
                # 提取核心规划信息
                route_info = self._extract_route_info(result, mode)
                return route_info
            else:
                error_msg = f"路线规划失败: {result.get('message', '未知错误')}"
                logger.warning(error_msg)
                return {
                    "status": "error", 
                    "message": error_msg
                }
        except Exception as e:
            logger.error(f"路线规划请求错误: {e}")
            logger.error(traceback.format_exc())
            return {"status": "error", "message": f"请求错误: {e}"}
    
    def _extract_route_info(self, result, mode):
        """
        从API返回结果中提取路线信息
        """
        try:
            route_info = {
                "status": "success",
                "mode": mode,
                "origin": result.get('origin', ''),
                "destination": result.get('destination', ''),
                "routes": []
            }
            
            if mode == 'driving':
                # 驾车路线解析 - 只保留总体信息，去掉详细步骤
                for path in result['result']['routes']:
                    route = {
                        "distance": path['distance'],  # 距离，单位：米
                        "duration": path['duration'],  # 耗时，单位：秒
                        "toll": path.get('toll', 0)    # 过路费，单位：元
                        # 不再包含详细steps信息
                    }
                    route_info["routes"].append(route)
            
            elif mode == 'walking':
                # 步行路线解析 - 只保留总体信息，去掉详细步骤
                for path in result['result']['routes']:
                    route = {
                        "distance": path['distance'],  # 距离，单位：米
                        "duration": path['duration']   # 耗时，单位：秒
                        # 不再包含详细steps信息
                    }
                    route_info["routes"].append(route)
            
            elif mode == 'transit':
                # 公交路线解析 - 公交路线结构不同，保留详细信息
                for transit in result['result']['routes']:
                    route = {
                        "distance": transit['distance'],  # 距离，单位：米
                        "duration": transit['duration'],  # 耗时，单位：秒
                        "cost": transit.get('price', 0),   # 费用，单位：元
                        "segments": []
                    }
                    
                    # 公交路线的步骤在steps中，不是schemes
                    route_segments = []
                    for step_group in transit.get('steps', []):
                        for step in step_group:
                            seg_info = {
                                "distance": step.get('distance', 0),
                                "duration": step.get('duration', 0),
                                "instruction": step.get('instructions', ''),
                                "vehicle_info": step.get('vehicle_info', {}),
                                "path": step.get('path', '')
                            }
                            route_segments.append(seg_info)
                    
                    route["segments"] = route_segments
                    route_info["routes"].append(route)
            
            return route_info
        
        except KeyError as e:
            logger.error(f"解析路线信息错误: {e}")
            logger.error(traceback.format_exc())
            return {"status": "error", "message": f"解析路线信息错误: {e}"}
    
    def format_route(self, route_info):
        """
        格式化路线信息为人类易读的文本
        """
        if route_info["status"] != "success" or not route_info.get("routes"):
            return f"获取路线失败: {route_info.get('message', '未知错误')}"
        
        mode_names = {
            "driving": "驾车",
            "walking": "步行",
            "transit": "公交"
        }
        
        mode = route_info["mode"]
        mode_name = mode_names.get(mode, mode)
        
        # 取第一条路线
        route = route_info["routes"][0]
        distance = route["distance"]
        duration = route["duration"]
        
        # 格式化距离
        if distance >= 1000:
            distance_str = f"{distance/1000:.1f}公里"
        else:
            distance_str = f"{distance}米"
        
        # 格式化时间
        hours = duration // 3600
        minutes = (duration % 3600) // 60
        time_str = ""
        if hours > 0:
            time_str += f"{hours}小时"
        if minutes > 0 or hours == 0:
            time_str += f"{minutes}分钟"
        
        # 确保起点和终点名称不为空
        origin = route_info.get('origin', '未知起点')
        destination = route_info.get('destination', '未知终点')
        
        result = f"【{mode_name}路线】\n从 {origin} 到 {destination}\n"
        result += f"距离: {distance_str}, 耗时: {time_str}"
        
        # 添加费用信息
        if mode == "driving" and "toll" in route:
            result += f", 过路费: {route['toll']}元"
            
            # 添加出租车费用估算
            taxi_fee = distance * 0.0025  # 粗略估算，每公里2.5元
            base_fee = 13  # 起步价
            result += f"\n出租车费用估算: {base_fee + taxi_fee:.0f}元"
            
        elif mode == "transit" and "cost" in route:
            result += f"\n公交费用: {route['cost']}元"
            
        return result

    def execute(self, origin: str = None, destination: str = None, city: str = None, 
               mode: str = "all", **kwargs) -> str:
        """
        执行路线规划
        
        参数:
            origin: 起点名称或坐标
            destination: 终点名称或坐标
            city: 城市名称（必填）
            mode: 出行方式（driving/transit/walking/all）
            
        返回:
            str: 格式化的路线规划结果
        """
        # 参数检查
        if not origin or not destination:
            return self.format_result(
                "必须提供起点和终点",
                error=True
            )
            
        if not city:
            return self.format_result(
                "必须指定城市名称，以确保在正确的城市范围内规划路线",
                error=True
            )
            
        # 设置当前城市
        self.current_city = city
        
        # 生成文件ID
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sanitized_origin = origin.replace(" ", "_").replace("/", "_")[:20]
        sanitized_dest = destination.replace(" ", "_").replace("/", "_")[:20]
        file_id = f"{timestamp}_{sanitized_origin}_to_{sanitized_dest}"
        
        try:
            # 只查询三种主要交通方式：步行、驾车、公交
            modes = ["driving", "transit", "walking"]
            results = []
            raw_results = {}
            
            for m in modes:
                route_info = self.plan_route(origin, destination, m)
                # 手动设置起点和终点名称
                if route_info["status"] == "success":
                    route_info["origin"] = origin
                    route_info["destination"] = destination
                formatted_result = self.format_route(route_info)
                results.append(formatted_result)
                raw_results[m] = route_info
            
            formatted_results = "\n\n".join(results)
            
            # 缓存结果
            try:
                from ..utils.tool_cache import ToolResultCache
                tool_cache = ToolResultCache()
                # 存储原始结果数据
                raw_data = {
                    "origin": origin,
                    "destination": destination,
                    "city": self.current_city,
                    "results": raw_results
                }
                tool_cache.save_tool_result("路线规划工具", raw_data, file_id)
                logger.debug(f"路径规划结果已保存，ID: {file_id}")
            except Exception as e:
                logger.warning(f"保存路径规划结果时出错: {e}")
                # 如果缓存失败，仍然返回格式化结果
                return self.format_result(
                    raw_results,
                    message=formatted_results
                )
            
            return self.format_result(
                raw_results,
                result_id=file_id,
                message=formatted_results
            )
            
        except Exception as e:
            logger.error(f"路径规划查询出错: {e}")
            logger.error(traceback.format_exc())
            error_message = f"查询从「{origin}」到「{destination}」的路径规划数据时出错: {str(e)}"
            return self.format_result(
                str(e),
                error=True,
                message=error_message
            )

# 测试代码
if __name__ == "__main__":
    tool = BaiduRouteTool()
    result = tool.execute(
        origin="北京市海淀区中关村",
        destination="北京市朝阳区国贸"
    )
    print(result)