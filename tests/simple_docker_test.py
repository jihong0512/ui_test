"""
简化的Docker环境测试
直接测试核心功能
"""
import requests
import json
import time

def test_backend_api():
    """测试后端API"""
    base_url = "http://localhost:8007"

    print("=" * 50)
    print("🔍 测试后端API")
    print("=" * 50)

    # 测试健康检查
    try:
        response = requests.get(f"{base_url}/health", timeout=10)
        print(f"✅ Health Check: {response.status_code} - {response.json()}")
    except Exception as e:
        print(f"❌ Health Check: {e}")
        return False

    # 测试可用的API端点
    test_endpoints = [
        "/docs",
        "/api/projects",
        "/api/screenshots"
    ]

    for endpoint in test_endpoints:
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=10)
            print(f"{'✅' if response.status_code < 400 else '❌'} {endpoint}: {response.status_code}")
        except Exception as e:
            print(f"❌ {endpoint}: {e}")

    return True

def test_optimized_generator():
    """测试优化的脚本生成器"""
    print("\n" + "=" * 50)
    print("⚡ 测试优化生成器")
    print("=" * 50)

    try:
        import sys
        import os
        sys.path.append('/Users/mac/AITestProject/uitest/backend')

        from ultra_optimized_generator import UltraOptimizedGenerator

        generator = UltraOptimizedGenerator()

        # 测试数据
        test_data = [
            {
                "page_title": "登录页面",
                "ocr_text": "用户名 密码 登录按钮",
                "elements": [
                    {"text": "用户名", "type": "input", "possible_actions": ["type"]},
                    {"text": "密码", "type": "input", "possible_actions": ["type"]},
                    {"text": "登录", "type": "button", "possible_actions": ["click"]}
                ]
            }
        ]

        # 测试不同优化级别
        for level in ["ultra", "micro"]:
            prompt = generator.generate_ultra_compact_script(
                test_data, "web", "登录功能测试", level
            )

            print(f"✅ {level.upper()} 优化: {len(prompt)} 字符")
            print(f"📝 预览: {prompt[:100]}...")

        return True

    except Exception as e:
        print(f"❌ 优化生成器测试失败: {e}")
        return False

def test_ocr_functionality():
    """测试OCR功能"""
    print("\n" + "=" * 50)
    print("🔤 测试OCR功能")
    print("=" * 50)

    try:
        import sys
        import os
        sys.path.append('/Users/mac/AITestProject/uitest/backend')

        # 检查OCR配置
        from app.services.enhanced_ui_analysis import qwen_vl_ocr_client

        # 查找测试图片
        test_image = "/Users/mac/AITestProject/uitest/backend/storage/uploads/ios/4/ios_4_20251118_122216_618885.png"

        if os.path.exists(test_image):
            print(f"📷 测试图片: {test_image}")

            # 执行OCR
            result = qwen_vl_ocr_client.extract_text(test_image)

            if result.get("success"):
                text = result.get("full_text", "")
                print(f"✅ OCR成功: 提取了 {len(text)} 个字符")
                print(f"📝 OCR内容: {text[:100]}...")
                return True
            else:
                print(f"❌ OCR失败: {result.get('error')}")
                return False
        else:
            print(f"❌ 测试图片不存在: {test_image}")
            return False

    except Exception as e:
        print(f"❌ OCR测试失败: {e}")
        return False

def test_docker_containers():
    """测试Docker容器状态"""
    print("\n" + "=" * 50)
    print("🐳 测试Docker容器")
    print("=" * 50)

    import subprocess

    try:
        # 获取容器状态
        result = subprocess.run(
            ["docker-compose", "ps"],
            capture_output=True,
            text=True,
            cwd="/Users/mac/AITestProject/uitest"
        )

        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            # 跳过标题行，统计运行的容器
            running_containers = 0
            for line in lines[2:]:  # 跳过标题和分隔行
                if "Up" in line:
                    running_containers += 1

            print(f"✅ Docker容器状态: {running_containers} 个容器正在运行")

            # 检查关键容器
            key_containers = ["backend", "mysql", "redis", "minio"]
            for container in key_containers:
                if container.lower() in result.stdout.lower():
                    print(f"✅ {container.capitalize()}: 运行中")
                else:
                    print(f"❌ {container.capitalize()}: 未运行")

            return running_containers >= 4  # 至少4个关键容器运行
        else:
            print(f"❌ Docker ps命令失败: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ Docker容器检查失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 Docker环境集成测试")
    print(f"⏰ 测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    results = []

    # 运行各项测试
    results.append(("Docker容器", test_docker_containers()))
    results.append(("后端API", test_backend_api()))
    results.append(("OCR功能", test_ocr_functionality()))
    results.append(("优化生成器", test_optimized_generator()))

    # 生成报告
    print("\n" + "=" * 50)
    print("📊 测试结果汇总")
    print("=" * 50)

    passed = 0
    total = len(results)

    for test_name, success in results:
        status = "✅ 通过" if success else "❌ 失败"
        print(f"{test_name:12} {status}")
        if success:
            passed += 1

    success_rate = (passed / total * 100) if total > 0 else 0
    print(f"\n总体结果: {passed}/{total} ({success_rate:.1f}%)")

    if success_rate >= 75:
        print("🎉 Docker环境部署成功！")
        return True
    else:
        print("⚠️  Docker环境存在问题，需要检查配置")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)