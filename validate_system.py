"""
系统验证脚本 - 确保LangGraph多Agent系统可以正常工作
"""

import json
import os
from src.simple_agent_graph import create_multi_agent_graph, create_initial_state


def validate_configuration():
    """验证配置文件"""
    print("🔧 验证配置文件...")
    
    # 检查langgraph.json
    if not os.path.exists("langgraph.json"):
        print("❌ langgraph.json 不存在")
        return False
    
    with open("langgraph.json", "r") as f:
        config = json.load(f)
    
    if "graphs" not in config:
        print("❌ langgraph.json 缺少 graphs 配置")
        return False
    
    if "multi_agent_system" not in config["graphs"]:
        print("❌ 缺少 multi_agent_system 图配置")
        return False
    
    print("✅ 配置文件验证通过")
    return True


def validate_environment():
    """验证环境变量"""
    print("🔧 验证环境变量...")
    
    if not os.path.exists(".env"):
        print("❌ .env 文件不存在")
        return False
    
    required_vars = ["ANTHROPIC_API_KEY"]
    missing_vars = []
    
    with open(".env", "r") as f:
        env_content = f.read()
        for var in required_vars:
            if var not in env_content:
                missing_vars.append(var)
    
    if missing_vars:
        print(f"❌ 缺少环境变量: {missing_vars}")
        return False
    
    print("✅ 环境变量验证通过")
    return True


def validate_graph_execution():
    """验证图执行"""
    print("🔧 验证图执行...")
    
    try:
        # 创建图
        graph = create_multi_agent_graph()
        
        # 创建测试状态
        initial_state = create_initial_state("验证系统运行")
        
        # 运行图
        result = graph.invoke(initial_state)
        
        # 验证结果
        if not result:
            print("❌ 图执行失败，无返回结果")
            return False
        
        if len(result["completed_tasks"]) != len(result["tasks"]):
            print(f"❌ 任务未全部完成: {len(result['completed_tasks'])}/{len(result['tasks'])}")
            return False
        
        if len(result["agents"]) < 2:
            print(f"❌ Agent数量不足: {len(result['agents'])}")
            return False
        
        print("✅ 图执行验证通过")
        return True
        
    except Exception as e:
        print(f"❌ 图执行出错: {e}")
        return False


def validate_agent_contexts():
    """验证Agent上下文管理"""
    print("🔧 验证Agent上下文管理...")
    
    try:
        graph = create_multi_agent_graph()
        initial_state = create_initial_state("测试上下文管理")
        result = graph.invoke(initial_state)
        
        # 验证每个Agent都有本地上下文
        for agent_id, agent in result["agents"].items():
            if not hasattr(agent, 'local_notes'):
                print(f"❌ Agent {agent_id} 缺少本地上下文")
                return False
            
            if not hasattr(agent, 'completed_tasks'):
                print(f"❌ Agent {agent_id} 缺少任务历史")
                return False
        
        # 验证全局上下文存在
        global_fields = ["project_name", "overall_progress", "tasks", "completed_tasks"]
        for field in global_fields:
            if field not in result:
                print(f"❌ 缺少全局上下文字段: {field}")
                return False
        
        print("✅ Agent上下文管理验证通过")
        return True
        
    except Exception as e:
        print(f"❌ 上下文管理验证出错: {e}")
        return False


def validate_collaboration():
    """验证协作机制"""
    print("🔧 验证协作机制...")
    
    try:
        graph = create_multi_agent_graph()
        initial_state = create_initial_state("测试协作机制")
        result = graph.invoke(initial_state)
        
        # 验证任务分配机制
        task_assigned = False
        for task in result["tasks"].values():
            if task.assigned_to:
                task_assigned = True
                break
        
        if not task_assigned:
            print("❌ 任务分配机制失效")
            return False
        
        # 验证Agent协作
        multiple_agents_worked = len([
            agent for agent in result["agents"].values() 
            if len(agent.completed_tasks) > 0
        ]) > 1
        
        if not multiple_agents_worked:
            print("❌ 多Agent协作机制失效")
            return False
        
        print("✅ 协作机制验证通过")
        return True
        
    except Exception as e:
        print(f"❌ 协作机制验证出错: {e}")
        return False


def main():
    """主验证流程"""
    print("=" * 80)
    print("🚀 LangGraph多Agent系统验证")
    print("验证核心概念：每个Agent有自己的小上下文，全局上下文同步整体进度")
    print("=" * 80)
    
    validations = [
        ("配置文件", validate_configuration),
        ("环境变量", validate_environment),
        ("图执行", validate_graph_execution),
        ("上下文管理", validate_agent_contexts),
        ("协作机制", validate_collaboration)
    ]
    
    all_passed = True
    
    for name, validator in validations:
        print(f"\n📋 {name}验证:")
        if not validator():
            all_passed = False
            print(f"💥 {name}验证失败")
        else:
            print(f"🎉 {name}验证成功")
    
    print("\n" + "=" * 80)
    if all_passed:
        print("🎊 所有验证通过！系统可以使用 'langgraph dev' 启动")
        print("\n📋 启动步骤:")
        print("1. 运行命令: langgraph dev --port 6007")
        print("2. 访问地址: http://localhost:6007")
        print("3. 选择图表: multi_agent_system")
        print("4. 输入消息: 启动多Agent协作系统")
        print("5. 观察多Agent协作过程")
        
        print("\n🎯 预期效果:")
        print("- 项目经理分析项目状态并分配任务")
        print("- 开发和测试团队执行具体任务")
        print("- 系统跟踪整体项目进度")
        print("- 所有Agent通过协作完成项目目标")
        
    else:
        print("❌ 验证失败，请检查错误信息并修复")
    
    return all_passed


if __name__ == "__main__":
    main()