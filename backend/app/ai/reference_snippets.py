"""
Lightweight reference snippets for MidScene script generation.
These are trimmed, runnable examples used in prompt construction to reduce token size
while preserving structure, teardown, and config fallbacks.
"""

WEB_REFERENCE_SNIPPET = '''import asyncio
import pytest
import allure
from midscene import Agent
from midscene.web import PlaywrightWebPage

try:
    from web_config import ADMIN_CONFIG, BROWSER_CONFIG
except ImportError:
    ADMIN_CONFIG = {
        "base_url": "https://admin.example.com",
        "login_url": "/login",
        "dashboard_url": "/dashboard",
        "username": "admin",
        "password": "password",
    }
    BROWSER_CONFIG = {"headless": False, "viewport": {"width": 1920, "height": 1080}}


@pytest.fixture
async def web_agent():
    """Create agent + page with teardown"""
    page = await PlaywrightWebPage.create(
        headless=BROWSER_CONFIG.get("headless", False),
        viewport_size=(
            BROWSER_CONFIG.get("viewport", {}).get("width", 1920),
            BROWSER_CONFIG.get("viewport", {}).get("height", 1080),
        ),
    )
    agent = Agent(page)
    yield agent, page
    await page.close()


class TestAdminSmoke:
    @pytest.mark.asyncio
    @allure.story("登录并进入仪表板")
    async def test_login_and_dashboard(self, web_agent):
        agent, page = web_agent
        await page.navigate_to(f"{ADMIN_CONFIG['base_url']}{ADMIN_CONFIG.get('login_url', '/login')}")
        await agent.ai_action(f"输入用户名 {ADMIN_CONFIG['username']}")
        await agent.ai_action(f"输入密码 {ADMIN_CONFIG['password']}")
        await agent.ai_action("点击登录按钮")
        await agent.ai_assert("仪表板")
'''

ANDROID_REFERENCE_SNIPPET = '''import asyncio
import pytest
import allure
from midscene.android import AndroidAgent


@pytest.fixture
async def android_agent():
    agent = await AndroidAgent.create()
    yield agent
    try:
        await agent.destroy()
    except Exception:
        pass


class TestAndroidSmoke:
    @pytest.mark.asyncio
    @allure.story("首页验证")
    async def test_open_home(self, android_agent):
        await android_agent.launch_app("com.example.app")
        await android_agent.ai_action("点击首页按钮")
        await android_agent.ai_assert("首页")
'''

IOS_REFERENCE_SNIPPET = '''import asyncio
import pytest
import allure
from midscene.ios import IOSAgent

try:
    from ios_config import IOS_PERMISSIONS
except ImportError:
    IOS_PERMISSIONS = {
        "notifications": {"chinese": ["通知"], "english": ["Notifications"], "action": "不允许"},
        "location": {"chinese": ["位置"], "english": ["Location"], "action": "使用App期间允许"},
    }


class IOSMyPageTest:
    def __init__(self):
        self.agent = None

    async def initialize(self):
        self.agent = await IOSAgent.create()
        return self.agent

    async def handle_ios_permission_popups(self):
        for cfg in IOS_PERMISSIONS.values():
            for word in cfg.get("chinese", []) + cfg.get("english", []):
                try:
                    await self.agent.ai_assert(word)
                    await self.agent.ai_action(f"点击{cfg.get('action', '不允许')}")
                    await asyncio.sleep(0.5)
                except Exception:
                    continue


@pytest.fixture
async def ios_agent():
    test = IOSMyPageTest()
    await test.initialize()
    await test.handle_ios_permission_popups()
    yield test
    try:
        await test.agent.destroy()
    except Exception:
        pass


class TestIOSSmoke:
    @pytest.mark.asyncio
    @allure.story("未登录提示")
    async def test_unlogged_banner(self, ios_agent):
        await ios_agent.agent.ai_assert("登录KS Fit，体验更多功能")
'''

WEB_HELPERS_SNIPPET = 'from app.ai.script_helpers import web_handle_popups, web_operate_table'

ANDROID_HELPERS_SNIPPET = 'from app.ai.script_helpers import android_recover_from_errors, android_smart_swipe, wait_for_stable'

IOS_HELPERS_SNIPPET = 'from app.ai.script_helpers import ios_handle_permissions, ios_swipe'


COMMON_HELPERS_SNIPPET = '''# 通用辅助函数（可直接复制进生成脚本）

async def handle_popups(agent, keywords):
    """遍历关键词尝试点击相关按钮"""
    for word in keywords:
        try:
            await agent.ai_action(f"点击{word}")
            await asyncio.sleep(0.5)
            return True
        except Exception:
            continue
    return False


async def wait_for_stable(agent, seconds: int = 5):
    """简单稳定等待，避免多次重复 assert 代码"""
    for _ in range(seconds):
        try:
            await agent.ai_assert("加载完成")
            break
        except Exception:
            await asyncio.sleep(1)


async def list_navigation(agent):
    """列表/表格常用操作：刷新、滑动、加载更多"""
    steps = [
        "从上往下滑动",  # 下拉刷新
        "从下往上滑动",  # 上拉加载
        "从右往左滑动",  # 左滑
        "从左往右滑动",  # 右滑
    ]
    for step in steps:
        try:
            await agent.ai_action(step)
            await asyncio.sleep(1)
        except Exception:
            continue
'''
