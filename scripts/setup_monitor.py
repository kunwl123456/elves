#!/usr/bin/env python3
"""
企业监控快速配置脚本

使用方法：
1. 修改此文件中的配置
2. 运行: python scripts/setup_monitor.py
"""

import requests
import json

# ==================== 配置区 ====================

# 服务地址
API_BASE_URL = "http://localhost:8000"

# 监控企业列表
COMPANIES = [
    "北京百度网讯科技有限公司",
    "阿里巴巴（中国）有限公司",
    "腾讯科技（深圳）有限公司",
    # 添加更多企业...
]

# 飞书多维表格配置
BITABLE_APP_TOKEN = "你的表格app_token"
BITABLE_TABLE_ID = "你的表格table_id"

# 定时任务配置（cron表达式）
# 格式: 分 时 日 月 周
# 示例:
#   "0 9 * * 1" - 每周一9点
#   "0 9 * * *" - 每天9点
#   "0 */6 * * *" - 每6小时
SCHEDULE_CRON = "0 9 * * 1"

# 数据源配置
# 选项: "tianyancha" 或 "qcc"
DATA_SOURCE = "tianyancha"

# 天眼查配置
TIANYANCHA_API_TOKEN = "你的天眼查API_Token"

# 企查查配置
QICHACHA_API_KEY = "你的企查查API_Key"
QICHACHA_API_SECRET = "你的企查查API_Secret"

# ==================== 主程序 ====================

def setup_monitor():
    """配置企业监控任务"""
    
    # 准备爬虫配置
    crawler_config = {
        "timeout": 30,
        "retry_times": 3,
        "use_proxy": False
    }
    
    if DATA_SOURCE == "tianyancha":
        crawler_config["api_token"] = TIANYANCHA_API_TOKEN
    elif DATA_SOURCE == "qcc":
        crawler_config["api_key"] = QICHACHA_API_KEY
        crawler_config["api_secret"] = QICHACHA_API_SECRET
    
    # 准备请求数据
    data = {
        "companies": COMPANIES,
        "bitable_app_token": BITABLE_APP_TOKEN,
        "bitable_table_id": BITABLE_TABLE_ID,
        "schedule_cron": SCHEDULE_CRON,
        "data_source": DATA_SOURCE,
        "crawler_config": crawler_config
    }
    
    # 发送配置请求
    print("=" * 60)
    print("🚀 开始配置企业监控任务...")
    print("=" * 60)
    print(f"📋 监控企业数量: {len(COMPANIES)}")
    print(f"⏰ 定时规则: {SCHEDULE_CRON}")
    print(f"📊 数据源: {DATA_SOURCE}")
    print("=" * 60)
    
    try:
        url = f"{API_BASE_URL}/api/company/monitor/config"
        response = requests.post(url, json=data)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                print("✅ 配置成功！")
                print(f"   - 企业数量: {result['data']['companies_count']}")
                print(f"   - 定时规则: {result['data']['schedule']}")
                print(f"   - 数据源: {result['data']['data_source']}")
            else:
                print(f"❌ 配置失败: {result.get('error')}")
        else:
            print(f"❌ 请求失败: HTTP {response.status_code}")
            print(response.text)
    
    except Exception as e:
        print(f"❌ 配置异常: {e}")
    
    print("=" * 60)


def test_single_company():
    """测试单个企业查询"""
    
    if not COMPANIES:
        print("❌ 请先配置企业列表")
        return
    
    test_company = COMPANIES[0]
    
    print("=" * 60)
    print(f"🔍 测试查询企业: {test_company}")
    print("=" * 60)
    
    # 准备爬虫配置
    crawler_config = {}
    if DATA_SOURCE == "tianyancha":
        crawler_config["api_token"] = TIANYANCHA_API_TOKEN
    elif DATA_SOURCE == "qcc":
        crawler_config["api_key"] = QICHACHA_API_KEY
        crawler_config["api_secret"] = QICHACHA_API_SECRET
    
    data = {
        "company_name": test_company,
        "data_source": DATA_SOURCE,
        "crawler_config": crawler_config
    }
    
    try:
        url = f"{API_BASE_URL}/api/company/info"
        response = requests.post(url, json=data)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                company_info = result["data"]
                print("✅ 查询成功！")
                print(f"   - 企业名称: {company_info['company_name']}")
                print(f"   - 法定代表人: {company_info['legal_person']}")
                print(f"   - 注册资本: {company_info['registered_capital']}")
                print(f"   - 成立日期: {company_info['establishment_date']}")
                print(f"   - 经营状态: {company_info['business_status']}")
                print(f"   - 司法风险: {company_info['judicial_risks']}")
                print(f"   - 经营异常: {company_info['business_anomalies']}")
                print(f"   - 风险级别: {company_info['risk_level']}")
            else:
                print(f"❌ 查询失败: {result.get('error')}")
        else:
            print(f"❌ 请求失败: HTTP {response.status_code}")
    
    except Exception as e:
        print(f"❌ 查询异常: {e}")
    
    print("=" * 60)


def run_monitor_now():
    """立即执行一次监控"""
    
    # 准备爬虫配置
    crawler_config = {
        "timeout": 30,
        "retry_times": 3
    }
    
    if DATA_SOURCE == "tianyancha":
        crawler_config["api_token"] = TIANYANCHA_API_TOKEN
    elif DATA_SOURCE == "qcc":
        crawler_config["api_key"] = QICHACHA_API_KEY
        crawler_config["api_secret"] = QICHACHA_API_SECRET
    
    data = {
        "companies": COMPANIES,
        "bitable_app_token": BITABLE_APP_TOKEN,
        "bitable_table_id": BITABLE_TABLE_ID,
        "data_source": DATA_SOURCE,
        "crawler_config": crawler_config
    }
    
    print("=" * 60)
    print("⚡ 立即执行企业监控任务...")
    print("=" * 60)
    
    try:
        url = f"{API_BASE_URL}/api/company/monitor/run"
        response = requests.post(url, json=data)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                data = result["data"]
                print("✅ 监控完成！")
                print(f"   - 总计: {data['total']} 家")
                print(f"   - 成功: {data['success']} 家")
                print(f"   - 失败: {data['failed']} 家")
                print(f"   - 变更: {data['changes_found']} 条")
                
                if data['companies']:
                    print("\n📊 详细结果:")
                    for company in data['companies']:
                        status_icon = "✅" if company['status'] == 'success' else "❌"
                        print(f"   {status_icon} {company['name']}")
                        if company['status'] == 'success':
                            print(f"      变更数: {company.get('changes', 0)}")
                        else:
                            print(f"      原因: {company.get('reason', '未知')}")
            else:
                print(f"❌ 执行失败: {result.get('error')}")
        else:
            print(f"❌ 请求失败: HTTP {response.status_code}")
    
    except Exception as e:
        print(f"❌ 执行异常: {e}")
    
    print("=" * 60)


if __name__ == "__main__":
    import sys
    
    print("\n" + "=" * 60)
    print("🏢 企业监控配置工具")
    print("=" * 60)
    print()
    print("请选择操作:")
    print("1. 配置定时监控任务")
    print("2. 测试单个企业查询")
    print("3. 立即执行一次监控")
    print("0. 退出")
    print()
    
    choice = input("请输入选项 (0-3): ").strip()
    
    if choice == "1":
        setup_monitor()
    elif choice == "2":
        test_single_company()
    elif choice == "3":
        run_monitor_now()
    elif choice == "0":
        print("👋 再见！")
    else:
        print("❌ 无效选项")
