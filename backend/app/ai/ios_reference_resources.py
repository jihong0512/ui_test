"""
Reference resources for advanced iOS MidScene script generation.
"""

IOS_REFERENCE_SCRIPT = '''"""
iOS我的页面功能自动化测试
基于MidScene + pytest + Allure
支持权限弹窗处理和完整功能测试
"""

import asyncio
import pytest
import allure
import random
from typing import List, Dict, Optional

from midscene import Agent  # 兼容已有导入风格
from midscene.ios import IOSAgent

# 尝试引入外部配置，生成的脚本可直接落地运行；若缺失则使用默认值
try:
    from ios_config import IOS_PERMISSIONS, IOS_SELECTORS, IOS_GESTURES
except ImportError:
    IOS_PERMISSIONS = {
        "notifications": {"chinese": ["通知"], "english": ["Notifications"], "action": "不允许"},
        "location": {"chinese": ["位置"], "english": ["Location"], "action": "使用App期间允许"},
        "health": {"chinese": ["健康"], "english": ["Health"], "action": "全部允许"},
        "camera": {"chinese": ["相机"], "english": ["Camera"], "action": "不允许"},
        "photos": {"chinese": ["照片"], "english": ["Photos"], "action": "不允许"},
        "motion": {"chinese": ["运动与健身"], "english": ["Motion & Fitness"], "action": "允许"},
    }
    IOS_SELECTORS = {
        "navigation_bar": "XCUIElementTypeNavigationBar",
        "tab_bar": "XCUIElementTypeTabBar",
        "button": "XCUIElementTypeButton",
        "static_text": "XCUIElementTypeStaticText",
    }
    IOS_GESTURES = {
        "tap": "tap",
        "double_tap": "doubleTap",
        "long_press": "press",
        "swipe_up": "swipeUp",
        "swipe_down": "swipeDown",
        "swipe_left": "swipeLeft",
        "swipe_right": "swipeRight",
    }

pytestmark = pytest.mark.asyncio


class IOSMyPageTest:
    """iOS我的页面测试类"""
    
    def __init__(self):
        self.agent = None
        self.current_page = "首页"
    
    async def initialize(self):
        """初始化iOS测试环境"""
        print("🚀 初始化iOS测试环境...")
        self.agent = await IOSAgent.create()
        return self.agent
    
    async def ensure_home_page(self):
        """确保当前在首页"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                await self.agent.ai_assert("当前在应用首页")
                self.current_page = "首页"
                print("✅ 确认在首页")
                return True
            except Exception as e:
                print(f"🔄 尝试返回首页 ({attempt + 1}/{max_retries}): {e}")
                await self.handle_ios_permission_popups()
                await self.agent.back()
                await asyncio.sleep(2)
        
        raise Exception("无法返回首页")
    
    async def handle_ios_permission_popups(self):
        """处理iOS权限弹窗"""
        permission_handlers = [
            self._handle_notification_permission,
            self._handle_location_permission,
            self._handle_healthkit_permission,
            self._handle_camera_permission,
            self._handle_photos_permission,
            self._handle_motion_permission
        ]
        
        for handler in permission_handlers:
            try:
                if await handler():
                    print(f"✅ 已处理iOS权限: {handler.__name__}")
                    await asyncio.sleep(1)
            except Exception as e:
                print(f"⚠️ 处理权限时出错: {e}")
    
    async def _handle_notification_permission(self) -> bool:
        """处理通知权限"""
        try:
            await self.agent.ai_assert("通知")
            await self.agent.ai_action("点击不允许")
            return True
        except:
            try:
                await self.agent.ai_assert("Notification")
                await self.agent.ai_action("点击Don't Allow")
                return True
            except:
                return False
    
    async def _handle_location_permission(self) -> bool:
        """处理位置权限"""
        try:
            await self.agent.ai_assert("位置")
            await self.agent.ai_action("点击使用App期间允许")
            return True
        except:
            try:
                await self.agent.ai_assert("Location")
                await self.agent.ai_action("点击While Using the App")
                return True
            except:
                return False
    
    async def _handle_healthkit_permission(self) -> bool:
        """处理HealthKit健康数据权限"""
        try:
            await self.agent.ai_assert("健康")
            await self.agent.ai_action("点击全部允许")
            return True
        except:
            try:
                await self.agent.ai_assert("Health")
                await self.agent.ai_action("点击Allow All")
                return True
            except:
                return False
    
    async def _handle_camera_permission(self) -> bool:
        """处理相机权限"""
        try:
            await self.agent.ai_assert("相机")
            await self.agent.ai_action("点击不允许")
            return True
        except:
            try:
                await self.agent.ai_assert("Camera")
                await self.agent.ai_action("点击Don't Allow")
                return True
            except:
                return False
    
    async def _handle_photos_permission(self) -> bool:
        """处理相册权限"""
        try:
            await self.agent.ai_assert("照片")
            await self.agent.ai_action("点击不允许")
            return True
        except:
            try:
                await self.agent.ai_assert("Photos")
                await self.agent.ai_action("点击Don't Allow")
                return True
            except:
                return False
    
    async def _handle_motion_permission(self) -> bool:
        """处理运动与健身权限"""
        try:
            await self.agent.ai_assert("运动与健身")
            await self.agent.ai_action("点击允许")
            return True
        except:
            try:
                await self.agent.ai_assert("Motion & Fitness")
                await self.agent.ai_action("点击Allow")
                return True
            except:
                return False
    
    async def handle_emergency_situation(self):
        """处理突发情况"""
        emergency_handlers = [
            self._handle_ios_alert,
            self._handle_network_error,
            self._handle_loading_timeout
        ]
        
        for handler in emergency_handlers:
            try:
                if await handler():
                    print(f"✅ 已处理: {handler.__name__}")
                    await asyncio.sleep(1)
            except Exception as e:
                print(f"⚠️ 处理 {handler.__name__} 时出错: {e}")
    
    async def _handle_ios_alert(self) -> bool:
        """处理iOS警告弹窗"""
        try:
            alert_buttons = ["确定", "取消", "好", "是", "否", "OK", "Cancel", "Yes", "No"]
            for button in alert_buttons:
                try:
                    await self.agent.ai_action(f"点击{button}")
                    return True
                except:
                    continue
        except:
            pass
        return False
    
    async def _handle_network_error(self) -> bool:
        """处理网络错误"""
        try:
            await self.agent.ai_assert("网络连接异常")
            await self.agent.ai_action("点击重试")
            return True
        except:
            return False
    
    async def _handle_loading_timeout(self) -> bool:
        """处理加载超时"""
        try:
            await self.agent.ai_assert("正在加载")
            for _ in range(10):
                try:
                    await self.agent.ai_assert("加载完成")
                    break
                except:
                    await asyncio.sleep(1)
            return True
        except:
            return False
    
    async def wait_for_loading(self, timeout: int = 10):
        """等待加载完成"""
        for _ in range(timeout):
            try:
                await self.agent.ai_assert("加载完成")
                break
            except:
                try:
                    await self.agent.ai_assert("正在加载")
                    await asyncio.sleep(1)
                except:
                    break
    
    async def perform_ios_swipe_gestures(self, context: str = ""):
        """执行iOS滑动操作"""
        swipe_gestures = [
            ("下拉刷新", "从上往下滑动"),
            ("上拉加载", "从下往上滑动"),
            ("左滑", "从右往左滑动"),
            ("右滑", "从左往右滑动"),
        ]
        
        for gesture_name, gesture_action in swipe_gestures:
            try:
                print(f"🔄 执行{gesture_name} {context}")
                await self.agent.ai_action(gesture_action)
                await asyncio.sleep(2)
                await self.handle_ios_permission_popups()
                await self.wait_for_loading()
            except Exception as e:
                print(f"⚠️ {gesture_name}失败: {e}")


class TestIOSMyPage:
    """iOS我的页面测试套件"""
    
    @pytest.fixture(scope="function")
    async def setup(self):
        """测试设置和清理"""
        test_instance = IOSMyPageTest()
        await test_instance.initialize()
        
        # 处理初始权限弹窗
        await test_instance.handle_ios_permission_popups()
        
        # 确保从首页开始
        await test_instance.ensure_home_page()
        
        yield test_instance
        
        # 测试结束后返回首页并销毁资源
        await test_instance.ensure_home_page()
        try:
            await test_instance.agent.destroy()
        except Exception:
            pass
        print("✅ 测试完成，返回首页并清理资源")
    
    @allure.feature("iOS我的页面")
    @allure.story("未登录状态测试")
    async def test_ios_unlogged_state(self, setup):
        """测试iOS未登录状态"""
        print("\\n📋 测试: iOS未登录状态")
        
        with allure.step("处理权限弹窗"):
            await setup.handle_ios_permission_popups()
        
        with allure.step("验证未登录页面"):
            await setup.agent.ai_assert("登录KS Fit，体验更多功能")
            await setup.agent.ai_assert("已阅读并同意用户协议和隐私政策")
            await setup.agent.ai_assert("运动数据")
            await setup.agent.ai_assert("健康数据")
            await setup.agent.ai_assert("我的设备")
            await setup.agent.ai_assert("家庭管理")
            await setup.agent.ai_assert("我的计划")
        
        with allure.step("验证登录提示"):
            await setup.agent.ai_assert("未登录账号时运动记录无法保存")
            await setup.agent.ai_assert("立即登录")
            await setup.agent.ai_assert("暂不登录")
        
        with allure.step("执行滑动操作"):
            await setup.perform_ios_swipe_gestures("未登录页面")
        
        with allure.step("返回首页"):
            await setup.ensure_home_page()
    
    @allure.feature("iOS我的页面")
    @allure.story("已登录首页测试")
    async def test_ios_logged_homepage(self, setup):
        """测试iOS已登录首页"""
        print("\\n📋 测试: iOS已登录首页")
        
        with allure.step("导航到我的页面"):
            await setup.agent.ai_action("点击我")
            await setup.agent.ai_assert("Penny Li")
            await setup.agent.ai_assert("30087")
        
        with allure.step("验证主要功能入口"):
            await setup.agent.ai_assert("我的计划")
            await setup.agent.ai_assert("我的收藏")
            await setup.agent.ai_assert("排行榜")
            await setup.agent.ai_assert("产品百科")
        
        with allure.step("验证运动数据"):
            await setup.agent.ai_assert("运动数据")
            await setup.agent.ai_assert("时长：1806分钟")
            await setup.agent.ai_assert("距离：209公里")
            await setup.agent.ai_assert("消耗：1120千卡")
        
        with allure.step("验证健康数据"):
            await setup.agent.ai_assert("健康数据")
            await setup.agent.ai_assert("60.5kg")
            await setup.agent.ai_assert("+2kg")
        
        with allure.step("验证设备管理"):
            await setup.agent.ai_assert("我的设备")
            await setup.agent.ai_assert("教你玩转 KS手环")
        
        with allure.step("验证家庭管理"):
            await setup.agent.ai_assert("家庭管理")
        
        with allure.step("执行滑动操作"):
            await setup.perform_ios_swipe_gestures("我的首页")
        
        with allure.step("返回首页"):
            await setup.ensure_home_page()
    
    @allure.feature("iOS我的页面")
    @allure.story("运动数据页面测试")
    async def test_ios_sports_data(self, setup):
        """测试iOS运动数据页面"""
        print("\\n📋 测试: iOS运动数据页面")
        
        with allure.step("进入运动数据页面"):
            await setup.agent.ai_action("点击运动数据")
            await setup.agent.ai_assert("运动数据")
        
        with allure.step("验证累计运动数据"):
            await setup.agent.ai_assert("累计运动")
            await setup.agent.ai_assert("68.2分钟")
            await setup.agent.ai_assert("总距离")
            await setup.agent.ai_assert("总消耗")
            await setup.agent.ai_assert("运动次数")
        
        with allure.step("验证具体运动项目"):
            await setup.agent.ai_assert("跑步机")
            await setup.agent.ai_assert("趣味跳绳")
            await setup.agent.ai_assert("12.6公里")
            await setup.agent.ai_assert("8200个")
        
        with allure.step("验证今日运动数据"):
            await setup.agent.ai_assert("今日运动")
            await setup.agent.ai_assert("时长(分钟)")
            await setup.agent.ai_assert("里程(公里)")
            await setup.agent.ai_assert("步数(步)")
        
        with allure.step("验证运动记录"):
            await setup.agent.ai_assert("运动记录")
            await setup.agent.ai_assert("跑步3.26公里")
            await setup.agent.ai_assert("骑行1.8公里")
            await setup.arbitrary_scroll_assert("划船9.01公里")
        
        with allure.step("执行滑动操作"):
            await setup.perform_ios_swipe_gestures("运动数据页面")
        
        with allure.step("返回我的页面"):
            await setup.agent.back()
            await setup.agent.ai_assert("Penny Li")
    
    @allure.feature("iOS我的页面")
    @allure.story("账号与安全测试")
    async def test_ios_account_security(self, setup):
        """测试iOS账号与安全页面"""
        print("\\n📋 测试: iOS账号与安全页面")
        
        with allure.step("进入账号与安全"):
            await setup.agent.ai_action("点击账号与安全")
            await setup.agent.ai_assert("账号与安全")
        
        with allure.step("验证账号信息"):
            await setup.agent.ai_assert("188****9999")
            await setup.agent.ai_assert("修改密码")
            await setup.agent.ai_assert("更换手机号")
            await setup.agent.ai_assert("第三方账号绑定")
        
        with allure.step("验证第三方绑定"):
            await setup.agent.ai_assert("微信")
            await setup.agent.ai_assert("Apple ID")
            await setup.agent.ai_assert("注销账号")
        
        with allure.step("执行滑动操作"):
            await setup.perform_ios_swipe_gestures("账号与安全页面")
        
        with allure.step("返回我的页面"):
            await setup.agent.back()
            await setup.agent.ai_assert("Penny Li")
    
    @allure.feature("iOS我的页面")
    @allure.story("隐私管理测试")
    async def test_ios_privacy_management(self, setup):
        """测试iOS隐私管理页面"""
        print("\\n📋 测试: iOS隐私管理页面")
        
        with allure.step("进入隐私管理"):
            await setup.agent.ai_action("点击隐私管理")
            await setup.agent.ai_assert("隐私管理")
        
        with allure.step("验证隐私设置"):
            await setup.agent.ai_assert("第三方信息共享清单")
            await setup.agent.ai_assert("撤回隐私政策授权")
            await setup.agent.ai_assert("个性化推荐")
        
        with allure.step("验证推荐说明"):
            await setup.agent.ai_assert("推荐适合你的课程、计划等")
            await setup.agent.ai_assert("关闭后将无法收到推荐内容")
        
        with allure.step("执行滑动操作"):
            await setup.perform_ios_swipe_gestures("隐私管理页面")
        
        with allure.step("返回我的页面"):
            await setup.agent.back()
            await setup.agent.ai_assert("Penny Li")
    
    @allure.feature("iOS家庭活动")
    @allure.story("创建家庭活动测试")
    async def test_ios_family_activity_creation(self, setup):
        """测试iOS创建家庭活动流程"""
        print("\\n📋 测试: iOS创建家庭活动")
        
        with allure.step("进入家庭管理"):
            await setup.agent.ai_action("点击家庭管理")
            await setup.handle_ios_permission_popups()
        
        with allure.step("创建家庭活动"):
            await setup.agent.ai_action("点击创建活动")
            await setup.agent.ai_assert("选择活动项目")
        
        with allure.step("验证活动项目选择"):
            await setup.agent.ai_assert("跑步")
            await setup.agent.ai_assert("走步")
            await setup.agent.ai_assert("骑行")
            await setup.agent.ai_assert("划船")
        
        with allure.step("选择活动项目"):
            await setup.agent.ai_action("点击跑步")
            await setup.agent.ai_assert("每日达标-排名挑战")
        
        with allure.step("验证活动规则"):
            await setup.agent.ai_assert("活动规则")
            await setup.agent.ai_assert("每天完成一定量的运动")
            await setup.agent.ai_assert("按照达标率排名")
            await setup.agent.ai_assert("达标值")
            await setup.agent.ai_assert("每天10公里")
            await setup.agent.ai_assert("淘汰规则")
            await setup.agent.ai_assert("不设置")
        
        with allure.step("设置活动时间"):
            await setup.agent.ai_action("点击活动时间")
            await setup.agent.ai_assert("活动开始时间")
            await setup.agent.ai_assert("2023")
            await setup.agent.ai_assert("2024")
            await setup.agent.ai_assert("2025")
            await setup.agent.ai_assert("2026")
        
        with allure.step("选择日期并确认"):
            await setup.agent.ai_action("点击2025")
            await setup.agent.ai_action("点击9")
            await setup.agent.ai_action("点击26")
            await setup.agent.ai_action("点击确定")
        
        with allure.step("验证家庭成员选择"):
            await setup.agent.ai_assert("辛普森一家")
            await setup.agent.ai_assert("设备2个·成员3人")
            await setup.agent.ai_assert("小金")
            await setup.agent.ai_assert("小史")
            await setup.agent.ai_assert("小斯")
            await setup.agent.ai_assert("添加")
        
        with allure.step("设置活动参数"):
            await setup.agent.ai_action("点击里程")
            await setup.agent.ai_action("点击小金")
            await setup.agent.ai_action("点击确定")
        
        with allure.step("处理权限弹窗"):
            await setup.handle_ios_permission_popups()
        
        with allure.step("返回首页"):
            await setup.ensure_home_page()
    
    @allure.feature("iOS综合测试")
    @allure.story("完整导航流程测试")
    async def test_ios_complete_navigation(self, setup):
        """测试iOS完整导航流程"""
        print("\\n📋 测试: iOS完整导航流程")
        
        navigation_paths = [
            ("我的计划", "我的计划"),
            ("我的收藏", "我的收藏"),
            ("排行榜", "排行榜"),
            ("产品百科", "产品百科"),
            ("运动数据", "运动数据"),
            ("家庭管理", "家庭管理")
        ]
        
        for button_name, expected_page in navigation_paths:
            with allure.step(f"测试导航到{expected_page}"):
                try:
                    await setup.agent.ai_action(f"点击{button_name}")
                    await setup.handle_ios_permission_popups()
                    await setup.wait_for_loading()
                    
                    # 验证页面加载
                    await setup.agent.ai_assert(expected_page)
                    
                    # 执行页面操作
                    await setup.perform_ios_swipe_gestures(f"{expected_page}页面")
                    
                    # 返回我的页面
                    await setup.agent.back()
                    await setup.agent.ai_assert("Penny Li")
                    
                except Exception as e:
                    allure.attach(f"导航到{expected_page}失败: {str(e)}", "导航错误")
                    await setup.ensure_home_page()
        
        with allure.step("最终验证"):
            await setup.agent.ai_assert("Penny Li")
            await setup.agent.ai_assert("我的计划")
            await setup.agent.ai_assert("运动数据")
    
    async def arbitrary_scroll_assert(self, text: str, max_scrolls: int = 5):
        """任意滑动直到找到文本"""
        for _ in range(max_scrolls):
            try:
                await self.agent.ai_assert(text)
                return True
            except:
                await self.agent.ai_action("从下往上滑动")
                await asyncio.sleep(1)
        raise Exception(f"未找到文本: {text}")


@pytest.fixture(scope="session")
def event_loop():
    """为pytest-asyncio创建事件循环"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.mark.asyncio
async def test_run_all_ios_tests():
    """运行所有iOS测试"""
    print("🎯 开始iOS我的页面功能自动化测试")
    print("=" * 50)
    
    test_instance = IOSMyPageTest()
    await test_instance.initialize()
    await test_instance.handle_ios_permission_popups()
    await test_instance.ensure_home_page()
    
    try:
        test_suite = TestIOSMyPage()
        
        await test_suite.test_ios_unlogged_state(test_instance)
        await asyncio.sleep(2)
        
        await test_suite.test_ios_logged_homepage(test_instance)
        await asyncio.sleep(2)
        
        await test_suite.test_ios_sports_data(test_instance)
        await asyncio.sleep(2)
        
        await test_suite.test_ios_account_security(test_instance)
        await asyncio.sleep(2)
        
        await test_suite.test_ios_privacy_management(test_instance)
        await asyncio.sleep(2)
        
        await test_suite.test_ios_family_activity_creation(test_instance)
        await asyncio.sleep(2)
        
        await test_suite.test_ios_complete_navigation(test_instance)
        
        print("\\n✅ 所有iOS测试完成!")
        
    except Exception as e:
        print(f"❌ iOS测试执行失败: {e}")
        raise
    
    finally:
        await test_instance.ensure_home_page()
        try:
            await test_instance.agent.destroy()
        except Exception:
            pass


async def main():
    """主函数"""
    await test_run_all_ios_tests()


if __name__ == "__main__":
    asyncio.run(main())
'''

