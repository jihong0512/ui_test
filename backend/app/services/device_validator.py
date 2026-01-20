"""
设备校验服务
用于校验Android、iOS和Web设备是否可用
"""
import subprocess
from typing import Dict, Any, List, Optional
from loguru import logger


class DeviceValidator:
    """设备校验器"""
    
    @staticmethod
    async def list_devices(platform: Optional[str] = None) -> Dict[str, Any]:
        """
        列出可用设备（android/ios/web），默认返回全部类别。
        """
        plat = (platform or "").lower()
        resp: Dict[str, Any] = {"android": [], "ios": [], "web": []}
        try:
            if plat in ("", "android"):
                resp["android"] = await DeviceValidator._list_android_devices()
            if plat in ("", "ios"):
                resp["ios"] = await DeviceValidator._list_ios_devices()
            if plat in ("", "web"):
                resp["web"] = await DeviceValidator._list_web_targets()
        except Exception as exc:  # 兜底，保证接口不直接异常
            logger.error(f"list_devices failed: {exc}")
        return resp

    @staticmethod
    async def validate_device(device_id: str, device_type: str, platform: str) -> Dict[str, Any]:
        """
        校验设备是否可用
        
        Args:
            device_id: 设备ID
            device_type: 设备类型（android/ios/web）
            platform: 平台类型（web/android/ios）
            
        Returns:
            校验结果
        """
        if platform == "android" or device_type == "android":
            return await DeviceValidator._validate_android_device(device_id)
        elif platform == "ios" or device_type == "ios":
            return await DeviceValidator._validate_ios_device(device_id)
        elif platform == "web" or device_type == "web":
            return await DeviceValidator._validate_web_device(device_id)
        else:
            return {
                "valid": False,
                "error": f"Unsupported platform: {platform}"
            }
    
    @staticmethod
    async def _validate_android_device(device_id: str) -> Dict[str, Any]:
        """校验Android设备"""
        try:
            # 检查ADB是否可用
            result = subprocess.run(
                ["adb", "version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return {
                    "valid": False,
                    "error": "ADB not available or not in PATH"
                }
            
            # 列出所有设备
            result = subprocess.run(
                ["adb", "devices"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return {
                    "valid": False,
                    "error": "Failed to list devices"
                }
            
            # 检查设备是否存在
            lines = result.stdout.strip().split('\n')[1:]  # 跳过标题行
            devices = []
            for line in lines:
                if '\t' in line:
                    dev_id = line.split('\t')[0]
                    status = line.split('\t')[1] if len(line.split('\t')) > 1 else ""
                    devices.append({"id": dev_id, "status": status})
            
            # 查找指定设备
            device = next((d for d in devices if d["id"] == device_id), None)
            
            if not device:
                return {
                    "valid": False,
                    "error": f"Device {device_id} not found. Available devices: {[d['id'] for d in devices]}",
                    "available_devices": [d["id"] for d in devices]
                }
            
            if device["status"] != "device":
                return {
                    "valid": False,
                    "error": f"Device {device_id} is not ready. Status: {device['status']}"
                }
            
            return {
                "valid": True,
                "device_id": device_id,
                "status": device["status"]
            }
            
        except subprocess.TimeoutExpired:
            return {
                "valid": False,
                "error": "Device validation timeout"
            }
        except FileNotFoundError:
            return {
                "valid": False,
                "error": "ADB not found. Please install Android SDK Platform Tools"
            }
        except Exception as e:
            logger.error(f"Error validating Android device: {e}")
            return {
                "valid": False,
                "error": str(e)
            }

    @staticmethod
    async def _list_android_devices() -> List[Dict[str, Any]]:
        """列出所有Android设备（通过adb devices）。"""
        try:
            result = subprocess.run(
                ["adb", "devices"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode != 0:
                return []
            lines = result.stdout.strip().split("\n")[1:]
            devices = []
            for line in lines:
                if "\t" in line:
                    dev_id, status = line.split("\t")[:2]
                    devices.append({"id": dev_id, "status": status})
            return devices
        except Exception as exc:
            logger.error(f"list android devices failed: {exc}")
            return []
    
    @staticmethod
    async def _validate_ios_device(device_id: str) -> Dict[str, Any]:
        """校验iOS设备"""
        try:
            # 检查idevice_id是否可用（libimobiledevice工具）
            result = subprocess.run(
                ["idevice_id", "-l"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                # 如果没有idevice_id，尝试使用xcrun simctl（模拟器）
                result = subprocess.run(
                    ["xcrun", "simctl", "list", "devices", "available"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if result.returncode != 0:
                    return {
                        "valid": False,
                        "error": "iOS device tools not available. Please install libimobiledevice or Xcode"
                    }
                
                # 解析模拟器列表
                lines = result.stdout.strip().split('\n')
                devices = []
                for line in lines:
                    if '(' in line and ')' in line:
                        # 提取设备信息
                        parts = line.split('(')
                        if len(parts) >= 2:
                            device_name = parts[0].strip()
                            device_id_part = parts[1].split(')')[0]
                            devices.append({"id": device_id_part, "name": device_name})
                
                device = next((d for d in devices if d["id"] == device_id), None)
                
                if not device:
                    return {
                        "valid": False,
                        "error": f"iOS Simulator {device_id} not found. Available simulators: {[d['id'] for d in devices]}",
                        "available_devices": [d["id"] for d in devices]
                    }
                
                return {
                    "valid": True,
                    "device_id": device_id,
                    "device_name": device["name"],
                    "type": "simulator"
                }
            
            # 真机设备
            devices = [line.strip() for line in result.stdout.strip().split('\n') if line.strip()]
            
            if device_id not in devices:
                return {
                    "valid": False,
                    "error": f"iOS device {device_id} not found. Available devices: {devices}",
                    "available_devices": devices
                }
            
            return {
                "valid": True,
                "device_id": device_id,
                "type": "device"
            }
            
        except subprocess.TimeoutExpired:
            return {
                "valid": False,
                "error": "Device validation timeout"
            }
        except FileNotFoundError:
            return {
                "valid": False,
                "error": "iOS device tools not found. Please install libimobiledevice or Xcode"
            }
        except Exception as e:
            logger.error(f"Error validating iOS device: {e}")
            return {
                "valid": False,
                "error": str(e)
            }

    @staticmethod
    async def _list_ios_devices() -> List[Dict[str, Any]]:
        """列出所有iOS真机/模拟器设备。"""
        devices: List[Dict[str, Any]] = []
        try:
            result = subprocess.run(
                ["idevice_id", "-l"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                ids = [line.strip() for line in result.stdout.strip().split("\n") if line.strip()]
                devices.extend([{"id": d, "type": "device"} for d in ids])
        except Exception:
            # 忽略 idevice_id 不存在的情况
            pass

        try:
            result = subprocess.run(
                ["xcrun", "simctl", "list", "devices", "available"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                lines = result.stdout.strip().split("\n")
                for line in lines:
                    if "(" in line and ")" in line:
                        parts = line.split("(")
                        if len(parts) >= 2:
                            name = parts[0].strip()
                            dev_id_part = parts[1].split(")")[0]
                            devices.append({"id": dev_id_part, "name": name, "type": "simulator"})
        except Exception:
            pass

        return devices

    @staticmethod
    async def _list_web_targets() -> List[Dict[str, Any]]:
        """
        列出可用的 Web 执行目标（浏览器），这里返回固定值 + 检测本地可用浏览器。
        """
        targets = [{"id": "chromium", "type": "browser"}]
        # 检查常见浏览器可执行文件
        for candidate in ["google-chrome", "chromium", "chrome", "microsoft-edge", "edge"]:
            try:
                result = subprocess.run(
                    ["which", candidate],
                    capture_output=True,
                    text=True,
                    timeout=3
                )
                if result.returncode == 0:
                    targets.append({"id": candidate, "type": "browser"})
            except Exception:
                continue
        # 去重
        uniq = []
        seen = set()
        for t in targets:
            if t["id"] not in seen:
                uniq.append(t)
                seen.add(t["id"])
        return uniq
    
    @staticmethod
    async def _validate_web_device(device_id: str) -> Dict[str, Any]:
        """校验Web浏览器设备"""
        # Web设备通常是浏览器名称，如 "chrome", "firefox", "safari", "edge"
        valid_browsers = ["chrome", "firefox", "safari", "edge", "chromium"]
        
        browser_name = device_id.lower()
        
        if browser_name not in valid_browsers:
            return {
                "valid": False,
                "error": f"Invalid browser: {device_id}. Valid browsers: {', '.join(valid_browsers)}",
                "available_browsers": valid_browsers
            }
        
        # 检查浏览器是否安装（简单检查）
        try:
            if browser_name == "chrome" or browser_name == "chromium":
                subprocess.run(["google-chrome", "--version"], capture_output=True, timeout=2, check=False)
            elif browser_name == "firefox":
                subprocess.run(["firefox", "--version"], capture_output=True, timeout=2, check=False)
            elif browser_name == "safari":
                # Safari在macOS上通常可用
                import platform
                if platform.system() == "Darwin":
                    return {
                        "valid": True,
                        "device_id": device_id,
                        "browser": browser_name
                    }
                else:
                    return {
                        "valid": False,
                        "error": "Safari is only available on macOS"
                    }
            elif browser_name == "edge":
                subprocess.run(["microsoft-edge", "--version"], capture_output=True, timeout=2, check=False)
            
            return {
                "valid": True,
                "device_id": device_id,
                "browser": browser_name
            }
            
        except Exception as e:
            logger.warning(f"Could not verify browser installation: {e}")
            # 即使无法验证，也认为浏览器可用（可能在不同路径）
            return {
                "valid": True,
                "device_id": device_id,
                "browser": browser_name,
                "warning": "Could not verify browser installation"
            }
    
    @staticmethod
    async def list_available_devices(platform: str) -> List[Dict[str, Any]]:
        """
        列出可用的设备
        
        Args:
            platform: 平台类型（web/android/ios）
            
        Returns:
            设备列表
        """
        if platform == "android":
            return await DeviceValidator._list_android_devices()
        elif platform == "ios":
            return await DeviceValidator._list_ios_devices()
        elif platform == "web":
            return await DeviceValidator._list_web_devices()
        else:
            return []
    
    @staticmethod
    async def _list_android_devices() -> List[Dict[str, Any]]:
        """列出Android设备"""
        try:
            result = subprocess.run(
                ["adb", "devices"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return []
            
            devices = []
            lines = result.stdout.strip().split('\n')[1:]
            for line in lines:
                if '\t' in line:
                    dev_id = line.split('\t')[0]
                    status = line.split('\t')[1] if len(line.split('\t')) > 1 else ""
                    if status == "device":
                        devices.append({
                            "id": dev_id,
                            "type": "android",
                            "status": status
                        })
            
            return devices
            
        except Exception as e:
            logger.error(f"Error listing Android devices: {e}")
            return []
    
    @staticmethod
    async def _list_ios_devices() -> List[Dict[str, Any]]:
        """列出iOS设备"""
        devices = []
        
        try:
            # 尝试列出真机
            result = subprocess.run(
                ["idevice_id", "-l"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                for device_id in result.stdout.strip().split('\n'):
                    if device_id.strip():
                        devices.append({
                            "id": device_id.strip(),
                            "type": "ios",
                            "device_type": "device"
                        })
        except:
            pass
        
        try:
            # 尝试列出模拟器
            result = subprocess.run(
                ["xcrun", "simctl", "list", "devices", "available"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                for line in lines:
                    if '(' in line and ')' in line:
                        parts = line.split('(')
                        if len(parts) >= 2:
                            device_name = parts[0].strip()
                            device_id = parts[1].split(')')[0]
                            devices.append({
                                "id": device_id,
                                "name": device_name,
                                "type": "ios",
                                "device_type": "simulator"
                            })
        except:
            pass
        
        return devices
    
    @staticmethod
    async def _list_web_devices() -> List[Dict[str, Any]]:
        """列出Web浏览器"""
        browsers = [
            {"id": "chrome", "name": "Google Chrome", "type": "web"},
            {"id": "firefox", "name": "Mozilla Firefox", "type": "web"},
            {"id": "safari", "name": "Safari", "type": "web"},
            {"id": "edge", "name": "Microsoft Edge", "type": "web"},
        ]
        return browsers


# 全局实例
device_validator = DeviceValidator()


