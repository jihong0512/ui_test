"""
测试套件导出器
借鉴示例代码的文件保存方式，提供测试套件导出功能
"""
import os
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger

from app.models.project import PlatformEnum
from app.ai.script_generator import script_generator


class TestSuiteExporter:
    """
    测试套件导出器
    借鉴示例代码的文件组织方式，但适配到项目需求
    """
    
    def __init__(self, base_export_dir: str = "generated_test_suites"):
        """
        初始化导出器
        
        Args:
            base_export_dir: 基础导出目录
        """
        self.base_dir = Path(base_export_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
    
    async def export_cross_platform_suite(
        self,
        test_suite: Dict[str, Any],
        suite_name: str,
        project_id: Optional[int] = None
    ) -> Dict[str, str]:
        """
        导出跨平台测试套件
        借鉴示例代码的文件保存方式
        
        Args:
            test_suite: 测试套件数据（包含各平台的测试代码）
            suite_name: 套件名称
            project_id: 项目ID（可选）
            
        Returns:
            导出的文件路径字典
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suite_dir = self.base_dir / f"{suite_name}_{timestamp}"
        suite_dir.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        # 导出Web测试
        if "web" in test_suite:
            web_dir = suite_dir / "web"
            web_dir.mkdir(exist_ok=True)
            exported_files.update(
                await self._export_web_tests(test_suite["web"], web_dir)
            )
        
        # 导出Android测试
        if "android" in test_suite:
            android_dir = suite_dir / "android"
            android_dir.mkdir(exist_ok=True)
            exported_files.update(
                await self._export_android_tests(test_suite["android"], android_dir)
            )
        
        # 导出iOS测试
        if "ios" in test_suite:
            ios_dir = suite_dir / "ios"
            ios_dir.mkdir(exist_ok=True)
            exported_files.update(
                await self._export_ios_tests(test_suite["ios"], ios_dir)
            )
        
        # 导出跨平台测试
        if "cross_platform" in test_suite:
            cross_dir = suite_dir / "cross_platform"
            cross_dir.mkdir(exist_ok=True)
            exported_files.update(
                await self._export_cross_platform_tests(test_suite["cross_platform"], cross_dir)
            )
        
        # 生成README文件
        readme_path = suite_dir / "README.md"
        readme_content = self._generate_readme(suite_name, test_suite, exported_files)
        readme_path.write_text(readme_content, encoding="utf-8")
        exported_files["readme"] = str(readme_path)
        
        # 生成配置元数据
        metadata_path = suite_dir / "metadata.json"
        metadata = {
            "suite_name": suite_name,
            "project_id": project_id,
            "exported_at": datetime.now().isoformat(),
            "platforms": list(test_suite.keys()),
            "files": exported_files
        }
        metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
        exported_files["metadata"] = str(metadata_path)
        
        logger.info(f"✅ 测试套件导出完成: {suite_dir}")
        return exported_files
    
    async def _export_web_tests(
        self,
        web_tests: Dict[str, str],
        web_dir: Path
    ) -> Dict[str, str]:
        """导出Web测试文件"""
        files = {}
        
        if "playwright" in web_tests:
            playwright_file = web_dir / "test_playwright.py"
            playwright_file.write_text(web_tests["playwright"], encoding="utf-8")
            files["web_playwright"] = str(playwright_file)
        
        if "selenium" in web_tests:
            selenium_file = web_dir / "test_selenium.py"
            selenium_file.write_text(web_tests["selenium"], encoding="utf-8")
            files["web_selenium"] = str(selenium_file)
        
        if "business_flows" in web_tests:
            flows_file = web_dir / "business_flows.py"
            flows_file.write_text(web_tests["business_flows"], encoding="utf-8")
            files["web_business_flows"] = str(flows_file)
        
        return files
    
    async def _export_android_tests(
        self,
        android_tests: Dict[str, str],
        android_dir: Path
    ) -> Dict[str, str]:
        """导出Android测试文件"""
        files = {}
        
        if "appium" in android_tests:
            appium_file = android_dir / "test_appium.py"
            appium_file.write_text(android_tests["appium"], encoding="utf-8")
            files["android_appium"] = str(appium_file)
        
        if "espresso" in android_tests:
            espresso_file = android_dir / "espresso_tests.kt"
            espresso_file.write_text(android_tests["espresso"], encoding="utf-8")
            files["android_espresso"] = str(espresso_file)
        
        if "ui_automator" in android_tests:
            uiautomator_file = android_dir / "uiautomator_tests.java"
            uiautomator_file.write_text(android_tests["ui_automator"], encoding="utf-8")
            files["android_uiautomator"] = str(uiautomator_file)
        
        if "business_flows" in android_tests:
            flows_file = android_dir / "business_flows.py"
            flows_file.write_text(android_tests["business_flows"], encoding="utf-8")
            files["android_business_flows"] = str(flows_file)
        
        return files
    
    async def _export_ios_tests(
        self,
        ios_tests: Dict[str, str],
        ios_dir: Path
    ) -> Dict[str, str]:
        """导出iOS测试文件"""
        files = {}
        
        if "appium" in ios_tests:
            appium_file = ios_dir / "test_appium.py"
            appium_file.write_text(ios_tests["appium"], encoding="utf-8")
            files["ios_appium"] = str(appium_file)
        
        if "xcuitest" in ios_tests:
            xcuitest_file = ios_dir / "xcuitest_tests.swift"
            xcuitest_file.write_text(ios_tests["xcuitest"], encoding="utf-8")
            files["ios_xcuitest"] = str(xcuitest_file)
        
        if "business_flows" in ios_tests:
            flows_file = ios_dir / "business_flows.py"
            flows_file.write_text(ios_tests["business_flows"], encoding="utf-8")
            files["ios_business_flows"] = str(flows_file)
        
        return files
    
    async def _export_cross_platform_tests(
        self,
        cross_tests: Dict[str, str],
        cross_dir: Path
    ) -> Dict[str, str]:
        """导出跨平台测试文件"""
        files = {}
        
        if "consistency" in cross_tests:
            consistency_file = cross_dir / "consistency_tests.py"
            consistency_file.write_text(cross_tests["consistency"], encoding="utf-8")
            files["cross_consistency"] = str(consistency_file)
        
        return files
    
    def _generate_readme(
        self,
        suite_name: str,
        test_suite: Dict[str, Any],
        exported_files: Dict[str, str]
    ) -> str:
        """生成README文件"""
        readme = f"""# {suite_name}

## 测试套件说明

本测试套件包含跨平台自动化测试代码，生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## 目录结构

```
{suite_name}/
├── web/              # Web平台测试
├── android/          # Android平台测试
├── ios/              # iOS平台测试
├── cross_platform/   # 跨平台一致性测试
├── README.md         # 本文件
└── metadata.json     # 元数据信息
```

## 平台支持

"""
        
        if "web" in test_suite:
            readme += """
### Web平台
- Playwright测试
- Selenium测试
- 业务流程测试
"""
        
        if "android" in test_suite:
            readme += """
### Android平台
- Appium测试
- Espresso测试 (Kotlin)
- UiAutomator测试 (Java)
- 业务流程测试
"""
        
        if "ios" in test_suite:
            readme += """
### iOS平台
- Appium测试
- XCUITest测试 (Swift)
- 业务流程测试
"""
        
        readme += f"""
## 文件列表

"""
        for key, path in exported_files.items():
            if key not in ["readme", "metadata"]:
                readme += f"- `{path}`\n"
        
        readme += """
## 使用说明

1. 根据你的测试框架选择对应的测试文件
2. 配置测试环境（设备、浏览器等）
3. 运行测试用例

## 注意事项

- 请确保测试环境已正确配置
- 凭据信息需要根据实际情况修改
- 建议在CI/CD环境中运行测试
"""
        
        return readme
    
    async def export_single_platform_suite(
        self,
        platform: PlatformEnum,
        test_code: Dict[str, str],
        suite_name: str
    ) -> Dict[str, str]:
        """
        导出单平台测试套件
        
        Args:
            platform: 平台类型
            test_code: 测试代码字典
            suite_name: 套件名称
            
        Returns:
            导出的文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suite_dir = self.base_dir / f"{suite_name}_{platform.value}_{timestamp}"
        suite_dir.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        for framework, code in test_code.items():
            if platform == PlatformEnum.WEB:
                if framework == "playwright":
                    file_path = suite_dir / "test_playwright.py"
                elif framework == "selenium":
                    file_path = suite_dir / "test_selenium.py"
                else:
                    file_path = suite_dir / f"{framework}.py"
            elif platform == PlatformEnum.ANDROID:
                if framework == "espresso":
                    file_path = suite_dir / "espresso_tests.kt"
                elif framework == "ui_automator":
                    file_path = suite_dir / "uiautomator_tests.java"
                else:
                    file_path = suite_dir / f"{framework}.py"
            elif platform == PlatformEnum.IOS:
                if framework == "xcuitest":
                    file_path = suite_dir / "xcuitest_tests.swift"
                else:
                    file_path = suite_dir / f"{framework}.py"
            else:
                file_path = suite_dir / f"{framework}.py"
            
            file_path.write_text(code, encoding="utf-8")
            exported_files[framework] = str(file_path)
        
        logger.info(f"✅ {platform.value}测试套件导出完成: {suite_dir}")
        return exported_files


# 创建全局实例
test_suite_exporter = TestSuiteExporter()




