#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
미션 16 · 씨네21 영화 데이터 수집기
==================================
강의 「1_웹에서_데이터_얻기」에서 배운 내용만으로 읽고 작성할 수 있는 난이도입니다! 여러분도 할 수 있습니다~

이 스크립트가 쓰는 기술은 딱 4가지입니다
--------------------------------------------------------------
  ① requests.get(주소)                 → HTML 문자열 받기
  ② BeautifulSoup(html, 'html.parser')  → 문자열을 '탐색 가능한 객체'로 바꾸기
  ③ select() / select_one()             → CSS 선택자로 원하는 태그 찾기
     + get_text() / stripped_strings / ['href']  → 값 꺼내기
  ④ pd.DataFrame(...).to_csv(...)       → 표로 만들어 파일로 저장

무엇을 모으나
--------------------------------------------------------------
  ① 박스오피스 카드 10개(div.list_with_upthumb_item)
     → 순위·제목·평점·관객수·누적관객·개봉일·movie_id
  ② 영화 상세페이지            → 장르·등급·상영시간·국가·감독·출연
  ③ 상세페이지 '전문가 별점'    → 평론가 이름·별점(10점 만점)·20자평

[왜 영화 랭킹 페이지(/movie/rank) 가 아니라 메인 페이지에서 모으나?]
--------------------------------------------------------------
  /movie/rank (영화 > 영화 랭킹) 는 서버가 목록을 그려주지 않는다.
  받아보면 <div id="movie_rank_list"> 라는 '빈 그릇'만 있고,
  그 안의 카드들은 페이지가 열린 뒤 자바스크립트가 따로 채워 넣는다.

      requests.get("/movie/rank")  →  카드 0개 (빈 그릇만 든 껍데기 HTML)

  반면 / (씨네21 메인) 는 같은 카드 10개를 서버가 HTML에 직접 담아 보내준다.
  우리가 쓰는 태그(div.list_with_upthumb_item / .rank / p.title / .etc_info)는
  바로 이 메인 페이지의 구조다. (개발자 도구로 확인한 그 구조)

  → 그래서 박스오피스는 메인 페이지에서 모은다. (5번 상세페이지 파싱은 그대로 유효)

크롤링 예절 (꼭 지킵시다)
--------------------------------------------------------------
  · 진짜 브라우저처럼 User-Agent / Referer 를 붙인다
  · 요청 사이에 1.2초쯤 쉰다(time.sleep) → 남의 서버를 괴롭히지 않는다
  · robots.txt 를 먼저 확인하고 결과를 화면에 남긴다
  · 같은 페이지를 여러 번 받지 않도록, 상세페이지는 한 편에 한 번만 요청한다

실행
--------------------------------------------------------------
    python cine21_collect.py (또는 python3 cine21_collect.py)

출력
--------------------------------------------------------------
    data/raw/cine21_movies_YYYYMMDD.csv    영화 1편 = 1행
    data/raw/cine21_reviews_YYYYMMDD.csv   평론 1건 = 1행
