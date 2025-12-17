"""定时任务调度器"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger
from typing import Optional, Callable, Dict, Any
import asyncio

from models.company import MonitorConfig
from services.company_monitor import get_monitor_service


class TaskScheduler:
    """定时任务调度器
    
    基于 APScheduler 实现定时任务调度
    """
    
    def __init__(self):
        """初始化调度器"""
        self.scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
        self.jobs = {}
        
    def start(self):
        """启动调度器"""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("✅ 定时任务调度器已启动")
        else:
            logger.warning("调度器已在运行中")
    
    def shutdown(self):
        """关闭调度器"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("🛑 定时任务调度器已关闭")
    
    def add_company_monitor_job(
        self, 
        config: MonitorConfig,
        job_id: str = "company_monitor"
    ) -> bool:
        """
        添加企业监控定时任务
        
        Args:
            config: 监控配置
            job_id: 任务ID
            
        Returns:
            是否成功
        """
        try:
            # 创建监控服务
            monitor_service = get_monitor_service(config)
            
            # 解析 cron 表达式
            # 格式: 分 时 日 月 周
            # 例如: "0 9 * * 1" 表示每周一9点
            cron_parts = config.schedule_cron.split()
            
            if len(cron_parts) != 5:
                logger.error(f"无效的 cron 表达式: {config.schedule_cron}")
                return False
            
            minute, hour, day, month, day_of_week = cron_parts
            
            # 创建触发器
            trigger = CronTrigger(
                minute=minute,
                hour=hour,
                day=day,
                month=month,
                day_of_week=day_of_week,
                timezone="Asia/Shanghai"
            )
            
            # 添加任务
            job = self.scheduler.add_job(
                func=self._run_company_monitor,
                trigger=trigger,
                args=[monitor_service],
                id=job_id,
                name=f"企业监控任务 ({len(config.companies)} 家企业)",
                replace_existing=True,
                max_instances=1  # 同时只运行一个实例
            )
            
            self.jobs[job_id] = job
            
            logger.info(f"✅ 已添加企业监控任务")
            logger.info(f"   - 任务ID: {job_id}")
            logger.info(f"   - 定时规则: {config.schedule_cron}")
            logger.info(f"   - 下次执行: {job.next_run_time}")
            logger.info(f"   - 监控企业: {', '.join(config.companies[:5])}" + 
                       (f" 等 {len(config.companies)} 家" if len(config.companies) > 5 else ""))
            
            return True
            
        except Exception as e:
            logger.exception(f"添加企业监控任务失败: {e}")
            return False
    
    async def _run_company_monitor(self, monitor_service):
        """
        执行企业监控任务
        
        Args:
            monitor_service: 监控服务实例
        """
        try:
            logger.info("\n" + "🔔 " * 20)
            logger.info("⏰ 定时任务触发：企业监控")
            logger.info("🔔 " * 20)
            
            results = await monitor_service.monitor_all_companies()
            
            # 发送通知（可选）
            await self._send_monitor_notification(results)
            
        except Exception as e:
            logger.exception(f"执行企业监控任务异常: {e}")
    
    async def _send_monitor_notification(self, results: Dict[str, Any]):
        """
        发送监控结果通知
        
        Args:
            results: 监控结果
        """
        try:
            # TODO: 可以通过飞书发送监控报告卡片
            # 这里暂时只记录日志
            logger.info("📧 监控结果通知")
            logger.info(f"   - 总计: {results['total']} 家")
            logger.info(f"   - 成功: {results['success']} 家")
            logger.info(f"   - 失败: {results['failed']} 家")
            logger.info(f"   - 变更: {results['changes_found']} 条")
            
        except Exception as e:
            logger.exception(f"发送通知异常: {e}")
    
    def add_custom_job(
        self,
        func: Callable,
        cron_expression: str,
        job_id: str,
        job_name: str = "",
        **kwargs
    ) -> bool:
        """
        添加自定义定时任务
        
        Args:
            func: 要执行的函数
            cron_expression: cron表达式
            job_id: 任务ID
            job_name: 任务名称
            **kwargs: 传递给函数的其他参数
            
        Returns:
            是否成功
        """
        try:
            cron_parts = cron_expression.split()
            if len(cron_parts) != 5:
                logger.error(f"无效的 cron 表达式: {cron_expression}")
                return False
            
            minute, hour, day, month, day_of_week = cron_parts
            
            trigger = CronTrigger(
                minute=minute,
                hour=hour,
                day=day,
                month=month,
                day_of_week=day_of_week,
                timezone="Asia/Shanghai"
            )
            
            job = self.scheduler.add_job(
                func=func,
                trigger=trigger,
                id=job_id,
                name=job_name or job_id,
                replace_existing=True,
                kwargs=kwargs
            )
            
            self.jobs[job_id] = job
            
            logger.info(f"✅ 已添加定时任务: {job_name or job_id}")
            logger.info(f"   - 下次执行: {job.next_run_time}")
            
            return True
            
        except Exception as e:
            logger.exception(f"添加定时任务失败: {e}")
            return False
    
    def remove_job(self, job_id: str) -> bool:
        """
        移除定时任务
        
        Args:
            job_id: 任务ID
            
        Returns:
            是否成功
        """
        try:
            self.scheduler.remove_job(job_id)
            if job_id in self.jobs:
                del self.jobs[job_id]
            logger.info(f"✅ 已移除定时任务: {job_id}")
            return True
        except Exception as e:
            logger.exception(f"移除定时任务失败: {e}")
            return False
    
    def pause_job(self, job_id: str) -> bool:
        """
        暂停定时任务
        
        Args:
            job_id: 任务ID
            
        Returns:
            是否成功
        """
        try:
            self.scheduler.pause_job(job_id)
            logger.info(f"⏸️  已暂停定时任务: {job_id}")
            return True
        except Exception as e:
            logger.exception(f"暂停定时任务失败: {e}")
            return False
    
    def resume_job(self, job_id: str) -> bool:
        """
        恢复定时任务
        
        Args:
            job_id: 任务ID
            
        Returns:
            是否成功
        """
        try:
            self.scheduler.resume_job(job_id)
            logger.info(f"▶️  已恢复定时任务: {job_id}")
            return True
        except Exception as e:
            logger.exception(f"恢复定时任务失败: {e}")
            return False
    
    def get_jobs(self) -> Dict[str, Any]:
        """
        获取所有任务信息
        
        Returns:
            任务信息字典
        """
        jobs_info = {}
        for job_id, job in self.jobs.items():
            jobs_info[job_id] = {
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger)
            }
        return jobs_info
    
    async def run_job_now(self, job_id: str) -> bool:
        """
        立即执行某个任务（不影响原定时计划）
        
        Args:
            job_id: 任务ID
            
        Returns:
            是否成功
        """
        try:
            job = self.jobs.get(job_id)
            if not job:
                logger.error(f"任务不存在: {job_id}")
                return False
            
            logger.info(f"⚡ 立即执行任务: {job.name}")
            job.modify(next_run_time=None)
            
            # 触发任务执行
            self.scheduler.add_job(
                func=job.func,
                args=job.args,
                kwargs=job.kwargs,
                id=f"{job_id}_manual",
                name=f"{job.name} (手动触发)",
                replace_existing=True
            )
            
            return True
            
        except Exception as e:
            logger.exception(f"立即执行任务失败: {e}")
            return False


# 全局单例
_scheduler: Optional[TaskScheduler] = None


def get_scheduler() -> TaskScheduler:
    """获取调度器单例"""
    global _scheduler
    if _scheduler is None:
        _scheduler = TaskScheduler()
    return _scheduler
