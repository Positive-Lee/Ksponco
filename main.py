# 1번 - 데이터 전처리 및 AI 패턴 분석
from nodes.data import data
from nodes.ai_pattern import ai_pattern

# 2번 - 시간표 최적화
from nodes.time_optimizer import time_optimizer

# 3번 - 검증 및 결과 출력
from nodes.test_schedule import test_schedule
from nodes.output import output

# 공통 State
from State import State

from langgraph.graph import StateGraph, START, END


# 최적화 실행 및 시도 횟수 증가
def optimize_node(state: State):

    result = time_optimizer(state)

    return {
        **result,
        "retry_count": state.get("retry_count", 0) + 1
    }


# 검증 결과에 따른 분기
def route_after_test(state: State):

    if state["evaluation"] == "PASS":
        return "output"

    if state["retry_count"] >= state["max_retries"]:
        return "output"

    return "time_optimizer"


# 그래프 생성
builder = StateGraph(State)

# 노드 등록
builder.add_node("data", data)
builder.add_node("ai_pattern", ai_pattern)
builder.add_node("time_optimizer", optimize_node)
builder.add_node("test_schedule", test_schedule)
builder.add_node("output", output)

# 노드 연결
builder.add_edge(START, "data")
builder.add_edge("data", "ai_pattern")
builder.add_edge("ai_pattern", "time_optimizer")
builder.add_edge("time_optimizer", "test_schedule")

# 검증 결과에 따른 조건부 분기
builder.add_conditional_edges(
    "test_schedule",
    route_after_test,
    {
        "output": "output",
        "time_optimizer": "time_optimizer"
    }
)

builder.add_edge("output", END)

# 그래프 컴파일
graph = builder.compile()


if __name__ == "__main__":

    initial_state: State = {
        "center": "분당",
        "target_month": "2026-07",

        "retry_count": 0,
        "max_retries": 3,

        "demand_weight": 1.0,
        "vacancy_weight": 0.3,
        "change_weight": 0.5
    }

    result = graph.invoke(initial_state)
