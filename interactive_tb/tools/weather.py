#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
天气查询工具
提供基于WeatherAPI.com的天气数据查询功能
"""

import os
import json
import logging
import requests
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path
from dotenv import load_dotenv

# 导入工具基类
from . import Tool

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

# 中文城市名到英文名的映射
CHINESE_TO_ENGLISH_CITIES = {
    "北京": "Beijing",
    "上海": "Shanghai",
    "广州": "Guangzhou",
    "深圳": "Shenzhen",
    "香港": "Hong Kong",
    "澳门": "Macau",
    "台北": "Taipei",
    "天津": "Tianjin",
    "重庆": "Chongqing",
    "杭州": "Hangzhou",
    "南京": "Nanjing",
    "武汉": "Wuhan",
    "西安": "Xian",
    "成都": "Chengdu",
    "长沙": "Changsha",
    "大连": "Dalian",
    "沈阳": "Shenyang",
    "青岛": "Qingdao",
    "济南": "Jinan",
    "太原": "Taiyuan",
    "郑州": "Zhengzhou",
    "长春": "Changchun",
    "哈尔滨": "Harbin",
    "福州": "Fuzhou",
    "厦门": "Xiamen",
    "南宁": "Nanning",
    "昆明": "Kunming",
    "贵阳": "Guiyang",
    "兰州": "Lanzhou",
    "拉萨": "Lhasa",
    "银川": "Yinchuan",
    "乌鲁木齐": "Urumqi",
    "海口": "Haikou",
    "三亚": "Sanya",
    "苏州": "Suzhou",
    "南通": "Nantong",
    "无锡": "Wuxi",
    "宁波": "Ningbo",
    "温州": "Wenzhou"
}

class WeatherTool(Tool):
    """天气预报工具，封装WeatherAPI.com的未来天气预报功能"""
    
    @property
    def name(self) -> str:
        return "天气预报工具"
    
    @property
    def description(self) -> str:
        return "查询特定城市或地区未来1-10天的天气预报"
    
    def __init__(self):
        self.api_key = os.getenv("WEATHER_API_KEY")
        if not self.api_key:
            logger.warning("未找到WEATHER_API_KEY环境变量，天气预报工具将无法正常工作")
        self.base_url = "http://api.weatherapi.com/v1"
        logger.debug("天气预报工具初始化完成")
    
    def execute(self, location: str = None, days: int = 3, date: str = None, **kwargs) -> str:
        """
        执行天气预报查询
        
        参数:
            location: 位置（城市名称，支持中文）
            days: 天数(1-10)
            date: 指定日期（可选）
            
        返回:
            str: 格式化的天气预报结果
        """
        # 参数检查和预处理
        if location is None:
            return self.format_result(
                "必须提供位置参数",
                error=True
            )
            
        # 保存原始位置字符串，用于错误提示
        original_location = location
            
        # 生成文件ID
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sanitized_location = location.replace(" ", "_").replace("/", "_")[:30]
        file_id = f"{timestamp}_{sanitized_location}"
        
        try:
            result = self.get_forecast_weather(location, days)
            # 使用工具缓存保存结果
            try:
                from ..utils.tool_cache import ToolResultCache
                tool_cache = ToolResultCache()
                tool_cache.save_tool_result("天气预报工具", result, file_id)
                logger.debug(f"天气预报结果已保存，ID: {file_id}")
            except Exception as e:
                logger.warning(f"保存天气预报结果时出错: {e}")
                # 如果缓存失败，仍然返回格式化结果
                summary = self._format_forecast_weather(result)
                return self.format_result(
                    result,
                    message=summary
                )
                
            summary = self._format_forecast_weather(result)
            return self.format_result(
                result,
                result_id=file_id,
                message=summary
            )
            
        except Exception as e:
            logger.error(f"天气预报查询时出错: {e}")
            error_message = f"查询位置\"{original_location}\"的天气预报数据时出错: {str(e)}"
            return self.format_result(
                str(e),
                error=True,
                message=error_message
            )
    
    def get_forecast_weather(self, location: str, days: int = 3) -> Dict[str, Any]:
        """
        获取天气预报数据
        参数:
            location: 位置（城市名称，支持中文）
            days: 天数(1-10)
        返回:
            dict: 天气预报数据
        """
        days = max(1, min(days, 10))
        
        # 转换中文城市名为英文
        if location in CHINESE_TO_ENGLISH_CITIES:
            location = CHINESE_TO_ENGLISH_CITIES[location]
            logger.debug(f"城市名已转换为英文: {location}")
        else:
            # 如果找不到映射，尝试添加国家代码
            if all('\u4e00' <= char <= '\u9fff' for char in location):  # 检查是否全是中文
                location = f"{location},CN"
                logger.debug(f"添加国家代码: {location}")
        
        url = f"{self.base_url}/forecast.json"
        params = {
            "key": self.api_key,
            "q": location,
            "days": days,
            "lang": "zh"
        }
        response = requests.get(url, params=params)
        if response.status_code != 200:
            error_info = response.json() if response.content else {"error": f"HTTP错误: {response.status_code}"}
            raise ValueError(f"API请求失败: {error_info}")
        return response.json()
    
    def _format_forecast_weather(self, data: Dict[str, Any]) -> str:
        """格式化天气预报数据"""
        location = data.get("location", {})
        forecast = data.get("forecast", {}).get("forecastday", [])
        location_name = f"{location.get('name', '')}, {location.get('region', '')}, {location.get('country', '')}"
        local_time = location.get("localtime", "")
        result = [f"📍 位置: {location_name}", f"🕒 当地时间: {local_time}", ""]
        if not forecast:
            return "\n".join(result + ["未获取到天气预报数据"])
        for day_data in forecast:
            date = day_data.get("date", "")
            day = day_data.get("day", {})
            max_temp = day.get("maxtemp_c", "")
            min_temp = day.get("mintemp_c", "")
            avg_temp = day.get("avgtemp_c", "")
            condition = day.get("condition", {}).get("text", "")
            chance_of_rain = day.get("daily_chance_of_rain", "")
            day_info = [
                f"📅 日期: {date}",
                f"🌡️ 温度: {min_temp}°C ~ {max_temp}°C (平均: {avg_temp}°C)",
                f"🌤️ 天气状况: {condition}",
                f"🌧️ 降雨概率: {chance_of_rain}%",
                ""
            ]
            result.extend(day_info)
        return "\n".join(result).strip()