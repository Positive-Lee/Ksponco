
import re
import pulp
import pandas as pd

from collections import defaultdict
from pathlib import Path
from State import State, Course


DAYS = ["월", "화", "수", "목", "금", "토", "일"]


# 시간 변환
def to_minutes(time_text):
    hour, minute = map(int, time_text.split(":"))

    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError("잘못된 시간입니다.")

    return hour * 60 + minute


def to_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


# 수강시간 파싱
def parse_time_range(value):

    match = re.search(
        r"(\d{1,2}:\d{2})\s*[-~]\s*(\d{1,2}:\d{2})",
        str(value)
    )

    if not match:
        return None

    try:
        start = to_minutes(match.group(1))
        end = to_minutes(match.group(2))

    except ValueError:
        return None

    if end <= start:
        return None

    return start, end


# 시간표 최적화 노드
def time_optimizer(state: State) -> State:

    print("\n[STEP] 시간표 최적화 시작")

    # 1. 전처리 데이터 불러오기
    df = state["processed_data"]["df"].copy()

    center = state["center"]
    target_month = state["target_month"]

    # 목적함수 가중치
    demand_weight = state.get("demand_weight", 1.0)
    vacancy_weight = state.get("vacancy_weight", 0.3)
    change_weight = state.get("change_weight", 0.5)

    # 2. 센터 및 분석 월 필터링
    df["수강월"] = pd.to_datetime(
        df["수강월"],
        errors="coerce"
    )

    df = df[
        (df["센터명"] == center)
        & (df["수강월"].dt.strftime("%Y-%m") == target_month)
    ].copy()

    if df.empty:
        return {
            "nice_time": [],
            "optimization_status": "NoData",
            "message": "해당 센터와 월의 데이터가 없습니다."
        }

    # 3. 정원 및 지원인원 전처리
    df["정원"] = pd.to_numeric(
        df["정원"],
        errors="coerce"
    )

    df["지원인원"] = pd.to_numeric(
        df["지원인원"],
        errors="coerce"
    )

    df["수강대상"] = df["수강대상"].fillna("미상")

    original_count = len(df)

    df = df.dropna(
        subset=["종목", "정원", "지원인원"]
    )

    df = df[
        (df["정원"] > 0)
        & (df["지원인원"] >= 0)
    ].copy()

    # 경쟁률 계산
    df["경쟁률"] = df["지원인원"] / df["정원"]

    # 초과지원인원 계산
    df["초과지원인원"] = (
        df["지원인원"] - df["정원"]
    ).clip(lower=0)

    # 미달인원 계산
    df["미달인원"] = (
        df["정원"] - df["지원인원"]
    ).clip(lower=0)

    # 4. 기존 강좌 정보 추출
    courses = []

    for _, row in df.iterrows():

        time_range = parse_time_range(
            row["수강시간"]
        )

        if time_range is None:
            continue

        start, end = time_range

        days = tuple(
            day for day in DAYS
            if day in str(row["수강요일"])
        )

        if not days:
            continue

        capacity = int(row["정원"])
        applicants = int(row["지원인원"])

        if capacity <= 0:
            continue

        courses.append({
            "course": str(row["강좌명"]),
            "sport": str(row["종목"]),
            "audience": str(row["수강대상"]),
            "days": days,
            "start": start,
            "end": end,
            "duration": end - start,
            "capacity": capacity,
            "applicants": applicants
        })

    if not courses:
        return {
            "nice_time": [],
            "optimization_status": "NoData",
            "message": "유효한 강좌 데이터가 없습니다."
        }

    # 5. 종목 및 수강대상별 수요 분석
    demand = defaultdict(int)
    original_supply = defaultdict(int)
    sport_count = defaultdict(int)

    for course in courses:

        group = (
            course["sport"],
            course["audience"]
        )

        demand[group] += course["applicants"]

        original_supply[group] += course["capacity"]

        sport_count[course["sport"]] += 1

    # 6. 기존 운영 자원 계산

    # 주간 총 강좌 운영시간
    original_minutes = sum(
        course["duration"] * len(course["days"])
        for course in courses
    )

    # 기존 동시 운영 강좌 수
    sport_occupancy = defaultdict(int)
    total_occupancy = defaultdict(int)

    for course in courses:

        for day in course["days"]:

            for minute in range(
                course["start"],
                course["end"]
            ):

                sport_occupancy[
                    course["sport"], day, minute
                ] += 1

                total_occupancy[
                    day, minute
                ] += 1

    # 종목별 최대 동시 운영 강좌 수
    sport_limits = defaultdict(int)

    for (sport, day, minute), count in sport_occupancy.items():

        sport_limits[sport] = max(
            sport_limits[sport],
            count
        )

    # 센터 전체 최대 동시 운영 강좌 수
    total_limit = max(
        total_occupancy.values(),
        default=1
    )

    # 7. 강좌 편성 후보 생성
    candidate_map = {}

    for course in courses:

        key = (
            course["sport"],
            course["audience"],
            course["course"],
            course["days"],
            course["start"],
            course["end"],
            course["capacity"]
        )

        if key not in candidate_map:

            candidate_map[key] = {
                **course,
                "original_count": 0,
                "original_applicants": 0
            }

        candidate_map[key]["original_count"] += 1

        candidate_map[key]["original_applicants"] += (
            course["applicants"]
        )

    candidates = list(candidate_map.values())

    # 8. PuLP 최적화 모델 생성
    model = pulp.LpProblem(
        "Demand_Based_Course_Optimization",
        pulp.LpMaximize
    )

    # 후보별 최종 운영 강좌 수
    x = {}

    for i, candidate in enumerate(candidates):

        x[i] = pulp.LpVariable(
            f"course_count_{i}",
            lowBound=0,
            upBound=sport_limits[candidate["sport"]],
            cat="Integer"
        )

    # 9. 수요 충족 인원 및 미충원 정원 변수
    served = {}
    vacancy = {}

    group_indices = defaultdict(list)

    for i, candidate in enumerate(candidates):

        group = (
            candidate["sport"],
            candidate["audience"]
        )

        group_indices[group].append(i)

    for j, group in enumerate(demand):

        served[group] = pulp.LpVariable(
            f"served_{j}",
            lowBound=0,
            upBound=demand[group],
            cat="Integer"
        )

        vacancy[group] = pulp.LpVariable(
            f"vacancy_{j}",
            lowBound=0,
            cat="Integer"
        )

        # 최적화 이후 공급 정원
        supply = pulp.lpSum(
            candidates[i]["capacity"] * x[i]
            for i in group_indices[group]
        )

        # 수요 충족 인원은 공급 정원 이하
        model += served[group] <= supply

        # 미충원 정원 계산
        model += vacancy[group] == supply - served[group]

    # 10. 기존 시간표 변경량 계산
    changes = {}

    for i, candidate in enumerate(candidates):

        changes[i] = pulp.LpVariable(
            f"change_{i}",
            lowBound=0,
            cat="Integer"
        )

        old_count = candidate["original_count"]

        model += changes[i] >= x[i] - old_count

        model += changes[i] >= old_count - x[i]

    # 11. 목적함수
    # 수요 충족 최대화
    # 미충원 정원 최소화
    # 불필요한 시간표 변경 최소화

    model += (
        demand_weight * pulp.lpSum(served.values())
        - vacancy_weight * pulp.lpSum(vacancy.values())
        - change_weight * pulp.lpSum(changes.values())
    )

    # 12. 주간 총 운영시간 제한
    model += pulp.lpSum(

        candidate["duration"]
        * len(candidate["days"])
        * x[i]

        for i, candidate in enumerate(candidates)

    ) <= original_minutes

    # 13. 종목별 최소 운영 강좌 수
    for sport in sport_count:

        model += pulp.lpSum(

            x[i]

            for i, candidate in enumerate(candidates)

            if candidate["sport"] == sport

        ) >= 1

    # 14. 동시 운영 제약조건
    sport_slots = defaultdict(list)
    total_slots = defaultdict(list)

    for i, candidate in enumerate(candidates):

        for day in candidate["days"]:

            for minute in range(
                candidate["start"],
                candidate["end"]
            ):

                sport_slots[
                    candidate["sport"], day, minute
                ].append(i)

                total_slots[
                    day, minute
                ].append(i)

    # 동일한 제약조건 중복 제거
    added_constraints = set()

    # 종목별 동시 운영 제한
    for (sport, day, minute), indices in sport_slots.items():

        limit = sport_limits[sport]

        key = (
            tuple(sorted(indices)),
            limit
        )

        if key not in added_constraints:

            model += pulp.lpSum(
                x[i] for i in indices
            ) <= limit

            added_constraints.add(key)

    # 센터 전체 동시 운영 제한
    for (day, minute), indices in total_slots.items():

        key = (
            tuple(sorted(indices)),
            total_limit
        )

        if key not in added_constraints:

            model += pulp.lpSum(
                x[i] for i in indices
            ) <= total_limit

            added_constraints.add(key)

    # 15. 최적화 실행
    print("\n[최적화 계산 시작]", flush=True)

    print(
        "후보 강좌 수:",
        len(candidates),
        flush=True
    )

    print(
        "변수 수:",
        len(model.variables()),
        flush=True
    )

    print(
        "제약조건 수:",
        len(model.constraints),
        flush=True
    )

    model.solve(
        pulp.PULP_CBC_CMD(
            msg=True,
            timeLimit=60,
            gapRel=0.001
        )
    )

    status = pulp.LpStatus[model.status]

    print("\n[최적화 계산 종료]")
    print("최적화 상태:", status)

    if status != "Optimal":

        return {
            "nice_time": [],
            "optimization_status": status,
            "message": "최적 시간표 생성에 실패했습니다."
        }

    # 16. 최적화 결과 정리
    # State.py의 Course 구조 적용
    optimized_schedule: list[Course] = []

    change_summary: list[Course] = []

    for i, candidate in enumerate(candidates):

        new_count = int(round(pulp.value(x[i])))

        old_count = candidate["original_count"]

        if new_count > old_count:

            action = "증설"

        elif new_count < old_count:

            action = "축소"

        else:

            action = "유지"

        # Course 타입 적용
        item: Course = {
            "course": candidate["course"],
            "sport": candidate["sport"],
            "center": center,
            "audience": candidate["audience"],

            "day": ",".join(candidate["days"]),

            "start": to_time(candidate["start"]),
            "end": to_time(candidate["end"]),

            "capacity": candidate["capacity"],

            "original_count": old_count,
            "optimized_count": new_count,

            "original_applicants":
                candidate["original_applicants"],

            "total_capacity":
                candidate["capacity"] * new_count,

            "action": action
        }

        # 변경 내역 저장
        if action != "유지":

            change_summary.append(item.copy())

        # 최종 시간표에는 운영 강좌만 포함
        if new_count > 0:

            optimized_schedule.append(item)

    # 17. 종목 및 수강대상별 개선 결과
    demand_summary = []

    for group in demand:

        sport, audience = group

        before_capacity = original_supply[group]

        after_capacity = sum(

            candidates[i]["capacity"]
            * int(round(pulp.value(x[i])))

            for i in group_indices[group]
        )

        before_served = min(
            demand[group],
            before_capacity
        )

        after_served = int(
            round(pulp.value(served[group]))
        )

        demand_summary.append({
            "sport": sport,
            "audience": audience,

            "applicants": demand[group],

            "before_capacity": before_capacity,
            "after_capacity": after_capacity,

            "before_served": before_served,
            "after_served": after_served,

            "before_unmet":
                demand[group] - before_served,

            "after_unmet":
                demand[group] - after_served
        })

    # 18. 최적화 전후 성과 비교
    total_demand = sum(demand.values())

    before_capacity = sum(
        course["capacity"]
        for course in courses
    )

    after_capacity = sum(
        item["total_capacity"]
        for item in optimized_schedule
    )

    before_served = sum(
        item["before_served"]
        for item in demand_summary
    )

    after_served = sum(
        item["after_served"]
        for item in demand_summary
    )

    optimized_minutes = sum(

        candidate["duration"]
        * len(candidate["days"])
        * int(round(pulp.value(x[i])))

        for i, candidate in enumerate(candidates)
    )

    metrics = {

        # 전체 수요
        "total_demand": total_demand,

        # 강좌 수 비교
        "before_course_count": len(courses),

        "after_course_count": sum(
            item["optimized_count"]
            for item in optimized_schedule
        ),

        # 전체 정원 비교
        "before_capacity": before_capacity,
        "after_capacity": after_capacity,

        # 수요 충족 인원 비교
        "before_served": before_served,
        "after_served": after_served,

        # 미충족 수요 비교
        "before_unmet":
            total_demand - before_served,

        "after_unmet":
            total_demand - after_served,

        # 미충원 정원 비교
        "before_vacancy":
            before_capacity - before_served,

        "after_vacancy":
            after_capacity - after_served,

        # 수요 충족률
        "before_demand_rate": round(
            before_served / total_demand * 100, 2
        ) if total_demand else 0,

        "after_demand_rate": round(
            after_served / total_demand * 100, 2
        ) if total_demand else 0,

        # 정원 충족률
        "before_fill_rate": round(
            before_served / before_capacity * 100, 2
        ) if before_capacity else 0,

        "after_fill_rate": round(
            after_served / after_capacity * 100, 2
        ) if after_capacity else 0,

        # 주간 운영시간
        "before_operating_minutes":
            original_minutes,

        "after_operating_minutes":
            optimized_minutes,

        # 제외된 데이터 수
        "excluded_records":
            original_count - len(courses),

        # 목적함수 최종 점수
        "objective_value":
            pulp.value(model.objective)
    }

    # 19. State에 최종 결과 반환
    return {
        "nice_time": optimized_schedule,

        "optimization_status": status,

        "existing_course_count": len(courses),

        "target_month": target_month,

        "change_summary": change_summary,

        "demand_summary": demand_summary,

        "optimization_metrics": metrics,

        "message": "시간표 최적화 완료"
    }


