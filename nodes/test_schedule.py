
from collections import Counter
import re
import pandas as pd

from State import State, Course


DAYS = ['월', '화', '수', '목', '금', '토', '일']


# 시간을 분 단위로 변환
def to_minutes(value):
    hour, minute = map(int, value.split(':'))

    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError('잘못된 시간')

    return hour * 60 + minute


# 기존 강좌와 개선 강좌를 비교하기 위한 식별 기준
def course_key(course):
    return (
        course['sport'],
        course['audience'],
        course['course'],
        tuple(d for d in DAYS if d in course['day']),
        to_minutes(course['start']),
        to_minutes(course['end']),
        course['capacity']
    )


# 종목별 및 센터 전체 동시 운영 강좌 수 계산
def calculate_occupancy(counts):

    sport_occupancy = Counter()
    total_occupancy = Counter()

    for key, count in counts.items():

        sport, audience, course, days, start, end, capacity = key

        for day in days:
            for minute in range(start, end):

                sport_occupancy[sport, day, minute] += count
                total_occupancy[day, minute] += count

    return sport_occupancy, total_occupancy


# 최적화 전후 성과 지표 계산
def calculate_metrics(counts, demand):

    supply = Counter()
    day_count = Counter()
    time_count = Counter()

    course_count = 0
    operating_minutes = 0

    for key, count in counts.items():

        sport, audience, course, days, start, end, capacity = key

        course_count += count

        supply[sport, audience] += capacity * count

        operating_minutes += (
            (end - start) * len(days) * count
        )

        for day in days:
            day_count[day] += count

            # 시작 시간대별 편성 횟수
            time_count[f'{start // 60:02d}:00'] += count

    total_demand = sum(demand.values())
    total_capacity = sum(supply.values())

    served = sum(
        min(applicants, supply[group])
        for group, applicants in demand.items()
    )

    _, occupancy = calculate_occupancy(counts)

    return {
        'course_count': course_count,
        'capacity': total_capacity,
        'demand': total_demand,
        'served': served,
        'unmet': total_demand - served,
        'vacancy': total_capacity - served,

        'demand_rate': round(
            served / total_demand * 100, 2
        ) if total_demand else 0,

        'fill_rate': round(
            served / total_capacity * 100, 2
        ) if total_capacity else 0,

        'operating_minutes': operating_minutes,

        'max_occupancy': max(
            occupancy.values(), default=0
        ),

        'day_count': {
            day: day_count[day] for day in DAYS
        },

        'time_count': dict(sorted(time_count.items()))
    }


