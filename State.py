from typing import TypedDict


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


# 현재 권장 시간표 데이터 구조
# input_data, nice_time 공통 형식
# 팀원 컨펌 이후 Course 정의 예정

'''
list[Course]

[
    {
        "course_id": "001",
        "course": "수영",
        "center": "분당",
        "day": "월",
        "start_time": "09:00",
        "end_time": "10:00",
        "capacity": 30
    }
]
'''