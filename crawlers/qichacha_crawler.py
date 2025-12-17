"""企查查数据爬虫"""
from typing import Optional, List, Dict, Any
from loguru import logger
import httpx
from datetime import datetime, timedelta

from .base_crawler import BaseCrawler
from models.company import CompanyInfo, CompanyChange, ChangeType, RiskLevel
from config import settings


class QiChaChaCrawler(BaseCrawler):
    """企查查爬虫
    
    注意：此实现为示例代码，实际使用需要：
    1. 企查查API接入（推荐）或有效的登录凭证
    2. 处理反爬虫机制
    3. 遵守企查查的服务条款
    """
    
    BASE_URL = "https://www.qcc.com"
    API_BASE_URL = "https://api.qichacha.com"
    
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        # 企查查API配置（优先从配置参数读取，其次从环境变量读取）
        self.api_key = self.config.get("api_key", "") or settings.QICHACHA_API_KEY
        self.api_secret = self.config.get("api_secret", "") or settings.QICHACHA_API_SECRET
        
        if self.api_key and self.api_secret:
            logger.info(f"使用企查查API模式 (Key: {self.api_key[:10]}...)")
        else:
            logger.warning("未配置企查查API，将使用模拟数据")
    
    async def get_company_info(self, company_name: str) -> Optional[CompanyInfo]:
        """
        获取企业基本信息
        
        Args:
            company_name: 企业名称
            
        Returns:
            企业信息对象
        """
        try:
            logger.info(f"[企查查] 开始获取企业信息: {company_name}")
            
            if self.api_key and self.api_secret:
                return await self._get_company_info_by_api(company_name)
            else:
                return await self._get_mock_company_info(company_name)
                
        except Exception as e:
            logger.exception(f"获取企业信息失败 [{company_name}]: {e}")
            return None
    
    async def _get_company_info_by_api(self, company_name: str) -> Optional[CompanyInfo]:
        """通过API获取企业信息
        
        参考企查查API文档: https://openapi.qcc.com/
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # 构建API请求
            url = f"{self.API_BASE_URL}/api/ECIEnterprise/GetBasicDetailsByName"
            
            # 企查查需要特殊的签名机制
            headers = {
                **self.headers,
                "Token": self.api_key,
                "Content-Type": "application/json"
            }
            
            params = {
                "keyword": company_name
            }
            
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            if data.get("Status") != "200":
                logger.error(f"API返回错误: {data.get('Message')}")
                return None
            
            result = data.get("Result", {})
            
            # 解析数据
            company_info = CompanyInfo(
                company_name=result.get("Name", company_name),
                unified_social_credit_code=result.get("CreditCode", ""),
                legal_person=result.get("OperName", ""),
                registered_capital=result.get("RegistCapi", ""),
                establishment_date=result.get("StartDate", ""),
                business_status=result.get("Status", ""),
                registered_address=result.get("Address", ""),
                business_scope=result.get("Scope", ""),
                shareholders=[],  # 需要额外调用API获取
                key_personnel=[],  # 需要额外调用API获取
                judicial_risks=0,  # 需要额外调用API获取
                business_anomalies=0,  # 需要额外调用API获取
                risk_level=RiskLevel.NONE,
                data_source="企查查API"
            )
            
            logger.info(f"[企查查] 成功获取企业信息: {company_name}")
            return company_info
    
    async def _get_mock_company_info(self, company_name: str) -> Optional[CompanyInfo]:
        """返回模拟数据（用于演示）"""
        return CompanyInfo(
            company_name=company_name,
            unified_social_credit_code="91110000000000000X",
            legal_person="张三",
            registered_capital="1000万人民币",
            establishment_date="2020-01-01",
            business_status="存续（在营、开业、在册）",
            registered_address="北京市朝阳区示例路1号",
            business_scope="技术开发、技术咨询、技术服务",
            shareholders=[
                {"name": "张三", "investment_ratio": "60%", "investment_amount": "600万"},
                {"name": "李四", "investment_ratio": "40%", "investment_amount": "400万"}
            ],
            key_personnel=[
                {"name": "张三", "position": "执行董事"},
                {"name": "王五", "position": "监事"}
            ],
            judicial_risks=0,
            business_anomalies=0,
            risk_level=RiskLevel.NONE,
            data_source="企查查（示例数据）"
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
            logger.info(f"[企查查] 开始获取企业变更信息: {company_name}，最近 {days} 天")
            
            if self.api_key and self.api_secret:
                return await self._get_company_changes_by_api(company_name, days)
            else:
                return []
                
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
            url = f"{self.API_BASE_URL}/api/ECIChange/GetList"
            
            headers = {
                **self.headers,
                "Token": self.api_key,
                "Content-Type": "application/json"
            }
            
            params = {
                "keyword": company_name,
                "pageSize": 50
            }
            
            response = await client.get(url, params=params, headers=headers)
            
            if response.status_code != 200:
                return changes
            
            data = response.json()
            if data.get("Status") != "200":
                return changes
            
            items = data.get("Result", {}).get("Result", [])
            
            # 过滤最近的变更
            cutoff_date = datetime.now() - timedelta(days=days)
            
            for item in items:
                change_date_str = item.get("ChangeTime", "")
                if not change_date_str:
                    continue
                
                try:
                    change_date = datetime.strptime(change_date_str.split()[0], "%Y-%m-%d")
                    if change_date < cutoff_date:
                        continue
                except:
                    continue
                
                change = CompanyChange(
                    company_name=company_name,
                    change_type=self._parse_change_type(item.get("Type", "")),
                    change_date=change_date_str,
                    before_content=item.get("Before", ""),
                    after_content=item.get("After", ""),
                    change_description=f"{item.get('Type', '')}: {item.get('Before', '')} -> {item.get('After', '')}",
                    data_source="企查查API"
                )
                changes.append(change)
            
            logger.info(f"[企查查] 找到 {len(changes)} 条变更记录")
            return changes
    
    def _parse_change_type(self, type_str: str) -> ChangeType:
        """解析变更类型"""
        type_map = {
            "股东变更": ChangeType.SHAREHOLDER,
            "投资人变更": ChangeType.SHAREHOLDER,
            "注册资本变更": ChangeType.CAPITAL,
            "法定代表人变更": ChangeType.LEGAL_PERSON,
            "主要人员变更": ChangeType.PERSONNEL,
            "董事变更": ChangeType.PERSONNEL,
            "经理变更": ChangeType.PERSONNEL,
            "经营范围变更": ChangeType.BUSINESS_SCOPE,
            "地址变更": ChangeType.ADDRESS,
            "住所变更": ChangeType.ADDRESS
        }
        
        return type_map.get(type_str, ChangeType.OTHER)
