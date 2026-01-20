"""
Reusable helper functions for MidScene-generated scripts.
Import these helpers in generated scripts to reduce duplication and token usage.
"""

import asyncio
from typing import Dict, Iterable, List, Any

try:
    from web_config import POPUP_HANDLING  # type: ignore
    TABLE_ACTIONS = None
    DEFAULT_WAIT_SECONDS = None
except Exception:
    POPUP_HANDLING = None
    TABLE_ACTIONS = None
    DEFAULT_WAIT_SECONDS = None

try:
    from ios_config import IOS_PERMISSIONS  # type: ignore
except Exception:
    IOS_PERMISSIONS = None


# ---------- Common ----------
async def handle_popups(agent, keywords: Iterable[str]) -> bool:
    """Try clicking a list of keywords; return True if any clicked."""
    for word in keywords:
        try:
            await agent.ai_action(f"点击{word}")
            await asyncio.sleep(0.5)
            return True
        except Exception:
            continue
    return False


async def wait_for_stable(agent, seconds: int = None) -> None:
    """Simple wait until '加载完成' or timeout."""
    wait_seconds = seconds or DEFAULT_WAIT_SECONDS or 5
    for _ in range(wait_seconds):
        try:
            await agent.ai_assert("加载完成")
            break
        except Exception:
            await asyncio.sleep(1)


async def list_navigation(agent) -> None:
    """Generic list gestures: refresh / load more / swipe."""
    steps = [
        "从上往下滑动",
        "从下往上滑动",
        "从右往左滑动",
        "从左往右滑动",
    ]
    for step in steps:
        try:
            await agent.ai_action(step)
            await asyncio.sleep(1)
        except Exception:
            continue


# ---------- Web ----------
async def web_handle_popups(agent, buttons=None) -> bool:
    if buttons is None and POPUP_HANDLING and isinstance(POPUP_HANDLING, dict):
        buttons = POPUP_HANDLING.get("cookie_buttons") or POPUP_HANDLING.get("alert_buttons")
    buttons = buttons or ["同意", "允许", "确定", "Accept", "Allow", "OK"]
    return await handle_popups(agent, buttons)


async def web_operate_table(agent, actions=None) -> None:
    actions = actions or TABLE_ACTIONS or ["点击表头排序", "点击下一页", "点击第一行", "点击详情按钮"]
    for act in actions:
        try:
            await agent.ai_action(act)
            await asyncio.sleep(0.5)
        except Exception:
            continue


# ---------- Android ----------
async def android_recover_from_errors(agent, keywords=None) -> bool:
    keywords = keywords or ["网络错误", "重试", "加载失败"]
    for word in keywords:
        try:
            await agent.ai_assert(word)
            await agent.ai_action("点击重试")
            await asyncio.sleep(1)
            return True
        except Exception:
            continue
    return False


async def android_smart_swipe(agent) -> None:
    for act in ["从上往下滑动", "从下往上滑动", "从右往左滑动", "从左往右滑动"]:
        try:
            await agent.ai_action(act)
            await asyncio.sleep(1)
        except Exception:
            continue


# ---------- iOS ----------
async def ios_handle_permissions(agent, permission_map: Dict = None) -> None:
    permission_map = permission_map or IOS_PERMISSIONS or {}
    for cfg in permission_map.values():
        for word in cfg.get("chinese", []) + cfg.get("english", []):
            try:
                await agent.ai_assert(word)
                await agent.ai_action(f"点击{cfg.get('action', '不允许')}")
                await asyncio.sleep(0.5)
                break
            except Exception:
                continue


async def ios_swipe(agent) -> None:
    for act in ["从上往下滑动", "从下往上滑动", "从右往左滑动", "从左往右滑动"]:
        try:
            await agent.ai_action(act)
            await asyncio.sleep(1)
        except Exception:
            continue


def clean_texts(texts: Iterable[Any], max_len: int = 80) -> List[str]:
    """Deduplicate/strip/truncate a list of texts."""
    seen = set()
    result: List[str] = []
    for t in texts:
        s = str(t).strip()
        if not s:
            continue
        if max_len:
            s = s[:max_len]
        if s in seen:
            continue
        seen.add(s)
        result.append(s)
    return result
