"""
视频播放测试系统
借鉴示例代码：测试视频播放、暂停、跳转等操作
"""
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class VideoPlayerTester:
    """
    视频播放测试系统
    借鉴示例代码：测试视频播放、暂停、跳转等操作
    """
    
    def __init__(self, llm_client=None):
        """
        初始化视频播放测试器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.video_state_history = []
    
    async def test_video_operations(
        self,
        platform_handler,
        video_element_info: Dict,
        operations: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        测试视频播放操作
        
        Args:
            platform_handler: 平台处理器
            video_element_info: 视频元素信息
            operations: 要测试的操作列表（默认：['play', 'pause', 'seek', 'stop']）
            
        Returns:
            测试结果
        """
        logger.info("🎬 开始视频播放测试...")
        
        if operations is None:
            operations = ['play', 'pause', 'seek', 'stop']
        
        test_results = {}
        
        for operation in operations:
            logger.info(f"  测试视频{operation}操作...")
            
            result = await getattr(self, f'_test_video_{operation}')(
                platform_handler, video_element_info
            )
            
            test_results[operation] = result
            
            # 操作间等待
            await asyncio.sleep(2)
        
        # 生成测试报告
        report = await self._generate_video_test_report(test_results)
        
        return {
            'success': all(result['success'] for result in test_results.values()),
            'results': test_results,
            'report': report
        }
    
    async def _test_video_play(
        self,
        platform_handler,
        video_element_info: Dict
    ) -> Dict[str, Any]:
        """测试视频播放"""
        try:
            # 1. 找到视频元素
            video_element = await self._find_video_element(platform_handler, video_element_info)
            if not video_element:
                return {'success': False, 'error': '未找到视频元素'}
            
            # 2. 获取播放前状态
            before_state = await self._get_video_state(platform_handler, video_element)
            
            # 3. 点击播放按钮
            play_success = await self._click_play_button(platform_handler, video_element)
            if not play_success:
                return {'success': False, 'error': '点击播放按钮失败'}
            
            # 4. 等待播放开始
            await asyncio.sleep(3)
            
            # 5. 获取播放后状态
            after_state = await self._get_video_state(platform_handler, video_element)
            
            # 6. 验证播放状态
            validation = await self._validate_play_state(before_state, after_state)
            
            self.video_state_history.append({
                'operation': 'play',
                'before_state': before_state,
                'after_state': after_state,
                'validation': validation
            })
            
            return validation
            
        except Exception as e:
            logger.error(f"视频播放测试失败: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _test_video_pause(
        self,
        platform_handler,
        video_element_info: Dict
    ) -> Dict[str, Any]:
        """测试视频暂停"""
        try:
            # 确保视频正在播放
            video_element = await self._find_video_element(platform_handler, video_element_info)
            if not video_element:
                return {'success': False, 'error': '未找到视频元素'}
            
            # 获取暂停前状态（应该是播放状态）
            before_state = await self._get_video_state(platform_handler, video_element)
            
            # 点击暂停按钮
            pause_success = await self._click_pause_button(platform_handler, video_element)
            if not pause_success:
                return {'success': False, 'error': '点击暂停按钮失败'}
            
            # 等待暂停生效
            await asyncio.sleep(2)
            
            # 获取暂停后状态
            after_state = await self._get_video_state(platform_handler, video_element)
            
            # 验证暂停状态
            validation = await self._validate_pause_state(before_state, after_state)
            
            self.video_state_history.append({
                'operation': 'pause',
                'before_state': before_state,
                'after_state': after_state,
                'validation': validation
            })
            
            return validation
            
        except Exception as e:
            logger.error(f"视频暂停测试失败: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _test_video_stop(
        self,
        platform_handler,
        video_element_info: Dict
    ) -> Dict[str, Any]:
        """测试视频停止"""
        try:
            video_element = await self._find_video_element(platform_handler, video_element_info)
            if not video_element:
                return {'success': False, 'error': '未找到视频元素'}
            
            before_state = await self._get_video_state(platform_handler, video_element)
            
            # 点击停止按钮
            stop_success = await self._click_stop_button(platform_handler, video_element)
            if not stop_success:
                return {'success': False, 'error': '点击停止按钮失败'}
            
            await asyncio.sleep(2)
            
            after_state = await self._get_video_state(platform_handler, video_element)
            
            validation = await self._validate_stop_state(before_state, after_state)
            
            self.video_state_history.append({
                'operation': 'stop',
                'before_state': before_state,
                'after_state': after_state,
                'validation': validation
            })
            
            return validation
            
        except Exception as e:
            logger.error(f"视频停止测试失败: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _test_video_seek(
        self,
        platform_handler,
        video_element_info: Dict,
        seek_time: float = 10.0
    ) -> Dict[str, Any]:
        """测试视频跳转"""
        try:
            video_element = await self._find_video_element(platform_handler, video_element_info)
            if not video_element:
                return {'success': False, 'error': '未找到视频元素'}
            
            before_state = await self._get_video_state(platform_handler, video_element)
            
            # 执行跳转操作
            seek_success = await self._perform_seek(platform_handler, video_element, seek_time)
            if not seek_success:
                return {'success': False, 'error': '跳转操作失败'}
            
            await asyncio.sleep(2)
            
            after_state = await self._get_video_state(platform_handler, video_element)
            
            validation = await self._validate_seek_state(before_state, after_state, seek_time)
            
            self.video_state_history.append({
                'operation': 'seek',
                'before_state': before_state,
                'after_state': after_state,
                'seek_time': seek_time,
                'validation': validation
            })
            
            return validation
            
        except Exception as e:
            logger.error(f"视频跳转测试失败: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _find_video_element(self, platform_handler, video_element_info: Dict):
        """查找视频元素"""
        try:
            if platform_handler.platform == 'web':
                page = platform_handler.page
                selector = video_element_info.get('selector', 'video')
                return await page.query_selector(selector)
            else:
                driver = platform_handler.driver
                from appium.webdriver.common.appiumby import AppiumBy
                selector = video_element_info.get('selector', '//video')
                return driver.find_element(AppiumBy.XPATH, selector)
        except:
            return None
    
    async def _click_play_button(self, platform_handler, video_element) -> bool:
        """点击播放按钮"""
        try:
            if platform_handler.platform == 'web':
                # Web: 直接点击视频元素或播放按钮
                play_button = await platform_handler.page.query_selector('button[aria-label*="播放"], button[aria-label*="Play"], .play-button')
                if play_button:
                    await play_button.click()
                else:
                    await video_element.click()
                return True
            else:
                # 移动端: 查找播放按钮
                from appium.webdriver.common.appiumby import AppiumBy
                play_buttons = platform_handler.driver.find_elements(
                    AppiumBy.XPATH,
                    '//*[@text="播放"] | //*[@text="Play"] | //*[@content-desc*="播放"]'
                )
                if play_buttons:
                    play_buttons[0].click()
                    return True
                return False
        except:
            return False
    
    async def _click_pause_button(self, platform_handler, video_element) -> bool:
        """点击暂停按钮"""
        try:
            if platform_handler.platform == 'web':
                pause_button = await platform_handler.page.query_selector('button[aria-label*="暂停"], button[aria-label*="Pause"], .pause-button')
                if pause_button:
                    await pause_button.click()
                    return True
                return False
            else:
                from appium.webdriver.common.appiumby import AppiumBy
                pause_buttons = platform_handler.driver.find_elements(
                    AppiumBy.XPATH,
                    '//*[@text="暂停"] | //*[@text="Pause"] | //*[@content-desc*="暂停"]'
                )
                if pause_buttons:
                    pause_buttons[0].click()
                    return True
                return False
        except:
            return False
    
    async def _click_stop_button(self, platform_handler, video_element) -> bool:
        """点击停止按钮"""
        try:
            if platform_handler.platform == 'web':
                stop_button = await platform_handler.page.query_selector('button[aria-label*="停止"], button[aria-label*="Stop"], .stop-button')
                if stop_button:
                    await stop_button.click()
                    return True
                return False
            else:
                from appium.webdriver.common.appiumby import AppiumBy
                stop_buttons = platform_handler.driver.find_elements(
                    AppiumBy.XPATH,
                    '//*[@text="停止"] | //*[@text="Stop"] | //*[@content-desc*="停止"]'
                )
                if stop_buttons:
                    stop_buttons[0].click()
                    return True
                return False
        except:
            return False
    
    async def _perform_seek(self, platform_handler, video_element, seek_time: float) -> bool:
        """执行跳转操作"""
        try:
            if platform_handler.platform == 'web':
                # Web: 使用JavaScript设置currentTime
                await platform_handler.page.evaluate(
                    f"(video) => {{ video.currentTime = {seek_time}; }}",
                    video_element
                )
                return True
            else:
                # 移动端: 点击进度条
                from appium.webdriver.common.appiumby import AppiumBy
                progress_bar = platform_handler.driver.find_element(
                    AppiumBy.CLASS_NAME, 'android.widget.ProgressBar'
                )
                if progress_bar:
                    # 计算点击位置（简化处理）
                    size = progress_bar.size
                    click_x = int(size['width'] * (seek_time / 100))  # 假设总时长100秒
                    progress_bar.click()
                    return True
                return False
        except:
            return False
    
    async def _get_video_state(self, platform_handler, video_element) -> Dict[str, Any]:
        """获取视频状态"""
        state = {
            'is_playing': False,
            'is_paused': False,
            'current_time': 0,
            'duration': 0,
            'volume': 0,
            'is_muted': False
        }
        
        if platform_handler.platform == 'web':
            return await self._get_web_video_state(platform_handler.page, video_element)
        else:
            return await self._get_mobile_video_state(platform_handler.driver, video_element)
    
    async def _get_web_video_state(self, page, video_element) -> Dict[str, Any]:
        """获取Web视频状态"""
        try:
            # 通过JavaScript获取视频状态
            state = await page.evaluate("""
                (video) => {
                    if (!video) return null;
                    return {
                        is_playing: !video.paused,
                        is_paused: video.paused,
                        current_time: video.currentTime,
                        duration: video.duration,
                        volume: video.volume,
                        is_muted: video.muted,
                        ready_state: video.readyState,
                        network_state: video.networkState
                    };
                }
            """, video_element)
            
            return state if state else {}
            
        except Exception as e:
            logger.error(f"获取Web视频状态失败: {e}")
            return {}
    
    async def _get_mobile_video_state(self, driver, video_element) -> Dict[str, Any]:
        """获取移动端视频状态"""
        state = {}
        
        try:
            from appium.webdriver.common.appiumby import AppiumBy
            
            # 检查是否有播放控制界面
            play_buttons = driver.find_elements(
                AppiumBy.XPATH,
                '//*[@text="播放"] | //*[@text="Play"]'
            )
            pause_buttons = driver.find_elements(
                AppiumBy.XPATH,
                '//*[@text="暂停"] | //*[@text="Pause"]'
            )
            
            # 如果有暂停按钮可见，说明正在播放
            if any(btn.is_displayed() for btn in pause_buttons):
                state['is_playing'] = True
                state['is_paused'] = False
            elif any(btn.is_displayed() for btn in play_buttons):
                state['is_playing'] = False
                state['is_paused'] = True
            
            # 尝试获取进度信息
            progress_bars = driver.find_elements(
                AppiumBy.CLASS_NAME, 'android.widget.ProgressBar'
            )
            if progress_bars:
                state['has_progress'] = True
            
            return state
            
        except Exception as e:
            logger.error(f"获取移动端视频状态失败: {e}")
            return {}
    
    async def _validate_play_state(self, before_state: Dict, after_state: Dict) -> Dict[str, Any]:
        """验证播放状态"""
        # 播放前应该是暂停或停止状态
        # 播放后应该是播放状态
        was_paused_or_stopped = before_state.get('is_paused', True) or before_state.get('current_time', 0) == 0
        now_playing = after_state.get('is_playing', False)
        
        # 时间应该前进
        time_progressed = after_state.get('current_time', 0) > before_state.get('current_time', 0)
        
        success = was_paused_or_stopped and now_playing and time_progressed
        
        return {
            'success': success,
            'confidence': 0.9 if success else 0.2,
            'details': {
                'was_paused_or_stopped': was_paused_or_stopped,
                'now_playing': now_playing,
                'time_progressed': time_progressed,
                'time_before': before_state.get('current_time', 0),
                'time_after': after_state.get('current_time', 0)
            }
        }
    
    async def _validate_pause_state(self, before_state: Dict, after_state: Dict) -> Dict[str, Any]:
        """验证暂停状态"""
        # 暂停前应该是播放状态
        # 暂停后应该是暂停状态
        was_playing = before_state.get('is_playing', False)
        now_paused = after_state.get('is_paused', False)
        
        # 时间应该基本不变（可能有微小变化）
        time_almost_same = abs(after_state.get('current_time', 0) - before_state.get('current_time', 0)) < 1.0
        
        success = was_playing and now_paused and time_almost_same
        
        return {
            'success': success,
            'confidence': 0.9 if success else 0.2,
            'details': {
                'was_playing': was_playing,
                'now_paused': now_paused,
                'time_almost_same': time_almost_same,
                'time_before': before_state.get('current_time', 0),
                'time_after': after_state.get('current_time', 0)
            }
        }
    
    async def _validate_stop_state(self, before_state: Dict, after_state: Dict) -> Dict[str, Any]:
        """验证停止状态"""
        # 停止后时间应该回到0或接近0
        time_reset = after_state.get('current_time', 0) < 1.0
        is_paused = after_state.get('is_paused', False)
        
        success = time_reset and is_paused
        
        return {
            'success': success,
            'confidence': 0.9 if success else 0.2,
            'details': {
                'time_reset': time_reset,
                'is_paused': is_paused,
                'time_before': before_state.get('current_time', 0),
                'time_after': after_state.get('current_time', 0)
            }
        }
    
    async def _validate_seek_state(
        self,
        before_state: Dict,
        after_state: Dict,
        seek_time: float
    ) -> Dict[str, Any]:
        """验证跳转状态"""
        # 跳转后时间应该接近目标时间
        current_time = after_state.get('current_time', 0)
        time_diff = abs(current_time - seek_time)
        time_close = time_diff < 2.0  # 允许2秒误差
        
        success = time_close
        
        return {
            'success': success,
            'confidence': 0.9 if success else 0.2,
            'details': {
                'time_close': time_close,
                'target_time': seek_time,
                'actual_time': current_time,
                'time_diff': time_diff
            }
        }
    
    async def _generate_video_test_report(self, test_results: Dict) -> str:
        """生成测试报告"""
        report_lines = ["视频播放测试报告", "=" * 50]
        
        for operation, result in test_results.items():
            status = "✅ 通过" if result.get('success') else "❌ 失败"
            report_lines.append(f"{operation.upper()}: {status}")
            if not result.get('success'):
                report_lines.append(f"  错误: {result.get('error', '未知错误')}")
        
        return "\n".join(report_lines)


# 创建全局实例
video_player_tester = VideoPlayerTester()



