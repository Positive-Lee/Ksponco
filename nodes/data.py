import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import warnings
from pathlib import Path

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

def data(state):
        #저희 폴더위치 맞추려면 이렇게 수정 해야할것같아서 수정했습니다 이대로 돌리면 3명다 될거에요~
    data_dir = Path(__file__).resolve().parent.parent / "data"

    path1 = data_dir / "bundang_time.csv"
    path2 = data_dir / "sports_time.csv"
    path3 = data_dir / "ansan_time.csv"
    path4 = data_dir / "anyang_time.csv"
    path5 = data_dir / "gunpo_time.csv"
    path6 = data_dir / "gwangmyeong_time.csv"
    path7 = data_dir / "hwaseong_time.csv"
    path8 = data_dir / "pyeongtaek_time.csv"
    path9 = data_dir / "seongnam_time.csv"
    path10 = data_dir / "siheung_time.csv"
    path11 = data_dir / "suwon_time.csv"
    path12 = data_dir / "yongin_time.csv"
    # path1 = r'C:\Users\User\Desktop\gongmo\bundang_time.csv'
    # path2 = r'C:\Users\User\Desktop\gongmo\sports_time.csv'
    # path3 = r'C:\Users\User\Desktop\gongmo\ansan_time.csv'
    # path4 = r'C:\Users\User\Desktop\gongmo\anyang_time.csv'
    # path5 = r'C:\Users\User\Desktop\gongmo\gunpo_time.csv'
    # path6 = r'C:\Users\User\Desktop\gongmo\gwangmyeong_time.csv'
    # path7 = r'C:\Users\User\Desktop\gongmo\hwaseong_time.csv'
    # path8 = r'C:\Users\User\Desktop\gongmo\pyeongtaek_time.csv'
    # path9 = r'C:\Users\User\Desktop\gongmo\seongnam_time.csv'
    # path10 = r'C:\Users\User\Desktop\gongmo\siheung_time.csv'
    # path11 = r'C:\Users\User\Desktop\gongmo\suwon_time.csv'
    # path12 = r'C:\Users\User\Desktop\gongmo\yongin_time.csv'

    data1 = pd.read_csv(path1, encoding='cp949')
    data2 = pd.read_csv(path2, encoding='cp949')
    data3 = pd.read_csv(path3, encoding='cp949')
    data4 = pd.read_csv(path4, encoding='cp949')
    data5 = pd.read_csv(path5, encoding='cp949')
    data6 = pd.read_csv(path6, encoding='cp949')
    data7 = pd.read_csv(path7, encoding='cp949')
    data8 = pd.read_csv(path8, encoding='cp949')
    data9 = pd.read_csv(path9, encoding='cp949')
    data10 = pd.read_csv(path10, encoding='cp949')
    data11 = pd.read_csv(path11, encoding='cp949')
    data12 = pd.read_csv(path12, encoding='cp949')

    # 컬럼명 통일
    data1 = data1.rename(columns={
        '시작종료시간': '수강시간',
        '수강료': '수강금액',
        '기간시작일': '수강시작일',
        '기간종료일': '수강종료일'
    })

    # 불필요한 컬럼 삭제
    data1 = data1.drop(columns=['강좌번호'])
    data2 = data2.drop(columns=['강좌서브일련번호'])

    # 센터 구분 컬럼 추가
    data1['센터명'] = '분당'
    data2['센터명'] = '올림픽'

    # 데이터 통합
    df = pd.concat([
        data1, data2, data3, data4,
        data5, data6, data7, data8,
        data9, data10, data11, data12
    ], ignore_index=True)

    # 수강대상 결측치 처리
    df['수강대상'] = df['수강대상'].fillna('미상')

    # 머신러닝용 데이터 생성
    X = df[['센터명', '수강요일', '수강시간', '정원']].copy()

    # 요일별 수치화
    days = ['월', '화', '수', '목', '금', '토', '일']

    for day in days:
        X[day] = X['수강요일'].str.contains(
            day, na=False
        ).astype(int)

    # 시작시간을 분 단위로 변환
    X['시작시간'] = X['수강시간'].str.split('-').str[0]
    X['시작시간'] = (
        pd.to_timedelta(X['시작시간'] + ':00')
        .dt.total_seconds() / 60
    )

    # 기존 문자열 컬럼 삭제
    X = X.drop(columns=['수강요일', '수강시간'])

    # 정원 및 시작시간 결측치 제외
    X = X.dropna(subset=['정원', '시작시간'])

    # 센터별 K-Means 학습
    X_list = []
    scaled_list = []
    k_results = []

    cluster_offset = 0

    for center, group in X.groupby('센터명'):

        # 센터명 제외하고 학습
        features = group.drop(columns=['센터명']).copy()

        # 스케일링
        scaler = StandardScaler()
        X_scaled_center = scaler.fit_transform(features)

        # 센터별 최적 K 탐색
        best_k = None
        best_score = -1

        max_k = min(20, len(features) - 1)

        for k in range(2, max_k + 1):

            model = KMeans(
                n_clusters=k,
                random_state=42,
                n_init=10
            )

            labels = model.fit_predict(X_scaled_center)

            score = silhouette_score(
                X_scaled_center,
                labels,
                sample_size=min(1000, len(features)),
                random_state=42
            )

            if score > best_score:
                best_score = score
                best_k = k

        # 선택된 K로 최종 학습
        kmeans = KMeans(
            n_clusters=best_k,
            random_state=42,
            n_init=10
        )

        labels = kmeans.fit_predict(X_scaled_center)

        # 센터별 군집 번호가 겹치지 않도록 설정
        group = group.copy()
        group['cluster'] = labels + cluster_offset

        cluster_offset += best_k

        X_list.append(group)

        scaled_list.append(
            pd.DataFrame(
                X_scaled_center,
                index=group.index,
                columns=features.columns
            )
        )

        k_results.append({
            '센터명': center,
            '최적 K': best_k,
            'Silhouette Score': round(best_score, 4),
            '데이터 수': len(group)
        })

    # 센터별 결과 통합
    X = pd.concat(X_list).sort_index()

    X_scaled = (
        pd.concat(scaled_list)
        .sort_index()
        .to_numpy()
    )

    # 군집별 평균값
    cluster_summary = X.groupby('cluster').mean(
        numeric_only=True
    )

    # 군집별 센터명 추가
    cluster_summary.insert(
        0,
        '센터명',
        X.groupby('cluster')['센터명'].first()
    )

    # 센터별 K 선택 결과
    k_summary = pd.DataFrame(k_results)

    return {
        "processed_data": {
            "df": df,
            "X": X,
            "X_scaled": X_scaled,
            "cluster_summary": cluster_summary,
            "k_summary": k_summary
        }
    }


if __name__ == "__main__":
    result = data({})

    print("\n[센터별 최적 K]")
    print(result["processed_data"]["k_summary"].to_string(index=False))

    print("\n[군집별 데이터 개수]")
    print(
        result["processed_data"]["X"]
        .groupby(['센터명', 'cluster'])
        .size()
    )

    print("\n[군집별 평균값]")
    print(
        result["processed_data"]["cluster_summary"]
        .round(2)
        .to_string()
    )
