"""
本地部署检查脚本
检查所有必需的依赖和配置是否就绪
"""
import sys
import os

def check_dependencies():
    """检查Python依赖包"""
    print("=" * 60)
    print("📦 检查Python依赖包")
    print("=" * 60)
    
    required_packages = {
        'fastapi': 'FastAPI Web框架',
        'uvicorn': 'ASGI服务器',
        'chromadb': '向量数据库（嵌入式，无需单独服务器）',
        'sentence_transformers': '文本向量化模型',
        'lark_oapi': '飞书SDK',
        'openai': 'OpenAI API客户端',
        'loguru': '日志库',
        'pydantic': '数据验证',
    }
    
    missing = []
    installed = []
    
    for package, description in required_packages.items():
        try:
            __import__(package)
            installed.append(f"✅ {package:25s} - {description}")
        except ImportError:
            missing.append(f"❌ {package:25s} - {description}")
    
    for item in installed:
        print(item)
    
    if missing:
        print("\n⚠️  缺少以下依赖包：")
        for item in missing:
            print(item)
        return False
    
    print("\n✅ 所有必需的依赖包都已安装！")
    return True

def check_configs():
    """检查配置文件"""
    print("\n" + "=" * 60)
    print("⚙️  检查配置文件")
    print("=" * 60)
    
    if not os.path.exists('.env'):
        print("❌ .env 文件不存在")
        return False
    
    required_configs = {
        'FEISHU_APP_ID': '飞书应用ID',
        'FEISHU_APP_SECRET': '飞书应用密钥',
        'FEISHU_VERIFICATION_TOKEN': '飞书验证Token',
        'FEISHU_ENCRYPT_KEY': '飞书加密Key',
        'LLM_PROVIDER': 'LLM提供商（openai/azure_openai）',
    }
    
    # 读取.env文件
    config_values = {}
    with open('.env', 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                config_values[key] = value
    
    missing = []
    configured = []
    
    for key, description in required_configs.items():
        value = config_values.get(key, '').strip()
        if value and value not in ['', 'your_', 'temp_']:
            configured.append(f"✅ {key:30s} - {description}")
        else:
            missing.append(f"⚠️  {key:30s} - {description} (未配置)")
    
    for item in configured:
        print(item)
    
    if missing:
        print("\n⚠️  以下配置需要补充：")
        for item in missing:
            print(item)
    
    # 检查LLM API Key
    llm_provider = config_values.get('LLM_PROVIDER', 'azure_openai')
    print(f"\n当前LLM提供商: {llm_provider}")
    
    if llm_provider == 'openai':
        openai_key = config_values.get('OPENAI_API_KEY', '').strip()
        if openai_key:
            print(f"✅ OPENAI_API_KEY           - 已配置")
        else:
            print(f"❌ OPENAI_API_KEY           - 未配置（必需）")
            missing.append('OPENAI_API_KEY')
    elif llm_provider == 'azure_openai':
        azure_key = config_values.get('AZURE_OPENAI_API_KEY', '').strip()
        azure_endpoint = config_values.get('AZURE_OPENAI_ENDPOINT', '').strip()
        azure_deployment = config_values.get('AZURE_OPENAI_DEPLOYMENT', '').strip()
        
        if azure_key:
            print(f"✅ AZURE_OPENAI_API_KEY     - 已配置")
        else:
            print(f"❌ AZURE_OPENAI_API_KEY     - 未配置（必需）")
            missing.append('AZURE_OPENAI_API_KEY')
            
        if azure_endpoint:
            print(f"✅ AZURE_OPENAI_ENDPOINT    - 已配置")
        else:
            print(f"❌ AZURE_OPENAI_ENDPOINT    - 未配置（必需）")
            missing.append('AZURE_OPENAI_ENDPOINT')
            
        if azure_deployment:
            print(f"✅ AZURE_OPENAI_DEPLOYMENT  - 已配置")
        else:
            print(f"❌ AZURE_OPENAI_DEPLOYMENT  - 未配置（必需）")
            missing.append('AZURE_OPENAI_DEPLOYMENT')
    
    return len(missing) == 0

def check_directories():
    """检查必需的目录"""
    print("\n" + "=" * 60)
    print("📁 检查目录结构")
    print("=" * 60)
    
    required_dirs = [
        './data',
        './data/chroma',
        './logs',
    ]
    
    for dir_path in required_dirs:
        if os.path.exists(dir_path):
            print(f"✅ {dir_path}")
        else:
            print(f"⚠️  {dir_path} (不存在，将自动创建)")
            try:
                os.makedirs(dir_path, exist_ok=True)
                print(f"   ✅ 已创建 {dir_path}")
            except Exception as e:
                print(f"   ❌ 创建失败: {e}")
    
    return True

def check_chromadb():
    """检查ChromaDB配置"""
    print("\n" + "=" * 60)
    print("🗄️  检查ChromaDB（向量数据库）")
    print("=" * 60)
    
    try:
        import chromadb
        print(f"✅ ChromaDB 版本: {chromadb.__version__}")
        print(f"ℹ️  ChromaDB是嵌入式数据库，数据存储在本地文件系统")
        print(f"ℹ️  数据目录: ./data/chroma")
        print(f"ℹ️  无需单独启动服务器")
        
        # 测试创建client（使用新版API）
        client = chromadb.PersistentClient(path="./data/chroma")
        print(f"✅ ChromaDB 初始化成功")
        
        # 查看集合数量
        collections = client.list_collections()
        print(f"ℹ️  当前集合数量: {len(collections)}")
        
        return True
    except Exception as e:
        print(f"❌ ChromaDB 检查失败: {e}")
        return False

def check_embedding_model():
    """检查文本向量化模型"""
    print("\n" + "=" * 60)
    print("🤖 检查文本向量化模型")
    print("=" * 60)
    
    try:
        from sentence_transformers import SentenceTransformer
        print("✅ sentence-transformers 已安装")
        print("ℹ️  首次运行时会自动下载模型（约500MB）")
        print("ℹ️  模型存储在: ~/.cache/torch/sentence_transformers/")
        return True
    except Exception as e:
        print(f"❌ 检查失败: {e}")
        return False

def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("🚀 飞书智能助手 - 本地部署检查")
    print("=" * 60)
    
    results = []
    
    # 1. 检查Python依赖
    results.append(("依赖包", check_dependencies()))
    
    # 2. 检查配置文件
    results.append(("配置文件", check_configs()))
    
    # 3. 检查目录
    results.append(("目录结构", check_directories()))
    
    # 4. 检查ChromaDB
    results.append(("ChromaDB", check_chromadb()))
    
    # 5. 检查向量化模型
    results.append(("向量化模型", check_embedding_model()))
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 检查结果总结")
    print("=" * 60)
    
    all_passed = True
    for name, passed in results:
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{status} - {name}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("🎉 恭喜！所有检查都通过了，可以启动服务！")
        print("\n启动命令：")
        print("  python main.py")
    else:
        print("⚠️  存在问题，请根据上述提示进行修复")
        print("\n修复建议：")
        print("  1. 安装缺失的依赖: pip install -r requirements.txt")
        print("  2. 完善.env配置文件")
        print("  3. 提供OpenAI API Key")
    print("=" * 60)
    
    return 0 if all_passed else 1

if __name__ == '__main__':
    sys.exit(main())
