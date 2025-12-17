"""
提前下载 sentence-transformers 模型
避免首次使用时等待
"""
from sentence_transformers import SentenceTransformer
import sys

def download_model(model_name='all-MiniLM-L6-v2'):
    """下载指定的 embedding 模型"""
    print(f"=" * 60)
    print(f"📥 开始下载模型: {model_name}")
    print(f"=" * 60)
    print(f"")
    print(f"模型信息：")
    print(f"  • 名称: {model_name}")
    print(f"  • 大小: ~23 MB")
    print(f"  • 维度: 384")
    print(f"  • 存储位置: ~/.cache/torch/sentence_transformers/")
    print(f"")
    print(f"⏳ 下载中，请稍候...")
    print(f"")
    
    try:
        # 加载模型（如果本地没有会自动下载）
        model = SentenceTransformer(model_name)
        print(f"✅ 模型下载成功！")
        print(f"")
        
        # 测试模型
        print(f"🧪 测试模型...")
        test_text = "这是一个测试句子"
        embedding = model.encode(test_text)
        print(f"✅ 模型测试成功！")
        print(f"  • 输入文本: {test_text}")
        print(f"  • 向量维度: {len(embedding)}")
        print(f"  • 向量示例: [{embedding[0]:.4f}, {embedding[1]:.4f}, ...]")
        print(f"")
        
        print(f"=" * 60)
        print(f"🎉 模型已准备就绪，可以使用了！")
        print(f"=" * 60)
        return True
        
    except Exception as e:
        print(f"❌ 下载失败: {e}")
        return False

if __name__ == '__main__':
    model_name = sys.argv[1] if len(sys.argv) > 1 else 'all-MiniLM-L6-v2'
    success = download_model(model_name)
    sys.exit(0 if success else 1)
