# Ksponco

공공 문화센터 12곳의 강좌 편성 데이터를 입력으로 받아, 수요 대비 공급을 다시 배치해 **수요 충족률을 높인 시간표 개선안**을 만들고, 전후 지표로 검증하는 AI 파이프라인입니다.

LangGraph로 5개 노드를 연결했고, 검증을 통과하지 못한 결과는 최대 3회까지 자동으로 다시 최적화합니다.

## 파이프라인

```
data → ai_pattern → time_optimizer → test_schedule → output
                                          │
                                          └─ 검증 실패 시 time_optimizer로 재시도 (최대 3회)
```

| 노드 | 파일 | 역할 |
| --- | --- | --- |
| `data` | `nodes/data.py` | 센터별 CSV 12개를 통합·정제하고, K-Means로 센터·시간대를 군집화 |
| `ai_pattern` | `nodes/ai_pattern.py` | 군집 결과를 LLM(gpt-4.1-mini)으로 해석해 비효율 시간대 요약을 생성 |
| `time_optimizer` | `nodes/time_optimizer.py` | PuLP(CBC) 정수계획법으로 수요 충족·미충원 정원 최소화·편성 변경 최소화의 가중합을 최적화 |
| `test_schedule` | `nodes/test_schedule.py` | 시간 충돌·정원·운영시간 등 규칙 검증과 최적화 전후 성과 지표 계산 |
| `output` | `nodes/output.py` | 전후 지표 비교표와 강좌 변경 내역 리포트 출력 |

노드 사이에 주고받는 값(분석 조건, 최적화 가중치, 최적화 결과, 검증 결과)은 `State.py`의 `State`(TypedDict)로 정의되어 있습니다.

## 입력 데이터

- `data/` 아래 센터별 강좌 편성 CSV 12개 (cp949 인코딩): 분당·올림픽·안산·안양·군포·광명·화성·평택·성남·시흥·수원·용인
- 전체 37,088행

## 실행

```bash
pip install pandas scikit-learn matplotlib seaborn pulp langgraph langchain-openai openai python-dotenv ipython
python main.py
```

- `main.py`는 `분당 / 2026-07`을 기본 대상으로 실행합니다. 센터·대상 월·가중치는 `initial_state`에서 바꿉니다.
- `ai_pattern` 노드는 `api_key.txt`(또는 환경변수 `OPENAI_API_KEY`)의 키로 OpenAI를 호출합니다. 키가 없으면 이 노드가 초기화 단계에서 실패하므로, 아래 실측 실행에서는 이 노드만 고정 문자열을 반환하도록 바꿔 실행했습니다. 이 노드가 만드는 요약은 이후 최적화·검증 노드에서 쓰이지 않습니다.
- `api_key.txt`와 `.env`는 `.gitignore`에 등록되어 있습니다.

## 실행 결과 (2026-12-13 로컬 실측)

12개 센터 × 2026년 5·6·7월, 센터-월 36건 기준입니다.

| 항목 | 기존 편성 | 최적화 편성 | 변화 |
| --- | ---: | ---: | ---: |
| 수요 충족률 | 95.48% | 98.36% | +2.88%p |
| 미충족 수요 | 4,552명 | 1,654명 | −63.7% |
| 미충원 정원 | 4,121석 | 2,678석 | −35.0% |

- 36건 중 34건이 `Optimal` + `PASS`, 2건은 해당 월 데이터가 없어 `NoData`였습니다.
- 편성 변경 905건 / 3,793건 (23.86%)
- 1회 최적화 평균 11.6초
- 강좌 사이 유휴 공백 비율은 16.36% → 17.77%로 늘어 개선 과제로 남아 있습니다.

## 역할

3인 팀 프로젝트입니다. 이 저장소에서 이준영(@Positive-Lee)이 LangGraph 그래프와 State 설계(`main.py`, `State.py`), 검증 노드(`test_schedule`), 출력 노드(`output`)를 맡았습니다.
