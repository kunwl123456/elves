"""
企业监控功能使用示例

展示如何使用企业监控功能
"""

import asyncio
from models.company import MonitorConfig
from services.company_monitor import CompanyMonitorService
from scheduler import get_scheduler

# ==================== 示例1：单次查询企业信息 ====================

async def example_1_query_company():
    """示例1：查询单个企业的信息"""
    print("\n" + "="*60)
    print("示例1：查询单个企业信息")
    print("="*60)
    
    from crawlers import TianYanChaCrawler
    
    # 创建爬虫
    crawler = TianYanChaCrawler({
        "api_token": "你的天眼查API_Token",
        "timeout": 30,
        "retry_times": 3
    })
    
    # 查询企业信息
    company_info = await crawler.get_company_info("北京百度网讯科技有限公司")
    
    if company_info:
        print(f"✅ 查询成功!")
        print(f"   企业名称: {company_info.company_name}")
        print(f"   法定代表人: {company_info.legal_person}")
        print(f"   注册资本: {company_info.registered_capital}")
        print(f"   经营状态: {company_info.business_status}")
        print(f"   司法风险: {company_info.judicial_risks}")
        print(f"   风险级别: {company_info.risk_level}")
    else:
        print("❌ 查询失败")


# ==================== 示例2：批量监控企业 ====================

async def example_2_batch_monitor():
    """示例2：批量监控多个企业"""
    print("\n" + "="*60)
    print("示例2：批量监控企业")
    print("="*60)
    
    # 创建监控配置
    config = MonitorConfig(
        companies=[
            "北京百度网讯科技有限公司",
            "阿里巴巴（中国）有限公司",
            "腾讯科技（深圳）有限公司"
        ],
        bitable_app_token="你的飞书表格app_token",
        bitable_table_id="你的飞书表格table_id",
        schedule_cron="0 9 * * 1",  # 每周一9点
        data_source="tianyancha",
        crawler_config={
            "api_token": "你的天眼查API_Token"
        }
    )
    
    # 创建监控服务
    monitor_service = CompanyMonitorService(config)
    
    # 执行监控
    results = await monitor_service.monitor_all_companies()
    
    print(f"✅ 监控完成!")
    print(f"   总计: {results['total']} 家")
    print(f"   成功: {results['success']} 家")
    print(f"   失败: {results['failed']} 家")
    print(f"   变更: {results['changes_found']} 条")


# ==================== 示例3：配置定时任务 ====================

def example_3_setup_schedule():
    """示例3：配置定时监控任务"""
    print("\n" + "="*60)
    print("示例3：配置定时任务")
    print("="*60)
    
    # 创建监控配置
    config = MonitorConfig(
        companies=[
            "北京百度网讯科技有限公司",
            "阿里巴巴（中国）有限公司"
        ],
        bitable_app_token="你的飞书表格app_token",
        bitable_table_id="你的飞书表格table_id",
        schedule_cron="0 9 * * 1",  # 每周一9点
        data_source="tianyancha",
        crawler_config={
            "api_token": "你的天眼查API_Token"
        }
    )
    
    # 获取调度器
    scheduler = get_scheduler()
    
    # 启动调度器
    scheduler.start()
    
    # 添加定时任务
    success = scheduler.add_company_monitor_job(config, job_id="my_monitor")
    
    if success:
        print("✅ 定时任务配置成功!")
        jobs = scheduler.get_jobs()
        for job_id, job_info in jobs.items():
            print(f"   任务: {job_info['name']}")
            print(f"   下次执行: {job_info['next_run_time']}")
    else:
        print("❌ 配置失败")


# ==================== 示例4：查询变更信息 ====================

async def example_4_get_changes():
    """示例4：查询企业变更信息"""
    print("\n" + "="*60)
    print("示例4：查询企业变更")
    print("="*60)
    
    from crawlers import TianYanChaCrawler
    
    crawler = TianYanChaCrawler({
        "api_token": "你的天眼查API_Token"
    })
    
    # 查询最近7天的变更
    changes = await crawler.get_company_changes("北京百度网讯科技有限公司", days=7)
    
    print(f"✅ 找到 {len(changes)} 条变更记录")
    
    for i, change in enumerate(changes, 1):
        print(f"\n变更 {i}:")
        print(f"   类型: {change.change_type}")
        print(f"   日期: {change.change_date}")
        print(f"   描述: {change.change_description}")


# ==================== 示例5：使用企查查数据源 ====================

async def example_5_qichacha():
    """示例5：使用企查查数据源"""
    print("\n" + "="*60)
    print("示例5：使用企查查数据源")
    print("="*60)
    
    from crawlers import QiChaChaCrawler
    
    # 创建企查查爬虫
    crawler = QiChaChaCrawler({
        "api_key": "你的企查查API_Key",
        "api_secret": "你的企查查API_Secret"
    })
    
    # 查询企业信息
    company_info = await crawler.get_company_info("北京百度网讯科技有限公司")
    
    if company_info:
        print(f"✅ 查询成功!")
        print(f"   企业名称: {company_info.company_name}")
        print(f"   数据来源: {company_info.data_source}")


# ==================== 示例6：监控单个企业 ====================

async def example_6_single_company():
    """示例6：监控单个企业并同步到飞书"""
    print("\n" + "="*60)
    print("示例6：监控单个企业")
    print("="*60)
    
    config = MonitorConfig(
        companies=["北京百度网讯科技有限公司"],
        bitable_app_token="你的飞书表格app_token",
        bitable_table_id="你的飞书表格table_id",
        data_source="tianyancha",
        crawler_config={
            "api_token": "你的天眼查API_Token"
        }
    )
    
    monitor_service = CompanyMonitorService(config)
    result = await monitor_service.monitor_single_company("北京百度网讯科技有限公司")
    
    if result and result['success']:
        print("✅ 监控成功!")
        print(f"   变更数: {result['changes_count']}")
    else:
        print("❌ 监控失败")


# ==================== 主函数 ====================

async def main():
    """主函数"""
    print("\n" + "🏢"*30)
    print("企业监控功能示例")
    print("🏢"*30)
    
    # 运行示例（选择一个运行）
    
    # await example_1_query_company()
    # await example_2_batch_monitor()
    # example_3_setup_schedule()
    # await example_4_get_changes()
    # await example_5_qichacha()
    # await example_6_single_company()
    
    print("\n提示：请修改示例代码中的配置信息后运行")
    print("取消注释相应的示例函数即可运行")


if __name__ == "__main__":
    asyncio.run(main())
