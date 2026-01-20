"""
执行前环境检查服务
检查依赖包、设备/驱动、网络连接等
"""
import subprocess
import importlib
import socket
import asyncio
from typing import Dict, Any, List, Optional
from pathlib import Path
from loguru import logger


class EnvironmentChecker:
    """环境检查器"""
    
    # 必需的Python包
    REQUIRED_PACKAGES = {
        "web": ["pytest", "playwright", "allure-pytest"],
        "android": ["pytest", "appium-python-client", "allure-pytest"],
        "ios": ["pytest", "appium-python-client", "allure-pytest"]
    }
    
    # 必需的系统工具
    REQUIRED_TOOLS = {
        "web": ["pytest", "allure"],
        "android": ["adb", "pytest", "allure"],
        "ios": ["pytest", "allure"]  # iOS可能需要idevice_id或xcrun
    }
    
    def __init__(self):
        self.check_results = {}
    
    async def check_environment(
        self,
        platform: str,
        device_id: Optional[str] = None,
        device_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        执行完整的环境检查
        
        Args:
            platform: 平台类型（web/android/ios）
            device_id: 设备ID（可选）
            device_type: 设备类型（可选）
            
        Returns:
            检查结果
        """
        results = {
            "ready": True,
            "checks": {},
            "errors": [],
            "warnings": []
        }
        
        # 1. 检查Python依赖包
        package_check = await self.check_dependencies(platform)
        results["checks"]["dependencies"] = package_check
        if not package_check["all_installed"]:
            results["ready"] = False
            results["errors"].extend(package_check["missing"])
        
        # 2. 检查系统工具
        tools_check = await self.check_system_tools(platform)
        results["checks"]["tools"] = tools_check
        if not tools_check["all_available"]:
            results["ready"] = False
            results["errors"].extend(tools_check["missing"])
        
        # 3. 检查设备/驱动
        if device_id and device_type:
            device_check = await self.check_device(device_id, device_type, platform)
            results["checks"]["device"] = device_check
            if not device_check["valid"]:
                results["ready"] = False
                results["errors"].append(device_check.get("error", "Device check failed"))
        else:
            results["checks"]["device"] = {"skipped": True, "reason": "No device specified"}
        
        # 4. 检查网络连接
        network_check = await self.check_network_connectivity()
        results["checks"]["network"] = network_check
        if not network_check["connected"]:
            results["warnings"].append("Network connectivity check failed (may not affect local tests)")
        
        # 5. 检查测试环境配置
        env_check = await self.check_test_environment(platform)
        results["checks"]["environment"] = env_check
        if not env_check["ready"]:
            results["warnings"].extend(env_check.get("warnings", []))
        
        return results
    
    async def check_dependencies(self, platform: str) -> Dict[str, Any]:
        """
        检查Python依赖包是否安装
        
        Args:
            platform: 平台类型
            
        Returns:
            检查结果
        """
        required = self.REQUIRED_PACKAGES.get(platform, [])
        installed = []
        missing = []
        
        for package in required:
            # 处理包名映射（如allure-pytest -> allure_pytest），appium-python-client 实际导入名为 appium
            import_name = package.replace("-", "_")
            if package == "appium-python-client":
                import_name = "appium"
            
            try:
                importlib.import_module(import_name)
                installed.append(package)
            except ImportError:
                missing.append(package)
        
        return {
            "all_installed": len(missing) == 0,
            "required": required,
            "installed": installed,
            "missing": missing
        }
    
    async def check_system_tools(self, platform: str) -> Dict[str, Any]:
        """
        检查系统工具是否可用
        
        Args:
            platform: 平台类型
            
        Returns:
            检查结果
        """
        required = self.REQUIRED_TOOLS.get(platform, [])
        available = []
        missing = []
        
        for tool in required:
            try:
                # 检查工具是否在PATH中
                result = subprocess.run(
                    ["which", tool] if tool != "allure" else ["allure", "--version"],
                    capture_output=True,
                    timeout=3
                )
                
                if result.returncode == 0 or tool == "allure":
                    # 对于allure，再检查版本
                    if tool == "allure":
                        version_result = subprocess.run(
                            ["allure", "--version"],
                            capture_output=True,
                            timeout=3
                        )
                        if version_result.returncode == 0:
                            available.append(tool)
                        else:
                            missing.append(tool)
                    else:
                        available.append(tool)
                else:
                    missing.append(tool)
            except (FileNotFoundError, subprocess.TimeoutExpired):
                missing.append(tool)
            except Exception as e:
                logger.warning(f"Error checking tool {tool}: {e}")
                missing.append(tool)
        
        return {
            "all_available": len(missing) == 0,
            "required": required,
            "available": available,
            "missing": missing
        }
    
    async def check_device(
        self,
        device_id: str,
        device_type: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        检查设备是否可用（复用DeviceValidator）
        
        Args:
            device_id: 设备ID
            device_type: 设备类型
            platform: 平台类型
            
        Returns:
            检查结果
        """
        from app.services.device_validator import device_validator
        
        try:
            result = await device_validator.validate_device(
                device_id,
                device_type,
                platform
            )
            return result
        except Exception as e:
            logger.error(f"Error checking device: {e}")
            return {
                "valid": False,
                "error": str(e)
            }
    
    async def check_network_connectivity(self) -> Dict[str, Any]:
        """
        检查网络连接
        
        Returns:
            检查结果
        """
        test_hosts = [
            ("8.8.8.8", 53),  # Google DNS
            ("1.1.1.1", 53),  # Cloudflare DNS
        ]
        
        connected = False
        for host, port in test_hosts:
            try:
                # 尝试连接（超时2秒）
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2)
                result = sock.connect_ex((host, port))
                sock.close()
                
                if result == 0:
                    connected = True
                    break
            except Exception:
                continue
        
        return {
            "connected": connected,
            "message": "Network is reachable" if connected else "Network connectivity check failed"
        }
    
    async def check_test_environment(self, platform: str) -> Dict[str, Any]:
        """
        检查测试环境配置
        
        Args:
            platform: 平台类型
            
        Returns:
            检查结果
        """
        warnings = []
        ready = True
        
        # 检查临时目录是否可写
        try:
            import tempfile
            with tempfile.NamedTemporaryFile(delete=True):
                pass
        except Exception as e:
            warnings.append(f"Cannot write to temp directory: {e}")
            ready = False
        
        # 检查报告目录是否可写
        try:
            report_dir = Path("./test_reports")
            report_dir.mkdir(parents=True, exist_ok=True)
            test_file = report_dir / ".test_write"
            test_file.write_text("test")
            test_file.unlink()
        except Exception as e:
            warnings.append(f"Cannot write to report directory: {e}")
            ready = False
        
        # 平台特定检查
        if platform == "android":
            # 检查ADB server是否运行
            try:
                result = subprocess.run(
                    ["adb", "devices"],
                    capture_output=True,
                    timeout=3
                )
                if result.returncode != 0:
                    warnings.append("ADB server may not be running")
            except Exception:
                warnings.append("Cannot check ADB server status")
        
        elif platform == "ios":
            # 检查iOS工具是否可用
            try:
                # 尝试检查xcrun
                result = subprocess.run(
                    ["xcrun", "--version"],
                    capture_output=True,
                    timeout=3
                )
                if result.returncode != 0:
                    warnings.append("Xcode command line tools may not be installed")
            except Exception:
                warnings.append("Cannot check iOS tools")
        
        elif platform == "web":
            # 检查Playwright浏览器是否安装
            try:
                result = subprocess.run(
                    ["playwright", "install", "--dry-run"],
                    capture_output=True,
                    timeout=5
                )
                # 如果返回非0，可能浏览器未安装
                if result.returncode != 0:
                    warnings.append("Playwright browsers may not be installed. Run 'playwright install'")
            except Exception:
                warnings.append("Cannot check Playwright browser installation")
        
        return {
            "ready": ready,
            "warnings": warnings
        }


# 全局实例
environment_checker = EnvironmentChecker()


