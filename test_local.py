"""
本地测试脚本 - 在使用langgraph dev之前先本地测试
"""

from src.multi_agent_graph import create_multi_agent_graph, create_initial_state
import json


def test_local():
    """本地测试多Agent系统"""
    print("=== 本地测试多Agent协作系统 ===")
    
    # 创建图
    graph = create_multi_agent_graph()
    
    # 创建初始状态
    user_request = "启动智能客服系统开发项目，请协调团队完成所有开发和测试任务"
    initial_state = create_initial_state(user_request)
    
    print(f"初始化状态:")
    print(f"- 项目名称: {initial_state['project_name']}")
    print(f"- 项目阶段: {initial_state['project_phase']}")
    print(f"- 总任务数: {len(initial_state['tasks'])}")
    print(f"- 待分配任务: {len(initial_state['task_queue'])}")
    
    try:
        # 运行图
        print("\n开始执行多Agent协作...")
        result = graph.invoke(initial_state)
        
        print("\n=== 执行结果 ===")
        print(f"项目进度: {result['overall_progress']:.1f}%")
        print(f"项目阶段: {result['project_phase']}")
        print(f"已完成任务: {len(result['completed_tasks'])}/{len(result['tasks'])}")
        
        print(f"\n=== Agent状态 ===")
        for agent_id, agent in result['agents'].items():
            print(f"{agent_id} ({agent.role.value}):")
            print(f"  - 已完成: {len(agent.completed_tasks)} 个任务")
            print(f"  - 经验等级: {agent.experience_level}")
            print(f"  - 当前状态: {'工作中' if agent.current_task else '空闲'}")
        
        print(f"\n=== 系统消息 ===")
        for msg in result['system_messages'][-5:]:  # 显示最后5条
            print(f"  {msg}")
        
        print(f"\n=== 最终对话 ===")
        if result['messages']:
            final_message = result['messages'][-1]
            print(f"[{final_message.name}]: {final_message.content[:200]}...")
        
        print("\n✅ 本地测试成功完成！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    test_local()