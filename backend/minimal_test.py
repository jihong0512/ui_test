"""Minimal test for script generation without external dependencies"""
import asyncio
from app.utils.ai_models import deepseek_client


async def test_deepseek_simple():
    """Test DeepSeek generation with simple prompt"""

    try:
        # Test basic DeepSeek functionality
        prompt = """你是一个专业的自动化测试工程师。请基于以下页面元素信息生成一个Android平台的测试脚本：

页面信息：
- 页面标题：课程-走步-目标筛选
- OCR文本：课程 走步 目标 筛选 确定 取消 保存 下一步
- 元素：
  1. 按钮："确定" - 确定按钮
  2. 按钮："取消" - 取消按钮
  3. 输入框："目标名称" - 目标输入框

请使用 midscene-python 和 AndroidAgent 生成测试脚本，要求：
1. 包含导入语句
2. 创建AndroidAgent实例
3. 包含实际的元素操作（ai_action或ai_tap）
4. 包含断言验证
5. 只返回Python代码，不要解释

生成的测试脚本："""

        print("Testing DeepSeek generation...")

        response = await deepseek_client.generate(
            prompt=prompt,
            max_tokens=2000,
            temperature=0.1
        )

        print("=== DeepSeek Response ===")
        print(response)
        print("=== End Response ===")

        if response and len(response) > 100:
            # Check for meaningful content
            has_imports = "import" in response
            has_android_agent = "AndroidAgent" in response
            has_actions = "ai_" in response or "agent." in response
            has_elements = "确定" in response or "取消" in response

            print(f"Has imports: {has_imports}")
            print(f"Has AndroidAgent: {has_android_agent}")
            print(f"Has actions: {has_actions}")
            print(f"Has element references: {has_elements}")

            if has_imports and has_android_agent and has_actions:
                print("✅ DeepSeek response appears successful!")
            else:
                print("❌ DeepSeek response incomplete")

        else:
            print("❌ DeepSeek response too short")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_deepseek_simple())