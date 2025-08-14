"""
多Agent协作系统 - LangGraph实现

演示概念：每个Agent有自己的小上下文，但必须有一个全局上下文来同步整体进度，确保大家最终能合力完成任务

系统设计：
1. Agent本地上下文：每个Agent维护自己的状态、技能、工作记录
2. 全局上下文：项目进度、任务队列、Agent协调信息
3. 同步机制：Agent通过全局状态协调工作

场景：软件开发项目管理
- 项目经理：分配任务、跟踪进度
- 开发者：实现功能、代码开发  
- 测试者：质量保证、测试验证
"""

import os
from typing import Annotated, Dict, List, Optional, TypedDict, Literal
from typing_extensions import TypedDict
from dataclasses import dataclass, field
from enum import Enum
import operator
import json
from dotenv import load_dotenv

from langgraph.graph import StateGraph, END
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_anthropic import ChatAnthropic

# 加载环境变量
load_dotenv()


# ==================== 数据模型 ====================

class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress" 
    TESTING = "testing"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class AgentRole(Enum):
    PROJECT_MANAGER = "project_manager"
    DEVELOPER = "developer"
    TESTER = "tester"


@dataclass
class Task:
    """任务定义"""
    task_id: str
    title: str
    description: str
    assigned_to: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 1
    estimated_hours: int = 1
    dependencies: List[str] = field(default_factory=list)
    result: Optional[str] = None


@dataclass
class AgentContext:
    """Agent本地上下文 - 每个Agent的私有状态"""
    agent_id: str
    role: AgentRole
    current_task: Optional[str] = None
    skills: List[str] = field(default_factory=list)
    workload: int = 0
    completed_tasks: List[str] = field(default_factory=list)
    personal_notes: str = ""
    experience_level: int = 1
    available: bool = True


# ==================== 全局状态定义 ====================

class MultiAgentState(TypedDict):
    """多Agent系统的全局状态 - 所有Agent共享的上下文"""
    
    # 项目信息
    project_name: str
    project_phase: str
    overall_progress: float  # 0-100%
    
    # 任务管理 - 全局任务协调
    tasks: Dict[str, Task]
    task_queue: List[str]  # 待分配任务
    active_tasks: List[str]  # 进行中任务
    completed_tasks: List[str]  # 已完成任务
    blocked_tasks: List[str]  # 被阻塞任务
    
    # Agent协调 - 管理所有Agent状态
    agents: Dict[str, AgentContext]  # agent_id -> AgentContext
    active_agent: Optional[str]  # 当前处理的Agent
    
    # 工作流控制
    workflow_step: str  # 当前工作流步骤
    iteration_count: int  # 迭代计数
    max_iterations: int  # 最大迭代次数
    
    # 通信与协调
    messages: Annotated[List[BaseMessage], operator.add]
    system_messages: List[str]  # 系统协调消息
    
    # 用户输入
    user_request: str  # 用户请求


# ==================== Agent实现 ====================

def create_llm():
    """创建LLM实例"""
    return ChatAnthropic(
        model=os.getenv("MODEL_NAME", "claude-3-5-sonnet-20241022"),
        api_key=os.getenv("ANTHROPIC_API_KEY"),
        base_url=os.getenv("BASE_URL"),
        temperature=0.1
    )