# 검증 노드
def test_schedule(state: State):

    errors = []
    warnings = []

    df = state['processed_data']['df'].copy()
    scheduled: list[Course] = state['nice_time']

    status = state.get('optimization_status')
    center = state.get('center')
    target_month = state.get('target_month')

    # 1. 최적화 상태 확인
    if status != 'Optimal':
        errors.append(f'최적화 실패: {status}')

    if not center or not target_month:
        errors.append('센터 또는 대상 월 정보가 없습니다.')

    # 2. 기존 시간표 추출
    months = pd.to_datetime(
        df['수강월'], errors='coerce'
    ).dt.strftime('%Y-%m')

    existing_df = df[
        (df['센터명'] == center)
        & (months == target_month)
    ].copy()

    if existing_df.empty:
        errors.append('대상 센터·월 기존 시간표 없음')

    existing_df['정원'] = pd.to_numeric(
        existing_df['정원'], errors='coerce'
    )

    existing_df['지원인원'] = pd.to_numeric(
        existing_df['지원인원'], errors='coerce'
    )

    existing_df['수강대상'] = (
        existing_df['수강대상'].fillna('미상')
    )

    original_counts = Counter()
    original_applicants = Counter()
    demand = Counter()

    skipped = 0

    # 3. 기존 강좌 집계
    for _, row in existing_df.iterrows():

        try:
            if pd.isna(row['종목']):
                raise ValueError()

            capacity = int(row['정원'])
            applicants = int(row['지원인원'])

            if capacity <= 0 or row['지원인원'] < 0:
                raise ValueError()

            match = re.search(
                r'(\d{1,2}:\d{2})\s*[-~]\s*(\d{1,2}:\d{2})',
                str(row['수강시간'])
            )

            if not match:
                raise ValueError()

            start, end = map(
                to_minutes, match.groups()
            )

            days = tuple(
                d for d in DAYS
                if d in str(row['수강요일'])
            )

            if end <= start or not days:
                raise ValueError()

            key = (
                str(row['종목']),
                str(row['수강대상']),
                str(row['강좌명']),
                days,
                start,
                end,
                capacity
            )

            original_counts[key] += 1
            original_applicants[key] += applicants

            demand[key[0], key[1]] += applicants

        except (ValueError, TypeError, OverflowError):
            skipped += 1

    if skipped:
        warnings.append(
            f'유효하지 않은 기존 데이터 {skipped}행 제외'
        )

    if not original_counts:
        errors.append('검증 가능한 기존 강좌가 없습니다.')

    # 4. 개선 시간표 데이터 검증
    optimized_counts = Counter()

    for course in scheduled:

        name = course.get('course', '미상')

        try:
            key = course_key(course)
            count = course['optimized_count']

            if course['center'] != center:
                errors.append(f'{name}: 센터 불일치')

            if key not in original_counts:
                errors.append(f'{name}: 기존에 없는 편성 조건')
                continue

            if type(count) is not int or count <= 0:
                errors.append(f'{name}: 운영 개수 오류')
                continue

            if key in optimized_counts:
                errors.append(f'{name}: 동일 편성 중복')
                continue

            old_count = original_counts[key]

            if course['original_count'] != old_count:
                errors.append(f'{name}: 기존 강좌 수 불일치')

            if course['original_applicants'] != original_applicants[key]:
                errors.append(f'{name}: 기존 지원인원 불일치')

            if course['total_capacity'] != course['capacity'] * count:
                errors.append(f'{name}: 총 정원 계산 오류')

            if count > old_count:
                expected_action = '증설'

            elif count < old_count:
                expected_action = '축소'

            else:
                expected_action = '유지'

            if course['action'] != expected_action:
                errors.append(f'{name}: 변경 유형 불일치')

            optimized_counts[key] = count

        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            errors.append(f'{name}: 필수 데이터 오류 ({exc})')

    # 5. 최적화 전후 성과 계산
    before = calculate_metrics(original_counts, demand)
    after = calculate_metrics(optimized_counts, demand)

    # 6. 총 운영시간 검증
    if after['operating_minutes'] > before['operating_minutes']:
        errors.append('기존 총 운영시간 초과')

    # 7. 기존 종목 유지 여부 검증
    original_sports = {
        key[0] for key in original_counts
    }

    optimized_sports = {
        key[0] for key in optimized_counts
    }

    missing_sports = original_sports - optimized_sports

    if missing_sports:
        errors.append(
            f'누락 종목: {sorted(missing_sports)}'
        )

    # 8. 동시 운영 강좌 수 검증
    old_sport, old_total = calculate_occupancy(
        original_counts
    )

    new_sport, new_total = calculate_occupancy(
        optimized_counts
    )

    sport_limits = Counter()

    for (sport, day, minute), count in old_sport.items():

        sport_limits[sport] = max(
            sport_limits[sport], count
        )

    exceeded_sports = set()

    for (sport, day, minute), count in new_sport.items():

        if count > sport_limits[sport]:
            exceeded_sports.add(sport)

    if exceeded_sports:
        errors.append(
            f'종목별 동시 운영 제한 초과: '
            f'{sorted(exceeded_sports)}'
        )

    total_limit = max(
        old_total.values(), default=0
    )

    if max(new_total.values(), default=0) > total_limit:
        errors.append('센터 전체 동시 운영 제한 초과')

    # 9. 증설·축소 내역 계산
    changes = []

    for key, old_count in original_counts.items():

        new_count = optimized_counts[key]

        if old_count == new_count:
            continue

        sport, audience, name, days, start, end, capacity = key

        changes.append({
            'course': name,
            'sport': sport,
            'audience': audience,
            'day': ','.join(days),
            'start': f'{start // 60:02d}:{start % 60:02d}',
            'end': f'{end // 60:02d}:{end % 60:02d}',
            'capacity': capacity,
            'original_count': old_count,
            'optimized_count': new_count,
            'difference': new_count - old_count,
            'action': '증설' if new_count > old_count else '축소'
        })

    # 10. 개선 효과 비교
    comparison = {
        key: round(after[key] - before[key], 2)
        for key in [
            'course_count',
            'capacity',
            'served',
            'unmet',
            'vacancy',
            'demand_rate',
            'fill_rate',
            'operating_minutes',
            'max_occupancy'
        ]
    }

    if after['demand_rate'] < before['demand_rate']:
        warnings.append('수요 충족률 감소')

    if after['vacancy'] > before['vacancy']:
        warnings.append('미충원 정원 증가')

    if after['max_occupancy'] == before['max_occupancy']:
        warnings.append('최대 동시 운영 강좌 수 변화 없음')

    warnings.append(
        '수요는 종목·수강대상별로 공유된다고 가정하여 계산함'
    )

    warnings.append(
        '지원인원은 더미데이터이며 실제 수요가 아님'
    )

    warnings.append(
        '실제 강사·시설 충돌은 검증할 수 없음'
    )

    # 11. 최종 검증 결과
    evaluation = 'RETRY' if errors else 'PASS'

    final_time = (
        f'검증 결과: {evaluation}\n'
        f'기존 강좌 수: {before["course_count"]}\n'
        f'개선 강좌 수: {after["course_count"]}\n'
        f'수요 충족률: {before["demand_rate"]}%'
        f' → {after["demand_rate"]}%\n'
        f'미충족 수요: {before["unmet"]}'
        f' → {after["unmet"]}\n'
        f'미충원 정원: {before["vacancy"]}'
        f' → {after["vacancy"]}\n'
        f'오류 수: {len(errors)}\n'
        f'경고 수: {len(warnings)}'
    )

    return {
        'evaluation': evaluation,
        'retry_reason': '; '.join(errors),

        'validation_result': {
            'center': center,
            'target_month': target_month,
            'before': before,
            'after': after,
            'comparison': comparison,
            'changes': changes,
            'excluded_records': skipped,
            'errors': errors,
            'warnings': warnings
        },

        'final_time': final_time
    }
