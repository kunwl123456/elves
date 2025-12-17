#coding=utf-8
#!/usr/bin/python
"""
天眼查API接口测试示例

包含三个主要接口：
1. 工商信息变更接口
2. 司法风险接口
3. 企业经营异常接口

注意：
- token 可以从天眼查 数据中心 -> 我的接口 中获取
- 需要安装 requests 库：pip install requests
- token 会自动从主干目录的 .env 文件中读取 TIANYANCHA_API_TOKEN 环境变量
"""

import os
import sys
from pathlib import Path
import requests
import json
from typing import Optional, Dict, Any
from dotenv import load_dotenv
from datetime import datetime

# 加载 feishu_assistant 目录下的 .env 文件
project_root = Path(__file__).parent.parent  # feishu_assistant 目录
env_path = project_root / '.env'
if env_path.exists():
    load_dotenv(env_path, override=True)  # override=True 确保覆盖已存在的环境变量
    print(f"✅ 已加载环境变量文件: {env_path}")
else:
    print(f"⚠️  未找到环境变量文件: {env_path}")


class TianYanChaAPI:
    """天眼查API封装类"""
    
    def __init__(self, token: Optional[str] = None):
        """
        初始化天眼查API客户端
        
        Args:
            token: 天眼查API token，如果不提供则从环境变量 TIANYANCHA_API_TOKEN 读取
        """
        if token is None:
            token = os.getenv('TIANYANCHA_API_TOKEN')
            if not token:
                raise ValueError(
                    "未找到天眼查API Token！\n"
                    "请在主干目录的 .env 文件中配置 TIANYANCHA_API_TOKEN，\n"
                    "或者在初始化时传入 token 参数"
                )
            print(f"✅ 已从环境变量读取 TIANYANCHA_API_TOKEN")
        
        self.token = token
        self.base_url = "http://open.api.tianyancha.com"
        self.headers = {'Authorization': self.token}
    
    def get_business_changes(self, company_name: str) -> Optional[Dict[str, Any]]:
        """
        获取工商信息变更
        
        Args:
            company_name: 公司名称或公司ID
            
        Returns:
            工商信息变更数据，失败返回None
        """
        print(f"\n{'='*60}")
        print(f"查询工商信息变更: {company_name}")
        print(f"{'='*60}")
        
        url = f"{self.base_url}/services/open/cb/ic/2.0?keyword={company_name}"
        
        try:
            response = requests.get(url, headers=self.headers, timeout=30)
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"响应数据: {json.dumps(result, ensure_ascii=False, indent=2)}")
                return result
            else:
                print(f"请求失败: {response.text}")
                return None
                
        except Exception as e:
            print(f"请求异常: {str(e)}")
            return None
    
    def get_judicial_risks(self, company_name: str) -> Optional[Dict[str, Any]]:
        """
        获取司法风险
        
        Args:
            company_name: 公司名称
            
        Returns:
            司法风险数据，失败返回None
        """
        print(f"\n{'='*60}")
        print(f"查询司法风险: {company_name}")
        print(f"{'='*60}")
        
        url = f"{self.base_url}/services/open/cb/judicial/2.0?keyword={company_name}"
        
        try:
            response = requests.get(url, headers=self.headers, timeout=30)
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"响应数据: {json.dumps(result, ensure_ascii=False, indent=2)}")
                return result
            else:
                print(f"请求失败: {response.text}")
                return None
                
        except Exception as e:
            print(f"请求异常: {str(e)}")
            return None
    
    def get_abnormal_operations(
        self, 
        company_name: str, 
        page_size: int = 20, 
        page_num: int = 1
    ) -> Optional[Dict[str, Any]]:
        """
        获取企业经营异常
        
        Args:
            company_name: 公司名称
            page_size: 每页数量，默认20
            page_num: 页码，默认1
            
        Returns:
            企业经营异常数据，失败返回None
        """
        print(f"\n{'='*60}")
        print(f"查询企业经营异常: {company_name}")
        print(f"{'='*60}")
        
        url = (f"{self.base_url}/services/open/mr/abnormal/2.0?"
               f"pageSize={page_size}&keyword={company_name}&pageNum={page_num}")
        
        try:
            response = requests.get(url, headers=self.headers, timeout=30)
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"响应数据: {json.dumps(result, ensure_ascii=False, indent=2)}")
                return result
            else:
                print(f"请求失败: {response.text}")
                return None
                
        except Exception as e:
            print(f"请求异常: {str(e)}")
            return None