def project_manager_agent(state: MultiAgentState) -> MultiAgentState:
    """
    项目经理Agent - 负责任务分配和进度跟踪
    本地上下文：管理技能、项目概览、分配策略
    全局上下文：更新任务分配、项目进度
    """
    llm = create_llm()
    
    # 初始化项目经理的本地上下文
    if "pm_001" not in state["agents"]:
        state["agents"]["pm_001"] = AgentContext(
            agent_id="pm_001",
            role=AgentRole.PROJECT_MANAGER,
            skills=["项目管理", "任务分配", "进度跟踪", "团队协调"],
            personal_notes="负责整体项目协调和任务分配"
        )
    
    pm_context = state["agents"]["pm_001"]
    
    # 项目经理的本地分析
    total_tasks = len(state["tasks"])
    pending_tasks = len(state["task_queue"])
    active_tasks = len(state["active_tasks"])
    completed_tasks = len(state["completed_tasks"])
    
    # 更新本地上下文
    pm_context.personal_notes = f"""
    本地分析：
    - 项目阶段: {state['project_phase']}
    - 总任务: {total_tasks}, 待分配: {pending_tasks}, 进行中: {active_tasks}, 已完成: {completed_tasks}
    - 当前进度: {state['overall_progress']:.1f}%
    - 团队规模: {len(state['agents'])} 人
    """
    
    # 构建项目经理的提示词
    system_prompt = f"""你是项目经理，负责协调团队完成项目。

项目信息：
- 项目名称：{state['project_name']}
- 当前阶段：{state['project_phase']}
- 整体进度：{state['overall_progress']:.1f}%

当前状态：
- 总任务数：{total_tasks}
- 待分配任务：{pending_tasks}
- 进行中任务：{active_tasks}
- 已完成任务：{completed_tasks}

用户请求：{state['user_request']}

你的职责：
1. 分析项目当前状态
2. 如果有待分配任务，制定分配策略
3. 跟踪项目进度
4. 提供项目状态报告

请提供你的分析和决策。"""

    messages = [SystemMessage(content=system_prompt)]
    
    if state["messages"]:
        messages.extend(state["messages"][-3:])  # 添加最近3条消息作为上下文
    
    response = llm.invoke(messages)
    
    # 更新全局状态
    state["active_agent"] = "pm_001"
    state["workflow_step"] = "task_assignment"
    
    # 如果有待分配任务，执行分配逻辑
    if state["task_queue"]:
        assigned_count = 0
        for task_id in state["task_queue"][:]:  # 创建副本避免修改问题
            task = state["tasks"][task_id]
            
            # 查找可用的开发者或测试者
            available_agent = None
            for agent_id, agent in state["agents"].items():
                if (agent.role in [AgentRole.DEVELOPER, AgentRole.TESTER] and 
                    agent.available and not agent.current_task):
                    
                    # 技能匹配
                    if (task.title.find("开发") != -1 and agent.role == AgentRole.DEVELOPER) or \
                       (task.title.find("测试") != -1 and agent.role == AgentRole.TESTER):
                        available_agent = agent
                        break
            
            if available_agent:
                # 执行任务分配
                task.assigned_to = available_agent.agent_id
                task.status = TaskStatus.IN_PROGRESS
                available_agent.current_task = task_id
                available_agent.available = False
                available_agent.workload += task.estimated_hours
                
                # 更新全局任务列表
                state["task_queue"].remove(task_id)
                state["active_tasks"].append(task_id)
                
                assigned_count += 1
                
                state["system_messages"].append(
                    f"[PM] 任务分配：{task.title} → {available_agent.agent_id}"
                )
    
    # 决定下一步工作流
    if state["active_tasks"]:
        state["workflow_step"] = "execute_tasks"
    elif state["task_queue"]:
        state["workflow_step"] = "wait_for_agents"
    else:
        state["workflow_step"] = "project_review"
    
    state["messages"].append(AIMessage(
        content=f"[项目经理] {response.content}",
        name="project_manager"
    ))
    
    return state


def developer_agent(state: MultiAgentState) -> MultiAgentState:
    """
    开发者Agent - 负责执行开发任务
    本地上下文：开发技能、当前任务、代码实现进度
    全局上下文：更新任务状态、提交开发结果
    """
    llm = create_llm()
    
    # 初始化开发者
    dev_agents = ["dev_001", "dev_002"]
    
    for dev_id in dev_agents:
        if dev_id not in state["agents"]:
            state["agents"][dev_id] = AgentContext(
                agent_id=dev_id,
                role=AgentRole.DEVELOPER,
                skills=["Python开发", "系统设计", "API开发", "数据库设计"],
                personal_notes=f"开发者{dev_id}，专注于功能实现"
            )
    
    # 查找有任务的开发者
    working_developers = []
    for agent_id, agent in state["agents"].items():
        if agent.role == AgentRole.DEVELOPER and agent.current_task:
            working_developers.append(agent)
    
    if not working_developers:
        return state
    
    # 处理开发任务
    for developer in working_developers:
        task = state["tasks"][developer.current_task]
        
        # 更新开发者本地上下文
        developer.personal_notes = f"""
        当前任务：{task.title}
        任务描述：{task.description}
        预计工时：{task.estimated_hours}小时
        开发进度：实现中...
        """
        
        # 开发者AI处理
        system_prompt = f"""你是开发者 {developer.agent_id}，正在处理开发任务。

当前任务：{task.title}
任务描述：{task.description}
预计工时：{task.estimated_hours}小时

你的技能：{', '.join(developer.skills)}
已完成任务：{len(developer.completed_tasks)}个

请描述你如何实现这个任务，包括技术方案和实现步骤。完成后输出"TASK_COMPLETED"。"""

        response = llm.invoke([SystemMessage(content=system_prompt)])
        
        # 模拟任务完成
        if "TASK_COMPLETED" in response.content or state["iteration_count"] > 1:
            # 完成开发任务
            task.status = TaskStatus.TESTING
            task.result = f"开发完成：{response.content[:200]}..."
            
            # 更新开发者状态
            developer.current_task = None
            developer.available = True
            developer.workload = max(0, developer.workload - task.estimated_hours)
            developer.completed_tasks.append(task.task_id)
            developer.experience_level += 1
            
            # 更新全局状态
            state["active_tasks"].remove(task.task_id)
            
            # 如果是测试任务，直接完成；否则等待测试
            if task.title.find("测试") != -1:
                task.status = TaskStatus.COMPLETED
                state["completed_tasks"].append(task.task_id)
                state["system_messages"].append(f"[DEV] {developer.agent_id} 完成开发和自测：{task.title}")
            else:
                # 等待测试
                state["system_messages"].append(f"[DEV] {developer.agent_id} 完成开发，等待测试：{task.title}")
        
        state["messages"].append(AIMessage(
            content=f"[开发者{developer.agent_id}] {response.content}",
            name=f"developer_{developer.agent_id}"
        ))
    
    return state


