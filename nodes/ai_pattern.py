import os, re, time, shutil, subprocess, base64, mimetypes, ast
from typing import List, Dict

from openai import OpenAI
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END, MessagesState

from IPython.display import Audio, display, Video
from pathlib import Path

key_path = Path(__file__).resolve().parent.parent / "api_key.txt"

with open(key_path, "r", encoding="utf-8-sig") as f:
    api_key = f.read().split(":", 1)[-1].strip()

# LLM 객체 생성
llm = ChatOpenAI(
    model="gpt-4.1-mini",
    api_key=api_key
)

def ai_pattern(state):
  processed_data = state['processed_data']

  df = processed_data['df']
  X = processed_data['X']
  cluster_summary = processed_data['cluster_summary']
  k_summary = processed_data['k_summary']

   # 센터별 군집 개수
  cluster_count = (
      X.groupby(['센터명', 'cluster'])
      .size()
  )

  # 센터별 요일 분포
  days = ['월', '화', '수', '목', '금', '토', '일']

  center_day_count = X.groupby('센터명')[days].sum()

  # 센터별 시간대 분포
  center_time_count = (
      X.assign(시간대=(X['시작시간'] // 60).astype(int))
      .groupby(['센터명', '시간대'])
      .size()
  )
  #프롬프트
  sys_msg = SystemMessage('''
    # 역할
    - 공공 스포츠센터별 강좌 편성 패턴을 분석하는 AI

    # 지침
    - 12개 스포츠센터의 운영 패턴을 센터별로 독립적으로 분석
    - 각 센터의 K-Means 군집별 요일, 시간대, 정원 특성을 분석
    - 센터별 군집 수와 Silhouette Score를 참고하여 군집의 특징을 해석
    - 센터별 요일과 시간대의 강좌 편성 현황을 분석
    - 특정 요일이나 시간대에 강좌가 집중되는 현상을 파악
    - 각 센터 내부의 강좌 편성 분포와 불균형 정도를 분석
    - 유사한 운영 패턴을 가진 군집의 공통점과 차이점을 설명
    - 다음 시간표 최적화 노드에서 활용할 수 있도록 편성 집중 구간과 조정 검토 항목을 정리

    # 주의사항
    - 제공된 데이터만을 근거로 분석할 것
    - 센터별 운영 패턴을 구분하고 서로 다른 센터의 강좌를 통합하거나 이동시키지 말 것
    - 지원인원 및 실제 이용 수요는 이번 분석에 포함하지 말 것
    - 강좌 집중도가 높다는 이유만으로 운영상 문제가 있다고 단정하지 말 것
    - 동일 시간대에 편성된 강좌가 실제 시설이나 강사와 충돌한다고 단정하지 말 것
    - 강좌 시간표를 직접 변경하거나 최적화하지 말 것
    - 확인할 수 없는 정보는 임의로 추정하지 말 것
    ''')

  hu_msg = HumanMessage(f'''
    # 전체 강좌 데이터 정보
    - 전체 데이터 수: {len(df)}
    - 군집화에 사용된 데이터 수: {len(X)}
    - 센터별 강좌 기록 수:
    {df["센터명"].value_counts().to_string()}

    # 센터별 K-Means 학습 결과
    {k_summary.to_string(index=False)}

    # 센터별 군집별 강좌 기록 수
    {cluster_count.to_string()}

    # K-Means 군집별 평균 특성
    {cluster_summary.round(2).to_string()}

    # 센터별 요일별 강좌 수
    {center_day_count.to_string()}

    # 센터별 시간대별 강좌 수
    {center_time_count.to_string()}

    # 요청사항
    - 12개 센터를 각각 독립적으로 분석할 것
    - 센터별 K-Means 군집의 운영 요일, 시작시간, 정원 특성을 설명할 것
    - 센터별 요일 및 시간대별 강좌 집중 현황을 분석할 것
    - 각 센터 내부에서 강좌 편성이 상대적으로 집중되거나 적은 구간을 파악할 것
    - 유사한 운영 패턴을 가진 군집을 비교할 것
    - 시간표 최적화 단계에서 참고할 수 있는 편성 패턴과 조정 검토 항목을 정리할 것
    - 데이터만으로 판단할 수 없는 사항은 명확하게 구분할 것
    ''')

  #llm 호출
  result = llm.invoke([sys_msg, hu_msg])

  #반환
  return {'ugly_time':result.content}