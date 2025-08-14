"""
简化的多Agent协作图 - 用于LangGraph Dev演示

核心概念：每个Agent有自己的小上下文，全局上下文同步整体进度
"""

import os
from typing import Annotated, Dict, List, Optional, TypedDict
from dataclasses import dataclass, field
from enum import Enum
import operator
from dotenv import load_dotenv

from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_anthropic import ChatAnthropic

# 加载环境变量
load_dotenv()


class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


@dataclass
class Task:
    task_id: str
    title: str
    status: TaskStatus = TaskStatus.PENDING
    assigned_to: Optional[str] = None
    result: Optional[str] = None


@dataclass
class AgentContext:
    """Agent本地上下文"""
    agent_id: str
    role: str
    current_task: Optional[str] = None
    completed_tasks: List[str] = field(default_factory=list)
    local_notes: str = ""


class SimpleMultiAgentState(TypedDict):
    """简化的多Agent状态"""
    # 全局项目信息
    project_name: str
    overall_progress: float
    
    # 任务管理 (全局上下文)
    tasks: Dict[str, Task]
    task_queue: List[str]
    completed_tasks: List[str]
    
    # Agent管理 (全局上下文)
    agents: Dict[str, AgentContext]
    
    # 工作流控制
    current_step: str
    iteration_count: int
    
    # 通信
    messages: Annotated[List[BaseMessage], operator.add]


def create_llm():
    """创建LLM实例"""
    try:
        return ChatAnthropic(
            model=os.getenv("MODEL_NAME", "claude-3-5-sonnet-20241022"),
            api_key=os.getenv("ANTHROPIC_API_KEY"),
            base_url=os.getenv("BASE_URL"),
            temperature=0.1
        )
    except Exception as e:
        print(f"⚠️ LLM创建失败，使用模拟模式: {e}")
        return None


def project_manager_node(state: SimpleMultiAgentState) -> SimpleMultiAgentState:
    """项目经理节点 - 任务分配和进度跟踪"""
    print("🔧 [项目经理] 分析项目状态...")
    
    # 确保所有必需字段存在
    if "agents" not in state:
        state["agents"] = {}
    if "task_queue" not in state:
        state["task_queue"] = []
    if "completed_tasks" not in state:
        state["completed_tasks"] = []
    if "overall_progress" not in state:
        state["overall_progress"] = 0.0
    if "iteration_count" not in state:
        state["iteration_count"] = 0
    if "tasks" not in state:
        state["tasks"] = {}
        
    # 如果没有任务，初始化默认任务（Studio模式）
    if not state["tasks"]:
        print("  🎯 初始化项目任务...")
        default_tasks = {
            "task1": Task("task1", "开发用户认证模块"),
            "task2": Task("task2", "开发API接口"),
            "task3": Task("task3", "数据库设计"),
            "task4": Task("task4", "测试用户功能"),
            "task5": Task("task5", "系统集成测试")
        }
        state["tasks"] = default_tasks
        state["task_queue"] = list(default_tasks.keys())
        if "project_name" not in state:
            state["project_name"] = "智能客服系统"
    
    # 初始化项目经理的本地上下文
    if "pm" not in state["agents"]:
        state["agents"]["pm"] = AgentContext(
            agent_id="pm",
            role="project_manager",
            local_notes="负责项目协调和任务分配"
        )
    
    pm = state["agents"]["pm"]
    
    # 项目经理的本地分析（小上下文）
    pending_tasks = len(state["task_queue"])
    completed_tasks = len(state["completed_tasks"])
    pm.local_notes = f"本地分析: 待分配{pending_tasks}个，已完成{completed_tasks}个"
    
    # 确保有执行团队
    if "dev" not in state["agents"]:
        state["agents"]["dev"] = AgentContext(agent_id="dev", role="developer")
        state["agents"]["tester"] = AgentContext(agent_id="tester", role="tester")
        print("  👥 初始化执行团队")
    
    # 分配任务到全局上下文
    assigned = 0
    for task_id in state["task_queue"][:]:
        task = state["tasks"][task_id]
        
        # 查找可用的Agent
        for agent_id, agent in state["agents"].items():
            if agent.role in ["developer", "tester"] and not agent.current_task:
                # 分配任务
                task.assigned_to = agent_id
                task.status = TaskStatus.IN_PROGRESS
                agent.current_task = task_id
                
                # 更新全局状态
                state["task_queue"].remove(task_id)
                assigned += 1
                
                print(f"  ✅ 分配任务: {task.title} → {agent_id}")
                break
    
    # 决定下一步
    if any(agent.current_task for agent in state["agents"].values() if agent.role != "project_manager"):
        state["current_step"] = "execute"
    else:
        state["current_step"] = "complete"
    
    print(f"  📊 分配了{assigned}个任务，下一步: {state['current_step']}")
    
    # 使用LLM生成项目状态报告
    llm = create_llm()
    if llm:
        try:
            prompt = f"""项目状态报告：
项目名称：{state['project_name']}
已完成任务：{len(state['completed_tasks'])}/{len(state['tasks'])}
当前进度：{state['overall_progress']:.1f}%

请简短总结项目状态（1-2句话）："""
            
            response = llm.invoke([SystemMessage(content=prompt)])
            pm.local_notes += f" | AI分析: {response.content[:100]}"
        except:
            pm.local_notes += " | AI分析: 无法获取"
    
    state["messages"].append(AIMessage(
        content=f"[项目经理] 分配了{assigned}个任务，项目进度{state['overall_progress']:.1f}%",
        name="project_manager"
    ))
    
    return state


