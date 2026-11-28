import pandas as pd


def output(state):
    result = state['validation_result']
    schedule = pd.DataFrame(state['nice_time'])
    df = state['processed_data']['df']
    months = pd.to_datetime(df['수강월'], errors='coerce').dt.strftime('%Y-%m')
    existing = df[(df['센터명'] == state['center']) & (months == state['target_month'])]
    columns = ['강좌명', '수강요일', '수강시간']
    old_table = existing[columns].to_string(index=False) if not existing.empty else '없음'
    new_table = schedule.to_string(index=False) if not schedule.empty else '없음'
    lines = [f"센터: {state['center']} / 대상 월: {state['target_month']}",
             f"최적화 상태: {state.get('optimization_status')}",
             f"검증 결과: {state['evaluation']}",
             f"기존 강좌 기록: {result['existing_course_count']}개",
             f"신규 요청 / 배정: {result['requested_count']} / {result['optimized_count']}",
             f"검증된 신규 강좌의 기존 강좌 중첩 합계: {result['total_overlap']}",
             '\n[기존 시간표]', old_table, '\n[신규 편성 시간표]', new_table,
             '\n[검증 오류]', * (result['errors'] or ['없음']), '\n[주의사항]', *result['warnings']]
    report = '\n'.join(lines)
    print(report)
    return {'output_result': report}
