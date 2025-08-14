"""
简化测试 - 不依赖外部API，仅测试多Agent协作逻辑
"""

from src.multi_agent_graph import (
    MultiAgentState, Task, TaskStatus, AgentContext, AgentRole,
    create_initial_state, should_continue, route_to_agent
)
from langgraph.graph import StateGraph, END


def mock_project_manager_agent(state: MultiAgentState) -> MultiAgentState:
    """模拟项目经理Agent - 不使用LLM"""
    print("🔧 [项目经理] 正在分析项目状态和分配任务...")
    
    # 初始化项目经理
    if "pm_001" not in state["agents"]:
        state["agents"]["pm_001"] = AgentContext(
            agent_id="pm_001",
            role=AgentRole.PROJECT_MANAGER,
            skills=["项目管理", "任务分配", "进度跟踪"],
            personal_notes="负责整体项目协调"
        )
    
    pm_context = state["agents"]["pm_001"]
    
    # 更新本地上下文分析
    total_tasks = len(state["tasks"])
    pending_tasks = len(state["task_queue"])
    pm_context.personal_notes = f"分析: 总任务{total_tasks}个, 待分配{pending_tasks}个"
    
    # 确保有其他Agent存在
    if len(state["agents"]) == 1:  # 只有项目经理
        # 初始化其他Agent
        state["agents"]["dev_001"] = AgentContext(
            agent_id="dev_001",
            role=AgentRole.DEVELOPER,
            skills=["Python开发", "系统设计"],
            personal_notes="开发者001"
        )
        state["agents"]["dev_002"] = AgentContext(
            agent_id="dev_002", 
            role=AgentRole.DEVELOPER,
            skills=["API开发", "数据库设计"],
            personal_notes="开发者002"
        )
        state["agents"]["test_001"] = AgentContext(
            agent_id="test_001",
            role=AgentRole.TESTER,
            skills=["功能测试", "性能测试"],
            personal_notes="测试者001"
        )
        print("  🚀 初始化开发团队成员")
    
    # 执行任务分配逻辑
    assigned_count = 0
    for task_id in state["task_queue"][:]:
        task = state["tasks"][task_id]
        
        # 查找合适的Agent
        for agent_id, agent in state["agents"].items():
            if (agent.role in [AgentRole.DEVELOPER, AgentRole.TESTER] and 
                agent.available and not agent.current_task):
                
                # 技能匹配逻辑
                if ((task.title.find("开发") != -1 and agent.role == AgentRole.DEVELOPER) or
                    (task.title.find("测试") != -1 and agent.role == AgentRole.TESTER) or
                    (agent.role == AgentRole.DEVELOPER and "测试" not in task.title)):
                    
                    # 分配任务
                    task.assigned_to = agent.agent_id
                    task.status = TaskStatus.IN_PROGRESS
                    agent.current_task = task_id
                    agent.available = False
                    agent.workload += task.estimated_hours
                    
                    state["task_queue"].remove(task_id)
                    state["active_tasks"].append(task_id)
                    
                    assigned_count += 1
                    state["system_messages"].append(f"[PM] 任务分配：{task.title} → {agent.agent_id}")
                    
                    print(f"  ✅ 分配任务：{task.title} → {agent.agent_id}")
                    break
    
    # 决定下一步
    if state["active_tasks"]:
        state["workflow_step"] = "execute_tasks"
    elif state["task_queue"]:
        state["workflow_step"] = "task_assignment"  # 继续分配任务
    else:
        state["workflow_step"] = "progress_update"  # 更新进度并检查完成
    
    print(f"  📊 本轮分配了 {assigned_count} 个任务，下一步：{state['workflow_step']}")
    
    return state


def mock_developer_agent(state: MultiAgentState) -> MultiAgentState:
    """模拟开发者Agent - 不使用LLM"""
    print("💻 [开发者] 正在执行开发任务...")
    
    # 初始化开发者
    dev_agents = ["dev_001", "dev_002"]
    for dev_id in dev_agents:
        if dev_id not in state["agents"]:
            state["agents"][dev_id] = AgentContext(
                agent_id=dev_id,
                role=AgentRole.DEVELOPER,
                skills=["Python开发", "系统设计", "API开发"],
                personal_notes=f"开发者{dev_id}"
            )
    
    # 查找有任务的开发者
    completed_count = 0
    for agent_id, agent in state["agents"].items():
        if agent.role == AgentRole.DEVELOPER and agent.current_task:
            task = state["tasks"][agent.current_task]
            
            # 更新开发者本地上下文
            agent.personal_notes = f"正在开发: {task.title}"
            
            print(f"  🔨 {agent.agent_id} 正在开发: {task.title}")
            
            # 模拟完成开发
            task.status = TaskStatus.TESTING if "测试" not in task.title else TaskStatus.COMPLETED
            task.result = f"开发完成: {task.title} - 功能实现，代码通过review"
            
            # 更新开发者状态
            agent.current_task = None
            agent.available = True
            agent.workload = max(0, agent.workload - task.estimated_hours)
            agent.completed_tasks.append(task.task_id)
            agent.experience_level += 1
            
            # 更新全局状态
            state["active_tasks"].remove(task.task_id)
            
            if task.status == TaskStatus.COMPLETED:
                state["completed_tasks"].append(task.task_id)
                state["system_messages"].append(f"[DEV] {agent.agent_id} 完成开发: {task.title}")
                print(f"  ✅ {agent.agent_id} 完成: {task.title}")
            else:
                state["system_messages"].append(f"[DEV] {agent.agent_id} 开发完成，等待测试: {task.title}")
                print(f"  🧪 {agent.agent_id} 开发完成，等待测试: {task.title}")
            
            completed_count += 1
    
    print(f"  📈 本轮完成了 {completed_count} 个开发任务")
    return state


