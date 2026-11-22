from typing import TypedDict

class State(TypedDict):
    retry_count : int #반복 횟수

    input_data : str #입력받은 데이터
    processed_data : dict #정리된 데이터
    ugly_time : str #개선이 필요한 구간 데이터
    nice_time : str #개선된 시간표 데이터
    final_time : str #최종 시간표 데이터

    output_result : str #최종 출력