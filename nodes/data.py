import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import warnings
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

def data(state):
    path1 = r'C:\Users\User\Desktop\gongmo\bundang_time.csv'
    path2 = r'C:\Users\User\Desktop\gongmo\sports_time.csv'

    data1 = pd.read_csv(path1, encoding='cp949')
    data2 = pd.read_csv(path2, encoding='cp949')

    #print(data1.columns)
    #print(data2.columns)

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
    df = pd.concat([data1, data2], ignore_index=True)

    #print(df.head())

    # 데이터 구조 확인
    # print(df.shape)
    # print(df.info())

    # # 결측치 확인
    # print(df.isnull().sum())

    # # 중복 데이터 확인
    # print("중복 행:", df.duplicated().sum())

    # 수강대상 결측치 처리
    df['수강대상'] = df['수강대상'].fillna('미상')

    # 결과 확인
    # print(df.isnull().sum())

    # print(df['수강요일'].unique())
    # print(df['수강시간'].unique())
    # print(df['수강월'].min())
    # print(df['수강월'].max())

    # 머신러닝용 데이터 생성
    # X는 머신러닝용 데이터
    X = df[['센터명', '수강요일', '수강시간', '정원']].copy()

    # 센터명 수치화
    X = pd.get_dummies(X, columns=['센터명'], dtype=int)

    # 요일별 수치화
    days = ['월', '화', '수', '목', '금', '토', '일']

    for day in days:
        X[day] = X['수강요일'].str.contains(day, na=False).astype(int)

    # 시작시간을 분 단위로 변환
    X['시작시간'] = X['수강시간'].str.split('-').str[0]
    X['시작시간'] = pd.to_timedelta(X['시작시간'] + ':00').dt.total_seconds() / 60

    # 기존 문자열 컬럼 삭제
    X = X.drop(columns=['수강요일', '수강시간'])

    # # 결과 확인
    # print(X.head())
    # print(X.isnull().sum())
    # #결과
    #      정원  센터명_분당  센터명_올림픽  월  화  수  목  금  토  일    시작시간
    # 0  30.0       1        0  1  1  1  1  1  0  0   540.0
    # 1  30.0       1        0  1  1  1  1  1  0  0   540.0
    # 2  30.0       1        0  1  1  1  1  1  0  0   540.0
    # 3  30.0       1        0  1  1  1  1  1  0  0  1260.0
    # 4  30.0       1        0  1  1  1  1  1  0  0  1260.0
    # 정원         1

    # 정원 결측치가 있는 행 제외
    X = X.dropna(subset=['정원'])

    # 스케일링
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # 결과 확인
    #print(X_scaled[:5])

    # 군집 수별 Inertia 저장
    inertias = []

    # K = 2 ~ 10
    for k in range(2, 11):
        model = KMeans(n_clusters=k, random_state=42, n_init=10)
        model.fit(X_scaled)
        inertias.append(model.inertia_)

    # 엘보우 그래프
    # 그래프 분석결과 명확한 결과는 K=8일때
    # plt.figure(figsize=(8, 5))
    # plt.plot(range(2, 11), inertias, marker='o')
    # plt.xlabel('Number of Clusters (K)')
    # plt.ylabel('Inertia')
    # plt.title('K-Means Elbow Method')
    # plt.xticks(range(2, 11))
    # plt.grid(True)
    # plt.show()

    # 군집 수별 Silhouette Score
    # scores = []

    #명확한 분석을 위해 K=6,7,8로 설정해 비교
    # for k in [6, 7, 8]:
    #     model = KMeans(n_clusters=k, random_state=42, n_init=10)
    #     labels = model.fit_predict(X_scaled)

    #     score = silhouette_score(
    #         X_scaled,
    #         labels,
    #         sample_size=5000,
    #         random_state=42
    #     )
    #     scores.append(score)

    #     print(f'K={k}, Silhouette Score={score:.4f}')

    # 그래프 출력
    # 역시 K=8일때 가장 높은 점수로 분석결과와 일치
    # plt.figure(figsize=(8, 5))
    # plt.plot([6, 7, 8], scores, marker='o')
    # plt.xlabel('Number of Clusters (K)')
    # plt.ylabel('Silhouette Score')
    # plt.title('K-Means Silhouette Score')
    # plt.xticks([6, 7, 8])
    # plt.grid(True)
    # plt.show()

    # K-Means 모델 학습
    kmeans = KMeans(n_clusters=8, random_state=42, n_init=10)

    # 군집 학습 및 예측
    labels = kmeans.fit_predict(X_scaled)

    # 군집 결과 저장
    X['cluster'] = labels

    # 군집별 데이터 개수 확인
    #print(X['cluster'].value_counts().sort_index())

    # 군집별 평균값 확인
    cluster_summary = X.groupby('cluster').mean()

    #print(cluster_summary.round(2))

    return {
        "processed_data": {
        "df": df,
        "X": X,
        "X_scaled": X_scaled,
        "cluster_summary": cluster_summary
        }
    }