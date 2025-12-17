"""企业信息数据模型"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class ChangeType(str, Enum):
    """变更类型"""
    SHAREHOLDER = "股东变更"
    CAPITAL = "注册资本变更"
    PERSONNEL = "主要人员变更"
    LEGAL_PERSON = "法人变更"
    BUSINESS_SCOPE = "经营范围变更"
    ADDRESS = "地址变更"
    OTHER = "其他变更"


class RiskLevel(str, Enum):
    """风险级别"""
    HIGH = "高风险"
    MEDIUM = "中风险"
    LOW = "低风险"
    NONE = "无风险"


class CompanyInfo(BaseModel):
    """企业基本信息"""
    company_name: str = Field(..., description="企业名称")
    unified_social_credit_code: Optional[str] = Field(None, description="统一社会信用代码")
    legal_person: Optional[str] = Field(None, description="法定代表人")
    registered_capital: Optional[str] = Field(None, description="注册资本")
    establishment_date: Optional[str] = Field(None, description="成立日期")
    business_status: Optional[str] = Field(None, description="经营状态")
    registered_address: Optional[str] = Field(None, description="注册地址")
    business_scope: Optional[str] = Field(None, description="经营范围")
    shareholders: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="股东信息")
    key_personnel: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="主要人员")
    
    # 风险信息
    judicial_risks: int = Field(0, description="司法风险数量")
    business_anomalies: int = Field(0, description="经营异常数量")
    risk_level: RiskLevel = Field(RiskLevel.NONE, description="风险级别")
    
    # 元数据
    last_updated: datetime = Field(default_factory=datetime.now, description="最后更新时间")
    data_source: str = Field("", description="数据来源")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class CompanyChange(BaseModel):
    """企业变更记录"""
    company_name: str = Field(..., description="企业名称")
    change_type: ChangeType = Field(..., description="变更类型")
    change_date: str = Field(..., description="变更日期")
    before_content: Optional[str] = Field(None, description="变更前内容")
    after_content: Optional[str] = Field(None, description="变更后内容")
    change_description: str = Field("", description="变更描述")
    
    # 元数据
    detected_time: datetime = Field(default_factory=datetime.now, description="检测时间")
    data_source: str = Field("", description="数据来源")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class MonitorConfig(BaseModel):
    """监控配置"""
    companies: List[str] = Field(default_factory=list, description="监控的企业名称列表")
    bitable_app_token: str = Field(..., description="飞书多维表格应用token")
    bitable_table_id: str = Field(..., description="飞书多维表格ID")
    schedule_cron: str = Field("0 9 * * 1", description="定时任务cron表达式，默认每周一9点")
    data_source: str = Field("tianyancha", description="数据源: tianyancha 或 qcc")
    
    # 爬虫配置
    crawler_config: Dict[str, Any] = Field(
        default_factory=lambda: {
            "timeout": 30,
            "retry_times": 3,
            "use_proxy": False
        },
        description="爬虫配置"
    )
