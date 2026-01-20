"""
AI模型成本控制器
控制AI模型调用频率和成本
"""
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional
from loguru import logger
import redis.asyncio as redis

from app.core.config import settings


class CostController:
    """AI模型成本控制器"""
    
    def __init__(self):
        """初始化成本控制器"""
        self.redis_client = None
        
        # 成本限制配置
        self.cost_limits = {
            'qwen_vl_daily': 50,  # 每天最多50次调用
            'qwen_vl_hourly': 10,  # 每小时最多10次
            'deepseek_tokens_daily': 100000,  # 每天10万token
            'deepseek_tokens_hourly': 20000,  # 每小时2万token
        }
        
        # 当前使用量
        self.usage = {
            'qwen_vl_daily': 0,
            'qwen_vl_hourly': 0,
            'deepseek_tokens_daily': 0,
            'deepseek_tokens_hourly': 0,
        }
    
    async def init_redis(self):
        """初始化Redis连接"""
        try:
            self.redis_client = await redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True
            )
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
    
    async def can_use_qwen_vl(self) -> bool:
        """
        检查是否可以使用Qwen-VL
        
        Returns:
            是否可以使用
        """
        if not self.redis_client:
            await self.init_redis()
        
        try:
            # 检查每日限制
            daily_key = f"qwen_vl_daily:{datetime.now().strftime('%Y%m%d')}"
            daily_count = await self.redis_client.get(daily_key)
            daily_count = int(daily_count) if daily_count else 0
            
            if daily_count >= self.cost_limits['qwen_vl_daily']:
                logger.warning(f"Qwen-VL daily limit reached: {daily_count}")
                return False
            
            # 检查每小时限制
            hourly_key = f"qwen_vl_hourly:{datetime.now().strftime('%Y%m%d%H')}"
            hourly_count = await self.redis_client.get(hourly_key)
            hourly_count = int(hourly_count) if hourly_count else 0
            
            if hourly_count >= self.cost_limits['qwen_vl_hourly']:
                logger.warning(f"Qwen-VL hourly limit reached: {hourly_count}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking Qwen-VL usage: {e}")
            return True  # 出错时允许使用
    
    async def record_qwen_vl_usage(self):
        """记录Qwen-VL使用"""
        if not self.redis_client:
            await self.init_redis()
        
        try:
            # 记录每日使用
            daily_key = f"qwen_vl_daily:{datetime.now().strftime('%Y%m%d')}"
            await self.redis_client.incr(daily_key)
            await self.redis_client.expire(daily_key, 86400)  # 24小时过期
            
            # 记录每小时使用
            hourly_key = f"qwen_vl_hourly:{datetime.now().strftime('%Y%m%d%H')}"
            await self.redis_client.incr(hourly_key)
            await self.redis_client.expire(hourly_key, 3600)  # 1小时过期
            
            logger.info("Recorded Qwen-VL usage")
            
        except Exception as e:
            logger.error(f"Error recording Qwen-VL usage: {e}")
    
    async def can_use_deepseek(self, estimated_tokens: int) -> bool:
        """
        检查是否可以使用DeepSeek
        
        Args:
            estimated_tokens: 预估token数量
            
        Returns:
            是否可以使用
        """
        if not self.redis_client:
            await self.init_redis()
        
        try:
            # 检查每日限制
            daily_key = f"deepseek_tokens_daily:{datetime.now().strftime('%Y%m%d')}"
            daily_tokens = await self.redis_client.get(daily_key)
            daily_tokens = int(daily_tokens) if daily_tokens else 0
            
            if daily_tokens + estimated_tokens > self.cost_limits['deepseek_tokens_daily']:
                logger.warning(f"DeepSeek daily token limit reached: {daily_tokens}")
                return False
            
            # 检查每小时限制
            hourly_key = f"deepseek_tokens_hourly:{datetime.now().strftime('%Y%m%d%H')}"
            hourly_tokens = await self.redis_client.get(hourly_key)
            hourly_tokens = int(hourly_tokens) if hourly_tokens else 0
            
            if hourly_tokens + estimated_tokens > self.cost_limits['deepseek_tokens_hourly']:
                logger.warning(f"DeepSeek hourly token limit reached: {hourly_tokens}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking DeepSeek usage: {e}")
            return True
    
    async def record_deepseek_usage(self, tokens_used: int):
        """
        记录DeepSeek使用
        
        Args:
            tokens_used: 使用的token数量
        """
        if not self.redis_client:
            await self.init_redis()
        
        try:
            # 记录每日使用
            daily_key = f"deepseek_tokens_daily:{datetime.now().strftime('%Y%m%d')}"
            await self.redis_client.incrby(daily_key, tokens_used)
            await self.redis_client.expire(daily_key, 86400)
            
            # 记录每小时使用
            hourly_key = f"deepseek_tokens_hourly:{datetime.now().strftime('%Y%m%d%H')}"
            await self.redis_client.incrby(hourly_key, tokens_used)
            await self.redis_client.expire(hourly_key, 3600)
            
            logger.info(f"Recorded DeepSeek usage: {tokens_used} tokens")
            
        except Exception as e:
            logger.error(f"Error recording DeepSeek usage: {e}")
    
    async def get_usage_stats(self) -> Dict[str, int]:
        """
        获取使用统计
        
        Returns:
            使用统计字典
        """
        if not self.redis_client:
            await self.init_redis()
        
        try:
            stats = {}
            
            # Qwen-VL统计
            daily_key = f"qwen_vl_daily:{datetime.now().strftime('%Y%m%d')}"
            stats['qwen_vl_daily'] = int(await self.redis_client.get(daily_key) or 0)
            
            hourly_key = f"qwen_vl_hourly:{datetime.now().strftime('%Y%m%d%H')}"
            stats['qwen_vl_hourly'] = int(await self.redis_client.get(hourly_key) or 0)
            
            # DeepSeek统计
            daily_key = f"deepseek_tokens_daily:{datetime.now().strftime('%Y%m%d')}"
            stats['deepseek_tokens_daily'] = int(await self.redis_client.get(daily_key) or 0)
            
            hourly_key = f"deepseek_tokens_hourly:{datetime.now().strftime('%Y%m%d%H')}"
            stats['deepseek_tokens_hourly'] = int(await self.redis_client.get(hourly_key) or 0)
            
            # 添加限制信息
            stats['limits'] = self.cost_limits
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting usage stats: {e}")
            return {}
    
    async def reset_usage(self, scope: str = "all"):
        """
        重置使用统计
        
        Args:
            scope: 重置范围 (all/daily/hourly)
        """
        if not self.redis_client:
            await self.init_redis()
        
        try:
            if scope in ["all", "daily"]:
                # 重置每日统计
                daily_keys = [
                    f"qwen_vl_daily:{datetime.now().strftime('%Y%m%d')}",
                    f"deepseek_tokens_daily:{datetime.now().strftime('%Y%m%d')}"
                ]
                for key in daily_keys:
                    await self.redis_client.delete(key)
            
            if scope in ["all", "hourly"]:
                # 重置每小时统计
                hourly_keys = [
                    f"qwen_vl_hourly:{datetime.now().strftime('%Y%m%d%H')}",
                    f"deepseek_tokens_hourly:{datetime.now().strftime('%Y%m%d%H')}"
                ]
                for key in hourly_keys:
                    await self.redis_client.delete(key)
            
            logger.info(f"Reset usage stats: {scope}")
            
        except Exception as e:
            logger.error(f"Error resetting usage: {e}")


# 创建全局实例
cost_controller = CostController()

