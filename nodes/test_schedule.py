from State import State
from collections import Counter


def test_schedule(state: State):

    # 1. 기존 및 개선 시간표 불러오기
    input_data = state["input_data"]
    nice_time = state["nice_time"]

    errors = []
    warnings = []

    # 2. 전체 강좌 수 비교
    original_count = len(input_data)
    optimized_count = len(nice_time)

    if original_count != optimized_count:
        errors.append("기존 강좌 수와 개선 강좌 수가 다릅니다.")

    # 3. 강좌 ID 추출 및 개수 계산
    original_courses = Counter(
        course["course_id"] for course in input_data
    )

    optimized_courses = Counter(
        course["course_id"] for course in nice_time
    )

    # 4. 강좌 누락 및 추가 검사
    missing = original_courses - optimized_courses
    added = optimized_courses - original_courses

    if missing:
        errors.append(f"누락된 강좌: {dict(missing)}")

    if added:
        errors.append(f"추가 또는 중복된 강좌: {dict(added)}")

    # 5. 세부 검증 결과 저장
    validation_result = {
        "original_count": original_count,
        "optimized_count": optimized_count,
        "missing_courses": dict(missing),
        "added_courses": dict(added),
        "errors": errors,
        "warnings": warnings
    }

    return {
        "validation_result": validation_result
    }