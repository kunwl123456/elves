"""天眼查数据爬虫"""
from typing import Optional, List, Dict, Any
from loguru import logger
import httpx
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
import json
import re

from .base_crawler import BaseCrawler
from models.company import CompanyInfo, CompanyChange, ChangeType, RiskLevel
from config import settings


class TianYanChaCrawler(BaseCrawler):
    """天眼查爬虫
    
    注意：此实现为示例代码，实际使用需要：
    1. 天眼查API接入（推荐）或有效的登录凭证
    2. 处理反爬虫机制（验证码、IP限制等）
    3. 遵守天眼查的服务条款和robots.txt
    """
    
    BASE_URL = "https://www.tianyancha.com"
    API_BASE_URL = "https://open.tianyancha.com"  # 开放API地址
    
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        # 天眼查API Token（优先从配置参数读取，其次从环境变量读取）
        self.api_token = self.config.get("api_token", "") or settings.TIANYANCHA_API_TOKEN
        
        if self.api_token:
            self.headers["Authorization"] = f"Bearer {self.api_token}"
            logger.info(f"使用天眼查API模式 (Token: {self.api_token[:10]}...)")
        else:
            logger.warning("未配置天眼查API Token，将使用网页爬取模式（不推荐）")
    
    async def get_company_info(self, company_name: str) -> Optional[CompanyInfo]:
        """
        获取企业基本信息
        
        Args:
            company_name: 企业名称
            
        Returns:
            企业信息对象
        """
        try:
            logger.info(f"开始获取企业信息: {company_name}")
            
            if self.api_token:
                # 使用API方式
                return await self._get_company_info_by_api(company_name)
            else:
                # 使用网页爬取方式（示例）
                return await self._get_company_info_by_web(company_name)
                
        except Exception as e:
            logger.exception(f"获取企业信息失败 [{company_name}]: {e}")
            return None
    
    async def _get_company_info_by_api(self, company_name: str) -> Optional[CompanyInfo]:
        """通过API获取企业信息"""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # 1. 搜索企业获取ID
            search_url = f"{self.API_BASE_URL}/services/open/search/2.0"
            search_params = {
                "word": company_name,
                "pageSize": 1
            }
            
            response = await client.get(
                search_url,
                params=search_params,
                headers=self.headers
            )
            response.raise_for_status()
            
            # 调试：打印响应内容
            logger.debug(f"API响应状态码: {response.status_code}")
            logger.debug(f"API响应内容前200字符: {response.text[:200]}")
            
            search_data = response.json()
            
            if not search_data.get("result", {}).get("items"):
                logger.warning(f"未找到企业: {company_name}")
                return None
            
            company_id = search_data["result"]["items"][0]["id"]
            
            # 2. 获取企业详细信息
            detail_url = f"{self.API_BASE_URL}/services/open/ic/baseinfo/2.0"
            detail_params = {"id": company_id}
            
            response = await client.get(
                detail_url,
                params=detail_params,
                headers=self.headers
            )
            response.raise_for_status()
            detail_data = response.json()
            
            result = detail_data.get("result", {})
            
            # 3. 获取股东信息
            shareholders_url = f"{self.API_BASE_URL}/services/open/ic/holder/2.0"
            shareholders_response = await client.get(
                shareholders_url,
                params={"id": company_id, "pageSize": 10},
                headers=self.headers
            )
            shareholders_data = []
            if shareholders_response.status_code == 200:
                shareholders_result = shareholders_response.json().get("result", {})
                shareholders_data = shareholders_result.get("items", [])
            
            # 4. 获取主要人员
            personnel_url = f"{self.API_BASE_URL}/services/open/ic/staff/2.0"
            personnel_response = await client.get(
                personnel_url,
                params={"id": company_id, "pageSize": 10},
                headers=self.headers
            )
            personnel_data = []
            if personnel_response.status_code == 200:
                personnel_result = personnel_response.json().get("result", {})
                personnel_data = personnel_result.get("items", [])
            
            # 5. 获取司法风险
            judicial_risks = await self._get_judicial_risks(client, company_id)
            
            # 6. 获取经营异常
            business_anomalies = await self._get_business_anomalies(client, company_id)
            
            # 构造CompanyInfo对象
            company_info = CompanyInfo(
                company_name=result.get("name", company_name),
                unified_social_credit_code=result.get("creditCode", ""),
                legal_person=result.get("legalPersonName", ""),
                registered_capital=result.get("regCapital", ""),
                establishment_date=result.get("estiblishTime", ""),
                business_status=result.get("regStatus", ""),
                registered_address=result.get("regLocation", ""),
                business_scope=result.get("businessScope", ""),
                shareholders=[
                    {
                        "name": s.get("name", ""),
                        "investment_ratio": s.get("percent", ""),
                        "investment_amount": s.get("amount", "")
                    }
                    for s in shareholders_data
                ],
                key_personnel=[
                    {
                        "name": p.get("name", ""),
                        "position": p.get("typeJoin", "")
                    }
                    for p in personnel_data
                ],
                judicial_risks=judicial_risks,
                business_anomalies=business_anomalies,
                risk_level=self._parse_risk_level(judicial_risks, business_anomalies),
                data_source="天眼查API"
            )
            
            logger.info(f"成功获取企业信息: {company_name}")
            return company_info
    
    async def _get_company_info_by_web(self, company_name: str) -> Optional[CompanyInfo]:
        """
        通过网页爬取获取企业信息
        
        注意：这只是示例代码，实际使用需要处理：
        - 登录验证
        - 反爬虫机制
        - 动态内容加载
        """
        logger.warning("网页爬取模式需要额外的登录凭证和反爬虫处理，当前返回模拟数据")
        
        # 这里返回一个示例数据结构
        return CompanyInfo(
            company_name=company_name,
            unified_social_credit_code="示例代码",
            legal_person="示例法人",
            registered_capital="1000万元",
            establishment_date="2020-01-01",
            business_status="存续",
            registered_address="示例地址",
            business_scope="示例经营范围",
            shareholders=[],
            key_personnel=[],
            judicial_risks=0,
            business_anomalies=0,
            risk_level=RiskLevel.NONE,
            data_source="天眼查网页（示例）"
        )
    
    async def get_company_changes(
        self, 
        company_name: str, 
        days: int = 7
    ) -> List[CompanyChange]:
        """
        获取企业变更信息
        
        Args:
            company_name: 企业名称
            days: 查询最近多少天的变更
            
        Returns:
            变更记录列表
        """
        try:
            logger.info(f"开始获取企业变更信息: {company_name}，最近 {days} 天")
            
            if self.api_token:
                return await self._get_company_changes_by_api(company_name, days)
            else:
                return await self._get_company_changes_by_web(company_name, days)
                
        except Exception as e:
            logger.exception(f"获取企业变更信息失败 [{company_name}]: {e}")
            return []
    
    async def _get_company_changes_by_api(
        self, 
        company_name: str, 
        days: int
    ) -> List[CompanyChange]:
        """通过API获取企业变更信息"""
        changes = []
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # 1. 获取企业ID
            search_url = f"{self.API_BASE_URL}/services/open/search/2.0"
            response = await client.get(
                search_url,
                params={"word": company_name, "pageSize": 1},
                headers=self.headers
            )
            response.raise_for_status()
            search_data = response.json()
            
            if not search_data.get("result", {}).get("items"):
                return changes
            
            company_id = search_data["result"]["items"][0]["id"]
            
            # 2. 获取变更记录
            changes_url = f"{self.API_BASE_URL}/services/open/ic/changeinfo/2.0"
            response = await client.get(
                changes_url,
                params={"id": company_id, "pageSize": 50},
                headers=self.headers
            )
            
            if response.status_code != 200:
                logger.warning(f"获取变更记录失败: {response.status_code}")
                return changes
            
            changes_data = response.json().get("result", {}).get("items", [])
            
            # 3. 过滤最近的变更
            cutoff_date = datetime.now() - timedelta(days=days)
            
            for item in changes_data:
                change_date_str = item.get("changeTime", "")
                if not change_date_str:
                    continue
                
                # 解析日期
                try:
                    change_date = datetime.strptime(change_date_str, "%Y-%m-%d")
                    if change_date < cutoff_date:
                        continue
                except:
                    continue
                
                # 判断变更类型
                change_type = self._parse_change_type(item.get("changeItem", ""))
                
                change = CompanyChange(
                    company_name=company_name,
                    change_type=change_type,
                    change_date=change_date_str,
                    before_content=item.get("contentBefore", ""),
                    after_content=item.get("contentAfter", ""),
                    change_description=f"{item.get('changeItem', '')}: {item.get('contentBefore', '')} -> {item.get('contentAfter', '')}",
                    data_source="天眼查API"
                )
                changes.append(change)
            
            logger.info(f"找到 {len(changes)} 条变更记录")
            return changes
    
    async def _get_company_changes_by_web(
        self, 
        company_name: str, 
        days: int
    ) -> List[CompanyChange]:
        """通过网页爬取获取变更信息"""
        logger.warning("网页爬取模式需要额外处理，返回空列表")
        return []
    
    async def _get_judicial_risks(
        self, 
        client: httpx.AsyncClient, 
        company_id: str
    ) -> int:
        """获取司法风险数量"""
        try:
            # 法律诉讼
            lawsuit_url = f"{self.API_BASE_URL}/services/open/jr/lawsuit/2.0"
            response = await client.get(
                lawsuit_url,
                params={"id": company_id, "pageSize": 1},
                headers=self.headers
            )
            lawsuit_count = 0
            if response.status_code == 200:
                lawsuit_count = response.json().get("result", {}).get("total", 0)
            
            # 被执行人
            zhixing_url = f"{self.API_BASE_URL}/services/open/jr/zhixing/2.0"
            response = await client.get(
                zhixing_url,
                params={"id": company_id, "pageSize": 1},
                headers=self.headers
            )
            zhixing_count = 0
            if response.status_code == 200:
                zhixing_count = response.json().get("result", {}).get("total", 0)
            
            return lawsuit_count + zhixing_count
        except:
            return 0
    
    async def _get_business_anomalies(
        self, 
        client: httpx.AsyncClient, 
        company_id: str
    ) -> int:
        """获取经营异常数量"""
        try:
            url = f"{self.API_BASE_URL}/services/open/ic/abnormal/2.0"
            response = await client.get(
                url,
                params={"id": company_id, "pageSize": 1},
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json().get("result", {}).get("total", 0)
            return 0
        except:
            return 0
    
    def _parse_change_type(self, change_item: str) -> ChangeType:
        """解析变更类型"""
        change_item = change_item.lower()
        
        if "股东" in change_item or "投资" in change_item:
            return ChangeType.SHAREHOLDER
        elif "注册资本" in change_item or "资本" in change_item:
            return ChangeType.CAPITAL
        elif "法人" in change_item or "法定代表人" in change_item:
            return ChangeType.LEGAL_PERSON
        elif "董事" in change_item or "经理" in change_item or "监事" in change_item:
            return ChangeType.PERSONNEL
        elif "经营范围" in change_item:
            return ChangeType.BUSINESS_SCOPE
        elif "地址" in change_item or "住所" in change_item:
            return ChangeType.ADDRESS
        else:
            return ChangeType.OTHER
