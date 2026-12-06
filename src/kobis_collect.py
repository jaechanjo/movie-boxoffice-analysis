#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
미션 16 · KOBIS(영화진흥위원회) 일별 박스오피스 수집기
====================================================================
강의 「1_API_기초와_통합실습」에서 배운 내용만으로 읽고 작성할 수 있는 난이도입니다! 여러분도 할 수 있습니다~

■ 강의 8단계 → 이 스크립트의 대응
--------------------------------------------------------------------
  ① 라이브러리   import requests, pandas            → 맨 위 import
  ② 인증키       getpass / .env 로 숨기기            → get_api_key()
  ③ 주소·변수    API_URL + params 딕셔너리           → BOXOFFICE_URL, params
  ④ 요청         requests.get(url, params=...)      → fetch_one_day()
  ⑤ 상태·형식    status_code · Content-Type         → fetch_one_day() 안에서 출력
  ⑥ JSON 변환    response.json()                    → fetch_one_day()
  ⑦ header/body  결과코드와 실제 목록 분리          → faultInfo 검사 + dailyBoxOfficeList
  ⑧ 반복·누적    총 건수 → 페이지 계산 → extend     → 날짜를 하나씩 돌며 extend
  ⑨ 저장         DataFrame · to_csv(utf-8-sig)      → save_csv()

  ※ 강의는 "페이지"를 돌았지만, KOBIS 일별 박스오피스는 "날짜"마다 한 번씩
    호출하는 API입니다. 그래서 반복 단위만 페이지 → 날짜로 바뀌고,
    "하나씩 요청해서 extend로 평평하게 쌓는다"는 뼈대는 똑같습니다.

■ 인증키 설정 (.env 방식 — 권장)
--------------------------------------------------------------------
  1) 이 파일과 같은 폴더에 이름이 정확히 ".env" 인 파일을 만들고 한 줄 적습니다.

         KOBIS_API_KEY=발급받은_키

     · 따옴표 없이, = 앞뒤 공백 없이, 한 줄에 하나
     · 메모장 대신 VS Code로 저장하세요 (메모장은 BOM이라는 글자를 몰래 붙여 키가 깨집니다)

  2) 같은 폴더의 ".gitignore" 파일에 아래 두 줄을 추가합니다.

         .env
         cache/

     · 이유: .env를 깃허브에 올리면 인증키가 전 세계에 공개됩니다.
     · .env를 만들었는데 .gitignore에 안 넣으면, 커밋 한 번에 키가 유출됩니다.

  3) 파이썬이 .env를 읽게 합니다 (한 번만 설치).

         pip install python-dotenv

  ※ python-dotenv가 없어도 스크립트는 죽지 않습니다.
    그때는 키를 직접 입력받습니다(getpass) — 화면에도 기록에도 남지 않습니다.

■ 실행
--------------------------------------------------------------------
    python kobis_collect.py (또는 python3 kobis_collect.py)

  기간을 바꾸고 싶으면 아래 [설정] 칸의 DAYS / START / END만 고치면 됩니다.
  (예: DAYS = 365 → 최근 1년)

■ 출력
--------------------------------------------------------------------
    data/raw/kobis_boxoffice_YYYYMMDD_YYYYMMDD.csv   (날짜 × 순위 = 1행, long format)
    cache/kobis/boxoffice_YYYYMMDD.json              (받은 응답 원본, 재실행 시 재사용)
