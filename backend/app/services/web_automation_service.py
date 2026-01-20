"""
Web UI自动化服务
使用 Playwright + MidScene 实现自动遍历和操作
"""
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path
from loguru import logger

from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from app.services.midscene_service import midscene_service
from app.utils.minio_client import minio_client
from app.core.config import settings
from app.models.screenshot import Screenshot
from app.models.project import PlatformEnum


class WebAutomationService:
    """Web自动化服务"""
    
    def __init__(self):
        self.midscene_service = midscene_service
        self.minio_client = minio_client
    
    async def traverse_and_test(
        self,
        url: str,
        login_username: Optional[str] = None,
        login_password: Optional[str] = None,
        max_pages: int = 10,
        task_id: Optional[int] = None,
        project_id: Optional[int] = None,
        screenshot_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        自动遍历页面并进行操作
        
        Args:
            url: 目标URL
            login_username: 登录用户名
            login_password: 登录密码
            max_pages: 最大遍历页面数
            task_id: 任务ID
            project_id: 项目ID
            screenshot_callback: 截图回调函数
            
        Returns:
            遍历结果
        """
        visited_urls = set()
        screenshots = []
        actions = []
        
        async with async_playwright() as p:
            # 启动浏览器
            browser = await p.chromium.launch(headless=False, slow_mo=100)
            context = await browser.new_context(
                viewport={"width": 1920, "height": 1080},
                locale="zh-CN"
            )
            page = await context.new_page()
            
            try:
                # 创建Midscene Agent
                agent = midscene_service.create_agent_for_playwright_page(
                    page=page,
                    context=context,
                    browser=browser
                )
                
                # 访问初始URL
                logger.info(f"Navigating to: {url}")
                await page.goto(url, wait_until="networkidle")
                visited_urls.add(url)
                
                # 登录（如果需要）
                if login_username and login_password:
                    logger.info("Attempting to login...")
                    try:
                        # 使用Midscene进行智能登录
                        await agent.ai_action(
                            f"登录系统，用户名是 {login_username}，密码是 {login_password}"
                        )
                        actions.append({
                            "type": "login",
                            "description": f"Login as {login_username}",
                            "timestamp": datetime.utcnow().isoformat()
                        })
                        await asyncio.sleep(2)  # 等待登录完成
                    except Exception as e:
                        logger.warning(f"Login failed: {e}")
                
                # 截图
                screenshot_data = await self._take_screenshot(page, url, task_id, project_id)
                if screenshot_data:
                    screenshots.append(screenshot_data)
                    if screenshot_callback:
                        await screenshot_callback(screenshot_data)
                
                # 遍历页面
                page_count = 1
                while page_count < max_pages:
                    try:
                        # 使用Midscene发现可点击的元素
                        logger.info(f"Discovering clickable elements on page {page_count}...")
                        
                        # 获取当前页面的链接和按钮
                        links = await page.query_selector_all("a[href], button, [role='button']")
                        
                        if not links:
                            logger.info("No more clickable elements found")
                            break
                        
                        # 随机选择一个未访问的链接
                        unvisited_links = []
                        for link in links[:20]:  # 限制检查数量
                            try:
                                href = await link.get_attribute("href")
                                if href and not href.startswith("#") and href not in visited_urls:
                                    unvisited_links.append(link)
                            except:
                                continue
                        
                        if not unvisited_links:
                            logger.info("No unvisited links found")
                            break
                        
                        # 选择第一个未访问的链接
                        link_to_click = unvisited_links[0]
                        link_text = await link_to_click.inner_text() or "Unknown"
                        href = await link_to_click.get_attribute("href")
                        
                        # 使用Midscene点击
                        logger.info(f"Clicking on: {link_text} ({href})")
                        try:
                            await agent.ai_action(f"点击 '{link_text}' 链接或按钮")
                            actions.append({
                                "type": "click",
                                "description": f"Click on {link_text}",
                                "url": href,
                                "timestamp": datetime.utcnow().isoformat()
                            })
                            
                            # 等待页面加载
                            await page.wait_for_load_state("networkidle", timeout=10000)
                            await asyncio.sleep(1)
                            
                            # 获取当前URL
                            current_url = page.url
                            if current_url not in visited_urls:
                                visited_urls.add(current_url)
                                
                                # 截图
                                screenshot_data = await self._take_screenshot(
                                    page, current_url, task_id, project_id
                                )
                                if screenshot_data:
                                    screenshots.append(screenshot_data)
                                    if screenshot_callback:
                                        await screenshot_callback(screenshot_data)
                                
                                page_count += 1
                        except Exception as e:
                            logger.warning(f"Failed to click link: {e}")
                            continue
                    
                    except Exception as e:
                        logger.error(f"Error during page traversal: {e}")
                        break
                
                return {
                    "success": True,
                    "visited_urls": list(visited_urls),
                    "screenshots_count": len(screenshots),
                    "actions_count": len(actions),
                    "screenshots": screenshots,
                    "actions": actions
                }
            
            finally:
                await browser.close()
    
    async def _take_screenshot(
        self,
        page: Page,
        url: str,
        task_id: Optional[int],
        project_id: Optional[int]
    ) -> Optional[Dict[str, Any]]:
        """截图并上传到MinIO"""
        try:
            # 获取页面标题
            page_title = await page.title()
            
            # 截图
            screenshot_bytes = await page.screenshot(full_page=True)
            
            # 生成文件名
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"web_{timestamp}.png"
            object_name = f"screenshots/web/{datetime.utcnow().strftime('%Y/%m/%d')}/{filename}"
            
            # 上传到MinIO
            minio_path = self.minio_client.upload_file(
                file_data=screenshot_bytes,
                object_name=object_name,
                content_type="image/png"
            )
            
            # 保存本地路径（用于后续处理）
            local_path = Path(settings.LOCAL_SCREENSHOT_DIR) / filename
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(screenshot_bytes)
            
            return {
                "file_path": str(local_path),
                "minio_path": minio_path,
                "page_title": page_title,
                "page_url": url,
                "platform": PlatformEnum.WEB.value,
                "task_id": task_id,
                "project_id": project_id,
                "created_at": datetime.utcnow()
            }
        
        except Exception as e:
            logger.error(f"Error taking screenshot: {e}")
            return None


# 创建全局实例
web_automation_service = WebAutomationService()

























