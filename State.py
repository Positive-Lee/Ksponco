from typing import TypedDict


class Course(TypedDict):
    course: str
    sport: str
    center: str
    audience: str
    day: str
    start: str
    end: str
    capacity: int
    original_count: int
    optimized_count: int
    original_applicants: int
    total_capacity: int
    action: str


class State(TypedDict, total=False):

    retry_count: int  # 반복 횟수
    max_retries: int  # 최대 반복 횟수

    # 공통 분석 조건
    center: str
    target_month: str

    # 1번
    input_data: list[dict]  # 기존 시간표
    processed_data: dict  # 전처리 데이터
    ugly_time: str  # AI 패턴 분석 결과

    # 2번 - 최적화 가중치
    demand_weight: float
    vacancy_weight: float
    change_weight: float

    # 2번 - 최적화 결과
    nice_time: list[Course]  # 개선 시간표
    optimization_status: str  # 최적화 상태
    existing_course_count: int  # 기존 강좌 수
    change_summary: list[Course]  # 강좌 변경 내역
    demand_summary: list[dict]  # 수요 분석 결과
    optimization_metrics: dict  # 최적화 성과
    message: str  # 상태 및 오류 메시지

    # 3번
    evaluation: str  # 검증 결과
    retry_reason: str  # 재최적화 이유
    validation_result: dict  # 세부 검증 결과
    final_time: str  # 검증 결과 설명
    output_result: str  # 최종 출력