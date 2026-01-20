"""
测试脚本调试器
"""
import asyncio
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger


class ScriptDebugger:
    """基于Pytest的轻量级脚本调试工具"""
    
    def __init__(self):
        self.python_executable = sys.executable
    
    async def run_debug_session(
        self,
        script_content: str,
        platform: str,
        collect_only: bool = True,
        timeout: int = 60,
        device_id: Optional[str] = None,
        device_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        运行调试会话
        """
        script_text = script_content or ""
        if not script_text.strip():
            return {
                "success": False,
                "error": "脚本内容为空"
            }
        
        tmp_dir = Path(tempfile.mkdtemp(prefix="script_debug_"))
        script_path = tmp_dir / "test_debug.py"
        conftest_path = tmp_dir / "conftest.py"
        
        try:
            script_path.write_text(script_text, encoding="utf-8")
            conftest_path.write_text(self._build_conftest(platform), encoding="utf-8")
            
            cmd = [
                self.python_executable,
                "-m",
                "pytest",
                str(script_path),
                "--maxfail=1",
                "--disable-warnings"
            ]
            if collect_only:
                cmd.append("--collect-only")
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(tmp_dir)
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                return {
                    "success": False,
                    "error": "调试超时",
                    "stdout": "",
                    "stderr": ""
                }
            
            stdout_text = stdout.decode("utf-8", errors="ignore")
            stderr_text = stderr.decode("utf-8", errors="ignore")
            success = process.returncode == 0
            
            return {
                "success": success,
                "exit_code": process.returncode,
                "stdout": stdout_text,
                "stderr": stderr_text,
                "command": " ".join(cmd),
                "collect_only": collect_only
            }
        except Exception as e:
            logger.error(f"Script debug session failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    
    def _build_conftest(self, platform: str) -> str:
        """构建基础fixture，避免因依赖缺失导致脚本失败"""
        # 获取项目根目录路径（backend的父目录）
        # script_debugger.py 位于 backend/app/services/script_debugger.py
        # 所以 backend_dir = backend/app/services -> parent -> backend/app -> parent -> backend
        backend_dir = Path(__file__).parent.parent.parent.resolve()
        project_root = backend_dir.parent.resolve()
        backend_path = str(backend_dir.absolute())
        uiauto_midscene_path = str((project_root / "UIAuto" / "Midscene-Python").absolute())
        
        return f"""
import sys
import os
from pathlib import Path

# 添加midscene模块路径到sys.path
# 优先使用backend/app/midscene（项目内的midscene实现）
backend_path = Path(r"{backend_path}")
uiauto_midscene_path = Path(r"{uiauto_midscene_path}")

if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

# 添加UIAuto/Midscene-Python路径（如果存在）
if uiauto_midscene_path.exists() and str(uiauto_midscene_path) not in sys.path:
    sys.path.insert(0, str(uiauto_midscene_path))

# 尝试导入midscene，如果失败则使用dummy实现
try:
    # 优先尝试从backend/app/midscene导入
    from app.midscene import Agent
    from app.midscene.web import PlaywrightWebPage
    
    # 创建一个完整的midscene包结构
    if 'midscene' not in sys.modules:
        import types
        
        # 创建midscene包
        midscene_pkg = types.ModuleType('midscene')
        midscene_pkg.Agent = Agent
        midscene_pkg.__path__ = []
        sys.modules['midscene'] = midscene_pkg
        
        # 创建midscene.web子包
        midscene_web_pkg = types.ModuleType('midscene.web')
        midscene_web_pkg.PlaywrightWebPage = PlaywrightWebPage
        sys.modules['midscene.web'] = midscene_web_pkg
        
        # 尝试导入其他子模块
        try:
            from app.midscene.android import AndroidAgent
            midscene_android_pkg = types.ModuleType('midscene.android')
            midscene_android_pkg.AndroidAgent = AndroidAgent
            sys.modules['midscene.android'] = midscene_android_pkg
        except ImportError:
            pass
        
        try:
            from app.midscene.ios import IOSAgent
            midscene_ios_pkg = types.ModuleType('midscene.ios')
            midscene_ios_pkg.IOSAgent = IOSAgent
            sys.modules['midscene.ios'] = midscene_ios_pkg
        except ImportError:
            pass
except ImportError:
    try:
        # 如果backend/app/midscene不存在，尝试从UIAuto/Midscene-Python导入
        # 这个包应该已经是一个完整的包结构，不需要额外处理
        from midscene import Agent
        from midscene.web import PlaywrightWebPage
    except ImportError:
        # 如果都导入失败，创建dummy实现
        import types
        midscene_pkg = types.ModuleType('midscene')
        sys.modules['midscene'] = midscene_pkg
        
        midscene_web_pkg = types.ModuleType('midscene.web')
        sys.modules['midscene.web'] = midscene_web_pkg
        
        # Dummy类
        class _DummyAgent:
            pass
        class _DummyPlaywrightWebPage:
            pass
        
        midscene_pkg.Agent = _DummyAgent
        midscene_web_pkg.PlaywrightWebPage = _DummyPlaywrightWebPage

import pytest


class _DummyPage:
    def __getattr__(self, name):
        def _noop(*args, **kwargs):
            return None
        return _noop
    
    def goto(self, *args, **kwargs):
        return None


class _DummyDriver:
    current_activity = "MainActivity"
    
    def find_element(self, *args, **kwargs):
        return self
    
    def find_elements(self, *args, **kwargs):
        return [self]
    
    def click(self, *args, **kwargs):
        return None
    
    def send_keys(self, *args, **kwargs):
        return None


@pytest.fixture
def page():
    return _DummyPage()


@pytest.fixture
def driver():
    return _DummyDriver()


@pytest.fixture
def agent(page):
    '''创建midscene Agent实例'''
    try:
        # 如果midscene可用，创建真实的Agent
        from midscene import Agent as MidsceneAgent
        # 如果page是DummyPage，创建一个dummy agent
        if isinstance(page, _DummyPage):
            class _DummyAgent:
                async def ai_action(self, description: str):
                    '''Dummy action方法'''
                    return None
                
                async def ai_assert(self, description: str):
                    '''Dummy assert方法'''
                    return True
            
            return _DummyAgent()
        else:
            # 如果page是真实对象，创建真实Agent
            return MidsceneAgent(page)
    except (ImportError, AttributeError):
        # 如果midscene不可用，返回dummy agent
        class _DummyAgent:
            async def ai_action(self, description: str):
                '''Dummy action方法'''
                return None
            
            async def ai_assert(self, description: str):
                '''Dummy assert方法'''
                return True
        
        return _DummyAgent()
"""


# 全局实例
script_debugger = ScriptDebugger()
