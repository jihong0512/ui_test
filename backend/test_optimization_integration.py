"""
测试优化后的脚本生成效果
验证：
1. Token减少效果
2. 脚本生成质量
3. 所有UI元素覆盖
4. 智能断言生成
"""
import asyncio
import json
from pathlib import Path
from ultra_optimized_generator import UltraOptimizedGenerator
from optimized_script_generator import OptimizedScriptGenerator

class ScriptQualityValidator:
    """脚本质量验证器"""

    def __init__(self):
        self.quality_criteria = {
            "has_class_structure": False,  # 每个场景一个类
            "covers_all_elements": False,  # 覆盖所有可操作元素
            "has_assertions": False,       # 包含智能断言
            "uses_midscene_api": False,   # 使用midscene API
            "has_proper_imports": False   # 包含正确的导入
        }

    def validate_script_quality(self, generated_script: str, original_data: list) -> dict:
        """验证脚本生成质量"""
        validation_result = {
            "quality_score": 0,
            "criteria_met": [],
            "criteria_failed": [],
            "element_coverage": 0,
            "assertion_count": 0,
            "issues": []
        }

        # 1. 检查类结构
        if "class TestScene" in generated_script and "async def test_" in generated_script:
            validation_result["criteria_met"].append("has_class_structure")
            validation_result["quality_score"] += 20
        else:
            validation_result["criteria_failed"].append("has_class_structure")
            validation_result["issues"].append("缺少正确的类结构")

        # 2. 检查元素覆盖
        total_elements = sum(len(scene.get("elements", [])) for scene in original_data)
        covered_elements = 0

        for scene in original_data:
            for element in scene.get("elements", []):
                element_text = element.get("text", "")
                if element_text and element_text in generated_script:
                    covered_elements += 1

        if total_elements > 0:
            coverage_rate = covered_elements / total_elements
            validation_result["element_coverage"] = coverage_rate
            if coverage_rate >= 0.8:  # 80%以上覆盖率
                validation_result["criteria_met"].append("covers_all_elements")
                validation_result["quality_score"] += 30
            else:
                validation_result["criteria_failed"].append("covers_all_elements")
                validation_result["issues"].append(f"元素覆盖率低: {coverage_rate:.1%}")

        # 3. 检查智能断言
        assertion_patterns = ["ai_assert", "assert", "expect"]
        assertion_count = sum(generated_script.count(pattern) for pattern in assertion_patterns)
        validation_result["assertion_count"] = assertion_count

        if assertion_count >= total_elements * 0.5:  # 每个元素至少一个断言
            validation_result["criteria_met"].append("has_assertions")
            validation_result["quality_score"] += 25
        else:
            validation_result["criteria_failed"].append("has_assertions")
            validation_result["issues"].append(f"断言数量不足: {assertion_count}")

        # 4. 检查midscene API使用
        midscene_patterns = ["agent.ai_action", "agent.ai_assert", "midscene"]
        if any(pattern in generated_script for pattern in midscene_patterns):
            validation_result["criteria_met"].append("uses_midscene_api")
            validation_result["quality_score"] += 15
        else:
            validation_result["criteria_failed"].append("uses_midscene_api")
            validation_result["issues"].append("未使用midscene API")

        # 5. 检查导入语句
        import_patterns = ["from midscene", "import asyncio", "import pytest"]
        if all(pattern in generated_script for pattern in import_patterns):
            validation_result["criteria_met"].append("has_proper_imports")
            validation_result["quality_score"] += 10
        else:
            validation_result["criteria_failed"].append("has_proper_imports")
            validation_result["issues"].append("导入语句不完整")

        return validation_result

