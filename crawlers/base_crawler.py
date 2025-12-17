"""企业信息爬虫基类"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from loguru import logger
import time

from models.company import CompanyInfo, CompanyChange


class BaseCrawler(ABC):
    """爬虫基类"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化爬虫
        
        Args:
            config: 爬虫配置
        """
        self.config = config or {}
        self.timeout = self.config.get("timeout", 30)
        self.retry_times = self.config.get("retry_times", 3)
        self.use_proxy = self.config.get("use_proxy", False)
        self.headers = self._get_default_headers()
    
    def _get_default_headers(self) -> Dict[str, str]:
        """获取默认请求头"""
        return {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }
    
    @abstractmethod
    async def get_company_info(self, company_name: str) -> Optional[CompanyInfo]:
        """
        获取企业基本信息
        
        Args:
            company_name: 企业名称
            
        Returns:
            企业信息对象
        """
        pass
    
    @abstractmethod
    async def get_company_changes(
        self, 
        company_name: str, 
        days: int = 7
    ) -> List[CompanyChange]:
        """
        获取企业变更信息
        
        Args:
            company_name: 企业名称
            days: 查询最近多少天的变更，默认7天
            
        Returns:
            变更记录列表
        """
        pass
    
    async def _retry_request(self, func, *args, **kwargs):
        """
        带重试的请求
        
        Args:
            func: 请求函数
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            请求结果
        """
        last_error = None
        for i in range(self.retry_times):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                last_error = e
                logger.warning(f"第 {i+1} 次请求失败: {e}")
                if i < self.retry_times - 1:
                    # 指数退避
                    wait_time = 2 ** i
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
        
        logger.error(f"请求失败，已重试 {self.retry_times} 次: {last_error}")
        raise last_error
    
    def _parse_risk_level(self, judicial_risks: int, business_anomalies: int) -> str:
        """
        根据风险数量判断风险级别
        
        Args:
            judicial_risks: 司法风险数量
            business_anomalies: 经营异常数量
            
        Returns:
            风险级别
        """
        total_risks = judicial_risks + business_anomalies
        
        if total_risks >= 10:
            return "高风险"
        elif total_risks >= 3:
            return "中风险"
        elif total_risks > 0:
            return "低风险"
        else:
            return "无风险"