IOS_CONFIG_TEMPLATE = '''"""
iOS专属配置
"""

# iOS权限处理配置
IOS_PERMISSIONS = {
    "notifications": {
        "chinese": ["通知", "允许通知"],
        "english": ["Notifications", "Allow Notifications"],
        "action": "不允许"
    },
    "location": {
        "chinese": ["位置", "定位服务"],
        "english": ["Location", "Location Services"],
        "action": "使用App期间允许"
    },
    "health": {
        "chinese": ["健康", "健康数据"],
        "english": ["Health", "Health Data"],
        "action": "全部允许"
    },
    "camera": {
        "chinese": ["相机", "摄像头"],
        "english": ["Camera"],
        "action": "不允许"
    },
    "photos": {
        "chinese": ["照片", "相册"],
        "english": ["Photos"],
        "action": "不允许"
    },
    "motion": {
        "chinese": ["运动与健身", "健身跟踪"],
        "english": ["Motion & Fitness", "Fitness Tracking"],
        "action": "允许"
    }
}

# iOS特定元素选择器
IOS_SELECTORS = {
    "navigation_bar": "XCUIElementTypeNavigationBar",
    "tab_bar": "XCUIElementTypeTabBar",
    "button": "XCUIElementTypeButton",
    "static_text": "XCUIElementTypeStaticText",
    "text_field": "XCUIElementTypeTextField",
    "table": "XCUIElementTypeTable",
    "cell": "XCUIElementTypeCell"
}

# iOS手势配置
IOS_GESTURES = {
    "tap": "tap",
    "double_tap": "doubleTap",
    "long_press": "press",
    "swipe_up": "swipeUp",
    "swipe_down": "swipeDown",
    "swipe_left": "swipeLeft",
    "swipe_right": "swipeRight"
}
'''

IOS_REQUIREMENTS = '''midscene
pytest
pytest-asyncio
allure-pytest
'''

IOS_RUN_INSTRUCTIONS = '''# 安装依赖
pip install -r requirements_ios.txt

# 连接iOS设备（USB 且信任此电脑）

# 运行iOS测试
pytest ios_my_page_test.py -v --alluredir=ios-allure-results

# 生成报告
allure serve ios-allure-results
'''

IOS_FEATURE_HIGHLIGHTS = '''1. iOS专属权限处理
- ✅ 通知、位置、HealthKit、相机、相册、运动与健身权限
- ✅ 中英文文案双语识别

2. 完整页面覆盖
- ✅ 未登录 / 已登录首页 / 运动数据 / 账号与安全 / 隐私管理 / 家庭活动

3. 手势与滑动支持
- ✅ 下拉刷新、上拉加载、左右滑动、任意滑动查找文本

4. 智能断言与错误恢复
- ✅ 文案断言、页面状态校验、网络错误与超时恢复

5. 运行管控
- ✅ pytest fixture 生命周期
- ✅ pytest-asyncio 事件循环
- ✅ Allure 步骤化记录
'''
