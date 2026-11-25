

import pulp

# 2번 담당: 강좌 시간표 최적화
def time_optimizer(state):
    courses = state["input_data"]

    # 배정 가능한 시간대
    time_slots = [
        "월 09:00", "월 10:00", "월 11:00",
        "화 09:00", "화 10:00", "화 11:00"
    ]

    # 최적화 문제 생성 (시간대별 강좌 집중 최소화)
    model = pulp.LpProblem("Schedule_Optimization", pulp.LpMinimize)

    # 강좌별 시간대 배정 변수
    x = {
        (i, t): pulp.LpVariable(f"x_{i}_{t}", cat="Binary")
        for i in range(len(courses))
        for t in range(len(time_slots))
    }

    # 시간대별 최대 강좌 수
    max_load = pulp.LpVariable("max_load", lowBound=0, cat="Integer")

    # 목적함수: 최대 시간대 집중도 최소화
    model += max_load

    # 각 강좌는 반드시 하나의 시간대에 배정
    for i in range(len(courses)):
        model += pulp.lpSum(x[i, t] for t in range(len(time_slots))) == 1

    # 각 시간대의 강좌 수가 max_load 이하
    for t in range(len(time_slots)):
        model += pulp.lpSum(x[i, t] for i in range(len(courses))) <= max_load

    # 최적화 실행
    model.solve(pulp.PULP_CBC_CMD(msg=False))

    if pulp.LpStatus[model.status] != "Optimal":
        return {
            "nice_time": [],
            "optimization_status": pulp.LpStatus[model.status]
        }

    # 최적화 결과 정리
    optimized_schedule = []

    for i, course in enumerate(courses):
        for t, slot in enumerate(time_slots):
            if pulp.value(x[i, t]) > 0.5:
                optimized_schedule.append({
                    "course": course["course"],
                    "time": slot
                })

    return {
        "nice_time": optimized_schedule,
        "optimization_status": "Optimal"
    }


# 단독 실행 테스트
if __name__ == "__main__":
    test_state = {
        "input_data": [
            {"course": "수영"},
            {"course": "요가"},
            {"course": "필라테스"},
            {"course": "헬스"},
            {"course": "에어로빅"},
            {"course": "배드민턴"}
        ]
    }

    result = time_optimizer(test_state)

    print("최적화 상태:", result["optimization_status"])
    print("\n최적화된 강좌 시간표:")

    for item in result["nice_time"]:
        print(item)
