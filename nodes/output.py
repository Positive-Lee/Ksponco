
import pandas as pd

from State import State, Course


def output(state: State):

    # 1. 검증 결과 가져오기
    evaluation = state['evaluation']
    validation = state['validation_result']
    final_time = state['final_time']

    scheduled: list[Course] = state['nice_time']

    before = validation['before']
    after = validation['after']
    comparison = validation['comparison']

    changes = validation['changes']
    errors = validation['errors']
    warnings = validation['warnings']

    # 출력 내용을 저장할 리스트
    lines = []

    # 2. 기본 정보 출력
    lines.append('=' * 70)
    lines.append('ClassDNA AI 시간표 최적화 결과')
    lines.append('=' * 70)

    lines.append(f"대상 센터: {validation['center']}")
    lines.append(f"대상 수강월: {validation['target_month']}")
    lines.append(
        f"최적화 상태: {state['optimization_status']}"
    )
    lines.append(f'검증 결과: {evaluation}')

    if evaluation != 'PASS':
        lines.append(
            '주의: 검증에 실패한 결과이므로 최종 시간표로 사용할 수 없습니다.'
        )

    # 3. 최적화 전후 성과 비교
    metric_names = {
        'course_count': '운영 강좌 수',
        'capacity': '총 정원',
        'served': '예상 수용 인원',
        'unmet': '미충족 수요',
        'vacancy': '미충원 정원',
        'demand_rate': '수요 충족률(%)',
        'fill_rate': '정원 충원율(%)',
        'operating_minutes': '주간 총 운영시간(분)',
        'max_occupancy': '최대 동시 운영 강좌 수'
    }

    metric_rows = []

    for key, name in metric_names.items():

        metric_rows.append({
            '평가 항목': name,
            '기존': before[key],
            '개선안': after[key],
            '변화량': comparison[key]
        })

    metrics_df = pd.DataFrame(metric_rows)

    lines.append('\n[1] 최적화 전후 성과 비교')
    lines.append(metrics_df.to_string(index=False))

    # 4. 증설 및 축소 강좌 출력
    lines.append('\n[2] 강좌 증설·축소 내역')

    if changes:

        changes_df = pd.DataFrame(changes)

        changes_df = changes_df.rename(columns={
            'course': '강좌명',
            'sport': '종목',
            'audience': '수강대상',
            'day': '요일',
            'start': '시작시간',
            'end': '종료시간',
            'capacity': '강좌별 정원',
            'original_count': '기존 운영 수',
            'optimized_count': '개선 운영 수',
            'difference': '변화량',
            'action': '변경 유형'
        })

        lines.append(changes_df.to_string(index=False))

    else:
        lines.append('변경된 강좌가 없습니다.')

    # 5. 개선 시간표 출력
    lines.append('\n[3] 개선 시간표')

    if scheduled:

        schedule_df = pd.DataFrame(scheduled)

        schedule_df = schedule_df[[
            'course',
            'sport',
            'audience',
            'day',
            'start',
            'end',
            'capacity',
            'optimized_count',
            'total_capacity',
            'action'
        ]]

        schedule_df = schedule_df.sort_values(
            by=['start', 'sport', 'course']
        )

        schedule_df = schedule_df.rename(columns={
            'course': '강좌명',
            'sport': '종목',
            'audience': '수강대상',
            'day': '요일',
            'start': '시작시간',
            'end': '종료시간',
            'capacity': '강좌별 정원',
            'optimized_count': '운영 강좌 수',
            'total_capacity': '총 정원',
            'action': '변경 유형'
        })

        lines.append(schedule_df.to_string(index=False))

    else:
        lines.append('생성된 개선 시간표가 없습니다.')

    # 6. 요일별 편성 비교
    lines.append('\n[4] 요일별 편성 변화')

    day_rows = []

    for day in ['월', '화', '수', '목', '금', '토', '일']:

        old_count = before['day_count'].get(day, 0)
        new_count = after['day_count'].get(day, 0)

        day_rows.append({
            '요일': day,
            '기존': old_count,
            '개선안': new_count,
            '변화량': new_count - old_count
        })

    day_df = pd.DataFrame(day_rows)

    lines.append(day_df.to_string(index=False))

    # 7. 시간대별 편성 비교
    lines.append('\n[5] 시간대별 편성 변화')

    time_rows = []

    time_slots = sorted(
        set(before['time_count'])
        | set(after['time_count'])
    )

    for time_slot in time_slots:

        old_count = before['time_count'].get(time_slot, 0)
        new_count = after['time_count'].get(time_slot, 0)

        time_rows.append({
            '시작 시간대': time_slot,
            '기존': old_count,
            '개선안': new_count,
            '변화량': new_count - old_count
        })

    if time_rows:

        time_df = pd.DataFrame(time_rows)

        lines.append(time_df.to_string(index=False))

    else:
        lines.append('비교할 시간대 정보가 없습니다.')

    # 8. 검증 오류 출력
    lines.append('\n[6] 검증 오류')

    if errors:

        for error in errors:
            lines.append(f'- {error}')

    else:
        lines.append('검증 오류 없음')

    # 9. 경고 및 한계 출력
    lines.append('\n[7] 경고 및 검증 한계')

    lines.append(
        f"분석 제외 데이터: {validation['excluded_records']}행"
    )

    if warnings:

        for warning in warnings:
            lines.append(f'- {warning}')

    else:
        lines.append('경고 없음')

    # 10. 최종 검증 요약
    lines.append('\n[8] 최종 검증 요약')
    lines.append(final_time)

    lines.append('=' * 70)

    # 11. 전체 출력 내용을 문자열로 변환
    output_result = '\n'.join(lines)

    print(output_result)

    return {
        'output_result': output_result
    }
'''  테스트 코드
if __name__ == "__main__":

    from nodes.data import data
    from nodes.time_optimizer import time_optimizer
    from nodes.test_schedule import test_schedule

    state = {
        "center": "분당",
        "target_month": "2026-07",
        "retry_count": 0
    }

    state.update(data(state))
    state.update(time_optimizer(state))
    state.update(test_schedule(state))
    state.update(output(state))
'''