def tester_agent(state: MultiAgentState) -> MultiAgentState:
    """
    测试者Agent - 负责质量保证和测试验证
    本地上下文：测试技能、测试计划、质量标准
    全局上下文：更新任务完成状态、质量报告
    """
    llm = create_llm()
    
    # 初始化测试者
    if "test_001" not in state["agents"]:
        state["agents"]["test_001"] = AgentContext(
            agent_id="test_001",
            role=AgentRole.TESTER,
            skills=["功能测试", "性能测试", "自动化测试", "质量保证"],
            personal_notes="负责项目质量保证和测试验证"
        )
    
    tester = state["agents"]["test_001"]
    
    # 查找需要测试的任务
    testing_tasks = []
    for task_id, task in state["tasks"].items():
        if task.status == TaskStatus.TESTING:
            testing_tasks.append(task)
    
    if not testing_tasks:
        return state
    
    # 处理测试任务
    for task in testing_tasks:
        # 更新测试者本地上下文
        tester.personal_notes = f"""
        测试任务：{task.title}
        开发结果：{task.result}
        测试策略：功能测试 + 性能验证
        质量标准：功能正确、性能达标、无明显bug
        """
        
        system_prompt = f"""你是测试工程师 {tester.agent_id}，正在测试开发完成的功能。

测试任务：{task.title}
任务描述：{task.description}
开发结果：{task.result}

你的技能：{', '.join(tester.skills)}

请进行全面测试，包括：
1. 功能测试 - 验证功能是否按需求实现
2. 性能测试 - 检查响应时间和稳定性
3. 边界测试 - 测试异常情况处理

测试完成后输出"TEST_PASSED"或"TEST_FAILED"。"""

        response = llm.invoke([SystemMessage(content=system_prompt)])
        
        # 处理测试结果
        if "TEST_PASSED" in response.content:
            # 测试通过
            task.status = TaskStatus.COMPLETED
            task.result += f" | 测试通过：{response.content[:100]}..."
            
            # 更新全局状态
            state["completed_tasks"].append(task.task_id)
            
            # 更新测试者状态
            tester.completed_tasks.append(task.task_id)
            tester.experience_level += 1
            
            state["system_messages"].append(f"[TEST] 测试通过：{task.title}")
            
        elif "TEST_FAILED" in response.content:
            # 测试失败，回到开发阶段
            task.status = TaskStatus.IN_PROGRESS
            task.assigned_to = None  # 需要重新分配
            state["task_queue"].append(task.task_id)
            
            state["system_messages"].append(f"[TEST] 测试失败，需要修复：{task.title}")
        
        state["messages"].append(AIMessage(
            content=f"[测试者] {response.content}",
            name="tester"
        ))
    
    return state


def progress_tracker(state: MultiAgentState) -> MultiAgentState:
    """
    进度跟踪器 - 更新全局进度和项目状态
    """
    # 计算整体进度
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
    
    # 递增迭代计数
    state["iteration_count"] += 1
    
    # 生成进度报告
    progress_report = f"""
=== 项目进度报告 ===
项目：{state['project_name']}
阶段：{state['project_phase']}
进度：{state['overall_progress']:.1f}%
任务统计：总计{total_tasks}，已完成{completed_tasks}，进行中{len(state['active_tasks'])}，待分配{len(state['task_queue'])}

团队状态：
"""
    
    for agent_id, agent in state["agents"].items():
        status = "工作中" if agent.current_task else "空闲"
        progress_report += f"- {agent_id} ({agent.role.value}): {status}, 已完成{len(agent.completed_tasks)}个任务\n"
    
    state["messages"].append(AIMessage(
        content=progress_report,
        name="progress_tracker"
    ))
    
    return state


# ==================== 工作流控制 ====================

