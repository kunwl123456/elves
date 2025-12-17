"""配置管理"""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置"""
    
    # 飞书配置
    FEISHU_APP_ID: str
    FEISHU_APP_SECRET: str
    FEISHU_VERIFICATION_TOKEN: str = ""  # 可选，用于事件订阅验证
    FEISHU_ENCRYPT_KEY: str = ""  # 可选，用于消息加密
    
    # LLM配置
    LLM_PROVIDER: str = "azure_openai"  # 支持: openai, azure_openai
    
    # OpenAI配置
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4-turbo-preview"
    
    # Azure OpenAI配置
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_VERSION: str = "2024-12-01-preview"
    AZURE_OPENAI_DEPLOYMENT: str = ""  # 部署名称，如 gpt-4o
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT: str = ""  # Embedding 部署名称
    
    # 服务配置
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000
    DEBUG: bool = False
    
    # 数据库配置
    REDIS_URL: str = "redis://localhost:6379/0"
    POSTGRES_URL: str = ""
    
    # 向量数据库配置
    CHROMA_PERSIST_DIRECTORY: str = "./data/chroma"
    EMBEDDING_MODEL: str = "text-embedding-ada-002"
    
    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "./logs/app.log"
    
    # 企业监控配置
    TIANYANCHA_API_TOKEN: str = ""  # 天眼查API Token
    QICHACHA_API_KEY: str = ""  # 企查查API Key
    QICHACHA_API_SECRET: str = ""  # 企查查API Secret
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例"""
    return Settings()


# 导出配置实例
settings = get_settings()

