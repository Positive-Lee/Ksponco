import os, re, time, shutil, subprocess, base64, mimetypes, ast
from typing import List, Dict

from pdf2image import convert_from_path
from langchain_community.document_loaders import PyMuPDFLoader

from openai import OpenAI
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_tavily import TavilySearch
from langgraph.graph import StateGraph, START, END, MessagesState

from google.colab import files
from IPython.display import Audio, display, Video

def ai_pattern(state):
  #state 정보
  processed_data = state["processed_data"]
  df = processed_data["df"]
  X = processed_data["X"]
  cluster_summary = processed_data["cluster_summary"]

  # 군집별 강좌 수
  cluster_count = X["cluster"].value_counts().sort_index()

  # 요일별 강좌 수
  days = ['월', '화', '수', '목', '금', '토', '일']
  day_count = X[days].sum()

  # 시간대별 강좌 수 (시작시간 기준)
  time_count = (X['시작시간'] // 60).astype(int).value_counts().sort_index()

  # 요일 × 시간대별 강좌 수
  day_time_count = X.groupby(
    (X['시작시간'] // 60).astype(int)
  )[days].sum()

  ##센터별 집계
  # 센터별 요일 강좌 수
  center_day_count = X.groupby(['센터명_분당', '센터명_올림픽'])[days].sum()

  # 센터별 시간대 강좌 수
  center_time_count = X.groupby(
    ['센터명_분당', '센터명_올림픽', (X['시작시간'] // 60).astype(int)]
  ).size()

  # 센터별 요일 × 시간대 강좌 수
  center_day_time_count = X.groupby(
    ['센터명_분당', '센터명_올림픽', (X['시작시간'] // 60).astype(int)]
  )[days].sum()

  # 실제 운영 시간대별 강좌 수
  time_slots = []

  for idx, row in df.loc[X.index].iterrows():
      start, end = row['수강시간'].split('-')

      start_min = int(start[:2]) * 60 + int(start[3:])
      end_min = int(end[:2]) * 60 + int(end[3:])

      for hour in range(start_min // 60, (end_min - 1) // 60 + 1):
          time_slots.append({
              '센터명': row['센터명'],
              '시간대': hour,
              '수강요일': row['수강요일']
          })

  time_df = pd.DataFrame(time_slots)

  # 센터별 실제 운영 시간대 강좌 수
  actual_time_count = time_df.groupby(
    ['센터명', '시간대']
  ).size()

  #프롬프트
  sys_msg = SystemMessage('''
    # 역할
    - 공공 스포츠센터의 강좌 편성 패턴을 분석하는 AI

    # 지침
    - 강좌 데이터를 바탕으로 종목별, 요일별, 시간대별 강좌 편성 현황을 분석
    - 특정 요일이나 시간대에 강좌가 집중되는 현상을 파악
    - 강좌별 운영시간, 정원, 종목을 고려하여 편성 패턴의 특징 분석
    - 요일 및 시간대별 강좌 분포의 불균형 정도를 분석
    - 동일 시간대에 강좌가 중복되거나 집중되는 구간을 탐지
    - 강좌 편성 패턴을 유사한 특성에 따라 분류하고 각 그룹의 특징을 설명
    - 다음 시간표 최적화 노드에서 활용할 수 있도록 불균형 구간과 개선이 필요한 항목을 정리

    # 주의사항
    - 제공된 데이터만을 근거로 분석할 것
    - 실제 이용 수요와 강좌 편성 현황을 혼동하지 말 것
    - 강좌 집중도가 높다는 이유만으로 운영상 문제가 있다고 단정하지 말 것
    - 강좌 시간표를 직접 변경하거나 최적화하지 말 것
    - 확인할 수 없는 정보는 임의로 추정하지 말 것
    ''')

  hu_msg = HumanMessage(f'''
    # 전체 강좌 데이터 정보
    - 전체 데이터 수: {len(df)}
    - 군집화에 사용된 데이터 수: {len(X)}
    - 센터별 강좌 기록 수: {df["센터명"].value_counts().to_string()}

    # K-Means 군집별 강좌 기록 수
    {cluster_count.to_string()}

    # K-Means 군집별 평균 특성
    {cluster_summary.round(2).to_string()}

    # 요일별 강좌 수
    {day_count.to_string()}

    # 시간대별 강좌 수
    {time_count.to_string()}

    # 요일 X 시간대별 강좌 수
    {day_time_count.to_string()}

    # 센터별 요일 강좌 수
    {center_day_count.to_string()}

    # 센터별 시간대 강좌 수
    {center_time_count.to_string()}

    # 센터별 요일 X 시간대 강좌 수
    {center_day_time_count.to_string()}

    # 센터별 실제 운영 시간대 강좌 수
    {actual_time_count.to_string()}

    # 요청사항
    - 각 군집의 강좌 편성 특징을 분석할 것
    - 센터별, 요일별, 시간대별 운영 패턴을 해석할 것
    - 편성 불균형이 의심되는 구간을 근거와 함께 정리할 것
    - 실제 데이터만으로 판단할 수 없는 사항을 구분할 것
    ''')

  #llm 호출
  result = llm.invoke([sys_msg, hu_msg])

  #반환
  return {'ugly_time':result.content}