#!/usr/bin/env python3
import requests
import json
import sys

BASE_URL = "http://localhost:8000"

def test_system():
    print("=" * 70)
    print("   PDF扫描纠偏系统 - 自动化测试")
    print("=" * 70)

    print("\n[1] 检查服务状态...")
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=5)
        if r.status_code == 200:
            print("    ✓ 后端服务运行正常")
        else:
            print(f"    ✗ 服务异常: {r.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("    ✗ 无法连接到后端服务 (http://localhost:8000)")
        print("    → 请确保后端服务已启动")
        print("    → 运行: cd /workspace/pdf-scan-fixer && python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000")
        return False

    print("\n[2] 检查前端服务...")
    try:
        r = requests.get("http://localhost:8080", timeout=5)
        if r.status_code == 200:
            print("    ✓ 前端服务运行正常 (http://localhost:8080)")
        else:
            print(f"    ✗ 前端服务异常")
    except requests.exceptions.ConnectionError:
        print("    ✗ 无法连接到前端服务 (http://localhost:8080)")
        print("    → 请启动前端服务")
        print("    → 运行: cd /workspace/pdf-scan-fixer/frontend && python -m http.server 8080 --bind 0.0.0.0")

    print("\n[3] 测试上传和处理流程...")
    try:
        with open('test_samples/normal_text.pdf', 'rb') as f:
            r = requests.post(f"{BASE_URL}/api/upload", files={'file': f}, timeout=10)
        data = r.json()
        task_id = data['task_id']
        print(f"    ✓ 上传成功 (task_id: {task_id[:8]}...)")

        print("    → 等待处理完成...")
        r = requests.get(f"{BASE_URL}/api/progress/{task_id}", stream=True, timeout=60)
        for line in r.iter_lines():
            if line:
                decoded = line.decode('utf-8')
                if decoded.startswith('data: '):
                    try:
                        event = json.loads(decoded[6:])
                        if event.get('event') == 'complete':
                            print("    ✓ 处理完成")
                            break
                        if event.get('event') == 'error':
                            print(f"    ✗ 错误: {event.get('message')}")
                            return False
                    except:
                        pass

        print("    → 测试下载...")
        r = requests.get(f"{BASE_URL}/api/download/{task_id}", timeout=10)
        if r.status_code == 200:
            with open('output/test_result.pdf', 'wb') as f:
                f.write(r.content)
            print(f"    ✓ 下载成功 ({len(r.content):,} bytes)")
        else:
            print(f"    ✗ 下载失败: {r.status_code}")

    except Exception as e:
        print(f"    ✗ 测试失败: {e}")
        return False

    print("\n" + "=" * 70)
    print("   测试完成!")
    print("=" * 70)
    print("\n访问地址:")
    print("  前端: http://localhost:8080")
    print("  后端: http://localhost:8000")
    print("\n如需重启服务:")
    print("  后端: cd /workspace/pdf-scan-fixer && python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000")
    print("  前端: cd /workspace/pdf-scan-fixer/frontend && python -m http.server 8080 --bind 0.0.0.0")
    return True

if __name__ == "__main__":
    success = test_system()
    sys.exit(0 if success else 1)