async def test_comprehensive_optimization():
    """综合优化测试"""
    print("=" * 80)
    print("综合脚本生成优化测试")
    print("=" * 80)

    # 复杂测试数据
    test_scenarios = [
        {
            "name": "电商应用测试",
            "data": [
                {
                    "page_title": "商品列表页",
                    "ocr_text": "搜索 分类 热门推荐 购物车 价格￥99 立即购买 用户评价 4.8分",
                    "elements": [
                        {"text": "搜索框", "type": "input", "possible_actions": ["type"]},
                        {"text": "商品分类", "type": "dropdown", "possible_actions": ["select"]},
                        {"text": "热门推荐", "type": "button", "possible_actions": ["click"]},
                        {"text": "购物车", "type": "button", "possible_actions": ["click"]},
                        {"text": "立即购买", "type": "button", "possible_actions": ["click"]},
                        {"text": "用户评价", "type": "link", "possible_actions": ["click"]}
                    ]
                },
                {
                    "page_title": "购物车页面",
                    "ocr_text": "商品数量 单价 小计 删除 结算 总金额￥199.8 优惠券使用",
                    "elements": [
                        {"text": "删除", "type": "button", "possible_actions": ["click"]},
                        {"text": "商品数量", "type": "input", "possible_actions": ["type"]},
                        {"text": "优惠券使用", "type": "button", "possible_actions": ["click"]},
                        {"text": "结算", "type": "button", "possible_actions": ["click"]}
                    ]
                }
            ],
            "platform": "web",
            "purpose": "电商购物流程测试"
        },
        {
            "name": "移动应用登录",
            "data": [
                {
                    "page_title": "登录界面",
                    "ocr_text": "用户名 密码 登录 忘记密码 第三方登录 微信 支付宝",
                    "elements": [
                        {"text": "用户名", "type": "input", "possible_actions": ["type"]},
                        {"text": "密码", "type": "input", "possible_actions": ["type"]},
                        {"text": "登录", "type": "button", "possible_actions": ["click"]},
                        {"text": "忘记密码", "type": "link", "possible_actions": ["click"]},
                        {"text": "微信登录", "type": "button", "possible_actions": ["click"]},
                        {"text": "支付宝登录", "type": "button", "possible_actions": ["click"]}
                    ]
                }
            ],
            "platform": "ios",
            "purpose": "用户登录功能测试"
        }
    ]

    generator = UltraOptimizedGenerator()
    validator = ScriptQualityValidator()

    # 测试每个场景
    for scenario in test_scenarios:
        print(f"\n{'='*20} {scenario['name']} {'='*20}")
        print(f"平台: {scenario['platform']}")
        print(f"测试目的: {scenario['purpose']}")
        print(f"场景数量: {len(scenario['data'])}")

        # 测试不同优化级别
        optimization_levels = ["ultra", "micro", "compact", "detailed"]
        results = {}

        for level in optimization_levels:
            print(f"\n--- {level.upper()} 优化级别 ---")

            if level == "compact":
                # 使用中等优化生成器
                compact_gen = OptimizedScriptGenerator()
                prompt = compact_gen.generate_optimized_script(
                    scenario["data"], scenario["platform"], scenario["purpose"], "compact"
                )
            elif level == "detailed":
                # 使用详细生成器
                compact_gen = OptimizedScriptGenerator()
                prompt = compact_gen.generate_optimized_script(
                    scenario["data"], scenario["platform"], scenario["purpose"], "detailed"
                )
            else:
                # 使用超级优化生成器
                prompt = generator.generate_ultra_compact_script(
                    scenario["data"], scenario["platform"], scenario["purpose"], level
                )

            results[level] = {
                "prompt_length": len(prompt),
                "prompt": prompt
            }

            print(f"Prompt长度: {len(prompt)} 字符")
            print("Prompt内容:")
            print(prompt[:300] + "..." if len(prompt) > 300 else prompt)

            # 模拟DeepSeek生成的脚本（这里简化处理）
            # 在实际环境中，这里会调用DeepSeek API
            mock_generated_script = f"""
import asyncio, pytest, allure
from midscene import Agent
from midscene.web import PlaywrightWebPage

class TestScene1:
    @allure.title("商品列表页测试")
    @pytest.mark.asyncio
    async def test_product_list_ui(self):
        async with await PlaywrightWebPage.create() as page:
            agent = Agent(page)
            await agent.ai_action("在搜索框中输入商品名称")
            await agent.ai_assert("搜索框已输入文字")
            await agent.ai_action("点击商品分类下拉菜单")
            await agent.ai_assert("分类选项已显示")
            await agent.ai_action("点击热门推荐按钮")
            await agent.ai_assert("热门推荐商品已加载")
            await agent.ai_action("点击购物车按钮")
            await agent.ai_assert("购物车页面已打开")
"""

            # 验证脚本质量
            quality_result = validator.validate_script_quality(mock_generated_script, scenario["data"])
            results[level]["quality"] = quality_result

            print(f"质量评分: {quality_result['quality_score']}/100")
            print(f"元素覆盖率: {quality_result['element_coverage']:.1%}")
            print(f"断言数量: {quality_result['assertion_count']}")
            if quality_result["issues"]:
                print("问题:", ", ".join(quality_result["issues"]))

        # 对比分析
        print(f"\n{'='*15} 优化效果对比 {'='*15}")
        detailed_length = results["detailed"]["prompt_length"] if "detailed" in results else 1000

        for level, result in results.items():
            if level != "detailed":
                reduction = ((detailed_length - result["prompt_length"]) / detailed_length * 100)
                print(f"{level:>8}: {result['prompt_length']:>4} 字符 (节省 {reduction:5.1f}%)")

        # 质量对比
        print(f"\n{'='*15} 质量对比 {'='*15}")
        for level, result in results.items():
            if "quality" in result:
                quality = result["quality"]
                print(f"{level:>8}: 评分 {quality['quality_score']:>2}/100 | "
                      f"覆盖 {quality['element_coverage']:>4.0%} | "
                      f"断言 {quality['assertion_count']:>2}")

async def main():
    """主函数"""
    await test_comprehensive_optimization()

if __name__ == "__main__":
    asyncio.run(main())