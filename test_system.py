#!/usr/bin/env python3
"""PDF扫描智能纠偏系统 - 集成测试脚本"""
import requests
import json
import sys
import os

BASE_URL = "http://localhost:8000"


def test_system():
    print("=" * 70)
    print("   PDF扫描纠偏系统 - 自动化测试")
    print("=" * 70)

    print("\n[1] 检查服务状态...")
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=5)
        if r.status_code == 200:
            print("    OK 后端服务运行正常")
        else:
            print(f"    FAIL 服务异常: {r.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("    FAIL 无法连接到后端服务 (http://localhost:8000)")
        print("    -> 请确保后端服务已启动")
        print("    -> 运行: python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000")
        return False

    print("\n[2] 检查前端页面...")
    try:
        r = requests.get(f"{BASE_URL}/", timeout=5)
        if r.status_code == 200:
            print("    OK 前端页面可访问 (http://localhost:8000)")
        else:
            print(f"    FAIL 前端页面异常: {r.status_code}")
    except requests.exceptions.ConnectionError:
        print("    FAIL 无法访问前端页面")

    print("\n[3] 测试上传和处理流程...")
    test_pdf = None
    for candidate in ['test_samples/normal_text.pdf', 'test_samples/sample.pdf', 'test_samples/test.pdf']:
        if os.path.exists(candidate):
            test_pdf = candidate
            break

    if not test_pdf:
        print("    SKIP 未找到测试PDF文件，请在 test_samples/ 目录放置测试文件")
        print("\n" + "=" * 70)
        print("   基础检查完成! (上传测试已跳过)")
        print("=" * 70)
        print("\n访问地址: http://localhost:8000")
        return True

    try:
        with open(test_pdf, 'rb') as f:
            r = requests.post(f"{BASE_URL}/api/upload", files={'file': f}, timeout=30)
        data = r.json()
        task_id = data['task_id']
        print(f"    OK 上传成功 (task_id: {task_id[:8]}..., {data.get('total_pages', '?')}页)")

        print("    -> 等待处理完成...")
        r = requests.get(f"{BASE_URL}/api/progress/{task_id}", stream=True, timeout=120)
        for line in r.iter_lines():
            if line:
                decoded = line.decode('utf-8')
                if decoded.startswith('data: '):
                    try:
                        event = json.loads(decoded[6:])
                        if event.get('event') == 'complete':
                            print("    OK 处理完成")
                            break
                        if event.get('event') == 'error':
                            print(f"    FAIL 错误: {event.get('message')}")
                            return False
                        if event.get('event') == 'progress':
                            step = event.get('step_name', '?')
                            progress = event.get('progress', '')
                            print(f"      步骤 {event.get('step')}: {step} [{event.get('status')}] {progress}")
                    except json.JSONDecodeError:
                        pass

        print("    -> 测试下载...")
        r = requests.get(f"{BASE_URL}/api/download/{task_id}", timeout=10)
        if r.status_code == 200:
            os.makedirs('output', exist_ok=True)
            with open('output/test_result.pdf', 'wb') as f:
                f.write(r.content)
            print(f"    OK 下载成功 ({len(r.content):,} bytes)")
        else:
            print(f"    FAIL 下载失败: {r.status_code}")

    except Exception as e:
        print(f"    FAIL 测试失败: {e}")
        return False

    print("\n" + "=" * 70)
    print("   测试完成!")
    print("=" * 70)
    print("\n访问地址: http://localhost:8000")
    return True


if __name__ == "__main__":
    success = test_system()
    sys.exit(0 if success else 1)