def execution_node(state: SimpleMultiAgentState) -> SimpleMultiAgentState:
    """执行节点 - 开发者和测试者工作"""
    print("💻 [执行团队] 处理分配的任务...")
    
    # 确保所有必需字段存在
    if "agents" not in state:
        state["agents"] = {}
    if "completed_tasks" not in state:
        state["completed_tasks"] = []
    if "tasks" not in state:
        state["tasks"] = {}
    if "messages" not in state:
        state["messages"] = []
    
    completed_count = 0
    
    # 处理所有有任务的Agent
    for agent_id, agent in state["agents"].items():
        if agent.current_task and agent.role in ["developer", "tester"]:
            task = state["tasks"][agent.current_task]
            
            # 更新Agent本地上下文
            agent.local_notes = f"正在处理: {task.title}"
            
            print(f"  🔨 {agent_id} 处理: {task.title}")
            
            # 模拟工作完成
            task.status = TaskStatus.COMPLETED
            task.result = f"{agent.role}完成: {task.title}"
            
            # 更新Agent状态
            agent.completed_tasks.append(task.task_id)
            agent.current_task = None
            agent.local_notes = f"已完成: {task.title}"
            
            # 更新全局状态
            state["completed_tasks"].append(task.task_id)
            completed_count += 1
            
            print(f"  ✅ {agent_id} 完成: {task.title}")
    
    print(f"  📈 本轮完成了{completed_count}个任务")
    
    # 使用LLM生成工作报告
    llm = create_llm()
    if llm and completed_count > 0:
        try:
            prompt = f"团队完成了{completed_count}个任务。请简短评价团队表现（1句话）："
            response = llm.invoke([SystemMessage(content=prompt)])
            
            state["messages"].append(AIMessage(
                content=f"[执行团队] {response.content}",
                name="execution_team"
            ))
        except:
            state["messages"].append(AIMessage(
                content=f"[执行团队] 完成了{completed_count}个任务",
                name="execution_team"
            ))
    
    return state


def progress_node(state: SimpleMultiAgentState) -> SimpleMultiAgentState:
    """进度节点 - 更新全局进度"""
    print("📊 [进度跟踪] 更新项目进度...")
    
    # 确保必需字段存在
    if "completed_tasks" not in state:
        state["completed_tasks"] = []
    if "tasks" not in state:
        state["tasks"] = {}
    if "overall_progress" not in state:
        state["overall_progress"] = 0.0
    if "iteration_count" not in state:
        state["iteration_count"] = 0
    if "task_queue" not in state:
        state["task_queue"] = []
    
    # 计算进度
    total_tasks = len(state["tasks"])
    completed_tasks = len(state["completed_tasks"])
    
    if total_tasks > 0:
        state["overall_progress"] = (completed_tasks / total_tasks) * 100
    
    state["iteration_count"] += 1
    
    print(f"  📈 项目进度: {state['overall_progress']:.1f}% ({completed_tasks}/{total_tasks})")
    
    # 决定下一步
    if state["overall_progress"] >= 100:
        state["current_step"] = "complete"
    elif state.get("task_queue", []):
        state["current_step"] = "assign"
    else:
        state["current_step"] = "complete"
    
    return state


