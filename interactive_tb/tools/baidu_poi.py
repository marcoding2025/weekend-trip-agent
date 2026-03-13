#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
百度地图POI查询工具
提供基于百度地图的POI(兴趣点)查询功能，支持获取地点的详细信息
包括地点名称、地址、经纬度、评分、电话、类型、图片等信息
直接使用百度地图Web API接口
"""

import os
import json
import logging
import requests
import traceback
from datetime import datetime
from typing import Dict, Any, Optional, List, Union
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

class BaiduPOITool(Tool):
    """百度地图POI查询工具"""

    @property
    def name(self) -> str:
        return "POI查询工具"
        
    @property
    def description(self) -> str:
        return "查询地点(POI)的详细信息，包括名称、地址、经纬度、评分、电话、类型等信息，支持精确查询和模糊搜索"

    def __init__(self):
        """初始化百度地图POI查询工具"""
        # 从环境变量获取百度地图API密钥
        self.ak = os.environ.get('BAIDU_MAP_AK', 'Bu4NbTuDPKQUmDUL7MbV3TmJ8ieGvMUn')
        self.search_url = "http://api.map.baidu.com/place/v2/search"
        self.detail_url = "http://api.map.baidu.com/place/v2/detail"
        self.geo_url = "http://api.map.baidu.com/geocoding/v3/"
        self.suggestion_url = "http://api.map.baidu.com/place/v2/suggestion"  # 添加模糊搜索接口URL
        logger.debug("百度地图POI查询工具初始化完成")
    
    def geocode(self, address):
        """
        地理编码：将地址转换为经纬度坐标
        """
        params = {
            'address': address,
            'output': 'json',
            'ak': self.ak
        }
        
        try:
            response = requests.get(self.geo_url, params=params)
            logger.debug(f"地理编码请求: {address}")
            result = response.json()
            
            if result['status'] == 0:
                location = result['result']['location']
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
    
    def search_poi(self, query: str, region: str = None, location: str = None, radius: int = 2000, tag: str = None):
        """
        精确搜索POI
        
        参数:
            query: 搜索关键词
            region: 区域名称，如"北京"
            location: 中心点坐标(纬度,经度)，如"39.915,116.404"
            radius: 搜索半径，默认2000米
            tag: 分类标签，如"美食"或"酒店"
            
        返回:
            搜索结果列表
        """
        params = {
            'query': query,
            'output': 'json',
            'ak': self.ak,
            'scope': 2  # 返回详细信息
        }
        
        # 城市内检索和周边检索二选一
        if region:
            params['region'] = region
        elif location:
            params['location'] = location
            params['radius'] = radius
        else:
            # 默认使用北京
            params['region'] = '北京'
        
        # 可选的标签过滤
        if tag:
            params['tag'] = tag
        
        try:
            response = requests.get(self.search_url, params=params)
            logger.debug(f"POI搜索请求: 关键词=\"{query}\", 区域=\"{region or '无'}\", 坐标=\"{location or '无'}\"")
            result = response.json()
            
            if result['status'] == 0:
                return {
                    "status": "success",
                    "results": result['results']
                }
            else:
                logger.warning(f"POI搜索失败: {result.get('message', '未知错误')}")
                return {
                    "status": "error",
                    "message": result.get('message', '未知错误')
                }
        except Exception as e:
            logger.error(f"POI搜索请求错误: {e}")
            logger.error(traceback.format_exc())
            return {
                "status": "error",
                "message": f"请求错误: {e}"
            }
    
    def suggestion_poi(self, query: str, region: str = None, location: str = None, city_limit: bool = False):
        """
        模糊搜索POI（使用地点输入提示接口）
        
        参数:
            query: 搜索关键词，支持模糊匹配和拼音
            region: 区域名称，如"北京"
            location: 中心点坐标(纬度,经度)，如"39.915,116.404"，用于结果排序参考
            city_limit: 是否仅返回region中指定城市的检索结果
            
        返回:
            模糊搜索结果列表
        """
        params = {
            'query': query,
            'output': 'json',
            'ak': self.ak
        }
        
        # 必须指定region参数
        if region:
            params['region'] = region
        else:
            # 默认使用北京
            params['region'] = '北京'
        
        # 是否限制在指定城市内
        if city_limit:
            params['city_limit'] = 'true'
        
        # 可选的位置排序参考
        if location:
            params['location'] = location
        
        try:
            response = requests.get(self.suggestion_url, params=params)
            logger.debug(f"POI模糊搜索请求: 关键词=\"{query}\", 区域=\"{region or '无'}\", 坐标=\"{location or '无'}\"")
            result = response.json()
            
            if result['status'] == 0:
                return {
                    "status": "success",
                    "results": result['result']  # 注意：suggestion接口返回的是result而不是results
                }
            else:
                logger.warning(f"POI模糊搜索失败: {result.get('message', '未知错误')}")
                return {
                    "status": "error",
                    "message": result.get('message', '未知错误')
                }
        except Exception as e:
            logger.error(f"POI模糊搜索请求错误: {e}")
            logger.error(traceback.format_exc())
            return {
                "status": "error",
                "message": f"请求错误: {e}"
            }
    
    def get_poi_detail(self, uid: str):
        """
        获取POI详情
        
        参数:
            uid: POI的唯一标识
            
        返回:
            POI详情信息
        """
        params = {
            'uid': uid,
            'output': 'json',
            'ak': self.ak,
            'scope': 2  # 返回详细信息
        }
        
        try:
            response = requests.get(self.detail_url, params=params)
            logger.debug(f"POI详情请求: uid={uid}")
            result = response.json()
            
            if result['status'] == 0:
                return {
                    "status": "success",
                    "result": result['result']
                }
            else:
                logger.warning(f"获取POI详情失败: {result.get('message', '未知错误')}")
                return {
                    "status": "error",
                    "message": result.get('message', '未知错误')
                }
        except Exception as e:
            logger.error(f"POI详情请求错误: {e}")
            logger.error(traceback.format_exc())
            return {
                "status": "error",
                "message": f"请求错误: {e}"
            }
    
    def format_poi_info(self, poi_data: Dict, is_suggestion: bool = False) -> str:
        """
        格式化POI信息为可读文本
        
        参数:
            poi_data: POI数据字典
            is_suggestion: 是否是模糊搜索的结果
            
        返回:
            格式化后的文本
        """
        if poi_data["status"] != "success":
            return f"获取POI信息失败: {poi_data.get('message', '未知错误')}"
        
        # 处理模糊搜索结果
        if is_suggestion:
            results = poi_data['results']
            if not results:
                return "未找到匹配的地点信息"
            
            formatted_results = []
            for index, poi in enumerate(results[:3]):  # 最多展示3个模糊匹配结果
                formatted = self._format_suggestion_poi(poi, index+1)
                formatted_results.append(formatted)
            
            return "\n\n".join(formatted_results)
        
        # 处理搜索结果列表
        elif 'results' in poi_data:
            results = poi_data['results']
            if not results:
                return "未找到匹配的地点信息"
            
            formatted_results = []
            for index, poi in enumerate(results[:3]):  # 最多展示3个结果
                formatted = self._format_single_poi(poi, index+1)
                formatted_results.append(formatted)
            
            return "\n\n".join(formatted_results)
        
        # 处理单个POI详情
        elif 'result' in poi_data:
            return self._format_single_poi(poi_data['result'])
        
        return "未找到地点信息"
    
    def _format_suggestion_poi(self, poi: Dict, index: Optional[int] = None) -> str:
        """格式化模糊搜索结果中的单个POI信息"""
        prefix = f"【{index}】" if index is not None else ""
        result = f"{prefix}【{poi.get('name', '未知地点')}】\n"
        
        # 基础信息
        if poi.get('address'):
            result += f"地址: {poi['address']}\n"
        
        # 添加城市信息
        city = poi.get('city', '')
        district = poi.get('district', '')
        if city or district:
            location_info = []
            if poi.get('province'):
                location_info.append(poi['province'])
            if city:
                location_info.append(city)
            if district:
                location_info.append(district)
            result += f"区域: {' '.join(location_info)}\n"
        
        # 添加分类信息
        if poi.get('tag'):
            result += f"类型: {poi['tag']}\n"
            
        # 添加商圈信息
        if poi.get('business'):
            result += f"商圈: {poi['business']}\n"
        
        # 添加位置信息
        location = poi.get('location', {})
        if location:
            lat = location.get('lat', '')
            lng = location.get('lng', '')
            if lat and lng:
                result += f"坐标: ({lat}, {lng})\n"
        
        # 添加商户ID
        uid = poi.get('uid', '')
        if uid:
            result += f"商户ID: {uid}\n"
        
        return result.strip()
    
    def _format_single_poi(self, poi: Dict, index: Optional[int] = None) -> str:
        """格式化单个POI信息"""
        prefix = f"【{index}】" if index is not None else ""
        result = f"{prefix}【{poi.get('name', '未知地点')}】\n"
        
        # 基础信息
        result += f"地址: {poi.get('address', '无地址信息')}\n"
        
        # 添加电话信息(如果有)
        telephone = poi.get('telephone', '')
        if telephone:
            result += f"电话: {telephone}\n"
        
        # 添加类型信息
        tag = poi.get('detail_info', {}).get('tag', '')
        if tag:
            result += f"类型: {tag}\n"
        
        # 添加评分信息(如果有)
        overall_rating = poi.get('detail_info', {}).get('overall_rating', '')
        if overall_rating:
            result += f"评分: {overall_rating}\n"
        
        # 添加价格信息(如果有)
        price = poi.get('detail_info', {}).get('price', '')
        if price:
            result += f"人均: {price}元\n"
        
        # 添加营业时间(如果有)
        open_time = poi.get('detail_info', {}).get('open_time', '')
        if open_time:
            result += f"营业时间: {open_time}\n"
        
        # 添加位置信息
        location = poi.get('location', {})
        if location:
            lat = location.get('lat', '')
            lng = location.get('lng', '')
            if lat and lng:
                result += f"坐标: ({lat}, {lng})\n"
        
        # 添加商户ID和来源网站
        uid = poi.get('uid', '')
        if uid:
            result += f"商户ID: {uid}\n"
        
        # 添加详情链接(如果有)
        detail_url = poi.get('detail_info', {}).get('detail_url', '')
        if detail_url:
            result += f"详情链接: {detail_url}\n"
        
        return result.strip()

    def execute(self, query: str = None, uid: str = None, region: str = None, 
               location: str = None, radius: int = 2000, tag: str = None, 
               fuzzy: bool = False, city_limit: bool = False, **kwargs) -> str:
        """
        执行POI查询
        
        参数:
            query: 搜索关键词，如"故宫博物院"
            uid: POI的唯一标识（与query二选一）
            region: 区域名称，如"北京"
            location: 中心点坐标(纬度,经度)，如"39.915,116.404"
            radius: 搜索半径，默认2000米
            tag: 分类标签，如"美食"或"酒店"
            fuzzy: 是否使用模糊搜索，默认为False（精确搜索）
            city_limit: 模糊搜索时是否仅返回指定城市的结果
            
        返回:
            str: 格式化的POI信息
        """
        # 兼容多种参数名
        query = kwargs.get('name', kwargs.get('keyword', kwargs.get('place', query)))
        region = kwargs.get('city', kwargs.get('area', region))
        location = kwargs.get('coordinate', kwargs.get('latlng', location))
        fuzzy = kwargs.get('suggestion', kwargs.get('fuzzy_search', fuzzy))
        
        # 参数检查
        if not query and not uid:
            return self.format_result(
                "必须提供搜索关键词(query)或POI唯一标识(uid)",
                error=True
            )
        
        # 生成文件ID
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sanitized_query = query.replace(" ", "_").replace("/", "_")[:30] if query else uid[:20]
        search_type = "fuzzy" if fuzzy else "poi"
        file_id = f"{timestamp}_{sanitized_query}_{search_type}"
        
        try:
            # 根据查询类型执行不同的搜索
            if uid:
                # 如果提供了uid，直接获取POI详情
                result = self.get_poi_detail(uid)
                formatted_result = self.format_poi_info(result)
            elif fuzzy:
                # 模糊搜索
                result = self.suggestion_poi(query, region, location, city_limit)
                formatted_result = self.format_poi_info(result, is_suggestion=True)
            else:
                # 精确搜索
                result = self.search_poi(query, region, location, radius, tag)
                formatted_result = self.format_poi_info(result)
            
            # 缓存结果
            try:
                from ..utils.tool_cache import ToolResultCache
                tool_cache = ToolResultCache()
                raw_data = {
                    "query": query,
                    "uid": uid,
                    "region": region,
                    "location": location,
                    "radius": radius,
                    "tag": tag,
                    "fuzzy": fuzzy,
                    "city_limit": city_limit,
                    "result": result
                }
                tool_cache.save_tool_result("POI查询工具", raw_data, file_id)
                logger.debug(f"POI查询结果已保存，ID: {file_id}")
            except Exception as e:
                logger.warning(f"保存POI查询结果时出错: {e}")
                # 如果缓存失败，仍然返回格式化结果
                return self.format_result(
                    result,
                    message=formatted_result
                )
            
            return self.format_result(
                result,
                result_id=file_id,
                message=formatted_result
            )
            
        except Exception as e:
            logger.error(f"POI查询出错: {e}")
            logger.error(traceback.format_exc())
            search_type_display = "模糊搜索" if fuzzy else "精确搜索"
            error_message = f"{search_type_display}「{query or uid}」的POI信息时出错: {str(e)}"
            return self.format_result(
                str(e),
                error=True,
                message=error_message
            )

# 测试代码
if __name__ == "__main__":
    tool = BaiduPOITool()
    # 通过关键词精确搜索POI
    result = tool.execute(
        query="故宫博物院",
        region="北京"
    )
    print(result)
    
    # 通过关键词模糊搜索POI
    result = tool.execute(
        query="故宫",
        region="北京",
        fuzzy=True
    )
    print(result)
    
    # 通过UID获取POI详情
    # result = tool.execute(
    #     uid="65e1ee886caadd31302e0737"  # 故宫博物院的UID(示例)
    # )
    # print(result) 