# ==================== 测试示例 ====================

def example_1_business_changes():
    """示例1：查询工商信息变更"""
    print("\n" + "🏢"*30)
    print("示例1：查询工商信息变更")
    print("🏢"*30)
    
    # 自动从环境变量读取token，也可以手动传入：api = TianYanChaAPI("your_token")
    api = TianYanChaAPI()
    
    # 测试1：使用公司ID查询
    #result1 = api.get_business_changes("9519792")
    
    # 测试2：使用公司名称查询
    result2 = api.get_business_changes("北京百度网讯科技有限公司")
    
    return result2


def example_2_judicial_risks():
    """示例2：查询司法风险"""
    print("\n" + "⚖️"*30)
    print("示例2：查询司法风险")
    print("⚖️"*30)
    
    # 自动从环境变量读取token
    api = TianYanChaAPI()
    
    # 查询百度的司法风险
    result = api.get_judicial_risks("广东星云开物科技股份有限公司")
    
    return result


def example_3_abnormal_operations():
    """示例3：查询企业经营异常"""
    print("\n" + "⚠️"*30)
    print("示例3：查询企业经营异常")
    print("⚠️"*30)
    
    # 自动从环境变量读取token
    api = TianYanChaAPI()
    
    # 查询企业经营异常，每页20条，第1页
    result = api.get_abnormal_operations(
        company_name="广东星云开物科技股份有限公司",
        page_size=20,
        page_num=1
    )
    
    return result


def example_4_batch_query():
    """示例4：批量查询多个企业的所有信息"""
    print("\n" + "📊"*30)
    print("示例4：批量查询企业信息")
    print("📊"*30)
    
    # 自动从环境变量读取token
    api = TianYanChaAPI()
    
    # 要查询的企业列表
    companies = [
        "北京百度网讯科技有限公司",
        "阿里巴巴（中国）有限公司",
        "腾讯科技（深圳）有限公司"
    ]
    
    results = {}
    
    for company in companies:
        print(f"\n{'#'*60}")
        print(f"正在查询: {company}")
        print(f"{'#'*60}")
        
        company_data = {
            'business_changes': api.get_business_changes(company),
            'judicial_risks': api.get_judicial_risks(company),
            'abnormal_operations': api.get_abnormal_operations(company)
        }
        
        results[company] = company_data
    
    return results


def main():
    """主函数"""
    # 创建输出目录
    output_dir = Path(__file__).parent.parent / "test_output"
    output_dir.mkdir(exist_ok=True)
    
    # 生成带时间戳的输出文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"tianyancha_test_{timestamp}.txt"
    
    # 重定向输出到文件
    original_stdout = sys.stdout
    with open(output_file, 'w', encoding='utf-8') as f:
        sys.stdout = f
        
        print("\n" + "="*60)
        print("天眼查API接口测试")
        print("="*60)
        print("\n💡 Token 配置说明：")
        print("   1. 在主干目录的 .env 文件中配置 TIANYANCHA_API_TOKEN（推荐）")
        print("   2. 或在代码中手动传入：api = TianYanChaAPI('your_token')")
        print("   Token 获取方式：天眼查 -> 数据中心 -> 我的接口\n")
        
        # 运行示例（取消注释相应的示例函数即可运行）
        
        # 示例1：查询工商信息变更
        #example_1_business_changes()
        
        # 示例2：查询司法风险
        #example_2_judicial_risks()
        
        # 示例3：查询企业经营异常
        #example_3_abnormal_operations()
        
        # 示例4：批量查询
        # example_4_batch_query()
        
        print("\n" + "="*60)
        print("提示：取消注释上面的示例函数即可运行测试")
        print("="*60)
    
    # 恢复标准输出
    sys.stdout = original_stdout
    
    # 在终端显示简要信息
    print(f"\n✅ 测试完成！结果已保存到: {output_file}")
    print(f"📁 文件大小: {output_file.stat().st_size / 1024:.2f} KB")


if __name__ == "__main__":
    main()
