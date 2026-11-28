from collections import Counter
from itertools import combinations
import re
import pandas as pd

DAYS = ['월', '화', '수', '목', '금', '토', '일']


def to_minutes(value):
    hour, minute = map(int, value.split(':'))
    if not (0 <= hour <= 24 and 0 <= minute < 60 and (hour < 24 or minute == 0)):
        raise ValueError('잘못된 시간')
    return hour * 60 + minute


def overlaps(a, b):
    return a['day'] == b['day'] and a['start'] < b['end'] and b['start'] < a['end']


def test_schedule(state):
    errors, warnings = [], []
    requested = state['new_courses']
    scheduled = state['nice_time']
    status = state.get('optimization_status')
    if status != 'Optimal':
        errors.append(f'최적화 실패: {status}')
    if not requested:
        errors.append('신규 강좌 요청이 없습니다.')
    if len(requested) != len(scheduled):
        errors.append('요청 강좌 수와 배정 강좌 수 불일치')
    original = Counter(c['course'] for c in requested)
    actual = Counter(c.get('course') for c in scheduled)
    missing, added = original - actual, actual - original
    if missing:
        errors.append(f'누락 강좌: {dict(missing)}')
    if added:
        errors.append(f'추가 또는 초과 중복 강좌: {dict(added)}')
    if any(n > 1 for n in original.values()):
        errors.append('동일 강좌명 요청은 고유 ID가 필요합니다.')
    requests = {c['course']: c for c in requested}
    opening = to_minutes(state.get('opening_time', '09:00'))
    closing = to_minutes(state.get('closing_time', '21:00'))
    interval = state.get('interval_minutes', 30)
    df = state['processed_data']['df']
    months = pd.to_datetime(df['수강월'], errors='coerce').dt.strftime('%Y-%m')
    existing_df = df[(df['센터명'] == state['center']) & (months == state['target_month'])]
    existing = []
    skipped = 0
    for _, row in existing_df.iterrows():
        match = re.search(r'(\d{1,2}:\d{2})\s*[-~]\s*(\d{1,2}:\d{2})', str(row['수강시간']))
        try:
            start, end = map(to_minutes, match.groups()) if match else (0, 0)
            days = [d for d in DAYS if d in str(row['수강요일'])]
            if end <= start or not days:
                raise ValueError()
        except ValueError:
            skipped += 1
            continue
        existing.extend({'day': d, 'start': start, 'end': end} for d in days)
    if existing_df.empty:
        errors.append('대상 센터·월 기존 시간표 없음')
    if skipped:
        errors.append(f'기존 시간표 해석 불가: {skipped}행')
    if existing_df['수강요일'].astype(str).str.contains(r'\(', regex=True).any():
        warnings.append('괄호 요일은 Optimizer와 동일하게 포함하여 계산했습니다.')
    if interval <= 0 or opening >= closing:
        errors.append('운영시간 또는 편성 간격 설정 오류')
    checked = []
    overlap_details = []
    for c in scheduled:
        name = c.get('course')
        try:
            start, end = to_minutes(c['start']), to_minutes(c['end'])
            day = c['day']
            request = requests[name]
            if c['center'] != state['center']:
                errors.append(f'{name}: 센터 불일치')
            if day not in DAYS or day not in request.get('allowed_days', DAYS):
                errors.append(f'{name}: 허용 요일 위반')
            if not opening <= start < end <= closing:
                errors.append(f'{name}: 운영시간 위반')
            if end - start != request['duration']:
                errors.append(f'{name}: 수업 길이 불일치')
            if interval > 0 and (start - opening) % interval:
                errors.append(f'{name}: 편성 간격 위반')
            slot = {'course': name, 'day': day, 'start': start, 'end': end}
            checked.append(slot)
            count = sum(overlaps(slot, old) for old in existing)
            if c.get('existing_overlap') != count:
                errors.append(f'{name}: 기존 강좌 중첩 계산 불일치')
            overlap_details.append({'course': name, 'existing_overlap': count})
        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            errors.append(f'{name}: 필수 데이터 오류 ({exc})')
    for a, b in combinations(checked, 2):
        if overlaps(a, b):
            errors.append(f"신규 강좌 충돌: {a['course']} / {b['course']}")
    warnings.append('강사·시설 충돌 및 실제 수요는 현재 데이터로 검증하지 않음')
    evaluation = 'RETRY' if errors else 'PASS'
    return {'evaluation': evaluation, 'retry_reason': '; '.join(errors),
            'validation_result': {'requested_count': len(requested), 'optimized_count': len(scheduled),
                'missing_courses': dict(missing), 'added_courses': dict(added),
                'existing_course_count': len(existing_df), 'overlap_details': overlap_details,
                'total_overlap': sum(c['existing_overlap'] for c in overlap_details),
                'errors': errors, 'warnings': warnings}}
