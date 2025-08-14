#!/usr/bin/env python3
"""
测试LangGraph服务器启动和Studio访问
"""

import subprocess
import time
import requests
import webbrowser
import os
import signal
import sys


def start_langgraph_server():
    """启动LangGraph服务器"""
    print("🚀 启动LangGraph服务器...")
    
    env = os.environ.copy()
    
    proc = subprocess.Popen(
        ["langgraph", "dev", "--no-browser"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        preexec_fn=os.setsid  # 创建新进程组
    )
    
    return proc


def wait_for_server_ready(port=2024, timeout=60):
    """等待服务器完全启动"""
    print(f"⏳ 等待服务器完全启动...")
    
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            # 测试文档端点
            response = requests.get(f"http://127.0.0.1:{port}/docs", timeout=3)
            if response.status_code == 200:
                print("✅ 服务器文档端点可访问")
                
                # 等待assistant注册完成
                time.sleep(2)
                try:
                    assistants_response = requests.get(f"http://127.0.0.1:{port}/assistants", timeout=3)
                    if assistants_response.status_code == 200:
                        assistants = assistants_response.json()
                        print(f"✅ 发现 {len(assistants)} 个assistants")
                        return True
                    else:
                        print(f"⏳ Assistants端点状态: {assistants_response.status_code}")
                except:
                    print("⏳ Assistants端点还未就绪...")
                    
        except requests.RequestException:
            pass
        
        print(".", end="", flush=True)
        time.sleep(2)
    
    print("\n❌ 服务器启动超时")
    return False


def test_studio_access():
    """测试Studio访问"""
    print("\n🧪 测试Studio访问...")
    
    studio_url = "https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024"
    
    print(f"🔗 Studio地址: {studio_url}")
    print("📝 使用说明:")
    print("   1. 在Studio中选择assistant或创建新会话")
    print("   2. 输入消息: '启动多Agent协作系统'")
    print("   3. 观察多Agent协作过程")
    
    try:
        # 尝试打开浏览器
        webbrowser.open(studio_url)
        print("✅ 浏览器已打开Studio页面")
    except:
        print("⚠️ 无法自动打开浏览器，请手动访问上述地址")
    
    return studio_url


def main():
    """主函数"""
    print("=" * 60)
    print("🎯 LangGraph多Agent系统 - Studio访问测试")
    print("=" * 60)
    
    # 启动服务器
    proc = start_langgraph_server()
    
    try:
        # 等待服务器就绪
        if wait_for_server_ready():
            
            # 测试Studio访问
            studio_url = test_studio_access()
            
            print(f"\n✅ 系统已就绪！")
            print(f"📍 本地API: http://127.0.0.1:2024")
            print(f"🎨 LangGraph Studio: {studio_url}")
            print(f"📚 API文档: http://127.0.0.1:2024/docs")
            
            print(f"\n🎯 在Studio中测试多Agent系统:")
            print(f"   消息输入: 启动多Agent协作系统")
            
            print(f"\n按Ctrl+C退出...")
            
            # 保持服务器运行
            try:
                proc.wait()
            except KeyboardInterrupt:
                print(f"\n收到退出信号...")
                
        else:
            print(f"\n❌ 服务器启动失败")
            
            # 显示服务器输出用于调试
            print(f"\n📋 服务器输出:")
            try:
                stdout, _ = proc.communicate(timeout=3)
                print(stdout[-1000:])  # 显示最后1000个字符
            except:
                print("无法获取服务器输出")
    
    finally:
        # 清理进程
        print(f"\n🛑 停止服务器...")
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            proc.wait(timeout=5)
        except:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except:
                pass
        
        print("✅ 清理完成")


if __name__ == "__main__":
    main()