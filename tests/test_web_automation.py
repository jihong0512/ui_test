"""
Web 自动化测试用例
"""
import pytest
import allure
from pages.base_page import BasePage

# 导入 Midscene（支持本地和标准导入）
try:
    # 尝试从项目内的 midscene 导入
    import sys
    import os
    backend_path = os.path.join(os.path.dirname(__file__), '..', 'backend')
    backend_path = os.path.abspath(backend_path)
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)
    from app.midscene.web import PlaywrightWebPage
except ImportError:
    try:
        # 尝试从标准 midscene 包导入
        from midscene.web import PlaywrightWebPage
    except ImportError:
        PlaywrightWebPage = None


@allure.epic("Web 自动化测试")
@allure.feature("Midscene AI 自动化")
class TestWebAutomation:
    """Web 自动化测试用例"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, playwright_page):
        """测试前置条件"""
        if not playwright_page:
            pytest.skip("PlaywrightWebPage is not available.")
        
        self.page = playwright_page
        self.base_page = BasePage(playwright_page)
        yield
        # 清理操作在 conftest.py 的 playwright_page fixture 中处理
    
    @allure.story("用户登录流程")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.web
    @pytest.mark.smoke
    async def test_user_login_flow(self):
        """测试用户登录完整流程"""
        with allure.step("导航到登录页面"):
            await self.page.navigate_to("https://example.com")
            await self.base_page.take_screenshot("login_page_loaded")
        
        with allure.step("执行登录操作"):
            await self.base_page.ai_click("点击登录按钮")
            await self.base_page.ai_input("在用户名输入框输入 'testuser@example.com'")
            await self.base_page.ai_input("在密码输入框输入 'password123'")
            await self.base_page.ai_click("点击提交按钮")
        
        with allure.step("验证登录成功"):
            await self.base_page.ai_assert("页面显示欢迎信息或用户仪表板")
            
            # 提取用户信息验证
            user_info = await self.base_page.ai_extract_data({
                "username": "用户名",
                "email": "邮箱地址",
                "login_status": "登录状态"
            })
            
            # 添加断言
            assert user_info.get("username") is not None, "用户名未正确显示"
            assert "example.com" in user_info.get("email", ""), "邮箱格式不正确"
    
    @allure.story("数据提取测试")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.web
    @pytest.mark.regression
    async def test_data_extraction(self):
        """测试 AI 数据提取功能"""
        await self.page.navigate_to("https://example.com/products")
        
        # 提取产品信息
        products = await self.base_page.ai_extract_data({
            "products": [
                {
                    "name": "产品名称",
                    "price": "产品价格", 
                    "description": "产品描述",
                    "rating": "评分"
                }
            ]
        }, "提取产品列表信息")
        
        # 验证数据格式
        assert "products" in products, "未找到产品列表"
        assert len(products["products"]) > 0, "产品列表为空"
        
        # 验证每个产品的必要字段
        for product in products["products"]:
            assert product.get("name"), "产品名称不能为空"
            assert product.get("price"), "产品价格不能为空"


@allure.epic("Playwright 集成测试")  
@allure.feature("复杂交互测试")
class TestPlaywrightIntegration:
    """Playwright 集成测试用例"""
    
    @pytest.fixture
    async def navigation_setup(self, playwright_page):
        """导航测试前置条件"""
        if not playwright_page:
            pytest.skip("PlaywrightWebPage is not available.")
        
        self.page = playwright_page
        self.base_page = BasePage(playwright_page)
        await self.page.navigate_to("https://playwright.dev")
        yield
        # 清理操作在 conftest.py 的 playwright_page fixture 中处理
    
    @allure.story("文档导航测试")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.web
    async def test_documentation_navigation(self, navigation_setup):
        """测试文档导航功能"""
        with allure.step("导航到文档页面"):
            await self.base_page.ai_click("点击文档链接", "进入文档页面")
            await self.base_page.ai_assert("页面显示文档目录")
        
        with allure.step("搜索文档内容"):
            await self.base_page.ai_click("点击搜索框", "激活搜索功能")
            await self.base_page.ai_input("输入 'getting started'", "搜索入门指南")
            await self.base_page.ai_click("点击搜索结果的第一个项目", "选择搜索结果")
        
        with allure.step("验证搜索结果"):
            page_info = await self.base_page.ai_extract_data({
                "title": "页面标题",
                "main_heading": "主要标题",
                "content_sections": ["内容章节列表"]
            }, "提取页面信息")
            
            assert "getting started" in page_info.get("title", "").lower(), \
                "页面标题不包含搜索关键词"
            assert len(page_info.get("content_sections", [])) > 0, \
                "未找到内容章节"
    
    @allure.story("复杂表单操作测试")
    @allure.severity(allure.severity_level.CRITICAL) 
    @pytest.mark.web
    @pytest.mark.regression
    async def test_complex_form_operations(self, playwright_page):
        """测试复杂表单操作"""
        if not playwright_page:
            pytest.skip("PlaywrightWebPage is not available.")
        
        self.base_page = BasePage(playwright_page)
        
        await playwright_page.navigate_to("https://example.com/forms")
        
        with allure.step("填写复杂表单"):
            await self.base_page.ai_input("在姓名输入框输入 '张三'")
            await self.base_page.ai_input("在邮箱输入框输入 'zhangsan@example.com'")
            await self.base_page.ai_click("选择职业下拉框")
            await self.base_page.ai_click("选择工程师选项")
            await self.base_page.ai_input("在备注文本框输入 '这是自动化测试备注'")
            await self.base_page.ai_click("点击同意条款复选框")
            await self.base_page.ai_click("点击提交按钮")
        
        with allure.step("验证提交结果"):
            await self.base_page.ai_assert("显示提交成功消息")
            
            result = await self.base_page.ai_extract_data({
                "success_message": "成功消息",
                "reference_number": "参考编号"
            })
            
            assert "成功" in result.get("success_message", ""), "未显示成功消息"

