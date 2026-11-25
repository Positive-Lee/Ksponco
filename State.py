from typing import TypedDict

 # State 가변 가능 
class State(TypedDict, total=False):

    retry_count: int  # 반복 횟수

    # 1번
    input_data: list[dict]  # 기존 시간표
    processed_data: dict  # 전처리 데이터
    ugly_time: str  # AI 패턴 분석 결과

    # 2번
    nice_time: list[dict]  # 개선 시간표
    optimization_status: str  # 최적화 상태

    # 3번
    evaluation: str  # 검증 결과
    retry_reason: str  # 재최적화 이유
    validation_result: dict  # 세부 검증 결과
    final_time: str  # 검증 결과 설명
    output_result: str  # 최종 출력


# 팀원 컨펌 이후 적용할 State.py 코드
# Course 데이터 구조 확정 후 적용 예정
# input_data, nice_time을 list[dict]에서 list[Course]로 변경

'''
class Course(TypedDict):
    course_id: str
    course: str
    center: str
    day: str
    start_time: str
    end_time: str
    capacity: int

class State(TypedDict, total=False):

    retry_count: int

    input_data: list[Course]
    processed_data: dict
    ugly_time: str

    nice_time: list[Course]
    optimization_status: str

    evaluation: str
    retry_reason: str
    validation_result: dict

    final_time: str
    output_result: str    
'''