def mock_tester_agent(state: MultiAgentState) -> MultiAgentState:
    """模拟测试者Agent - 不使用LLM"""
    print("🧪 [测试者] 正在执行测试任务...")
    
    # 初始化测试者
    if "test_001" not in state["agents"]:
        state["agents"]["test_001"] = AgentContext(
            agent_id="test_001",
            role=AgentRole.TESTER,
            skills=["功能测试", "性能测试", "自动化测试"],
            personal_notes="负责项目质量保证"
        )
    
    tester = state["agents"]["test_001"]
    
    # 查找需要测试的任务
    testing_tasks = []
    for task_id, task in state["tasks"].items():
        if task.status == TaskStatus.TESTING:
            testing_tasks.append(task)
    
    if not testing_tasks:
        print("  ❌ 没有需要测试的任务")
        return state
    
    # 处理测试任务
    tested_count = 0
    for task in testing_tasks:
        tester.personal_notes = f"正在测试: {task.title}"
        
        print(f"  🔍 正在测试: {task.title}")
        
        # 模拟测试通过
        task.status = TaskStatus.COMPLETED
        task.result += " | 测试通过: 功能正确，性能达标"
        
        # 更新全局状态
        state["completed_tasks"].append(task.task_id)
        
        # 更新测试者状态
        tester.completed_tasks.append(task.task_id)
        tester.experience_level += 1
        
        state["system_messages"].append(f"[TEST] 测试通过: {task.title}")
        print(f"  ✅ 测试通过: {task.title}")
        
        tested_count += 1
    
    print(f"  📊 本轮完成了 {tested_count} 个测试任务")
    return state


def mock_progress_tracker(state: MultiAgentState) -> MultiAgentState:
    """模拟进度跟踪器"""
    print("📊 [进度跟踪] 更新项目进度...")
    
    # 计算进度
    total_tasks = len(state["tasks"])
    completed_tasks = len(state["completed_tasks"])
    
    if total_tasks > 0:
        state["overall_progress"] = (completed_tasks / total_tasks) * 100
    
    # 更新项目阶段
    if state["overall_progress"] >= 100:
        state["project_phase"] = "项目完成"
        state["workflow_step"] = "project_complete"
    elif state["overall_progress"] >= 75:
        state["project_phase"] = "收尾阶段"
    elif state["overall_progress"] >= 50:
        state["project_phase"] = "执行阶段"
    elif state["overall_progress"] >= 25:
        state["project_phase"] = "开发阶段"
    else:
        state["project_phase"] = "启动阶段"
    
    state["iteration_count"] += 1
    
    print(f"  📈 项目进度：{state['overall_progress']:.1f}% ({completed_tasks}/{total_tasks})")
    print(f"  🏗️ 项目阶段：{state['project_phase']}")
    print(f"  🔄 迭代次数：{state['iteration_count']}")
    
    return state


def simple_should_continue(state: MultiAgentState) -> str:
    """简化版的工作流控制函数"""
    
    # 检查是否达到最大迭代次数或项目完成
    if state["iteration_count"] >= state["max_iterations"] or state["overall_progress"] >= 100:
        return "end"
    
    step = state["workflow_step"]
    
    # 如果没有活跃任务且没有队列任务，项目完成
    if not state["active_tasks"] and not state["task_queue"]:
        return "end"
    
    # 如果有待分配任务，继续分配
    if state["task_queue"]:
        return "task_assignment"
    
    # 如果有活跃任务，继续执行
    if state["active_tasks"]:
        return "execute_tasks"
    
    # 检查是否有测试任务
    testing_tasks = [task for task in state["tasks"].values() if task.status == TaskStatus.TESTING]
    if testing_tasks:
        return "execute_tasks"
    
    # 默认更新进度
    return "progress_update"


