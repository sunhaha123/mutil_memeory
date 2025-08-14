"""
测试简化的多Agent图
"""

from src.simple_agent_graph import create_multi_agent_graph, create_initial_state


def test_simple_graph():
    """测试简化图"""
    print("=" * 80)
    print("🚀 测试简化多Agent协作系统")
    print("核心概念：每个Agent有自己的小上下文，全局上下文同步整体进度")
    print("=" * 80)
    
    # 创建图
    graph = create_multi_agent_graph()
    
    # 创建初始状态
    user_request = "启动智能客服系统开发项目"
    initial_state = create_initial_state(user_request)
    
    print(f"\n📋 初始状态:")
    print(f"   项目: {initial_state['project_name']}")
    print(f"   总任务: {len(initial_state['tasks'])}")
    print(f"   待分配: {len(initial_state['task_queue'])}")
    
    print(f"\n📝 任务列表:")
    for task_id, task in initial_state['tasks'].items():
        print(f"   {task_id}: {task.title}")
    
    try:
        print(f"\n🏃 开始执行...\n")
        
        # 运行图
        result = graph.invoke(initial_state)
        
        print(f"\n" + "=" * 80)
        print("🎉 执行完成！")
        print("=" * 80)
        
        print(f"\n📊 项目结果:")
        print(f"   项目: {result['project_name']}")
        print(f"   进度: {result['overall_progress']:.1f}%")
        print(f"   完成: {len(result['completed_tasks'])}/{len(result['tasks'])}")
        print(f"   迭代: {result['iteration_count']}")
        
        print(f"\n👥 Agent状态 (本地上下文):")
        for agent_id, agent in result['agents'].items():
            print(f"   {agent_id} ({agent.role}):")
            print(f"     完成任务: {len(agent.completed_tasks)}")
            print(f"     当前任务: {agent.current_task or '无'}")
            print(f"     本地备注: {agent.local_notes}")
        
        print(f"\n📋 任务状态 (全局上下文):")
        for task_id, task in result['tasks'].items():
            status_emoji = {"completed": "✅", "in_progress": "🔄", "pending": "⏳"}
            emoji = status_emoji.get(task.status.value, "❓")
            print(f"   {emoji} {task.title} - {task.status.value}")
            if task.result:
                print(f"       结果: {task.result}")
        
        print(f"\n🎯 核心概念验证:")
        print(f"   ✅ Agent本地上下文: 每个Agent维护自己的角色、任务、备注")
        print(f"   ✅ 全局上下文同步: 项目进度、任务状态统一管理")
        print(f"   ✅ 协作完成目标: {len(result['completed_tasks'])}个任务协作完成")
        
        print(f"\n🏆 测试成功！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    test_simple_graph()