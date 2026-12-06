# 🎬 영화 데이터로 읽는 박스오피스

**씨네21 스크래핑 × KOBIS OpenAPI** — 두 출처를 직접 수집하고, 시간축을 맞춘 뒤, 흥행의 쏠림과 1년의 리듬까지 파고듭니다.

<p>
<img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
<img alt="Jupyter" src="https://img.shields.io/badge/Jupyter-Notebook-F37626?logo=jupyter&logoColor=white">
<img alt="pandas" src="https://img.shields.io/badge/pandas-2.2-150458?logo=pandas&logoColor=white">
<img alt="License" src="https://img.shields.io/badge/License-MIT-2ea44f">
</p>

씨네21은 **영화의 맥락**(장르·등급·평론)을, KOBIS는 **흥행의 수치**(관객·매출·스크린)를 줍니다.
두 창을 겹쳐야 *"이 영화는 어떤 영화이고, 얼마나 팔렸나"* 가 한 줄에 놓입니다.

---

## ⚠️ 먼저 읽어 주세요 — 씨네21 `audience` 는 **최근 6일 합계**입니다

이 프로젝트에서 가장 헷갈리기 쉬운 지점이라 맨 앞에 둡니다.

> **씨네21 영화 상세 페이지의 `audience` 값은 "개봉 후 누적 관객수"가 아니라,
> 수집일을 제외한 최근 6일간의 관객수 합계입니다.**

| 항목 | 실제 의미 | 비고 |
| :--- | :--- | :--- |
| `audience` | 수집일 제외 **최근 6일 합계** (이번 수집: 11-23 ~ 11-28) | 하루치가 아닙니다 |
| `cumulative_audience` | **개봉 이후 누적** (KOBIS `audi_acc` 와 동일) | 이쪽이 누적값 |
| 두 값을 더하면 | ❌ **이중 집계** — 같은 관객을 두 번 셉니다 | 절대 합산하지 마세요 |

**이렇게 판단한 근거** — 같은 10편을 KOBIS 일별 데이터로 6일 창(11-23 ~ 11-28) 합산해 대조했습니다.

- 10편 전부 매칭, 평균 오차 **6.23%**, 중앙값 **0.00%**, 상관계수 **r = 0.999**
- 오차 1% 미만 **8편** (치이카와 0.02% · 슬픈 열대 0.49% · 헥스 1.02%)
- 유일한 예외는 **라라랜드 60.72%** — Top10 에 2일만 진입해 6일 창을 채우지 못한 경우

따라서 이 저장소의 **모든 비중(%) 계산은 `audience`(6일 창)** 을 기준으로 하고,
`cumulative_audience` 는 **"개봉 후 총관객"을 서술할 때만** 따로 씁니다.
**데이터 기준일은 2026-11-28**(KOBIS 수집 종료일)입니다.

---

## 📌 한눈에 보기

| 항목 | 내용 |
| :--- | :--- |
| **출처** | 씨네21(영화 상세 + 전문가 20자평) · KOBIS 오픈API(일별 박스오피스) |
| **수집 규모** | 영화 **10편 × 14열** · 평론 **31건 × 6열** · 일별 박스오피스 **3,650행 × 18열** |
| **기간** | KOBIS **2025-11-29 ~ 2026-11-28 (365일)** · 씨네21 **2026-11-29** 수집 |
| **분석 환경** | Python 3.12 · pandas · statsmodels · kiwipiepy · matplotlib |
| **노트북** | `notebooks/movie_boxoffice_analysis.ipynb` — **99셀**(코드 32 · 마크다운 67), 그림 15, **에러 0** |
| **API 호출** | 365회 (일일 한도 3,000회의 **12%**) — 날짜별 JSON 캐시로 재실행 시 실패분만 재요청 |

---

## 🔎 이 프로젝트가 답하는 세 가지 질문

| | 질문 | 답이 있는 곳 |
| :--- | :--- | :--- |
| **Q1** | 상위 10편은 어떤 영화들인가 — 장르·등급·국가, 그리고 흥행은 어디에 몰려 있는가? | `PART 4` |
| **Q2** | 평론가의 별점은 흥행을 예측하는가? | `PART 5` |
| **Q3** | 20자평 31건은 무슨 말을 하는가 · 365일 관객수에는 어떤 리듬이 있는가? | `PART 6 · 7` |

### 결과 요약