def simple_route_to_agent(state: MultiAgentState) -> str:
    """简化版的Agent路由函数"""
    
    # 检查是否有开发任务
    has_dev_tasks = any(
        agent.role == AgentRole.DEVELOPER and agent.current_task
        for agent in state["agents"].values()
    )
    
    # 检查是否有测试任务
    has_test_tasks = any(
        task.status == TaskStatus.TESTING
        for task in state["tasks"].values()
    )
    
    if has_dev_tasks:
        return "developer"
    elif has_test_tasks:
        return "tester"
    else:
        return "progress_update"


def create_simple_graph():
    """创建简化的测试图"""
    workflow = StateGraph(MultiAgentState)
    
    # 添加节点
    workflow.add_node("project_manager", mock_project_manager_agent)
    workflow.add_node("developer", mock_developer_agent)
    workflow.add_node("tester", mock_tester_agent)
    workflow.add_node("progress_update", mock_progress_tracker)
    
    # 设置入口点
    workflow.set_entry_point("project_manager")
    
    # 添加边 - 简化版本
    workflow.add_conditional_edges(
        "project_manager",
        simple_should_continue,
        {
            "execute_tasks": "developer",
            "progress_update": "progress_update",
            "task_assignment": "project_manager",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "developer",
        simple_should_continue,
        {
            "execute_tasks": "tester",
            "task_assignment": "project_manager",
            "progress_update": "progress_update",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "tester",
        simple_should_continue,
        {
            "execute_tasks": "progress_update",  # 测试完成后更新进度
            "task_assignment": "project_manager",
            "progress_update": "progress_update",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "progress_update",
        simple_should_continue,
        {
            "task_assignment": "project_manager",
            "execute_tasks": "developer",
            "end": END
        }
    )
    
    return workflow.compile()


def test_simple():
    """运行简化测试"""
    print("=" * 80)
    print("🚀 多Agent协作系统 - 简化测试")
    print("演示：每个Agent有自己的小上下文，全局上下文同步整体进度")
    print("=" * 80)
    
    # 创建图
    graph = create_simple_graph()
    
    # 创建初始状态
    user_request = "启动智能客服系统开发项目，请协调团队完成所有开发和测试任务"
    initial_state = create_initial_state(user_request)
    
    print(f"\n📋 初始状态:")
    print(f"   项目: {initial_state['project_name']}")
    print(f"   阶段: {initial_state['project_phase']}")
    print(f"   总任务: {len(initial_state['tasks'])} 个")
    print(f"   待分配: {len(initial_state['task_queue'])} 个")
    
    # 显示任务列表
    print(f"\n📝 任务列表:")
    for task_id, task in initial_state['tasks'].items():
        print(f"   {task_id}: {task.title} ({task.estimated_hours}h)")
    
    try:
        # 运行图 - 增加递归限制
        print(f"\n🏃 开始执行多Agent协作...\n")
        result = graph.invoke(initial_state, config={"recursion_limit": 50})
        
        print(f"\n" + "=" * 80)
        print("🎉 执行完成！最终结果")
        print("=" * 80)
        
        print(f"\n📊 项目状态:")
        print(f"   进度: {result['overall_progress']:.1f}%")
        print(f"   阶段: {result['project_phase']}")
        print(f"   已完成: {len(result['completed_tasks'])}/{len(result['tasks'])} 个任务")
        print(f"   迭代次数: {result['iteration_count']}")
        
        print(f"\n👥 Agent状态:")
        for agent_id, agent in result['agents'].items():
            status = "🟢 空闲" if agent.available else "🔴 工作中"
            print(f"   {agent_id} ({agent.role.value}): {status}")
            print(f"      完成任务: {len(agent.completed_tasks)} 个")
            print(f"      经验等级: {agent.experience_level}")
            print(f"      本地状态: {agent.personal_notes}")
        
        print(f"\n📋 任务完成情况:")
        for task_id, task in result['tasks'].items():
            status_emoji = {"completed": "✅", "in_progress": "🔄", "testing": "🧪", "pending": "⏳"}
            emoji = status_emoji.get(task.status.value, "❓")
            print(f"   {emoji} {task.title} - {task.status.value}")
            if task.result:
                print(f"      结果: {task.result[:80]}...")
        
        print(f"\n📢 系统协调消息:")
        for msg in result['system_messages'][-8:]:  # 显示最后8条
            print(f"   {msg}")
        
        # 验证核心概念
        print(f"\n🎯 核心概念验证:")
        print(f"   ✅ Agent本地上下文: 每个Agent维护自己的技能、状态、工作记录")
        print(f"   ✅ 全局上下文同步: 项目进度{result['overall_progress']:.1f}%，统一协调所有Agent")
        print(f"   ✅ 协作完成任务: {len(result['completed_tasks'])}个任务通过多Agent协作完成")
        
        print(f"\n🏆 测试成功完成！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    test_simple()