"""

# ============================================================
# 0. 준비 — 라이브러리 가져오기
# ============================================================
import random                                   # 요청 간격에 '약간의 흔들림'을 주려고
import re                                       # "1,234,567명" 같은 글자에서 숫자만 뽑을 때
import time                                     # time.sleep(초) 로 쉬어가기
from datetime import datetime                   # 오늘 날짜를 파일 이름에 붙이려고
from pathlib import Path                        # 폴더·파일 경로를 다루기 편하게

import pandas as pd                             # 표(데이터프레임) 만들고 CSV로 저장
import requests                                 # 웹페이지 요청
from bs4 import BeautifulSoup                   # 받은 HTML을 탐색 가능한 객체로

# ============================================================
# 1. 설정값 — 여기만 바꾸면 됩니다
# ============================================================
TOP_N = 10                 # 몇 위까지 모을까? (미션은 Top10)
DELAY = 1.2                # 상세페이지 요청 사이에 쉬는 시간(초)
OUT_DIR = Path("../data/raw")  # CSV를 저장할 폴더 (없으면 자동으로 만듭니다)

BASE_URL = "https://www.cine21.com"
DETAIL_URL = BASE_URL + "/movie/info/?movie_id={}"  # 영화 상세페이지 : 영화 > 영화 랭킹 > 특정 영화 클릭

# 박스오피스 카드를 실제로 받아올 주소 = 씨네21 메인 페이지
#   (/movie/rank 는 <div id="movie_rank_list"> 빈 그릇만 있고 목록을 JS가 채우므로 requests 로는 0개)
BOXOFFICE_URL = f"{BASE_URL}/"

# 브라우저인 척하는 '신분증'. 이게 없으면 사이트가 로봇으로 보고 막는 경우가 있습니다.
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
    "Referer": f"{BASE_URL}/",      # "이 페이지에서 넘어왔습니다"라는 표시
}


# ============================================================
# 2. 작은 도구들 — 글자 정리하기
# ============================================================
def clean(text):
    """'  액션 |  ' 처럼 지저분한 글자를 '액션'처럼 깔끔하게 만든다."""
    if text is None:
        return None
    text = re.sub(r"\s+", " ", str(text)).strip(" :·|")   # 연속 공백 → 한 칸, 앞뒤 기호 제거
    return text or None                                   # 빈 문자열이면 None


def to_int(text):
    """'2,062,445명' → 2062445  (숫자만 남겨서 정수로)"""
    if text is None:
        return None
    digits = re.sub(r"[^\d]", "", str(text))              # 숫자가 아닌 글자는 전부 지운다
    return int(digits) if digits else None


def to_float(text):
    """'6.86' → 6.86  (소수점 있는 숫자 하나만 뽑기)"""
    if text is None:
        return None
    found = re.search(r"\d+(?:\.\d+)?", str(text))        # 첫 번째 숫자 덩어리
    return float(found.group()) if found else None


def text_of(tag):
    """태그가 있으면 글자를, 없으면 None을 돌려준다. (없을 때 에러가 나지 않게)"""
    return clean(tag.get_text(strip=True)) if tag is not None else None


def links_of(li):
    """<li> 안의 <a> 태그 글자를 ', '로 이어 붙인다. (감독·출연처럼 사람이 여러 명일 때)

    예) <p class="title">감독</p><a>홍의정</a> <a>박선우</a>  →  "홍의정, 박선우"
    """
    names = [a.get_text(strip=True) for a in li.select("a") if a.get_text(strip=True)]
    return ", ".join(names) if names else None


# ============================================================
# 3. 페이지 받아오기
# ============================================================
def get_html(url, timeout=20):
    """주소 → HTML 문자열. (강의의 requests.get + response.text 두 줄을 함수로 묶은 것)"""
    response = requests.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()          # 404·500 같은 오류면 여기서 멈춘다
    response.encoding = "utf-8"          # 한글이 깨지지 않게 인코딩을 지정
    return response.text


# (참고) cine21.com/robots.txt 는 SemrushBot만 전체 금지, 나머지는 자유 -> 우리는 자유
### - SemrushBot은 SEO 분석 업체(시밀러웹 계열)의 봇입니다. 서버 부하를 많이 주는 봇만 골라 막아둔 것으로 보입니다.
### - 참고로 요즘 많은 사이트가 GPTBot·CCBot 같은 AI 크롤러를 통째로 막는데, 씨네21은 그런 줄이 없습니다. 학습 목적 수집에는 우호적인 편입니다.
def check_robots():
    """수집 예절: robots.txt에 '이 주소는 긁지 마세요'라고 적혀 있는지 확인만 한다."""
    try:
        robots = get_html(f"{BASE_URL}/robots.txt")
    except Exception as error:                                          # noqa: BLE001
        print(f"[robots] 확인 실패({type(error).__name__}) — 그대로 진행합니다.")
        return

    # robots.txt 안에서 /movie/ 관련 'Disallow' 줄만 찾아본다
    blocked = [line.strip() for line in robots.splitlines()
               if line.lower().startswith("disallow") and "/movie" in line]

    if blocked:
        print(f"[robots] /movie/ 관련 제한 규칙: {blocked} → 천천히, 최소한으로 요청합니다.")
    else:
        print("[robots] /movie/ 수집 제한 규칙 없음 → 예절(간격 두기)을 지켜 수집합니다.")


# ============================================================
# 4. ① 메인 페이지 — 박스오피스 Top10
# ============================================================
def parse_boxoffice(soup, top_n):
    """
    박스오피스 카드 하나의 HTML 모양(개발자 도구로 확인한 구조):

        <div class="list_with_upthumb_item">
            <a href="/movie/info/?movie_id=63428">        ← 상세페이지 주소에서 movie_id를 얻는다
                <div class="rank">1</div>                 ← 순위
                <p class="title">폭설</p>                  ← 제목
                <p class="num">6.86</p>                   ← 씨네21 평점
                <div class="etc_info">
                    <p>431,290명</p>                      ← 그날 관객수
                    <p>누적 : 543,596명</p>                ← 누적 관객수
                    <p>개봉일 : 2026-11-18</p>             ← 개봉일
                </div>
            </a>
        </div>

    → 카드(div.list_with_upthumb_item)를 전부 잡고, 카드마다 select_one으로 하나씩 꺼낸다.
    """
    movies = []

    for card in soup.select("div.list_with_upthumb_item"):
        link = card.select_one("a[href*='movie_id=']")     # movie_id가 들어있는 링크 (*=는 '포함'이라는 뜻)
        if link is None:
            continue                                       # 카드 모양이 다르면 건너뛴다

        # href="/movie/info/?movie_id=63428" → "63428"
        found = re.search(r"movie_id=(\d+)", link["href"])
        if found is None:
            continue
        movie_id = found.group(1) # .group(1)은 괄호 안에 있는 첫 번째 그룹, 즉 숫자만 가져온다

        # etc_info 안의 <p> 세 줄: [0]=관객수, [1]=누적, [2]=개봉일
        etc_lines = [p.get_text(" ", strip=True) for p in card.select(".etc_info p")] # get_text(" ", strip=True) : <p> 안의 글자를 공백 한 칸으로 연결해서 한 줄로 합치고, 앞뒤 공백 제거
        audience = cumulative = open_date = None
        for line in etc_lines:
            if line.startswith("누적"):                     # "누적 : 543,596명"
                cumulative = to_int(line)
            elif line.startswith("개봉일"):                  # "개봉일 : 2026-11-18"
                date = re.search(r"\d{4}-\d{2}-\d{2}", line)
                open_date = date.group() if date else None
            elif line.endswith("명"):                       # "431,290명"
                audience = to_int(line)

        movies.append({
            "rank": to_int(text_of(card.select_one(".rank"))),
            "title": text_of(card.select_one("p.title")),
            "cine21_score": to_float(text_of(card.select_one(".num"))),
            "audience": audience,
            "cumulative_audience": cumulative,
            "open_date": open_date,
            "movie_id": movie_id,
        })

    # 순위가 없는 카드(광고 등)는 버리고, 순위 순서로 정렬한 뒤 Top N만 남긴다
    movies = [m for m in movies if m["rank"] is not None]
    movies.sort(key=lambda m: m["rank"])
    return movies[:top_n]


# ============================================================
# 5. ②③ 상세페이지 — 기본정보 + 전문가 20자평
# ============================================================

# 라벨(화면에 보이는 글자) → 우리 표의 컬럼 이름
LABEL_MAP = {
    "장르": "genre",
    "등급": "rating",
    "시간": "runtime",
    "국가": "country",
    "감독": "director",
    "출연": "cast",
    "개봉": "open_date",
    "관객": "audience_total",
}


def parse_info_list(soup):
    """
    (A) 기본정보 — 개발자 도구로 확인한 실제 구조(2026-11 기준)

        <div class="movie_detail_info">
          <div class="info">
            <ul class="info_list">
              <li>              <p class="title">개봉</p>  2026-11-18 </li>
              <li>              <p class="title">등급</p>  15세이상관람가 </li>
              <li>              <p class="title">시간</p>  88분 </li>
              <li>              <p class="title">관객</p>  717,134명 </li>
              <li class="width_full"> <p class="title">장르</p>  드라마, 미스터리 </li>
              <li class="width_full"> <p class="title">국가</p>  한국 </li>
              <li class="width_full"> <p class="title">개봉</p>  2026-11-18 </li>   ← 개봉이 두 번!
              <li class="width_full">
                  <p class="title">감독</p>
                  <a href="/db/person/info/?person_id=109471">홍의정</a>
                  &nbsp;&nbsp;
                  <a href="/db/person/info/?person_id=129987">박선우</a>
              </li>
              <li class="width_full">
                  <p class="title">출연</p>
                  <a href="...">김윤석</a> <a href="...">구교환</a> <a href="...">박수영</a>
              </li>
            </ul>
          </div>
        </div>

    ★ 이 구조에서 꼭 기억할 3가지
      1. 라벨은 <span>이 아니라 <p class="title"> 다.        → li.select_one("p.title")
      2. '개봉' 라벨이 두 번 나온다(위쪽 한 줄 + 아래쪽 width_full).
         → 이미 값이 있으면 덮어쓰지 않는다("첫 값만 유지")로 해결.
      3. 감독·출연은 사람이 여러 명이라 <a> 태그가 여러 개다.
         → li 전체 글자를 자르면 "홍의정 박선우"처럼 붙어버리므로
           <a> 태그 글자만 골라 ", "로 이어 붙인다.  (links_of 함수)
    """
    info = {"genre": None, "rating": None, "runtime": None, "country": None,
            "director": None, "cast": None, "open_date": None, "audience_total": None}

    items = soup.select(".movie_detail_info .info_list > li")
    if not items:                                   # 클래스 이름이 바뀌었을 때를 대비한 2차 시도
        items = soup.select("ul.info_list > li")

    for li in items:
        label = text_of(li.select_one("p.title")) or text_of(li.select_one(".title"))
        if label is None:
            continue

        # 라벨에서 '개봉일 :' 처럼 뒤에 부가 설명이 붙어도 잡히도록 앞 두 글자로 매칭
        field = LABEL_MAP.get(label) or LABEL_MAP.get(label[:2])
        if field is None:
            continue                                # 관심 없는 줄(배급사 등)은 건너뛴다

        # 값 꺼내기 — 감독·출연은 <a> 태그들을, 나머지는 '라벨을 뺀 나머지 글자'를 쓴다
        if field in ("director", "cast"):
            value = links_of(li) or clean(li.get_text(" ", strip=True).replace(label, "", 1))
        else:
            value = clean(li.get_text(" ", strip=True).replace(label, "", 1))

        # '개봉'이 두 번 나오므로 첫 값만 유지 (뒤에 나온 같은 라벨은 무시)
        if value and info[field] is None:
            info[field] = value

    return info


def score_from_star(li):
    """별점 숫자가 없을 때 별 그래픽의 너비로 되살린다.

    <div class="star_on" style="width: 60%"> → 6.0  (10점 만점의 60%니까)
    """
    star = li.select_one(".star_on")
    if star is None:
        return None
    found = re.search(r"width:\s*([\d.]+)%", star.get("style", "") or "")
    return round(float(found.group(1)) / 10, 1) if found else None


def parse_reviews(soup, movie_id, title):
    """
    (B) 전문가 별점 — 개발자 도구로 확인한 실제 구조(2026-11 기준)

        <section class="expert_star">
          <p class="submain_title">전문가 별점</p>
          <ul class="expert_star_list">
            <li>
              <div class="reviewer">
                <p class="name">이자연</p>                 ← 평론가 이름
                <div class="star_wrap">                   ← 별점은 이 안에!
                  <div class="star">
                    <div class="star_on" style="width: 60%"></div>   ← 별 그래픽(60% = 6점)
                  </div>
                  <p class="num">6</p>                    ← 실제 점수 숫자
                </div>
              </div>
              <div class="review">설산의 침묵 속 가장 시끄러운 건 ...</div>   ← 20자평
            </li>
          </ul>
        </section>

    ★ 포인트
      · 이름은 <p class="name">, 점수는 .reviewer 안의 <p class="num">.
      · .num 이 비어 있는 경우가 있으므로 별 너비(star_on style)로 한 번 더 시도한다.
      · 평론이 0건인 영화도 있으니 '없으면 빈 리스트'로 조용히 넘어가야 한다.
    """
    reviews = []

    for li in soup.select(".expert_star_list > li"):
        name = text_of(li.select_one(".reviewer .name")) or text_of(li.select_one(".name"))
        comment = text_of(li.select_one(".review"))

        if name is None or comment is None:
            continue
        if name in ("관객 별점", "관객평점"):            # 관객 평균 칸은 '전문가' 평이 아니므로 제외
            continue

        score = to_float(text_of(li.select_one(".reviewer .num")) or text_of(li.select_one(".num")))
        if score is None:                                # 숫자가 없으면 별 너비로 복원
            score = score_from_star(li)

        reviews.append({
            "movie_id": movie_id,
            "title": title,
            "critic_name": name,
            "critic_score": score,
            "review_text": comment,
        })

    return reviews


def parse_detail(html, movie_id, title):
    """상세페이지 HTML 하나 → (기본정보 dict, 평론 list). 위 두 함수를 합쳐 주는 역할만 한다."""
    soup = BeautifulSoup(html, "html.parser")
    info = parse_info_list(soup)
    reviews = parse_reviews(soup, movie_id, title)
    return info, reviews


# ============================================================
# 6. 실행 — 위에서 만든 함수들을 순서대로 부르기만 하면 됩니다
# ============================================================
def main():
    check_robots()

    # ---------- ① 박스오피스 Top N ----------
    print(f"[1/2] 박스오피스 Top{TOP_N} 수집 — {BOXOFFICE_URL}")
    soup = BeautifulSoup(get_html(BOXOFFICE_URL), "html.parser")
    movies = parse_boxoffice(soup, TOP_N)

    if not movies:
        print("[실패] 박스오피스 카드를 찾지 못했습니다. 사이트 구조가 바뀌었는지 확인하세요.")
        return 2

    print(f"  · {len(movies)}편 확인: {', '.join(m['title'] for m in movies[:3])} …")

    # ---------- ② 각 영화의 상세페이지 ----------
    print(f"[2/2] 상세페이지 {len(movies)}편 — 요청 간 {DELAY}s 대기")
    movie_rows = []
    review_rows = []

    for i, movie in enumerate(movies, start=1):
        url = DETAIL_URL.format(movie["movie_id"])

        try:
            html = get_html(url)
        except Exception as error:                      # noqa: BLE001
            print(f"  [{i:>2}/{len(movies)}] {movie['title'][:24]} — 실패({type(error).__name__}), 빈 값으로 저장")
            movie_rows.append({**movie, "genre": None, "rating": None, "runtime": None,
                               "country": None, "director": None, "cast": None})
            continue

        info, reviews = parse_detail(html, movie["movie_id"], movie["title"])

        # 박스오피스 정보 + 상세정보를 한 행으로 합친다
        #   · 개봉일/누적관객은 랭킹 페이지 값을 우선 쓰고, 비어 있으면 상세페이지 값으로 채운다
        #     (상세페이지의 '관객' 라벨 = 누적 관객수)
        movie_rows.append({
            "rank": movie["rank"],
            "title": movie["title"],
            "cine21_score": movie["cine21_score"],
            "audience": movie["audience"],
            "cumulative_audience": movie["cumulative_audience"]
                                   if movie["cumulative_audience"] is not None
                                   else to_int(info["audience_total"]),
            "open_date": movie["open_date"] or clean(info["open_date"]),
            "movie_id": movie["movie_id"],
            "genre": info["genre"],
            "rating": info["rating"],
            "runtime": info["runtime"],
            "country": info["country"],
            "director": info["director"],
            "cast": info["cast"],          # ← 상세페이지 '출연' (이번에 새로 추가)
        })
        review_rows.extend(reviews)

        print(f"  [{i:>2}/{len(movies)}] {movie['title'][:24]:<24} "
              f"장르={info['genre'] or '-':<20} 평론 {len(reviews)}건")

        # 예절: 다음 영화로 넘어가기 전에 잠깐 쉰다 (0.85~1.25배로 살짝 흔들어서)
        if i < len(movies):
            time.sleep(DELAY * random.uniform(0.85, 1.25))

    # ---------- ③ 표로 만들고 CSV로 저장 ----------
    movies_df = pd.DataFrame(movie_rows)
    reviews_df = pd.DataFrame(review_rows, columns=[
        "movie_id", "title", "critic_name", "critic_score", "review_text"])

    # 언제 모은 데이터인지 남겨두면 나중에 비교하기 좋다
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    movies_df["collected_at"] = now
    reviews_df["collected_at"] = now

    OUT_DIR.mkdir(parents=True, exist_ok=True)          # 폴더가 없으면 만들어 준다
    tag = datetime.now().strftime("%Y%m%d")             # 파일 이름에 붙일 오늘 날짜

    movies_path = OUT_DIR / f"cine21_movies_{tag}.csv"
    reviews_path = OUT_DIR / f"cine21_reviews_{tag}.csv"

    # encoding='utf-8-sig' : 엑셀에서 열어도 한글이 깨지지 않게 (강의 PART 5 에서 배운 그 옵션)
    movies_df.to_csv(movies_path, index=False, encoding="utf-8-sig")
    reviews_df.to_csv(reviews_path, index=False, encoding="utf-8-sig")

    # ---------- ④ 결과 요약 ----------
    print("\n" + "=" * 62)
    print(f"저장 완료 : {movies_path}  ({len(movies_df)}편 × {movies_df.shape[1]}열)")
    print(f"저장 완료 : {reviews_path}  ({len(reviews_df)}건 / 평론가 {reviews_df['critic_name'].nunique()}명)")
    if not reviews_df.empty:
        print(f"  · 평균 전문가 별점 : {reviews_df['critic_score'].mean():.2f} / 10")
        print(f"  · 20자평 평균 길이 : {reviews_df['review_text'].str.len().mean():.1f}자")
    print(f"  · 결측 있는 영화    : {int(movies_df[['genre', 'rating', 'country']].isna().any(axis=1).sum())}편")
    print("=" * 62)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
