
from langgraph.graph import StateGraph, START, END
from state import State
from data import data
from ai_pattern import ai_pattern

from pathlib import Path
from langchain_openai import ChatOpenAI

# API 키 파일 읽기
key_path = Path.home() / "Desktop" / "api_key2.txt"

with open(key_path, "r", encoding="utf-8-sig") as f:
    api_key = f.read().split(":", 1)[1].strip()

# LLM 설정
llm = ChatOpenAI(
    model="gpt-4.1-mini",
    api_key=api_key
)

# 그래프 생성
graph = StateGraph(State)

# 노드 등록
graph.add_node("data", data)
graph.add_node("ai_pattern", ai_pattern)

# 노드 연결
graph.add_edge(START, "data")
graph.add_edge("data", "ai_pattern")
graph.add_edge("ai_pattern", END)

# 그래프 컴파일
app = graph.compile()

# 실행
result = app.invoke({"input_data": ""})

# 결과 확인
print(result["ugly_time"])
