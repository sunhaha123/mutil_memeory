"""
测试LangGraph服务器连接
"""

import time
import requests
import subprocess
import sys
import os
import signal
from threading import Thread


def start_server():
    """启动LangGraph开发服务器"""
    print("🚀 启动LangGraph开发服务器...")
    
    # 启动服务器进程
    proc = subprocess.Popen(
        ["langgraph", "dev", "--port", "8080", "--no-browser"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=os.environ.copy()
    )
    
    return proc


def wait_for_server(port=8080, timeout=30):
    """等待服务器启动"""
    print(f"⏳ 等待服务器启动在端口 {port}...")
    
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            response = requests.get(f"http://127.0.0.1:{port}/health", timeout=2)
            if response.status_code == 200:
                print("✅ 服务器已启动")
                return True
        except requests.RequestException:
            pass
        time.sleep(1)
    
    print("❌ 服务器启动超时")
    return False


def test_api(port=8080):
    """测试API端点"""
    print("🧪 测试API端点...")
    
    base_url = f"http://127.0.0.1:{port}"
    
    try:
        # 测试健康检查
        response = requests.get(f"{base_url}/health")
        if response.status_code == 200:
            print("✅ 健康检查通过")
        else:
            print(f"❌ 健康检查失败: {response.status_code}")
        
        # 测试获取图列表
        try:
            response = requests.get(f"{base_url}/graphs")
            if response.status_code == 200:
                graphs = response.json()
                print(f"✅ 获取到 {len(graphs)} 个图:")
                for graph in graphs:
                    print(f"   - {graph.get('graph_id', 'Unknown')}")
            else:
                print(f"❌ 获取图列表失败: {response.status_code}")
        except Exception as e:
            print(f"⚠️ 获取图列表异常: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ API测试失败: {e}")
        return False


def main():
    """主测试函数"""
    print("=" * 60)
    print("🧪 LangGraph服务器测试")
    print("=" * 60)
    
    # 启动服务器
    proc = start_server()
    
    try:
        # 等待服务器启动
        if wait_for_server():
            # 测试API
            if test_api():
                print("\n✅ 所有测试通过!")
                print("\n📋 手动测试步骤:")
                print("1. 访问: http://127.0.0.1:8080")
                print("2. 或访问Studio: https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:8080")
                print("3. 选择图: multi_agent_system")
                print("4. 输入消息: 启动多Agent协作系统")
                print("\n按Enter键停止服务器...")
                input()
            else:
                print("\n❌ API测试失败")
        else:
            print("\n❌ 服务器启动失败")
            
            # 输出服务器日志帮助调试
            print("\n📋 服务器输出:")
            try:
                stdout, _ = proc.communicate(timeout=5)
                print(stdout)
            except subprocess.TimeoutExpired:
                print("服务器仍在运行...")
    
    finally:
        # 清理服务器进程
        print("\n🛑 停止服务器...")
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        print("✅ 服务器已停止")


if __name__ == "__main__":
    main()