# ==================================================
# 단독 실행 테스트
# ==================================================

if __name__ == "__main__":

    # Ksponco/data 폴더
    folder = (
        Path(__file__).resolve().parent.parent / "data"
    )

    file_map = {
        "bundang_time.csv": "분당",
        "sports_time.csv": "올림픽",
        "ansan_time.csv": "안산",
        "anyang_time.csv": "안양",
        "gunpo_time.csv": "군포",
        "gwangmyeong_time.csv": "광명",
        "hwaseong_time.csv": "화성",
        "pyeongtaek_time.csv": "평택",
        "seongnam_time.csv": "성남",
        "siheung_time.csv": "시흥",
        "suwon_time.csv": "수원",
        "yongin_time.csv": "용인"
    }

    data_list = []

    print("\n[CSV 데이터 불러오기]")

    for filename, center_name in file_map.items():

        file_path = folder / filename

        temp = pd.read_csv(
            file_path,
            encoding="cp949"
        )

        temp = temp.rename(columns={
            "시작종료시간": "수강시간",
            "수강료": "수강금액",
            "기간시작일": "수강시작일",
            "기간종료일": "수강종료일"
        })

        if "센터명" not in temp.columns:

            temp["센터명"] = center_name

        data_list.append(temp)

        print(
            f"{center_name}: {len(temp)}개 데이터"
        )

    df = pd.concat(
        data_list,
        ignore_index=True
    )

    print("\n전체 데이터 수:", len(df))

    # State 타입 적용
    test_state: State = {

        "retry_count": 0,

        "max_retries": 3,

        "processed_data": {
            "df": df
        },

        "center": "분당",

        "target_month": "2026-07",

        "demand_weight": 1.0,

        "vacancy_weight": 0.3,

        "change_weight": 0.5
    }

    # 최적화 노드 실행
    result = time_optimizer(test_state)

    print("\n[최적화 상태]")

    print(result["optimization_status"])

    if result["optimization_status"] == "Optimal":

        print("\n[분석 대상]")

        print("센터:", test_state["center"])

        print("분석 월:", test_state["target_month"])

        print("\n[최적화 전후 비교]")

        for key, value in result["optimization_metrics"].items():

            print(f"{key}: {value}")

        print("\n[종목별 수요 분석]")

        print(
            pd.DataFrame(
                result["demand_summary"]
            ).to_string(index=False)
        )

        print("\n[강좌 변경 내역]")

        print(
            pd.DataFrame(
                result["change_summary"]
            ).to_string(index=False)
        )

        print("\n[최종 강좌 시간표]")

        print(
            pd.DataFrame(
                result["nice_time"]
            ).to_string(index=False)
        )

    else:

        print(result.get("message"))