def should_continue(state: MultiAgentState) -> str:
    """决定工作流下一步"""
    
    # 检查是否达到最大迭代次数
    if state["iteration_count"] >= state["max_iterations"]:
        return "end"
    
    # 检查是否所有任务都完成
    if state["overall_progress"] >= 100:
        return "end"
    
    # 根据当前工作流步骤决定下一步
    step = state["workflow_step"]
    
    if step == "task_assignment":
        if state["active_tasks"]:
            return "execute_tasks"
        elif state["task_queue"]:
            return "task_assignment"  # 继续分配
        else:
            return "progress_update"
    
    elif step == "execute_tasks":
        # 检查是否还有进行中的任务
        if state["active_tasks"]:
            return "execute_tasks"  # 继续执行
        else:
            return "progress_update"
    
    elif step == "wait_for_agents":
        return "task_assignment"
    
    elif step == "progress_update":
        if state["task_queue"] or state["active_tasks"]:
            return "task_assignment"
        else:
            return "end"
    
    elif step == "project_complete":
        return "end"
    
    else:
        return "task_assignment"  # 默认回到任务分配


def route_to_agent(state: MultiAgentState) -> str:
    """路由到具体的Agent"""
    step = state["workflow_step"]
    
    if step == "task_assignment":
        return "project_manager"
    
    elif step == "execute_tasks":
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
    
    else:
        return "progress_update"


# ==================== 图构建 ====================

def create_multi_agent_graph():
    """创建多Agent协作图"""
    
    # 创建状态图
    workflow = StateGraph(MultiAgentState)
    
    # 添加节点
    workflow.add_node("project_manager", project_manager_agent)
    workflow.add_node("developer", developer_agent)
    workflow.add_node("tester", tester_agent)
    workflow.add_node("progress_update", progress_tracker)
    
    # 设置入口点
    workflow.set_entry_point("project_manager")
    
    # 添加边
    workflow.add_conditional_edges(
        "project_manager",
        should_continue,
        {
            "execute_tasks": "developer",
            "progress_update": "progress_update",
            "task_assignment": "project_manager",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "developer",
        should_continue,
        {
            "execute_tasks": "tester",
            "task_assignment": "project_manager",
            "progress_update": "progress_update",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "tester",
        should_continue,
        {
            "execute_tasks": "developer",
            "task_assignment": "project_manager", 
            "progress_update": "progress_update",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "progress_update",
        should_continue,
        {
            "task_assignment": "project_manager",
            "execute_tasks": "developer",
            "end": END
        }
    )
    
    return workflow.compile()


# ==================== 初始化函数 ====================

def create_initial_state(user_request: str) -> MultiAgentState:
    """创建初始状态"""
    
    # 创建示例任务
    tasks = {
        "task_001": Task(
            task_id="task_001",
            title="开发用户认证模块",
            description="实现用户登录、注册、密码重置功能",
            estimated_hours=8
        ),
        "task_002": Task(
            task_id="task_002", 
            title="开发API接口层",
            description="设计和实现RESTful API接口",
            estimated_hours=6
        ),
        "task_003": Task(
            task_id="task_003",
            title="数据库设计",
            description="设计用户数据表结构和关系",
            estimated_hours=4
        ),
        "task_004": Task(
            task_id="task_004",
            title="测试用户认证功能",
            description="对认证模块进行全面测试",
            estimated_hours=3
        ),
        "task_005": Task(
            task_id="task_005",
            title="测试API接口",
            description="测试API接口的功能和性能",
            estimated_hours=3
        )
    }
    
    return {
        "project_name": "智能客服系统开发",
        "project_phase": "启动阶段",
        "overall_progress": 0.0,
        "tasks": tasks,
        "task_queue": list(tasks.keys()),
        "active_tasks": [],
        "completed_tasks": [],
        "blocked_tasks": [],
        "agents": {},
        "active_agent": None,
        "workflow_step": "task_assignment",
        "iteration_count": 0,
        "max_iterations": 10,
        "messages": [HumanMessage(content=user_request)],
        "system_messages": [],
        "user_request": user_request
    }


# ==================== 主要导出 ====================

def create_runnable():
    """创建可运行的图 - LangGraph平台的入口点"""
    graph = create_multi_agent_graph()
    
    def run_multi_agent_system(inputs: dict):
        user_request = inputs.get("message", "启动多Agent协作系统，开始软件开发项目")
        initial_state = create_initial_state(user_request)
        
        result = graph.invoke(initial_state)
        
        # 返回最终结果
        return {
            "project_progress": result["overall_progress"],
            "project_phase": result["project_phase"],
            "completed_tasks": len(result["completed_tasks"]),
            "total_tasks": len(result["tasks"]),
            "system_messages": result["system_messages"][-5:],  # 最后5条系统消息
            "final_response": result["messages"][-1].content if result["messages"] else "项目执行完成"
        }
    
    return run_multi_agent_system