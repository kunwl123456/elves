"""飞书智能助手主程序"""
from fastapi import FastAPI, Request, Header
from fastapi.responses import JSONResponse
from loguru import logger
from typing import Optional
import uvicorn
import sys
import json

from config import settings
from handlers.message_handler import message_handler
from core.feishu_client import feishu_client
from scheduler import get_scheduler

# 配置日志
logger.remove()
logger.add(
    sys.stdout,
    level=settings.LOG_LEVEL,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
)
logger.add(
    settings.LOG_FILE,
    rotation="500 MB",
    retention="10 days",
    level=settings.LOG_LEVEL,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}"
)

# 创建FastAPI应用
app = FastAPI(
    title="飞书智能助手",
    description="基于RAG的企业智能助手",
    version="1.0.0"
)


@app.get("/")
async def root():
    """健康检查"""
    return {
        "status": "running",
        "service": "飞书智能助手",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """健康检查接口"""
    try:
        from core.vector_store import vector_store
        stats = vector_store.get_collection_stats()
        
        return {
            "status": "healthy",
            "vector_db": "connected",
            "documents": stats["total_documents"]
        }
    except Exception as e:
        logger.exception("健康检查失败")
        return JSONResponse(
            status_code=500,
            content={"status": "unhealthy", "error": str(e)}
        )


@app.post("/feishu/webhook")
async def feishu_webhook(
    request: Request,
    x_lark_request_timestamp: Optional[str] = Header(None),
    x_lark_request_nonce: Optional[str] = Header(None),
    x_lark_signature: Optional[str] = Header(None)
):
    """
    飞书事件回调接口
    
    接收飞书发送的事件，包括消息、文档变更等
    """
    try:
        # 获取请求体
        body = await request.body()
        logger.info(f"收到原始请求体: {body.decode('utf-8')}")
        
        body_dict = json.loads(body) if body else {}
        logger.info(f"解析后的请求: {body_dict}")
        
        # 处理加密消息
        if "encrypt" in body_dict:
            logger.info("检测到加密消息，尝试解密...")
            if settings.FEISHU_ENCRYPT_KEY:
                try:
                    from core.feishu_client import decrypt_message
                    decrypted_data = decrypt_message(
                        body_dict["encrypt"],
                        settings.FEISHU_ENCRYPT_KEY
                    )
                    body_dict = json.loads(decrypted_data)
                    logger.info(f"解密成功: {body_dict}")
                except Exception as e:
                    logger.error(f"解密失败: {e}")
                    return JSONResponse(
                        status_code=400,
                        content={"error": "解密失败，请检查 Encrypt Key"}
                    )
            else:
                logger.error("收到加密消息但未配置 FEISHU_ENCRYPT_KEY")
                return JSONResponse(
                    status_code=400,
                    content={"error": "请配置 FEISHU_ENCRYPT_KEY 或在飞书后台关闭消息加密"}
                )
        
        logger.info(f"收到飞书事件类型: {body_dict.get('type')}")
        
        # 处理URL验证
        if body_dict.get("type") == "url_verification":
            challenge = body_dict.get("challenge")
            logger.info(f"URL验证，返回challenge: {challenge}")
            return {"challenge": challenge}
        
        # 验证签名（生产环境必须启用）
        if settings.FEISHU_VERIFICATION_TOKEN:
            # TODO: 实现签名验证
            pass
        
        # 处理事件
        event_type = body_dict.get("header", {}).get("event_type")
        event_data = body_dict.get("event", {})
        
        if event_type == "im.message.receive_v1":
            # 异步处理消息（避免超时）
            import asyncio
            asyncio.create_task(process_message_async(event_data))
            
        return {"code": 0, "msg": "success"}
        
    except Exception as e:
        logger.exception(f"处理webhook异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "msg": str(e)}
        )


async def process_message_async(event_data: dict):
    """异步处理消息"""
    try:
        message_handler.handle_message_receive(event_data)
    except Exception as e:
        logger.exception(f"异步处理消息异常: {e}")


@app.post("/api/query")
async def api_query(request: Request):
    """
    API查询接口
    
    接收JSON格式的查询请求
    
    请求格式:
    {
        "user_id": "用户ID",
        "query": "查询问题"
    }
    """
    try:
        data = await request.json()
        user_id = data.get("user_id")
        query = data.get("query")
        
        if not user_id or not query:
            return JSONResponse(
                status_code=400,
                content={"error": "缺少必要参数: user_id 或 query"}
            )
        
        # 获取用户权限
        user_permissions = {"user_id": user_id}
        
        # 执行查询
        from core.rag_engine import rag_engine
        result = rag_engine.query(query, user_permissions)
        
        return {
            "code": 0,
            "data": result
        }
        
    except Exception as e:
        logger.exception(f"API查询异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.post("/api/sync/document")
async def sync_document(request: Request):
    """
    同步飞书文档到知识库
    
    请求格式:
    {
        "document_id": "文档ID",
        "user_id": "用户ID"
    }
    """
    try:
        data = await request.json()
        document_id = data.get("document_id")
        user_id = data.get("user_id")
        
        if not document_id or not user_id:
            return JSONResponse(
                status_code=400,
                content={"error": "缺少必要参数"}
            )
        
        from core.rag_engine import rag_engine
        user_info = {"user_id": user_id}
        success = rag_engine.sync_feishu_document(document_id, user_info)
        
        if success:
            return {"code": 0, "msg": "同步成功"}
        else:
            return JSONResponse(
                status_code=500,
                content={"code": -1, "msg": "同步失败"}
            )
        
    except Exception as e:
        logger.exception(f"同步文档异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.post("/api/sync/bitable")
async def sync_bitable(request: Request):
    """
    同步多维表格到知识库
    
    请求格式:
    {
        "app_token": "应用token",
        "table_id": "表格ID",
        "user_id": "用户ID"
    }
    """
    try:
        data = await request.json()
        app_token = data.get("app_token")
        table_id = data.get("table_id")
        user_id = data.get("user_id")
        
        if not all([app_token, table_id, user_id]):
            return JSONResponse(
                status_code=400,
                content={"error": "缺少必要参数"}
            )
        
        from core.rag_engine import rag_engine
        user_info = {"user_id": user_id}
        success = rag_engine.sync_bitable(app_token, table_id, user_info)
        
        if success:
            return {"code": 0, "msg": "同步成功"}
        else:
            return JSONResponse(
                status_code=500,
                content={"code": -1, "msg": "同步失败"}
            )
        
    except Exception as e:
        logger.exception(f"同步表格异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.get("/api/stats")
async def get_stats():
    """获取系统统计信息"""
    try:
        from core.vector_store import vector_store
        stats = vector_store.get_collection_stats()
        
        return {
            "code": 0,
            "data": {
                "total_documents": stats["total_documents"],
                "collection_name": stats["collection_name"],
                "service_status": "running"
            }
        }
    except Exception as e:
        logger.exception(f"获取统计信息异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


# ==================== 企业监控相关接口 ====================

@app.post("/api/company/monitor/config")
async def setup_company_monitor(request: Request):
    """
    配置企业监控任务
    
    请求格式:
    {
        "companies": ["公司1", "公司2"],
        "bitable_app_token": "应用token",
        "bitable_table_id": "表格ID",
        "schedule_cron": "0 9 * * 1",  // cron表达式，默认每周一9点
        "data_source": "tianyancha",    // tianyancha 或 qcc
        "crawler_config": {
            "api_token": "天眼查/企查查API token",
            "timeout": 30,
            "retry_times": 3
        }
    }
    """
    try:
        data = await request.json()
        
        # 验证必要参数
        required_fields = ["companies", "bitable_app_token", "bitable_table_id"]
        for field in required_fields:
            if field not in data:
                return JSONResponse(
                    status_code=400,
                    content={"code": -1, "error": f"缺少必要参数: {field}"}
                )
        
        # 创建监控配置
        from models.company import MonitorConfig
        config = MonitorConfig(**data)
        
        # 添加定时任务
        scheduler = get_scheduler()
        success = scheduler.add_company_monitor_job(config)
        
        if success:
            return {
                "code": 0,
                "msg": "企业监控任务配置成功",
                "data": {
                    "companies_count": len(config.companies),
                    "schedule": config.schedule_cron,
                    "data_source": config.data_source
                }
            }
        else:
            return JSONResponse(
                status_code=500,
                content={"code": -1, "error": "配置任务失败"}
            )
        
    except Exception as e:
        logger.exception(f"配置企业监控异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.post("/api/company/monitor/run")
async def run_company_monitor_now(request: Request):
    """
    立即执行企业监控任务（不等待定时触发）
    
    请求格式:
    {
        "companies": ["公司1", "公司2"],  // 可选，不提供则使用配置的列表
        "bitable_app_token": "应用token",
        "bitable_table_id": "表格ID",
        "data_source": "tianyancha",
        "crawler_config": {
            "api_token": "API token"
        }
    }
    """
    try:
        data = await request.json()
        
        # 创建临时配置
        from models.company import MonitorConfig
        from services.company_monitor import CompanyMonitorService
        
        config = MonitorConfig(**data)
        monitor_service = CompanyMonitorService(config)
        
        # 立即执行监控
        logger.info("🚀 手动触发企业监控任务")
        results = await monitor_service.monitor_all_companies()
        
        return {
            "code": 0,
            "msg": "监控任务执行完成",
            "data": results
        }
        
    except Exception as e:
        logger.exception(f"执行企业监控异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.get("/api/company/monitor/jobs")
async def get_monitor_jobs():
    """获取所有定时任务信息"""
    try:
        scheduler = get_scheduler()
        jobs = scheduler.get_jobs()
        
        return {
            "code": 0,
            "data": jobs
        }
    except Exception as e:
        logger.exception(f"获取任务信息异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.post("/api/company/monitor/job/{job_id}/pause")
async def pause_monitor_job(job_id: str):
    """暂停定时任务"""
    try:
        scheduler = get_scheduler()
        success = scheduler.pause_job(job_id)
        
        if success:
            return {"code": 0, "msg": f"任务 {job_id} 已暂停"}
        else:
            return JSONResponse(
                status_code=500,
                content={"code": -1, "error": "暂停任务失败"}
            )
    except Exception as e:
        logger.exception(f"暂停任务异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.post("/api/company/monitor/job/{job_id}/resume")
async def resume_monitor_job(job_id: str):
    """恢复定时任务"""
    try:
        scheduler = get_scheduler()
        success = scheduler.resume_job(job_id)
        
        if success:
            return {"code": 0, "msg": f"任务 {job_id} 已恢复"}
        else:
            return JSONResponse(
                status_code=500,
                content={"code": -1, "error": "恢复任务失败"}
            )
    except Exception as e:
        logger.exception(f"恢复任务异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.delete("/api/company/monitor/job/{job_id}")
async def delete_monitor_job(job_id: str):
    """删除定时任务"""
    try:
        scheduler = get_scheduler()
        success = scheduler.remove_job(job_id)
        
        if success:
            return {"code": 0, "msg": f"任务 {job_id} 已删除"}
        else:
            return JSONResponse(
                status_code=500,
                content={"code": -1, "error": "删除任务失败"}
            )
    except Exception as e:
        logger.exception(f"删除任务异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.post("/api/company/info")
async def get_company_info(request: Request):
    """
    获取单个企业的实时信息（不写入表格）
    
    请求格式:
    {
        "company_name": "企业名称",
        "data_source": "tianyancha",
        "crawler_config": {
            "api_token": "API token"
        }
    }
    """
    try:
        data = await request.json()
        company_name = data.get("company_name")
        
        if not company_name:
            return JSONResponse(
                status_code=400,
                content={"code": -1, "error": "缺少参数: company_name"}
            )
        
        # 创建爬虫
        data_source = data.get("data_source", "tianyancha")
        crawler_config = data.get("crawler_config", {})
        
        from crawlers import TianYanChaCrawler, QiChaChaCrawler
        
        if data_source == "tianyancha":
            crawler = TianYanChaCrawler(crawler_config)
        else:
            crawler = QiChaChaCrawler(crawler_config)
        
        # 获取企业信息
        company_info = await crawler.get_company_info(company_name)
        
        if company_info:
            return {
                "code": 0,
                "data": company_info.dict()
            }
        else:
            return JSONResponse(
                status_code=404,
                content={"code": -1, "error": "未找到企业信息"}
            )
        
    except Exception as e:
        logger.exception(f"获取企业信息异常: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": -1, "error": str(e)}
        )


@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    logger.info("🔧 初始化定时任务调度器...")
    scheduler = get_scheduler()
    scheduler.start()
    logger.info("✅ 定时任务调度器已启动")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件"""
    logger.info("🛑 正在关闭定时任务调度器...")
    scheduler = get_scheduler()
    scheduler.shutdown()
    logger.info("✅ 定时任务调度器已关闭")


def main():
    """启动应用"""
    logger.info("=" * 60)
    logger.info("🚀 飞书智能助手启动中...")
    logger.info(f"📡 监听地址: {settings.SERVER_HOST}:{settings.SERVER_PORT}")
    logger.info(f"🔧 调试模式: {settings.DEBUG}")
    logger.info(f"🤖 LLM模型: {settings.OPENAI_MODEL}")
    logger.info("=" * 60)
    
    uvicorn.run(
        app,
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        log_level=settings.LOG_LEVEL.lower()
    )


if __name__ == "__main__":
    main()

