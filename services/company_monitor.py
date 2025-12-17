"""企业监控服务"""
from typing import List, Dict, Any, Optional
from loguru import logger
from datetime import datetime
import json
import asyncio

from models.company import CompanyInfo, CompanyChange, MonitorConfig
from crawlers import TianYanChaCrawler, QiChaChaCrawler, BaseCrawler
from core.feishu_client import feishu_client
from config import settings


class CompanyMonitorService:
    """企业监控服务
    
    功能：
    1. 定期抓取关注企业的工商信息
    2. 检测变更信息
    3. 同步到飞书多维表格
    """
    
    def __init__(self, config: MonitorConfig):
        """
        初始化监控服务
        
        Args:
            config: 监控配置
        """
        self.config = config
        self.crawler: BaseCrawler = self._init_crawler()
        
    def _init_crawler(self) -> BaseCrawler:
        """初始化爬虫"""
        crawler_config = self.config.crawler_config
        
        if self.config.data_source == "tianyancha":
            logger.info("使用天眼查数据源")
            return TianYanChaCrawler(crawler_config)
        elif self.config.data_source == "qcc" or self.config.data_source == "qichacha":
            logger.info("使用企查查数据源")
            return QiChaChaCrawler(crawler_config)
        else:
            logger.warning(f"未知数据源 {self.config.data_source}，使用天眼查")
            return TianYanChaCrawler(crawler_config)
    
    async def monitor_all_companies(self) -> Dict[str, Any]:
        """
        监控所有配置的企业
        
        Returns:
            监控结果统计
        """
        logger.info("=" * 60)
        logger.info("🔍 开始企业监控任务")
        logger.info(f"📋 监控企业数量: {len(self.config.companies)}")
        logger.info(f"📊 数据源: {self.config.data_source}")
        logger.info(f"🗂️  目标表格: {self.config.bitable_app_token}/{self.config.bitable_table_id}")
        logger.info("=" * 60)
        
        results = {
            "total": len(self.config.companies),
            "success": 0,
            "failed": 0,
            "changes_found": 0,
            "companies": []
        }
        
        for company_name in self.config.companies:
            try:
                logger.info(f"\n{'='*50}")
                logger.info(f"🏢 处理企业: {company_name}")
                logger.info(f"{'='*50}")
                
                # 1. 获取企业信息
                company_info = await self.crawler.get_company_info(company_name)
                if not company_info:
                    logger.warning(f"❌ 未能获取企业信息: {company_name}")
                    results["failed"] += 1
                    results["companies"].append({
                        "name": company_name,
                        "status": "failed",
                        "reason": "获取企业信息失败"
                    })
                    continue
                
                # 2. 获取变更信息
                changes = await self.crawler.get_company_changes(company_name, days=7)
                logger.info(f"📝 发现 {len(changes)} 条变更记录")
                
                # 3. 同步到飞书多维表格
                sync_success = await self._sync_to_feishu_bitable(
                    company_info, 
                    changes
                )
                
                if sync_success:
                    results["success"] += 1
                    results["changes_found"] += len(changes)
                    results["companies"].append({
                        "name": company_name,
                        "status": "success",
                        "changes": len(changes)
                    })
                    logger.info(f"✅ 企业信息同步成功: {company_name}")
                else:
                    results["failed"] += 1
                    results["companies"].append({
                        "name": company_name,
                        "status": "failed",
                        "reason": "同步到飞书失败"
                    })
                    logger.warning(f"❌ 同步到飞书失败: {company_name}")
                
                # 避免请求过快
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.exception(f"处理企业异常 [{company_name}]: {e}")
                results["failed"] += 1
                results["companies"].append({
                    "name": company_name,
                    "status": "failed",
                    "reason": str(e)
                })
        
        logger.info("\n" + "=" * 60)
        logger.info("📊 监控任务完成")
        logger.info(f"✅ 成功: {results['success']}")
        logger.info(f"❌ 失败: {results['failed']}")
        logger.info(f"📝 变更记录: {results['changes_found']}")
        logger.info("=" * 60)
        
        return results
    
    async def _sync_to_feishu_bitable(
        self, 
        company_info: CompanyInfo, 
        changes: List[CompanyChange]
    ) -> bool:
        """
        同步企业信息到飞书多维表格
        
        Args:
            company_info: 企业信息
            changes: 变更记录
            
        Returns:
            是否成功
        """
        try:
            # 1. 检查企业是否已存在
            existing_record = self._find_company_record(company_info.company_name)
            
            # 2. 准备字段数据
            fields = self._prepare_bitable_fields(company_info, changes)
            
            # 3. 创建或更新记录
            if existing_record:
                # 更新现有记录
                record_id = existing_record["record_id"]
                logger.info(f"📝 更新现有记录: {record_id}")
                success = feishu_client.update_bitable_record(
                    self.config.bitable_app_token,
                    self.config.bitable_table_id,
                    record_id,
                    fields
                )
            else:
                # 创建新记录
                logger.info("📝 创建新记录")
                record_id = feishu_client.create_bitable_record(
                    self.config.bitable_app_token,
                    self.config.bitable_table_id,
                    fields
                )
                success = record_id is not None
            
            # 4. 如果有变更记录，写入变更表（可选）
            if success and changes:
                await self._sync_changes_to_bitable(changes)
            
            return success
            
        except Exception as e:
            logger.exception(f"同步到飞书异常: {e}")
            return False
    
    def _find_company_record(self, company_name: str) -> Optional[Dict]:
        """
        查找企业记录
        
        Args:
            company_name: 企业名称
            
        Returns:
            记录信息，不存在返回None
        """
        try:
            # 使用过滤器查询
            filter_formula = f'CurrentValue.[企业名称]="{company_name}"'
            records = feishu_client.get_bitable_records(
                self.config.bitable_app_token,
                self.config.bitable_table_id,
                filter_formula=filter_formula
            )
            
            if records:
                return records[0]
            return None
            
        except Exception as e:
            logger.exception(f"查找企业记录异常: {e}")
            return None
    
    def _prepare_bitable_fields(
        self, 
        company_info: CompanyInfo, 
        changes: List[CompanyChange]
    ) -> Dict[str, Any]:
        """
        准备多维表格字段数据
        
        Args:
            company_info: 企业信息
            changes: 变更记录
            
        Returns:
            字段字典
        """
        # 统计变更类型
        change_summary = {}
        for change in changes:
            change_type = change.change_type.value
            if change_type not in change_summary:
                change_summary[change_type] = 0
            change_summary[change_type] += 1
        
        # 构建字段
        # 注意：字段名称需要与实际飞书多维表格中的字段名称一致
        fields = {
            "企业名称": company_info.company_name,
            "统一社会信用代码": company_info.unified_social_credit_code or "",
            "法定代表人": company_info.legal_person or "",
            "注册资本": company_info.registered_capital or "",
            "成立日期": company_info.establishment_date or "",
            "经营状态": company_info.business_status or "",
            "注册地址": company_info.registered_address or "",
            "经营范围": company_info.business_scope or "",
            "股东信息": json.dumps(company_info.shareholders, ensure_ascii=False) if company_info.shareholders else "",
            "主要人员": json.dumps(company_info.key_personnel, ensure_ascii=False) if company_info.key_personnel else "",
            "司法风险数": company_info.judicial_risks,
            "经营异常数": company_info.business_anomalies,
            "风险级别": company_info.risk_level.value,
            "最近变更数": len(changes),
            "变更摘要": json.dumps(change_summary, ensure_ascii=False) if change_summary else "",
            "最后更新时间": int(datetime.now().timestamp() * 1000),  # 毫秒时间戳
            "数据来源": company_info.data_source
        }
        
        return fields
    
    async def _sync_changes_to_bitable(self, changes: List[CompanyChange]) -> bool:
        """
        同步变更记录到多维表格（可选功能）
        
        如果配置了单独的变更记录表，可以将变更详情写入
        
        Args:
            changes: 变更记录列表
            
        Returns:
            是否成功
        """
        # TODO: 如果需要单独的变更记录表，可以在这里实现
        # 目前将变更信息作为摘要写在主表中
        return True
    
    async def monitor_single_company(
        self, 
        company_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        监控单个企业
        
        Args:
            company_name: 企业名称
            
        Returns:
            监控结果
        """
        try:
            logger.info(f"开始监控企业: {company_name}")
            
            # 获取企业信息
            company_info = await self.crawler.get_company_info(company_name)
            if not company_info:
                return None
            
            # 获取变更信息
            changes = await self.crawler.get_company_changes(company_name, days=7)
            
            # 同步到飞书
            success = await self._sync_to_feishu_bitable(company_info, changes)
            
            return {
                "company_name": company_name,
                "success": success,
                "changes_count": len(changes),
                "company_info": company_info.dict(),
                "changes": [change.dict() for change in changes]
            }
            
        except Exception as e:
            logger.exception(f"监控企业异常 [{company_name}]: {e}")
            return None


# 全局单例
_monitor_service: Optional[CompanyMonitorService] = None


def get_monitor_service(config: MonitorConfig = None) -> CompanyMonitorService:
    """
    获取企业监控服务单例
    
    Args:
        config: 监控配置，首次调用时必须提供
        
    Returns:
        监控服务实例
    """
    global _monitor_service
    
    if _monitor_service is None:
        if config is None:
            raise ValueError("首次调用必须提供配置")
        _monitor_service = CompanyMonitorService(config)
    
    return _monitor_service