def should_continue(state: SimpleMultiAgentState) -> str:
    """工作流控制"""
    
    # 确保所有必需字段存在
    if "agents" not in state:
        state["agents"] = {}
    if "overall_progress" not in state:
        state["overall_progress"] = 0.0
    if "iteration_count" not in state:
        state["iteration_count"] = 0
    if "task_queue" not in state:
        state["task_queue"] = []
    if "current_step" not in state:
        state["current_step"] = "assign"
    
    agents = state["agents"]
    
    # 检查完成条件
    if (state["overall_progress"] >= 100 or 
        state["iteration_count"] >= 8 or 
        (not state["task_queue"] and not any(agent.current_task for agent in agents.values()))):
        print(f"  🎯 工作流终止: 进度{state['overall_progress']:.1f}%, 迭代{state['iteration_count']}")
        return "end"
    
    # 根据当前步骤和状态决定下一步
    step = state["current_step"]
    
    # 有任务队列且无人工作 -> 分配任务
    if state["task_queue"] and not any(agent.current_task for agent in agents.values()):
        return "project_manager"
    
    # 有人在工作 -> 执行任务
    elif any(agent.current_task for agent in agents.values()):
        return "execution"
    
    # 没有任务队列且无人工作 -> 更新进度
    else:
        return "progress"


def create_multi_agent_graph():
    """创建多Agent协作图"""
    
    workflow = StateGraph(SimpleMultiAgentState)
    
    # 添加节点
    workflow.add_node("project_manager", project_manager_node)
    workflow.add_node("execution", execution_node)
    workflow.add_node("progress", progress_node)
    
    # 设置入口点
    workflow.set_entry_point("project_manager")
    
    # 添加条件边
    workflow.add_conditional_edges(
        "project_manager",
        should_continue,
        {
            "execution": "execution",
            "progress": "progress",
            "project_manager": "project_manager",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "execution",
        should_continue,
        {
            "project_manager": "project_manager",
            "progress": "progress",
            "execution": "execution",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "progress",
        should_continue,
        {
            "project_manager": "project_manager",
            "execution": "execution",
            "progress": "progress",
            "end": END
        }
    )
    
    return workflow.compile()


def create_initial_state(user_input: str) -> SimpleMultiAgentState:
    """创建初始状态"""
    
    tasks = {
        "task1": Task("task1", "开发用户认证模块"),
        "task2": Task("task2", "开发API接口"),
        "task3": Task("task3", "数据库设计"),
        "task4": Task("task4", "测试用户功能"),
        "task5": Task("task5", "系统集成测试")
    }
    
    return {
        "project_name": "智能客服系统",
        "overall_progress": 0.0,
        "tasks": tasks,
        "task_queue": list(tasks.keys()),
        "completed_tasks": [],
        "agents": {},
        "current_step": "assign",
        "iteration_count": 0,
        "messages": [HumanMessage(content=user_input)]
    }


# LangGraph Platform入口点
def create_runnable():
    """创建可运行的多Agent系统"""
    graph = create_multi_agent_graph()
    
    def run_system(inputs: dict):
        user_request = inputs.get("message", "启动多Agent协作系统")
        initial_state = create_initial_state(user_request)
        
        # 确保状态完整性
        if "agents" not in initial_state:
            initial_state["agents"] = {}
        
        result = graph.invoke(initial_state)
        
        return {
            "project_name": result["project_name"],
            "progress": result["overall_progress"],
            "completed_tasks": len(result["completed_tasks"]),
            "total_tasks": len(result["tasks"]),
            "agents_status": {
                agent_id: {
                    "role": agent.role,
                    "completed": len(agent.completed_tasks),
                    "notes": agent.local_notes
                }
                for agent_id, agent in result.get("agents", {}).items()
            },
            "final_message": result["messages"][-1].content if result["messages"] else "系统执行完成"
        }
    
    return run_system