| 분석 | 핵심 수치 |
| :--- | :--- |
| **쏠림 (6일 창)** | 1위가 Top10 합계의 **40.4%**, Top3 **69.7%**, 하위 5편 합계 **13.3%** |
| **쏠림 (365일 교차 확인)** | 하루 1위 한 편이 그날 Top10 합계의 **50.2%**(중앙 48.4%, 최대 88.3%), Top3 **81.1%** |
| **평점 vs 흥행** | `r = +0.195, p = 0.643` · `ρ = +0.048, p = 0.911` (n=8) → **유의미한 관계 없음** |
| **텍스트** | 평론 **31건 · 평론가 17명 · 8편**, 평균 **25.5자**, 고유 어휘 **95%**(120토큰 중 114) |
| **시계열** | 주말/평일 **2.23배**(`F=25.8, p=1.9e-25, η²=0.302`), STL 계절 **41.1%** / 추세 **26.9%** / 잔차 **28.3%** |
| **예측** | 28일 창 9회 백테스트 — 계절 naive **MAPE 49.4%** > STL+ETS 60.6% > ETS 68.2% > SARIMA 85.8% |
| **반증된 가설** | "개봉 주에 급등한다" → 신작 있는 날 **1.00배**, `p = 0.984` → **기각** |

> **한 줄 결론** — 박스오피스는 *한 편이 절반을 가져가는* 구조이고, 그 위에 요일·계절의 리듬이 얹혀 있습니다.
> 평론 점수는 그 리듬을 설명하지 못합니다.

---

## 📁 폴더 구조

```text
movie-boxoffice-analysis/
├── src/
│   ├── cine21_collect.py        # 씨네21 Top10 + 상세(14열) + 전문가 20자평 수집
│   └── kobis_collect.py         # KOBIS 일별 박스오피스 (DAYS 상수 한 줄로 기간 조절)
├── notebooks/
│   └── movie_boxoffice_analysis.ipynb   # 분석 보고서 (PART 1 ~ 7)
├── data/
│   ├── raw/                     # 수집 CSV — git 미포함, 스크립트로 재생성
│   └── processed/               # 분석용 가공 테이블
├── cache/kobis/                 # 날짜별 API 응답 JSON — git 미포함
├── .env.example                 # 복사해서 .env 로 (실제 키는 git 미포함)
├── .gitignore
├── requirements.txt
└── README.md
```

> 📎 `data/raw/` 와 `cache/` 는 저장소에 올리지 않았습니다. 아래 **빠른 시작** 4단계를 실행하면 그대로 재생성됩니다.

---

## 🚀 빠른 시작

```bash
# 1) 가상환경
python3 -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .\.venv\Scripts\Activate.ps1

# 2) 패키지
python -m pip install -U pip
pip install -r requirements.txt

# 3) API 키
cp .env.example .env                 # Windows: Copy-Item .env.example .env
#   .env 를 열어 KOBIS_API_KEY=발급받은키 로 채웁니다

# 4) 수집 — 반드시 src/ 안에서 실행 (저장 경로가 ../data/raw 상대경로)
cd src
python cine21_collect.py             # 10편 + 31건 · 약 1~2분 (sleep 1.2s)
python kobis_collect.py              # DAYS=365 → 365회 호출 · 약 3~5분
cd ..

# 5) 분석
jupyter lab                          # 또는 VS Code 로 노트북 열고 커널을 .venv 로 선택
```

**노트북 커널 지정** — VS Code 기준, 노트북 우측 상단 커널 클릭 → `Python 3.12.x ('.venv': venv)` 선택.
커널을 바꾸지 않으면 전역 파이썬으로 실행되어 `ModuleNotFoundError: No module named 'pandas'` 가 납니다.

> ⚠️ 두 스크립트의 저장 경로는 **상대경로(`../data/raw`, `../cache/kobis`)** 입니다.
> 프로젝트 루트에서 실행하면 `FileNotFoundError` 가 납니다.

---

## 🔑 API 키 발급