"""

# ============================================================
# 0. 라이브러리 — 강의 6-1과 같은 출발점
# ============================================================
import json                                     # 응답 원본을 캐시 파일로 저장할 때
import os                                       # 환경변수(.env로 넣은 키) 읽기
import time                                     # time.sleep() 으로 요청 사이 쉬기
from datetime import datetime, timedelta, timezone   # 날짜 계산
from getpass import getpass                     # 키를 화면에 안 보이게 입력받기
from pathlib import Path                        # 폴더·파일 경로 다루기

import pandas as pd                             # 표(데이터프레임) 만들고 CSV로 저장
import requests                                 # API에 GET 요청 보내기

# .env 파일을 환경변수처럼 읽어주는 도구 (없으면 조용히 넘어간다)
try:
    from dotenv import load_dotenv
    load_dotenv()                               # ← 이 한 줄이 .env의 KOBIS_API_KEY를 os.environ에 넣어 준다
    ENV_LOADED = True
except ImportError:                             # pip install python-dotenv 를 안 했을 때
    ENV_LOADED = False


# ============================================================
# 1. 설정 — 여기만 바꾸면 됩니다
# ============================================================
DAYS = 365                   # 최근 며칠치를 모을까? (미션은 14일 이상)
START = None                # "20261130" 처럼 직접 지정하고 싶으면 채우기 (채우면 DAYS는 무시)
END = None                  # "20261230" 처럼 직접 지정 (비우면 '어제')
DELAY = 0.3                 # 날짜 사이에 쉬는 시간(초). 예절이자 서버 보호
OUT_DIR = Path("../data/raw")  # CSV 저장 폴더
CACHE_DIR = Path("../cache/kobis")   # 응답 원본 저장 폴더 (재실행 시 호출 한도 절약)

# KOBIS API 주소 : 가이드 문서 참조(https://www.kobis.or.kr/kobisopenapi/homepg/apiservice/searchServiceInfo.do)

BASE = "https://www.kobis.or.kr/kobisopenapi/webservice/rest"
BOXOFFICE_URL = f"{BASE}/boxoffice/searchDailyBoxOfficeList.json"

KST = timezone(timedelta(hours=9))     # 한국 시간. '어제'를 정확히 계산하려고
DAILY_QUOTA = 3000                     # KOBIS 하루 호출 한도(안내 기준)

# API가 주는 필드명 → 우리 표의 컬럼명
#   ※ 영문 이름을 그대로 쓰는 이유: 분석 노트북이 이 이름으로 CSV를 읽습니다.
#     (이름을 바꾸면 노트북의 코드도 같이 고쳐야 합니다)
COLUMNS = {
    "rank": "rank",                    # 순위
    "rankInten": "rank_inten",         # 순위 증감
    "rankOldAndNew": "rank_old_and_new",  # 신작 여부(OLD/NEW)
    "movieCd": "movie_cd",             # 영화 코드 (영화를 구분하는 고유번호)
    "movieNm": "movie_nm",             # 영화명
    "openDt": "open_dt",               # 개봉일
    "salesAmt": "sales_amt",           # 매출액
    "salesShare": "sales_share",       # 매출 비중(%)
    "salesInten": "sales_inten",       # 매출 증감
    "salesChange": "sales_change",     # 매출 증감률(%)
    "salesAcc": "sales_acc",           # 누적 매출액
    "audiCnt": "audi_cnt",             # 그날 관객수  ← 분석의 핵심 값
    "audiInten": "audi_inten",         # 관객수 증감
    "audiChange": "audi_change",       # 관객수 증감률(%)
    "audiAcc": "audi_acc",             # 누적 관객수
    "scrnCnt": "scrn_cnt",             # 스크린 수
    "showCnt": "show_cnt",             # 상영 횟수
}

# 숫자로 바꿔야 계산(평균·합계·상관)을 할 수 있는 컬럼들
NUMERIC_COLUMNS = [
    "rank", "rank_inten", "sales_amt", "sales_share", "sales_inten",
    "sales_change", "sales_acc", "audi_cnt", "audi_inten", "audi_change",
    "audi_acc", "scrn_cnt", "show_cnt",
]


# ============================================================
# 2. 인증키 확보 — ① .env ② 환경변수 ③ 직접 입력
# ============================================================
def get_api_key():
    """
    인증키는 '비밀번호'입니다. 코드에 직접 쓰지 않습니다.
    찾는 순서:
      ① .env 파일 (또는 터미널 export) → os.environ["KOBIS_API_KEY"]
      ② 없으면 getpass()로 물어보기  ← 화면에도, 히스토리에도 남지 않음
    """
    key = os.environ.get("KOBIS_API_KEY", "").strip()   # .strip(): 복사하며 붙은 공백·줄바꿈 제거

    if key:
        source = ".env 파일" if ENV_LOADED else "환경변수"
        print(f"[키] {source}에서 인증키를 읽었습니다. (길이 {len(key)}자)")
        return key

    print("[키] .env 또는 환경변수 KOBIS_API_KEY를 찾지 못했습니다.")
    print("     발급: https://www.kobis.or.kr/kobisopenapi  →  키 발급/관리")
    key = getpass("KOBIS 인증키를 입력하세요(화면에 표시되지 않습니다): ").strip()

    if not key:
        raise SystemExit("[중단] 인증키가 비어 있습니다.")
    return key


# ============================================================
# 3. 조회 기간 정하기
# ============================================================
def make_date_list():
    """
    KOBIS는 '오늘' 데이터를 아직 제공하지 않습니다(집계가 끝나야 하니까).
    그래서 기본 종료일은 '어제'(한국 시간 기준)입니다.

    → 날짜 리스트를 만들어 두면, 아래 수집 루프가 그냥 for문 한 번으로 끝납니다.
    """
    yesterday = datetime.now(KST).date() - timedelta(days=1)

    end = datetime.strptime(END, "%Y%m%d").date() if END else yesterday
    start = (datetime.strptime(START, "%Y%m%d").date()
             if START else end - timedelta(days=DAYS - 1))

    if end > yesterday:
        print(f"[안내] 오늘은 조회할 수 없어 종료일을 {yesterday}로 조정합니다.")
        end = yesterday
    if start > end:
        raise SystemExit(f"[중단] 시작일({start})이 종료일({end})보다 늦습니다.")

    count = (end - start).days + 1
    # range(n)은 0부터 n-1까지 → start에 0일,1일,...을 더하면 연속된 날짜가 됩니다
    return [start + timedelta(days=i) for i in range(count)]


# ============================================================
# 4. 하루치 요청 — 강의 6-4 ~ 6-8을 함수 하나로
# ============================================================
class ApiKeyError(Exception):
    """키가 틀렸을 때만 쓰는 예외. 이 경우 14일을 다 헛되이 호출하지 않고 즉시 멈춘다."""


def fetch_one_day(session, key, target_dt, verbose=False):
    """
    target_dt 하루치 Top10을 '딕셔너리 리스트'로 돌려준다. 실패하면 None.

    verbose=True 이면 첫 요청에서만 응답을 자세히 보여준다(강의 6-5~6-8).
    """
    stamp = target_dt.strftime("%Y%m%d")
    cache_file = CACHE_DIR / f"boxoffice_{stamp}.json"

    # --- 캐시가 있으면 네트워크를 타지 않는다 (호출 한도 절약 + 이어받기) ---
    if cache_file.exists():
        payload = json.loads(cache_file.read_text(encoding="utf-8"))
        return payload["boxOfficeResult"]["dailyBoxOfficeList"]

    # --- ③ 주소 + ④ 요청 변수: params 딕셔너리로 넘긴다 ---
    #     URL에 직접 붙이지 않는 이유: requests가 알아서 인코딩해 주고 읽기도 쉽다.
    params = {"key": key, "targetDt": stamp}

    try:
        # ④ GET 요청
        response = session.get(BOXOFFICE_URL, params=params, timeout=30)
        response.raise_for_status()            # 4xx·5xx면 여기서 예외 → 아래 except로
    except requests.RequestException as error:
        print(f"    × 요청 실패({type(error).__name__}) — {error}")
        return None

    # ⑤ 상태·형식 확인 (첫 요청에서만 자세히 보여준다)
    if verbose:
        print(f"    · HTTP 상태코드 : {response.status_code}")
        print(f"    · 응답 형식     : {response.headers.get('Content-Type')}")

    # ⑥ JSON 문자열 → 파이썬 객체
    payload = response.json()

    # ⑦ '신분증' 먼저 확인 — HTTP 200인데 본문이 거절일 수 있다(강의의 resultCode 자리)
    if "faultInfo" in payload:
        info = payload["faultInfo"]
        code = info.get("errorCode")
        print(f"    × API 거절: {info.get('message')} (code={code})")
        if str(code) == "320010":
            # 키 문제는 날짜를 바꿔도 100% 똑같이 실패한다 → 바로 멈추는 게 맞다
            raise ApiKeyError(f"인증키가 유효하지 않습니다: {info.get('message')}")
        return None

    if "boxOfficeResult" not in payload:       # 예상과 다른 모양이면 원인 파악용으로 앞부분 출력
        print(f"    × 예상 밖 응답: {list(payload)[:5]}")
        return None

    # ⑦ '내용물' 꺼내기 — 실제 데이터는 dailyBoxOfficeList 안의 리스트
    result = payload["boxOfficeResult"]
    rows = result["dailyBoxOfficeList"]

    if verbose and rows:
        print(f"    · 최상위 키     : {list(payload)}")
        print(f"    · 결과 키       : {list(result)}")
        print(f"    · 조회 구간     : {result.get('showRange')}")
        print(f"    · 한 건 예시    : {rows[0]['rank']}위 {rows[0]['movieNm']} "
              f"(관객 {rows[0]['audiCnt']}명)")

    # 원본을 저장 → 다음 실행부터는 서버에 다시 묻지 않는다
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    return rows


# ============================================================
# 5. 표로 만들고 CSV로 저장 — 강의 6-12 ~ 6-14
# ============================================================
def save_csv(all_rows):
    df = pd.DataFrame(all_rows)                    # 딕셔너리 리스트 → 표 (키가 컬럼명)

    # 날짜/개봉일을 진짜 날짜형으로 (문자열이면 시계열 분석이 안 됩니다)
    df["target_dt"] = pd.to_datetime(df["target_dt"])
    df["open_dt"] = pd.to_datetime(df["open_dt"], errors="coerce")  # 빈 값은 NaT로

    # API가 "12345" 같은 문자열로 주는 숫자들을 진짜 숫자로
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.sort_values(["target_dt", "rank"]).reset_index(drop=True) # 날짜·순위 순으로 정렬

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    start, end = df["target_dt"].min(), df["target_dt"].max()
    path = OUT_DIR / f"kobis_boxoffice_{start:%Y%m%d}_{end:%Y%m%d}.csv"

    # index=False  : 0,1,2... 행 번호를 파일에 쓰지 않음(안 쓰면 Unnamed: 0 컬럼이 생김)
    # utf-8-sig    : 엑셀에서 열어도 한글이 안 깨지게(BOM 표시 추가)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return df, path


# ============================================================
# 6. 실행
# ============================================================
def main():
    key = get_api_key()
    dates = make_date_list()

    print(f"[계획] {dates[0]} ~ {dates[-1]} / {len(dates)}일 / "
          f"최대 {len(dates)}회 호출 (일일 한도 {DAILY_QUOTA}회)")
    if len(dates) > DAILY_QUOTA - 100:
        raise SystemExit("[중단] 하루 한도에 너무 가깝습니다. 기간을 줄이세요.")

    session = requests.Session()          # 연결을 재사용해서 조금 더 빠르게
    all_rows = []                         # ← extend로 평평하게 쌓을 리스트
    failures = []

    for i, target_dt in enumerate(dates, start=1):
        print(f"  [{i:>3}/{len(dates)}] {target_dt:%Y-%m-%d}", end="  ")

        try:
            rows = fetch_one_day(session, key, target_dt, verbose=(i == 1))
        except ApiKeyError as error:
            print(f"\n[중단] {error}")
            print("      → .env의 KOBIS_API_KEY를 다시 확인하세요(앞뒤 공백·따옴표 제거).")
            return 2

        if rows is None:                  # 실패한 날짜는 기록만 하고 계속 (전체를 멈추지 않음)
            failures.append(f"{target_dt:%Y%m%d}")
            print("→ 실패")
            continue

        # 각 영화 1편을 1행으로: 필드명을 우리 컬럼명으로 바꾸고 날짜를 붙인다
        for entry in rows:
            row = {COLUMNS[field]: entry.get(field) for field in COLUMNS}
            row["target_dt"] = target_dt
            all_rows.append(row)

        print(f"→ {len(rows)}편 (누적 {len(all_rows):,}행)")

        if i < len(dates):                # 마지막 날짜 뒤에는 쉬지 않는다
            time.sleep(DELAY)

    if not all_rows:
        print("[실패] 모은 행이 없습니다. 인증키와 네트워크를 확인하세요.")
        for line in failures[:5]:
            print("  ·", line)
        return 2

    df, path = save_csv(all_rows)

    # ---------------- 검산: 요청한 날짜가 다 들어왔나? ----------------
    print("\n" + "=" * 62)
    print(f"저장 완료 : {path}")
    print(f"  · 기간   : {df['target_dt'].min():%Y-%m-%d} ~ {df['target_dt'].max():%Y-%m-%d} "
          f"({df['target_dt'].nunique()}일)")
    print(f"  · 행/열  : {len(df):,}행 × {df.shape[1]}열 (날짜 × 순위 long format)")
    print(f"  · 영화   : {df['movie_cd'].nunique():,}편")
    print(f"  · 수집 실패일 : {len(failures)}건")
    print("=" * 62)

    if failures:
        print("[경고] 일부 날짜 실패 — 같은 명령을 다시 실행하면 캐시 덕분에 그 날짜만 다시 받습니다.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
