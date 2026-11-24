
import re
import pulp
import pandas as pd


# 기존 강좌를 유지하면서 신규 강좌 편성 최적화

DAYS = ["월", "화", "수", "목", "금", "토", "일"]


def to_minutes(time_text):
    """HH:MM 문자열을 분 단위로 변환"""
    hour, minute = map(int, time_text.split(":"))
    return hour * 60 + minute


def to_time(minutes):
    """분 단위를 HH:MM 문자열로 변환"""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_time_range(value):
    """수강시간 문자열에서 시작·종료시간 추출"""
    match = re.search(
        r"(\d{1,2}:\d{2})\s*[-~]\s*(\d{1,2}:\d{2})",
        str(value)
    )

    if not match:
        return None

    start = to_minutes(match.group(1))
    end = to_minutes(match.group(2))

    if end <= start:
        return None

    return start, end


def time_optimizer(state):
    # 담당자의 전처리 데이터
    df = state["processed_data"]["df"].copy()

    # 운영자가 지정한 편성 조건
    center = state["center"]
    target_month = state["target_month"]
    new_courses = state["new_courses"]

    opening = to_minutes(state.get("opening_time", "09:00"))
    closing = to_minutes(state.get("closing_time", "21:00"))
    interval = state.get("interval_minutes", 30)

    # 센터 및 분석 월 필터링
    df["수강월"] = pd.to_datetime(df["수강월"], errors="coerce")

    df = df[
        (df["센터명"] == center)
        & (df["수강월"].dt.strftime("%Y-%m") == target_month)
    ].copy()

    if df.empty:
        return {
            "nice_time": [],
            "optimization_status": "NoData",
            "message": "해당 센터와 월의 강좌 데이터가 없습니다."
        }

    # 기존 강좌의 요일·시간 추출
    existing = []

    for _, row in df.iterrows():
        time_range = parse_time_range(row["수강시간"])

        if time_range is None:
            continue

        start, end = time_range

        for day in DAYS:
            if day in str(row["수강요일"]):
                existing.append({
                    "day": day,
                    "start": start,
                    "end": end
                })

    # 신규 강좌별 후보 시간 생성
    candidates = {}

    for i, course in enumerate(new_courses):
        duration = course["duration"]
        allowed_days = course.get("allowed_days", DAYS)
        slots = []

        for day in allowed_days:
            if day not in DAYS:
                continue

            for start in range(
                opening,
                closing - duration + 1,
                interval
            ):
                end = start + duration

                # 기존 강좌와 시간이 겹치는 개수 계산
                overlap = sum(
                    1 for item in existing
                    if item["day"] == day
                    and start < item["end"]
                    and end > item["start"]
                )

                slots.append({
                    "day": day,
                    "start": start,
                    "end": end,
                    "overlap": overlap
                })

        candidates[i] = slots

        if not slots:
            return {
                "nice_time": [],
                "optimization_status": "Infeasible",
                "message": f"{course['course']}의 후보 시간이 없습니다."
            }

    # PuLP 최적화 문제
    model = pulp.LpProblem(
        "New_Course_Optimization",
        pulp.LpMinimize
    )

    # 신규 강좌별 후보 시간 선택 변수
    x = {
        (i, j): pulp.LpVariable(
            f"x_{i}_{j}",
            cat="Binary"
        )
        for i in candidates
        for j in range(len(candidates[i]))
    }

    # 목적함수: 기존 강좌와 겹치는 정도 최소화
    model += pulp.lpSum(
        slot["overlap"] * x[i, j]
        for i, slots in candidates.items()
        for j, slot in enumerate(slots)
    )

    # 신규 강좌는 각각 한 번씩 배정
    for i, slots in candidates.items():
        model += pulp.lpSum(
            x[i, j] for j in range(len(slots))
        ) == 1

    # 신규 강좌끼리는 같은 요일에 시간이 겹치지 않도록 설정
    for i in candidates:
        for k in candidates:
            if i >= k:
                continue

            for j, a in enumerate(candidates[i]):
                for l, b in enumerate(candidates[k]):
                    if (
                        a["day"] == b["day"]
                        and a["start"] < b["end"]
                        and b["start"] < a["end"]
                    ):
                        model += x[i, j] + x[k, l] <= 1

    # 최적화 실행
    model.solve(pulp.PULP_CBC_CMD(msg=False))

    status = pulp.LpStatus[model.status]

    if status != "Optimal":
        return {
            "nice_time": [],
            "optimization_status": status
        }

    # 결과 정리
    optimized_schedule = []

    for i, slots in candidates.items():
        for j, slot in enumerate(slots):
            if pulp.value(x[i, j]) > 0.5:
                optimized_schedule.append({
                    "course": new_courses[i]["course"],
                    "center": center,
                    "day": slot["day"],
                    "start": to_time(slot["start"]),
                    "end": to_time(slot["end"]),
                    "existing_overlap": slot["overlap"]
                })

    return {
        "nice_time": optimized_schedule,
        "optimization_status": status,
        "existing_course_count": len(df),
        "target_month": target_month
    }


# 단독 실행 테스트
if __name__ == "__main__":
    from pathlib import Path

    folder = Path(__file__).resolve().parent

    data1 = pd.read_csv(
        folder / "bundang_time.csv",
        encoding="cp949"
    )

    data2 = pd.read_csv(
        folder / "sports_time.csv",
        encoding="cp949"
    )

    data1 = data1.rename(columns={
        "시작종료시간": "수강시간"
    })

    data1["센터명"] = "분당"
    data2["센터명"] = "올림픽"

    df = pd.concat([data1, data2], ignore_index=True)

    test_state = {
        "processed_data": {"df": df},
        "center": "분당",
        "target_month": "2026-07",
        "opening_time": "09:00",
        "closing_time": "21:00",
        "interval_minutes": 30,
        "new_courses": [
            {
                "course": "신규 요가",
                "duration": 60,
                "allowed_days": ["월", "화", "수"]
            },
            {
                "course": "신규 필라테스",
                "duration": 60,
                "allowed_days": ["화", "목", "금"]
            }
        ]
    }

    result = time_optimizer(test_state)

    print("최적화 상태:", result["optimization_status"])
    print("분석 대상:", test_state["target_month"])
    print("센터:", test_state["center"])

    for item in result["nice_time"]:
        print(item)