1. [KOBIS 오픈API](https://www.kobis.or.kr/kobisopenapi) 접속 → 회원가입 → **인증키 발급**
2. 발급받은 키를 `.env` 에 넣습니다.

```dotenv
KOBIS_API_KEY=abc123...
```

| 항목 | 처리 |
| :--- | :--- |
| `.env` | **절대 커밋하지 않습니다** (`.gitignore` 등록). `.env.example` 만 저장소에 포함 |
| 일일 한도 | **3,000회** — `DAYS=365` 는 **365회(12%)** 로 여유가 큼 |
| 재실행 | 날짜별 JSON 캐시(`cache/kobis/`) 덕분에 **실패한 날짜만** 다시 요청 |
| 기간 변경 | `kobis_collect.py` 의 `DAYS` 상수 한 줄만 수정 |

> 🔒 노트북에서도 `load_dotenv()` + `os.getenv()` 를 씁니다. 셀에 키를 직접 쓰면 노트북 파일에 그대로 박혀 커밋됩니다.

---

## 📋 데이터 명세

### 1. 씨네21 — 영화 상세 `cine21_movies_20261129.csv` (10행 × 14열)

| 열 | 설명 | 주의 |
| :--- | :--- | :--- |
| `title` `english_title` `year` | 제목 · 원제 · 개봉연도 | |
| `genre` `nation` `rating` | 장르 · 국가 · 관람등급 | 장르는 **다중 표기**(`/` 구분) → `explode` 시 중복 합산 주의 |
| `runtime` `director` `cast` | 상영시간 · 감독 · 출연 | `cast` 는 쉼표 구분 다중값 |
| `audience` | **수집일 제외 최근 6일 합계** | ⚠️ 누적값 아님 — 맨 위 경고 참고 |
| `cumulative_audience` | 개봉 후 누적 (= KOBIS `audi_acc`) | ⚠️ `audience` 와 **합산 금지** |
| `score` `review_count` `synopsis` | 씨네21 평점 · 평론 수 · 줄거리 | `score` 는 **전문가 별점 평균**과 일치(최대차 0.003) |

### 2. 씨네21 — 전문가 20자평 `cine21_reviews_20261129.csv` (31행 × 6열)

`movie_title` · `critic` · `rating` · `comment` · `media` · `collected_at`
→ **31건 / 평론가 17명 / 8편**. 편당 평론 수는 **1 ~ 7건**으로 분포합니다(1·2·3·3·4·4·7·7).

### 3. KOBIS — 일별 박스오피스 `kobis_boxoffice_20251129_20261128.csv` (3,650행 × 18열)

`rank` `movie_cd` `movie_nm` `open_dt` `sales_amt` `audi_cnt` `audi_acc` `screen_cnt` `show_cnt` `rank_inten` …

| 주의 | 내용 |
| :--- | :--- |
| **Top10만 제공** | KOBIS 일별 API는 하루 10편만 줍니다 → 합계는 "시장 전체"가 아니라 **Top10 합계** |
| **행 수** | 365일 × 10편 = **3,650행**, 등장 영화 **299편** |
| **누적 합계** | 365일 Top10 관객 합계 약 **1.18억 명** |

---

## 🧭 분석 구성

| PART | 주제 | 핵심 방법 |
| :--- | :--- | :--- |
| **1** | 문제 정의와 데이터 설계 | 두 출처의 시간축 정렬 |
| **2** | 수집 | UA · Referer · `sleep 1.2s` · robots.txt 준수 |
| **3** | 정제 | 타입 변환, 결측·중복 처리 |
| **4** | 쏠림 구조 | 비중 · 스크린당 관객 · 순위 상관 |
| **5** | 평점의 의미 | Pearson / Spearman, n=8 의 한계 명시 |
| **6** | 20자평 언어 | Kiwi 형태소 · 빈도 · 문자수↔별점 |
| **7** | 365일의 리듬 | STL 분해 · ADF/KPSS · ACF/PACF · 백테스트 5종 |

**PART 7 주요 수치** — 평균 **323,069** / 중앙 **225,200** / SD **251,236**(CV 0.78).
최대 **2025-12-25 (1,347,645)** ↔ 최소 **2026-11-16 월요일 (43,925)** → **30.7배**.
월평균 8월 **617,771** ↔ 11월 **125,970**(4.9배).
ADF 원계열 `p = 0.0092`(정상) · ACF lag1 **0.619** ≈ lag7 **0.599**(요일 주기) · 7일 차분 후 lag7 **−0.325**(과차분 신호).

---

## 🧹 수집 예절

| 항목 | 처리 |
| :--- | :--- |
| User-Agent | 일반 브라우저 UA 지정 |
| Referer | 씨네21 도메인 지정 |
| 요청 간격 | `sleep(1.2s)` + 난수 지터 |
| robots.txt | 수집 전 확인 |
| 실패 처리 | 4xx/5xx 재시도 후 로그만 남기고 계속 |
| 캐시 | 날짜별 JSON 저장 → 중복 호출 방지 |

---

## 🛠 트러블슈팅

| 증상 | 원인 | 해결 |
| :--- | :--- | :--- |
| `KeyError: 'KOBIS_API_KEY'` | `.env` 위치 또는 오타 | 프로젝트 루트의 `.env` 확인 |
| `FileNotFoundError: ../data/raw` | 루트에서 실행 | `cd src` 후 실행 |
| `ModuleNotFoundError: pandas` | 커널 미지정 | VS Code 커널을 `.venv` 로 선택 |
| 수집 결과가 비어 있음 | 키 승인 전 / 한도 초과 | 발급 메일 확인, 다음 날 재시도(캐시가 이어받음) |
| 한글 파일명이 `\353\252\250…` | git 설정 | `git config --global core.quotepath false` |

---

## 📚 참고와 출처

- **씨네21** — 영화 상세·평론 (<https://www.cine21.com>)
- **KOBIS 영화관입장권통합전산망** — 일별 박스오피스 오픈API (<https://www.kobis.or.kr/kobisopenapi>)
- 형태소 분석 — Kiwi (`kiwipiepy`)
- 시계열 — `statsmodels` (STL · ADF · KPSS · SARIMAX)

## 📄 라이선스

분석 코드와 문서는 **MIT**. 수집한 데이터의 저작권은 원 제공처(**씨네21 · 영화진흥위원회**)에 있으며,
본 저장소는 학습·분석 목적으로만 사용합니다.
