#!/usr/bin/env python3
"""포켓몬 — Claude 를 쓴 만큼(누적 토큰) 포켓몬을 발견해 잡고, 토큰이 채운 물약으로 진화시켜 세대별 도감을 채운다.

누적 토큰: 각 세션의 pane-tools mod 가 usage/<sid>.json 의 gained 에 적는 값(메인 대화와 서브에이전트·워크플로 에이전트의 컨텍스트가 늘어난 만큼)을 모두 더한 것.
- 도감은 세대별(1~9세대). 데이터는 처음 열 때 PokeAPI 에서 받아 ~/.claude/pane-tools/pokedex.json 에 둔다(_pokedata.py). 그 세대 도감을 다 채우거나
  사천왕·챔피언을 이기고 그 세대 야생 종(전설·환상 포함)을 다 잡고 도감을 90%(gen_target — 환생 목표와 같다, 2026-12-14 사용자) 채우면 다음 세대가 열리고
  (opened_gen — 모자라면 소식 genwait), 야생에선 열린 세대 중 가장 최근 세대가 나온다. 이상한사탕(주간 상)은 진화할 수 있는 포켓몬 아무나 바로 진화시킨다(가방에서).
- 나오는 순서: 스타팅·피카츄·이브이 → 일반(원작 포획률 높은 = 흔한 것부터) → 전설 → 환상. 앞쪽 WINDOW 마리 중 무작위 —
  후보가 전부 가방에 있으면 후보 전체에서(wild_odds). 탐색 OLD_GEN_RATE 는 이전 세대 전체 + 지금 세대에서 계열을 다 잡은 종(old_pool) — 전설·환상은 한 종마다 OLD_LEGEND_EACH(old_pick),
  가방 속 종은 거기서도 1/10(BOXED_WEIGHT — 합체·진화로 써 버린 큐레무·파이리가 다시 잘 나오게, 2026-11-25).
- ENCOUNTER_EVERY 토큰마다 탐색 1회. 볼 BALLS 개 + 보유 볼, 다 빗나가면 도망(나중에 다시 나온다). 잡으면 보유 볼 +1.
  전설·환상은 프레셔스볼 CHERISH_BALLS 개도 받는다 — 그 만남에서만, 전설·환상에만, 확률 고정 CHERISH_RATE(전설 10% · 환상 5%), 던진 볼 기록엔 안 센다(2026-12-15 사용자).
- 지금 가방에 있는 종은 다른 종의 1/10 확률로만 나온다(BOXED_WEIGHT — 지금 세대·이전 세대 섞기 모두, 가방에 없는 종이 10배). 나오면 똑같이 잡을 수 있다 — 같은 종이라도 개체값(HP·공·방·특공·특방·스피드
  여섯, 0~15, roll_iv — 목록엔 % 만)이 달라 골라 키운다. 남는 것은 [박사에게] 보내면 급에 따라 몬스터볼 1~5개(dupe_balls) — [정리]는 같은 종 중
  개체값·경험치가 가장 좋은 것만 남기고 한꺼번에(교환 [박사에게]의 '중복만', s 두 번). 동료·팀·이로치·우두머리와 재료로 만든 모습(made — 합체·메가 등)은 보내지 않는다(send_away).
- 물약 병(2026-12-14 사용자 — 전엔 동료 진화 경험치): 토큰이 빈 병에 POTION_MAX 까지 차고 넘친 토큰은 버려진다(potion · 가득 차면 소식 potion_full).
  가방에서 물약 → 진화할 수 있는 포켓몬 아무나 → 그 진화 몫(STAGE_XP — 1→2단계 · 2→3단계)만큼 덜어 진화(use_potion).
- 야생 배틀·친밀도(2026-12-14 사용자): 풀숲에서 만나면(레이드 보스 빼고) 동료가 일대일 자동 배틀(wild_fight — 야생은 막 잡은 그 종의 레벨·개체값,
  우두머리는 ALPHA_BOOST). 이겨야 볼을 던지고(포획 확률은 그대로), 지면 야생은 도망친다(본 것은 남는다). 동료가 없거나 배틀 자료가 없으면 배틀 없이.
  친밀도는 포켓몬마다(m['friend'] — 동료를 바꿔도 남는다): 야생 승 +FRIEND_WIN · 패 +FRIEND_LOSE · 동료가 든 팀이 체육관·사천왕·타워·레이드를 이기면 +FRIEND_TEAM ·
  일한 보상 +FRIEND_WORK · 동료일 때 알 부화 +FRIEND_HATCH. 단계 FRIEND_LV(10·25·45·70·100점) — 5단계면 단짝 리본(befriend), 능력치엔 상관없다. 메인·상세에 빨간 ♥ 와 흐린 점(put_hearts).
  동료는 한 마리 — 그림·팀·환생 동행 등은 그대로고 진화와는 상관없다. 아직 안 열린 세대로의 진화는 그 세대가 열린 뒤. 갈래가 여럿이면 아직 가방에 없는 모습을 먼저 고른다.
- 체육관·사천왕은 그 세대 포켓몬만 나간다(팀의 다른 세대는 빠진다) — 세대마다 팀을 새로 키운다. 상대는 레벨
  +OPP_LV_BONUS 와 개체값(체육관 7~14 · 사천왕 14 · 챔피언 15)을 가진다(_battle.py). 내 레벨은 진화 단계 + 배틀 경험치인데, 경험치로
  오르는 몫의 상한은 2세대부터 세대마다 LV_PER_GEN(level_cap — load() 가 LEVEL_CAP 에 둔다, 5세대 52 · 9세대 64).
  [추천](_battle.recommend): 일대일 어림(duel)으로 추리고, (승률, 깎은 HP 비율 — evaluate) 이 가장 오르게 하나씩 더한 뒤
  팀원 바꾸기·순서 맞바꾸기(상성이 같으면 앞 순서가 먼저 나간다). 배틀 규칙(발버둥·교체)은 _battle.py 머리말.
- 볼 네 가지: 몬스터볼 · 슈퍼볼(1.5배) · 하이퍼볼(2배) · 마스터볼(반드시 잡힘). 전설·환상은 하이퍼볼·마스터볼과
  만날 때 받은 프레셔스볼로만 잡힌다(다른 볼은 쓰지 않고 알려만 준다 — 셋이 다 떨어지면 도망). 마스터볼은 세대마다 두 개 — 8관 지방 정복과 사천왕·챔피언 첫 승리.
  체육관은 처음 이길 때마다 이상한사탕 1개(2026-12-07 사용자 — 전엔 하이퍼볼). [교환] → [몬스터볼]에서 볼을 위 단계로 바꾼다(TRADES — 몬스터볼 5 → 슈퍼볼,
  슈퍼볼 10 → 하이퍼볼, 하이퍼볼 5 → 마스터볼 · BP 2 → 슈퍼볼, BP 20 → 하이퍼볼). 칸은 이번 회차에 던진 볼로 열린다(TRADE_UNLOCK · trade_lock).
- 일한 보상 — 그날 push·PR 병합·배포가 든 completed 가 하나라도 있으면 탐색 +WORK_EXPLORES(하루 한 번, 기록은 feed.py 가 읽는
  ~/.claude/jobs 의 timeline), 주말이면 +WEEKEND_EXPLORES. 그런 날이 STREAK_DAYS 일 연속이면 탐색 +STREAK_BONUS 더 — 쉰 주말은
  연속을 끊지 않고, 일한 주말은 하루로 센다.
- 알(2026-12-07 사용자): 잡을 때 EGG_CATCH 확률로 · 지방 정복 · 배틀 타워 상으로 하나씩 가방에 쌓인다(st['egg_bag'], 개수 제한 없음 — 종류 2·5·7·10·12km 는 EGG_TIER_W 가중치).
  가방에서 알 → 품을 포켓몬(egg_choices — 도감에서 본 1단계 종 중 알 종류가 같은 것, 전설·환상 빼고)을 골라 품는다(incubate, 동시에 EGG_MAX 개). 품은 알은 받은 때(base)부터
  따로 자라 고른 종이 태어나고, 메인 화면에 한 줄씩(egg_lines). 덤 볼은 없다. 이로치는 야생의 2배(EGG_SHINY — 12km 도 같다).
- 주간 과제: 주마다(월요일) WEEKLY 에서 하나 — 이루면 WEEKLY_PRIZE. 일일 과제: 날마다 DAILY 에서 하나 — 이루면 탐색 +DAILY_PRIZE · 슈퍼볼 +DAILY_SUPER(daily · bump 가 함께 센다).
  이룬 과제·받은 오늘 보상 줄은 메인에서 숨긴다(weekly_text · daily_text · today_text 가 '', 2026-12-14 사용자).
- 리전폼(알로라·가라르·히스이·팔데아 모습, FORMS): 이전 세대 탐색(OLD_GEN_RATE)에 그 종의 세대가 지난 폼이 함께 나온다.
  잡으면 가방에 폼 번호(FORMS 의 키, 10000 위)로 들어가 진화·레벨·배틀을 한다 — 종족값·타입은 그 모습 것(battle.json),
  세대·진화 단계는 원래 종으로(sp). 같은 지방 모습으로 진화하고(evo_next), 지방 전용 진화형(REGIONAL_EVO)도 있다.
  도감 숫자에는 안 들어가고 st['forms'] 에 따로 모인다(도감 마지막 쪽에 목록).
- 합체(FUSIONS, SPECIALS 의 'fuse'): 합체 모습마다 도구(FUSE_ITEMS 이름 — 'stone:<합체 모습>')를 쓰고, 가방에서 도구 → 기본 포켓몬 — 레시라무·제크로무 / 솔가레오·루나아라 /
  블리자포스·레이스포스 하나를 재료로 써서(사라진다 — 팀 밖·개체값 낮은 것부터, 이로치·우두머리는 맨 뒤) 합체 모습이 된다. 레벨·개체값은 기본(큐레무 등)을
  따르고, 그 모습의 타입·종족값으로 싸운다. 분리는 없다(2026-10-30).
- 특수 모습(SPECIALS — 메가진화·원시회귀·울트라버스트·거다이맥스·모습 바꾸기·합체): 세대가 열리면 그 포켓몬 + 그 모습 아이템('stone:<모습>' —
  메가스톤·구슬·울트라네크로Z·모습별 다이수프·도구)으로 바뀐다(change_options · change). 기본 종(합체는 본체) 연구를 마쳐야 한다. 아이템은 모두 쓰면 사라진다(2026-11-12 사용자).
  아이템 얻기: ① 그 종 연구 완료 — 모습마다 1개, 한 번만, 환생 0회차만(give_stones) ② 모습 레이드 포인트 → [교환](form_exchange, 모자라면 타워 BP).
  옛 범용 다이수프(soup)는 아무 거다이맥스에나. 가방에서 아이템 → 포켓몬(item_targets). 도감 항목이라 환생 조건에 든다(rebirth_goals, 전체 90%). 이로치는 이로치 그림 —
  도감 상세·목록은 가방에 그 모습 이로치가 있으면 보통·이로치 나란히·금색(has_shiny, 이로치 기록은 종 번호뿐이라),
  연구는 그 모습 도감에 따로(만들기 1 · 배틀 승리). 메가 지가르데는 도트 그림이 없어 HOME 그림(_pokedata._fetch).
- 모습 바꾸기(ALT_FORMS — 데오키시스·쉐이미·기라티나·로토무·메로엣타·지가르데·영물폼·후파·자시안/자마젠타·디아루가/펄기아 오리진, SPECIALS 의 'alt'):
  도구(그라시데아꽃 등)로 바꾸고, 같은 도구 하나를 더 쓰면 기본 모습으로 되돌린다(로토무는 가전끼리 바로).
- 연구 레벨: 종마다 (잡기, 배틀 승리) — 일반 기본형 RESEARCH_CATCH·RESEARCH_WIN, 진화형(세대 무관) EVOLVED_RESEARCH, 전설 LEGEND_RESEARCH,
  환상 MYTH_RESEARCH(포획·부화·진화로 얻으면 모두 잡기) · 진화 1(진화형이 있으면)을 채우면 도감 ★ 와
  RESEARCH_PRIZE(research_bump). 우두머리: 탐색의 ALPHA_RATE 로 붉은 눈의 큰 개체 — 포획률 절반, 볼 ALPHA_TRIES 번 안에 못 잡으면
  도망, 잡으면 개체값 최소 ALPHA_IV · 배틀 능력치 ×ALPHA_BOOST(alpha_x) · 박사에게·정리로 안 보낸다.
- 레이드(체육관 왼쪽 열 맨 위, 탐색 RAID_COST — 전설 레이드는 하루 첫 도전 무료(raid_cost) · HP ×RAID_HP · 개체값 15 · 그 세대 8관 레벨 +2(최대 내 최고 레벨 -RAID_LV_GAP) · 모든 세대 팀):
  전설 'R' — 날마다(raid_key) 열린 세대의 전설 하나(raid_boss), 이기면 레이드볼 RAID_BALLS 개로만 잡을 기회(가진 볼은 못 쓴다),
  잡든 놓치든 그날은 끝. 이기고 못 만난 보스는 날이 바뀌어도 한 번 나온다(raid_state 의 late — 기록의 'week' 칸이 날짜 키).
  [레이드] 한 줄 안에 전설·메가진화·거다이맥스·다른 모습(gym_right 'R'). 모습 'M'·'X'·'A'(FORM_RAIDS, 목록 화면 view 'raids') — 기본 종을 잡았고 세대가 열린 모습과(raid_forms) 그 모습으로 싸운다
  (거다이맥스는 종족값이 기본과 같아 ×GMAX_BOOST). 이기면 그 모습 RP(레이드 포인트) RAID_WIN_PTS · 지면 RAID_LOSE_PTS(st['rpts'], 모습마다 따로) — 교환 값은 RP, BP 는 모자란 만큼만.
- 배틀 타워(챔피언 뒤, 체육관 목록의 'T' 줄): 팀 앞 TOWER_SIZE 마리, 시작할 때만 탐색 TOWER_COST 번, 지기 전까지 연승
  (tower_state · tower_opp — 상대는 7연승마다 레벨 +TOWER_LV_STEP·개체값 +1, 상한 없음). TOWER_PRIZES 마다 알과 병뚜껑, TOWER_BP 마다 BP(st['bp']).
  상대 순서(seed)는 지난 도전이 끝날 때 뽑아 둔다 — 준비 화면·추천·승률의 상대가 곧 새 도전의 첫 상대(2026-11-25).
  병뚜껑(cap 은색 · gcap 금색)은 가방에서 쓰는 특훈 — 고른 개체값(여섯 중) 하나 +1 / 15로(change_options 의 ('iv', k) · ('ivmax', k)).
- 메타몽(DITTO): 야생에선 다른 일반 포켓몬으로 변신해 나오고(disguises · wild['disguise'] · shown), 잡아야 정체가 드러난다.
  이로치 메타몽도 변신한 모습은 보통 색 — 이로치인 것은 정체와 함께 드러난다.
  조로아·조로아크(히스이 포함, ZORUA)는 팀 마지막 포켓몬(없으면 동료)의 환영으로 나온다(illusion) — 같은 disguise 구조.
- 이로치: 탐색마다 SHINY_RATE(리전폼도 — 우두머리도 같다). 같은 종이라도 이로치와 기본 모습은 다른 포켓몬으로 친다(진화 갈래 고르기는 따로) — 출현의 가방 1/10 은 이로치만 있어도 가진 종(2026-12-21 사용자). 이름은 금색.
- 화면(2026-12-21 시안 A): 주 버튼은 만남 화면까지 늘 오른쪽 위(main 의 primary — 56칸보다 좁으면 맨 아래). 메인은 장식(도감 훈장 자동 dex_medals · 고른 장식 SHOWCASE_MAX) ·
  동료(그림·이름·친밀도·소식, Enter 면 동료 고르기) · 팀 3×2(크기는 패널에 맞춰 team_layout, 빈 줄은 접음, Enter 면 slotpick) · 알 · 볼 · 과제(task_line) | 버튼 열(side_buttons).
  만남은 found(새 종·✨·전설·우두머리만 — wild_special) → fight → wild(볼 고르기 — ball_choices · default_ball, 마스터볼은 저절로 안 고른다) → got(결과) 순서이고 진 배틀은 fight 에서 끝난다.
  세대가 열리면 opened 를 한 번(st['gen_seen']). 큰 그림은 stage(big_art — Sixel 은 SIXEL_SCALE 배로 그려져 그만큼 당긴다).
  가방은 아이템 목록(bag_items — 물약 병은 늘 맨 위) → Enter → 쓸 포켓몬(item_targets — 물약은 줄마다 드는 양, 알이면 품을 종 egg_choices) → 두 번 눌러 쓴다.
- 조작은 방향키·Enter·q: 메인·만남은 위치대로 움직이고(move_geo — ↑↓ 같은 열, ←→ 옆 열), 목록 화면은 ↑↓ 로 줄, ←→ 로 아래 버튼.
  도감은 전체(열린 세대 통합, F 찾기)에서 시작해 ←→ 가 세대, 도감 상세는 ←→ 가 앞뒤 포켓몬. 교환은 Tab 정렬(SORTS, PC 설정에 저장).
  화면은 패널 폭에 맞춘다 — 긴 줄은 para/fold 로 접고, 80칸 미만이면 버튼 여백을 줄인다. 마우스 클릭도 된다.
상태는 ~/.claude/pane-tools/pokemon.json — 못 읽으면 _broken 상태를 돌려주고 save() 가 쓰지 않는다(깨진 JSON 은 .bad 사본).
허브는 summary() 로 동료를 보여 준다. 메인 화면은 동료·팀·알 그림을 장식 배지와 한 번에 놓는다(mon_art · join_art).
`python3 pokemon.py --selftest` 로 규칙을 점검한다(데이터가 없으면 먼저 받는다).
"""
import collections
import curses
import glob
import json
import locale
import math
import os
import random
import re
import shutil
import signal
import sys
import multiprocessing
import time
import zlib
from datetime import datetime, timedelta

import _battle
import _gfx
import _lang
import _pokedata
import feed  # 세션 기록(슈퍼볼 보상) · 금색(이로치)
from _lang import L
import memo
from memo import focus_reporting, getkey, put  # 한글 2칸 폭을 맞춰 그리기 · 한글 자판 단축키 — 메모장과 같이 쓴다

ROOT = os.path.expanduser('~/.claude/pane-tools')
ENCOUNTER_EVERY = 30_000
STAGE_XP = [150_000, 400_000]  # 물약으로 진화할 때 드는 양 — 1→2단계, 2→3단계
POTION_MAX = 2_000_000  # 물약 병 — 토큰이 이만큼까지 차고 넘친 토큰은 버려진다(2026-12-14 사용자 — 동료 진화 경험치를 바꿈)
BALLS = 3
WINDOW = 4  # 순서상 앞쪽 몇 마리 중에서 나오나
BOXED_WEIGHT = 0.1  # 지금 가방에 있는 종은 다른 종의 1/10 만 나온다 — 지금 세대(wild_odds)·이전 세대 섞기(old_pick) 모두.
# 가방에 없는 종이 10배 — 합체·특수 모습·진화로 써 버린 종(큐레무·파이리)도 다시 잘 만난다(2026-11-25 사용자)
EVO_WILD_WEIGHT = 0.1  # 이전 세대 종에서 진화하는 종(에브이·블래키 등)도 1/10 — 주로 진화로 얻게(evo_wild)
SHINY_RATE = 1 / 256
# [교환] → [몬스터볼]: (낼 볼, 받을 볼, 개수) — 마스터볼까지 몬스터볼 500개(5×20×5). 전설은 하이퍼볼부터라 슈퍼볼→하이퍼볼이 비싸다(2026-10-28)
TRADE_UNLOCK = {'super': ('balls', 200), 'hyper': ('super', 100), 'master': ('hyper', 20)}  # 받을 볼 → 그 칸을 여는 (던진 볼, 개수) — 이번 회차에서,
# BP 상점도 같은 볼 칸을 따른다(2026-12-14 사용자). 기록이 없던 저장은 모두 열린 채로(load)
TRADES = [('balls', 'super', 5), ('super', 'hyper', 10), ('hyper', 'master', 5), ('bp', 'super', 2), ('bp', 'hyper', 20)]  # 뒤 둘은 BP 상점(2026-12-09 사용자 — 쓸 곳 없이 쌓이던 타워 BP, 마스터볼은 안 판다) · 슈퍼볼 → 하이퍼볼 20 → 10(2026-12-09 사용자 — 타워가 볼을 안 줘 하이퍼볼 구할 곳이 없었다)
BALL_BONUS = {'ball': 1.0, 'super': 1.5, 'hyper': 2.0}  # 마스터볼은 배율 없이 반드시 잡힌다(throw)
# 프레셔스볼: 전설·환상 만남마다 받는 볼 — 그 만남에서만, 배율 없이 고정 확률(전설 10% · 환상 5%). 초반엔 하이퍼볼·마스터볼을 구할 데가 없어 도망만 쳤다(2026-12-15 사용자)
CHERISH_BALLS, CHERISH_RATE = 3, {1: 0.10, 2: 0.05}
SUPER_SESSIONS = 1  # 하루에 내보낸 일을 끝낸 세션이 이만큼이면 슈퍼볼 1개 — 세션 하나만 쓰는 PC도 받게(2026-10-21 3→1)
SHIP = re.compile(r'(?<![a-z])PRs?(?![a-z])|병합|배포|(?<![a-z])(merge|deploy|push|release)|푸시|올렸|릴리스', re.I)  # completed 요약에 이게 있으면 '내보낸 일'
# '올렸' — 세션 요약이 'GitHub main에 올렸습니다'·'dev에 올렸습니다'로 쓰여 하루 내내 push·배포를 하고도 0이었다(2026-11-26 사용자).
# '업로드'는 'BOM 업로드는 중복이라' 같은 문장에도 걸려 넣지 않았다
# 영문자만 경계로 — prefix·approval 의 pr 은 빼고(2026-10-30, 실제 기록 37건), 'PR을' 처럼 한글이 붙은 건 잡는다
NEEDS_NAG = 600  # needs 를 이만큼(초) 넘게 두면 동료가 재촉한다
# 일한 보상(2026-11-11 사용자 — 슈퍼볼 1개 · 3일 연속 하이퍼볼에서 바꿈): 그날 탐색 +1, 평일 5일 연속(월~금이면 한 주)마다 +5 더.
# 주말은 보통 쉬어서 쉬어도 연속을 끊지 않고, 주말에 일하면 주말 부스트 — 탐색 +2 에 연속도 하루 센다(같은 날 사용자).
# 받은 탐색은 st['extra'] 에 쌓여 tickets 에 더해진다.
WORK_EXPLORES, WEEKEND_EXPLORES, STREAK_DAYS, STREAK_BONUS = 1, 2, 5, 5
ALPHA_RATE, ALPHA_IV, ALPHA_TRIES = 0.01, 12, 3  # 우두머리: 탐색 100번에 1번 · 개체값 최소 12 · 볼 3번 안에 못 잡으면 도망
ALPHA_BOOST = 1.1  # 우두머리 배틀 능력치 배수(2026-11-06 사용자)
# 레이드 보스 HP 배수 · 레이드볼 · 도전 1번에 쓰는 탐색. 레이드는 모든 세대가 나간다 — 모든 세대 최종 진화형 중 고른 팀을 보스 레벨에 맞춰
# 1~3세대 전설 17마리로 잰 승률(2026-10-30): ×40 개체값 7 49%·15 57%, ×48 40%·49%, ×56 28%·28%
RAID_HP, RAID_BALLS, RAID_COST = 24, 3, 2  # 모든 레이드 같은 배수 — ×36 은 해 보니 바로 100%(2026-11-12 사용자, 다시 ×48)
# 9세대까지 열리자 보스 Lv110 · 우리 최고 103 이라 최선의 팀도 전설 20종 평균 8%(17종이 5% 미만) — ×24 와 RAID_LV_GAP 으로 69%(2026-12-22 사용자)
RAID_LV_GAP = 13  # 보스는 우리 쪽 최고 레벨보다 적어도 이만큼 낮다
# 모습 레이드(2026-11-12 사용자 설계): 메가 M · 거다이맥스 X · 다른 모습 A — 상대가 그 모습. 이기면 그 모습 포인트 RAID_WIN_PTS,
# 져도 RAID_LOSE_PTS(범위 안 무작위). FORM_PRICE 포인트로 [교환]에서 그 모습 아이템 1개 — 모자라면 타워 BP 로 채운다.
# 거다이맥스 모습은 종족값이 기본과 같아 보스 능력치에 GMAX_BOOST 배(레이드다운 강함 — 메가·다른 모습은 그 모습 종족값이 이미 다르다).
RAID_WIN_PTS, RAID_LOSE_PTS, FORM_PRICE, GMAX_BOOST = (20, 30), (1, 10), 100, 1.2
FORM_RAIDS = {'M': ('메가진화 레이드', 'Mega raid'), 'X': ('거다이맥스 레이드', 'Gigantamax raid'), 'A': ('다른 모습 레이드', 'Form raid')}
RAID_SUB = {'M': ('메가진화', 'Mega Evolution'), 'X': ('거다이맥스', 'Gigantamax'), 'A': ('다른 모습', 'Other forms')}  # [레이드] 안의 칸 이름
TOWER_AHEAD, TOWER_PACE = 70, 0.4  # 앞 상대 표가 내다보는 판 수 · 이어서 싸울 때 판 사이(초)
TOWER_BP = (10, 5)  # 배틀 타워 10연승마다 BP 5 — [교환]에서 모습 포인트에 보탠다
# 배틀 타워(챔피언 뒤): 팀 앞 TOWER_SIZE 마리로 지기 전까지 연승. 시작할 때만 탐색 TOWER_COST 번. 상대는 7연승마다 한 단계 —
# 레벨 TOWER_LV0 + 단계 × TOWER_LV_STEP(상한 없이 — 다 키운 팀도 언젠가 진다), 개체값 6 + 단계(15까지). 7번째·49번째는 강한 상대.
TOWER_SIZE, TOWER_COST, TOWER_LV0, TOWER_LV_STEP = 3, 2, 45, 6  # 2026-11-04 측정: 기대 연승 다 키운 팀 58 · Lv79 사용자 팀 44 · Lv60 팀 27
TOWER_PRIZES = [(7, [('egg', 1), ('cap', 2)]), (21, [('egg', 1), ('gcap', 1)]), (49, [('egg', 1), ('candy', 1)])]  # n 연승마다 — 21 금색 병뚜껑 1 · 49 이상한사탕 1(2026-12-07 사용자, 49 의 금색 2개는 뺌) — 알 종류는 EGG_TIER_W[n](2026-12-07 사용자 — 전엔 볼) · 은색 7개 ≈ 금색 1개, 개체값 6칸이라 둘씩
RESEARCH_CATCH, RESEARCH_WIN, RESEARCH_PRIZE = 5, 3, ('super', 2)  # 연구(일반 기본형): 잡기 5 · 진화 1(진화형이 있으면) · 배틀 승리 3
EVOLVED_RESEARCH, LEGEND_RESEARCH, MYTH_RESEARCH = (2, 3), (3, 5), (2, 10)  # (잡기, 배틀 승리) — 진화형·전설·환상(2026-12-12 사용자)
IV_FLOOR = 12  # 알·전설·환상은 개체값이 최소 이만큼 — 여섯 다 12 면 80%(2026-12-16 사용자, 전엔 포켓몬고처럼 10 = 67%)
# 이전 세대 탐색에서 전설·환상 한 종이 나올 몫 — 후보 수와 상관없이 같게(2026-11-09 사용자). 처음엔 가중치(다른 종의 10배)라
# 1세대처럼 후보가 몇십 종일 때는 섞기 탐색 넷 중 하나가 같은 전설이었다(파이어가 잡은 뒤에도 연달아). 값은 그 10배가 8세대에서
# 내던 몫(후보 529 · 전설·환상 68 → 한 종 0.88%, 전체 60%) — 8세대쯤 특정 전설 재회 약 15일이라는 그때 결정은 그대로.
OLD_LEGEND_EACH = 0.0088
OLD_LEGEND_CAP = 0.6  # 전설·환상 전체 몫 상한 — 전설이 많아져도 섞기 탐색의 대부분을 차지하지 않게
# 최소치(2026-12-21 사용자 — 1세대에 머물며 전설을 더 잡으려는데 한 종에 600번에 1번꼴) — 전설이 적은 초반 세대는 위 몫만으로는 너무 드물다.
# 섞기 탐색에서 한 종 5%·합쳐 25% 는 되게(1세대 5종 → 탐색 20번에 1번). 이미 더 높은 후반 세대는 그대로, 한 종 5% 라 연달아 나오지도 않는다.
OLD_LEGEND_MIN_EACH, OLD_LEGEND_MIN = 0.05, 0.25
OLD_GEN_RATE = 0.2  # 탐색 5번 중 1번은 이전 세대 전체에서 — 다 채운 세대도 이로치를 노릴 수 있게(현재 8 : 이전 2)
EGG_CATCH, EGG_MAX, EGG_STEP = 0.1, 3, 5000  # 잡을 때 알을 함께 얻을 확률 · 동시에 품는 알(가방의 알은 제한 없음) · 부화 걸음 하나당 토큰
# 주간 과제 (종류, 목표, 한국어, 영어) — 주 번호로 하나를 고른다. 이번 주에 쌓인 횟수로 센다
WEEKLY = [('catch', 8, '포켓몬 {n}마리 잡기', 'Catch {n} Pokémon'), ('explore', 15, '풀숲 {n}번 탐색', 'Explore {n} times'),
          ('gym', 5, '체육관·사천왕 {n}번 이기기', 'Win {n} gym/league battles'), ('evolve', 2, '{n}번 진화시키기', 'Evolve {n} times'),
          ('ship', 4, 'push·PR·배포한 날 {n}일', 'Ship on {n} days'), ('hatch', 1, '알 {n}개 부화', 'Hatch {n} egg(s)')]
# 일일 과제(2026-11-19 사용자) — 날마다 하나, 하루 안에 채울 만한 것만(알 부화·push 일수는 주간에). 보상은 탐색 기회 DAILY_PRIZE
DAILY = [('catch', 3, '포켓몬 {n}마리 잡기', 'Catch {n} Pokémon'), ('explore', 5, '풀숲 {n}번 탐색', 'Explore {n} times'),
         ('gym', 1, '체육관·사천왕 {n}번 이기기', 'Win {n} gym/league battle'), ('evolve', 1, '{n}번 진화시키기', 'Evolve {n} time')]
DAILY_PRIZE = 1
DAILY_SUPER = 1  # 일일 과제 슈퍼볼(2026-12-09 사용자)
WEEKLY_PRIZE = [('candy', 1), ('extra', 5)]  # 이상한사탕 1개(아무 포켓몬 즉시 진화) · 탐색 +5 — 볼은 배틀 타워로 넉넉해 뺐다(2026-11-23 사용자)
EGG_SHINY = SHINY_RATE * 2  # 알은 모두(12km 도) 야생의 2배 — 환생·부적 배수는 그 위에 곱한다(2026-12-17 사용자, 전엔 4배 · 12km 8배)
RAID_SHINY = 1 / 64  # 전설 레이드 보스 — 알과 같은 값을 쓰다 알만 내렸다
EGG_TIER_W = {'wild': (15, 60, 12, 10, 3), 7: (30, 50, 15, 5, 0), 21: (10, 35, 30, 20, 5), 49: (0, 15, 25, 35, 25)}  # 알 종류(EGG_KM 2·5·7·10·12km) 가중치 — 야생·지방 정복 / 타워 n연승(2026-12-07 사용자)
MYSTERY_KM, MYSTERY_STEPS = 12, 50  # 12km 알은 종을 고르지 않는다 — 부화할 때 모든 세대 전설·환상 중 무작위(2026-12-16 사용자)
DONE_SHOW, NEWS_SHOW, STALE = 120, 300, 12 * 3600  # 완료 반응 · 보상 소식 보이는 시간 · 이보다 오래된 needs 는 무시(초)

DEX, GENS, GEN_SIZE, CHILDREN = {}, 0, {}, {}  # load_dex() 가 채운다


def load_dex():
    """받아 둔 도감(pokedex.json)을 읽는다. 없으면 False — 허브는 그대로 두고, pokemon 화면이 처음 열릴 때 받는다."""
    global DEX, GENS, GEN_SIZE, CHILDREN
    try:
        with open(_pokedata.OUT, encoding='utf-8') as f:
            DEX = {r[0]: r for r in json.load(f)}  # 번호 → [번호, 한국어, 세대, 진화 전, 포획률, 급, 영어]
    except (OSError, ValueError):
        return False
    GENS = max(r[2] for r in DEX.values())
    GEN_SIZE = {g: sum(1 for r in DEX.values() if r[2] == g) for g in range(1, GENS + 1)}
    CHILDREN = {}
    regional_only = {c for cs in REGIONAL_EVO.values() for c in cs}  # 나이킹 등 — PokeAPI 는 보통 나옹에서 나온다고 적지만 지방 모습에서만(evo_next)
    for r in DEX.values():
        if r[3] and r[0] not in regional_only:
            CHILDREN.setdefault(r[3], []).append(r[0])
    return True


FORMS = {}  # 리전폼 그림 번호 → (종 번호, 'alola' · 'paldea-aqua-breed' …) — load_forms() 가 채운다
REGION = {'alola': ('알로라', 'Alolan'), 'galar': ('가라르', 'Galarian'), 'hisui': ('히스이', 'Hisuian'), 'paldea': ('팔데아', 'Paldean')}
BREED = {'combat': ('컴뱃종', 'Combat Breed'), 'blaze': ('블레이즈종', 'Blaze Breed'), 'aqua': ('워터종', 'Aqua Breed')}
# 지방 모습만 가는 진화형(원작) — 폼 번호 → 종 번호. 가라르 나옹 → 나이킹, 가라르 파오리 → 창파나이트, 가라르 지그제구리(진화형)
# → 가로막구리, 가라르 코산호 → 산호르곤, 가라르 마임맨 → 마임꽁꽁, 가라르 데스마스 → 데스판, 히스이 포푸니 → 포푸니크,
# 히스이 침바루 → 장침바루, 팔데아 우파 → 토오. 종 번호는 PokeAPI 도감 번호(코드엔 번호만 둔다)
REGIONAL_EVO = {10161: [863], 10166: [865], 10175: [862], 10173: [864], 10168: [866], 10179: [867], 10235: [903],
                10234: [904], 10253: [980]}


# 합체 모습(원작) — 그림 번호(PokeAPI 모습 번호) → (본체 종, 상대 종, 한국어, 영어). 가방에서 본체를 골라 [합체]
FUSIONS = {10022: (646, 644, '블랙큐레무', 'Black Kyurem'), 10023: (646, 643, '화이트큐레무', 'White Kyurem'),
           10155: (800, 791, '네크로즈마(황혼의 갈기)', 'Dusk Mane Necrozma'),
           10156: (800, 792, '네크로즈마(새벽의 날개)', 'Dawn Wings Necrozma'),
           10193: (898, 896, '버드렉스(백마 탄 모습)', 'Ice Rider Calyrex'), 10194: (898, 897, '버드렉스(흑마 탄 모습)', 'Shadow Rider Calyrex')}


SPECIALS = {}  # 특수 모습 번호 → (종, 'mega'|'gmax'|'primal'|'ultra', 열리는 세대, 'x'|'y'|'z'|'', 덧붙일 말) — load_specials()
SPECIAL_KIND = {'mega': ('메가', 'Mega'), 'gmax': ('거다이맥스', 'Gigantamax'), 'primal': ('원시', 'Primal'), 'ultra': ('울트라', 'Ultra')}
SPECIAL_EXTRA = {'male': ('수컷', 'Male'), 'female': ('암컷', 'Female'), 'original': ('500년 전 색', 'Original Color'),
                 'curly': ('젖힌 모습', 'Curly'), 'droopy': ('늘어진 모습', 'Droopy'), 'stretchy': ('뻗은 모습', 'Stretchy'),
                 'single-strike': ('일격의 태세', 'Single Strike'), 'rapid-strike': ('연격의 태세', 'Rapid Strike'),
                 'amped': ('하이한 모습', 'Amped'), 'low-key': ('로우한 모습', 'Low Key')}
ULTRA_BASE = (10155, 10156)  # 울트라네크로즈마는 합체한 네크로즈마(황혼의 갈기·새벽의 날개)에서
PRIMAL_ORB = {382: ('쪽빛구슬', 'Blue Orb'), 383: ('주홍구슬', 'Red Orb')}
# 도구로 바꾸는 모습(원작, 2026-11-12 사용자 '다 넣자') — 모습 번호 → (종, 열리는 세대, 이름, 영어, 도구, 영어).
# 도구는 쓰면 사라진다(2026-11-12 사용자 — 레이드를 하는 의미). 같은 도구 하나를 더 쓰면 기본 모습으로 되돌린다(로토무는 가전끼리 바로).
ALT_FORMS = {10001: (386, 3, '데오키시스(어택폼)', 'Deoxys (Attack)', '운석(어택폼)', 'Meteorite (Attack)'),
             10002: (386, 3, '데오키시스(디펜스폼)', 'Deoxys (Defense)', '운석(디펜스폼)', 'Meteorite (Defense)'),
             10003: (386, 3, '데오키시스(스피드폼)', 'Deoxys (Speed)', '운석(스피드폼)', 'Meteorite (Speed)'),
             10006: (492, 4, '쉐이미(스카이폼)', 'Shaymin (Sky)', '그라시데아꽃', 'Gracidea'),
             10007: (487, 4, '기라티나(오리진폼)', 'Giratina (Origin)', '백금옥', 'Griseous Orb'),
             10008: (479, 4, '히트로토무', 'Heat Rotom', '전자레인지', 'Microwave'),
             10009: (479, 4, '워시로토무', 'Wash Rotom', '세탁기', 'Washing Machine'),
             10010: (479, 4, '프로스트로토무', 'Frost Rotom', '냉장고', 'Refrigerator'),
             10011: (479, 4, '스핀로토무', 'Fan Rotom', '선풍기', 'Electric Fan'),
             10012: (479, 4, '커트로토무', 'Mow Rotom', '잔디깎기', 'Lawn Mower'),
             10018: (648, 5, '메로엣타(스텝폼)', 'Meloetta (Pirouette)', '고대의노래', 'Relic Song'),
             10181: (718, 6, '지가르데(10%폼)', 'Zygarde (10%)', '지가르데큐브(10%폼)', 'Zygarde Cube (10%)'),
             10120: (718, 6, '지가르데(퍼펙트폼)', 'Zygarde (Complete)', '지가르데큐브(퍼펙트폼)', 'Zygarde Cube (Complete)'),
             10019: (641, 5, '토네로스(영물폼)', 'Tornadus (Therian)', '비추는거울(토네로스)', 'Reveal Glass (Tornadus)'),
             10020: (642, 5, '볼트로스(영물폼)', 'Thundurus (Therian)', '비추는거울(볼트로스)', 'Reveal Glass (Thundurus)'),
             10021: (645, 5, '랜드로스(영물폼)', 'Landorus (Therian)', '비추는거울(랜드로스)', 'Reveal Glass (Landorus)'),
             10086: (720, 6, '굴레를 벗어난 후파', 'Hoopa Unbound', '굴레의항아리', 'Prison Bottle'),
             10188: (888, 8, '자시안(검왕)', 'Zacian (Crowned)', '녹슨검', 'Rusted Sword'),
             10189: (889, 8, '자마젠타(방패왕)', 'Zamazenta (Crowned)', '녹슨방패', 'Rusted Shield'),
             10245: (483, 8, '디아루가(오리진폼)', 'Dialga (Origin)', '큰금강옥', 'Adamant Crystal'),
             10246: (484, 8, '펄기아(오리진폼)', 'Palkia (Origin)', '큰백옥', 'Lustrous Globe'),
             10249: (905, 8, '러브로스(영물폼)', 'Enamorus (Therian)', '비추는거울(러브로스)', 'Reveal Glass (Enamorus)')}


def load_specials():
    """받아 둔 특수 모습(specials.json)을 읽는다. 없으면 False — 특수 모습 없이 그대로 돈다."""
    try:
        with open(_pokedata.SPECIALS, encoding='utf-8') as f:
            SPECIALS.update({p: (n, kind, g, letter, extra) for p, n, kind, g, letter, extra in json.load(f) if n in DEX})
    except (OSError, ValueError):
        return False
    SPECIALS.update({p: (n, 'alt', g, '', '') for p, (n, g, *_) in ALT_FORMS.items() if n in DEX})
    SPECIALS.update({f: (b, 'fuse', DEX[b][2], '', '') for f, (b, *_) in FUSIONS.items() if b in DEX})  # 합체 모습도 도감 항목으로(2026-11-12)
    return True


def raid_kind(p):
    """그 특수 모습이 나오는 모습 레이드 — 메가 'M' · 거다이맥스 'X' · 그 밖(모습 바꾸기·원시·울트라·합체) 'A'."""
    k = SPECIALS[p][1]
    return 'M' if k == 'mega' else 'X' if k == 'gmax' else 'A'


def sp(n):
    """리전폼·합체 모습 번호면 원래(본체) 종 번호, 아니면 그대로 — 세대·진화 단계·포획률처럼 종이 정하는 것을 읽을 때."""
    return FORMS[n][0] if n in FORMS else FUSIONS[n][0] if n in FUSIONS else SPECIALS[n][0] if n in SPECIALS else n


def evo_next(n):
    """다음 모습들(세대가 열렸는지·가방과 무관). 리전폼은 같은 지방의 진화형 폼과 REGIONAL_EVO 로만 —
    알로라 꼬렛은 알로라 레트라로(보통 레트라로는 안 간다)."""
    if n not in FORMS:
        return CHILDREN.get(n, [])
    s, region = FORMS[n][0], FORMS[n][1].split('-')[0]
    kids = CHILDREN.get(s, [])
    return [p for p, (c, ident) in FORMS.items() if c in kids and ident.split('-')[0] == region] + \
        [c for c in REGIONAL_EVO.get(n, []) if c in DEX]


def load_forms():
    """받아 둔 리전폼(forms.json)을 읽는다. 없으면 False — 리전폼 없이 그대로 돈다."""
    try:
        with open(_pokedata.FORMS, encoding='utf-8') as f:
            FORMS.update({p: (sp, ident) for p, sp, ident in json.load(f) if sp in DEX})
    except (OSError, ValueError):
        return False
    return True


load_dex()
load_forms()
load_specials()
STARTERS = {1, 4, 7, 152, 155, 158, 252, 255, 258, 387, 390, 393, 495, 498, 501, 650, 653, 656,
            722, 725, 728, 810, 813, 816, 906, 909, 912, 25, 133, 172}


def gen(n):
    return DEX[sp(n)][2]  # 리전폼은 원래 종의 세대


def depth(n):
    """진화 단계(0부터). 그 포켓몬보다 나중 세대에 추가된 진화 전(피츄 같은 베이비)은 세지 않는다 — 1세대 피카츄는 1단계.
    리전폼은 원래 종의 단계(알로라 레트라는 2단계)."""
    n = sp(n)
    d, g = 0, gen(n)
    while DEX[n][3] and gen(DEX[n][3]) <= g:
        n, d = DEX[n][3], d + 1
    return d


def order_key(n):
    """나오는 순서: 스타팅류 → 일반(흔한 것부터) → 전설 → 환상."""
    tier = 0 if n in STARTERS else {0: 1, 1: 3, 2: 4}[DEX[n][5]]
    return tier, -DEX[n][4], n


def wild_ok(n):
    """야생에서 나올 수 있나 — 진화 전이 없거나 다른 세대에 있으면. 같은 세대 진화형은 진화로만."""
    pre = DEX[n][3]
    return not pre or gen(pre) != gen(n)


def descendants(n):
    out, todo = [], list(CHILDREN.get(n, []))
    while todo:
        c = todo.pop()
        out.append(c)
        todo += CHILDREN.get(c, [])
    return out


def current_gen(st):
    caught = set(st['caught'])
    for g in range(1, GENS + 1):
        if sum(1 for n in caught if gen(n) == g) < GEN_SIZE[g]:
            return g
    return None  # 전 세대 완성


def opened_gen(st):
    """열린 가장 높은 세대 — 1세대부터, 도감을 다 채웠거나 사천왕·챔피언을 이기고 그 세대 야생 종(전설·환상 포함)을 다 잡고
    도감을 환생 목표(gen_target — REBIRTH_PCT %)만큼 채운 세대의 다음 세대가 열린다. 도감만으로는 진화로만 얻는 종 때문에 한 달씩 갇혔고(2026-10-27),
    챔피언만으로는 넘긴 세대의 전설·환상이 이전 세대 탐색에서 거의 안 나와 2년씩 걸렸다(2026-11-09 사용자).
    90% 는 2026-12-14 사용자 — 환생 도감 목표가 끝에 몰리지 않고 세대마다 채워지게."""
    g = 1
    while g < GENS and (gen_done(st, g) or (str(g) in st.get('league', {}) and not gen_short(st, g) and not wild_left(st, g))):
        g += 1
    return g


def gen_target(g):
    """g 세대 도감 목표 — 그 세대 종의 REBIRTH_PCT %. 환생 조건(rebirth_gens)과 다음 세대 열기(opened_gen)가 함께 쓴다."""
    return math.ceil(GEN_SIZE[g] * REBIRTH_PCT / 100)


def gen_short(st, g):
    """g 세대 도감이 목표(gen_target)에 모자란 종 수."""
    return max(0, gen_target(g) - sum(1 for n in st['caught'] if gen(n) == g))


def wild_left(st, g):
    """g 세대에서 야생으로 잡을 수 있는데(wild_ok — 전설·환상 포함) 아직 못 잡은 종."""
    caught = set(st['caught'])
    return [n for n in DEX if gen(n) == g and wild_ok(n) and n not in caught]


def wild_pool(st):
    """야생에서 나올 차례인 포켓몬들, 순서대로 — 열린 세대 중 가장 최근 세대부터, 그 세대 야생을 다 잡았으면 이전 세대.
    아직 못 잡은 같은 세대 진화형이 남은 계열도 계속 나온다."""
    if current_gen(st) is None:
        return []
    caught = set(st['caught'])
    for g in range(opened_gen(st), 0, -1):
        pool = [n for n in DEX if gen(n) == g and wild_ok(n)
                and (n not in caught or any(gen(d) == g and d not in caught for d in descendants(n)))]
        if pool:
            return sorted(pool, key=order_key)
    return []


def is_legend(n):
    """전설·환상인가 — 리전폼 전설(가라르 프리져 등)도 원래 종으로 판정(2026-11-09)."""
    return bool(DEX[sp(n)][5])


def catch_wanted(st, ns):
    """ns 중 잡기 연구가 남은 전설·환상 — 이미 가방에 있어도 다시 나와야 할 것(2026-12-23 사용자: 같은 전설을 3번 잡아야 하는데 안 나온다)."""
    r = st.get('research', {})
    return {n for n in ns if n in DEX and DEX[n][5] and n not in st.get('researched', []) and r.get(str(n), {}).get('c', 0) < research_goals(n)['c']}


def old_weights(old, inbag=(), wanted=()):
    """이전 세대 섞기(와 세대 골라 탐색)에서 종마다의 가중치 — 전설·환상은 한 종마다 OLD_LEGEND_EACH(전체는 OLD_LEGEND_CAP 까지), 나머지는 고르게.
    가방 감점까지 치고도 전설·환상을 합친 확률이 최소치(한 종 OLD_LEGEND_MIN_EACH, 전체 OLD_LEGEND_MIN)보다 낮으면 거기까지 올린다.
    inbag(가방에 있는 종)은 그 몫의 BOXED_WEIGHT — 가방에 없는 종이 10배. wanted(catch_wanted)는 전설·환상끼리의 몫만 10배로 — 합친 확률은 그대로."""
    legs = sum(1 for n in old if is_legend(n))
    rest = len(old) - legs
    share = min(OLD_LEGEND_CAP, OLD_LEGEND_EACH * legs) if rest else 1
    weights = [(share / legs if is_legend(n) else (1 - share) / rest) * (BOXED_WEIGHT if n in inbag else 1) for n in old]
    if legs and rest:
        leg_w, low = sum(w for n, w in zip(old, weights) if is_legend(n)), min(OLD_LEGEND_MIN, OLD_LEGEND_MIN_EACH * legs)
        up = low / (1 - low) * (sum(weights) - leg_w) / leg_w  # 전설 몫이 딱 low 가 되는 배수 — 1 보다 작으면 이미 넘는다
        weights = [w * max(1, up) if is_legend(n) else w for n, w in zip(old, weights)]
    if wanted and legs:
        leg_w = sum(w for n, w in zip(old, weights) if is_legend(n))
        pull = [(1 if n in wanted or n not in inbag else BOXED_WEIGHT) if is_legend(n) else 0 for n in old]
        weights = [leg_w * x / sum(pull) if is_legend(n) else w for n, w, x in zip(old, weights, pull)]
    return weights


def old_pick(old, rng=random, inbag=(), wanted=()):
    """이전 세대 섞기·세대 골라 탐색에서 한 종(몫은 old_weights)."""
    return rng.choices(old, weights=old_weights(old, inbag, wanted))[0]


# 세대 골라 탐색(2026-12-21 사용자) — 야생을 다 잡은 세대를 고르면 그 세대 포켓몬(지난 세대면 리전폼도)만 나온다. 메인 화면 g 로 바꾼다.
# 세대가 갈수록 이전 세대 전설 한 종이 묽어지던 것(9세대에서 750번에 1번)의 해법 — 한 마리를 콕 집어 쫓는 방식은 발견하는 재미가 없어 뺐다.
def hunt_gens(st):
    """고를 수 있는 세대들 — 열려 있고 야생 종(전설·환상 포함)을 다 잡은 세대. 진화형은 남아 있어도 된다(지난 세대도 도감 90% 로 넘어온다)."""
    return [g for g in range(1, opened_gen(st) + 1) if not wild_left(st, g)]


def hunt_gen(st):
    """지금 골라 둔 세대 — 안 골랐거나 고를 수 없게 됐으면 0."""
    return st['hunt'] if st.get('hunt') in hunt_gens(st) else 0


def hunt_pool(st, g):
    """g 세대를 골랐을 때 나오는 종 — 서식지와 함께 걸린다. 리전폼은 섞기와 같이 그 세대가 지나야."""
    return [n for n in [n for n in DEX if gen(n) == g and wild_ok(n)] + [f for f, (s, _) in FORMS.items() if gen(s) == g < opened_gen(st)]
            if in_habitat(st, n)]


def hunt_text(st):
    """세대를 바꿨을 때 메인 한 줄 — 무엇이 나오고 전설·환상이 얼마나 나오나(실제 가중치로 센다)."""
    g = hunt_gen(st)
    if not g:
        return L('탐색: 모든 세대 — 도감이 덜 찬 포켓몬부터 나온다', 'Exploring: every generation — what the Pokédex misses first')
    pool = hunt_pool(st, g)
    legs, ws = sum(map(is_legend, pool)), old_weights(pool, boxed(st), catch_wanted(st, pool)) if pool else []
    pct = round(100 * sum(w for n, w in zip(pool, ws) if is_legend(n)) / sum(ws)) if legs else 0
    return L(f'탐색: {g}세대만 — 전설·환상 {legs}종, 확률 {pct}%', f'Exploring: Gen {g} only — {legs} legendary/mythical, {pct}% chance')


def explore_label(st, t):
    """주 버튼 두 줄(안쪽 11칸) — '하늘 탐색' / '646회 남음'(세대를 골랐으면 '1세대 646회'), 기회가 없으면 '다음 탐색' / '18k 남음'."""
    if st['wild']:
        return [L('앗! 야생', 'Wild!'), L('만나러 가기', 'go meet it')]
    k, g, hb = tickets(st, t), hunt_gen(st), habitat(st)
    if k <= 0:
        left = fmt_tok(ENCOUNTER_EVERY - t % ENCOUNTER_EVERY)
        return [L('다음 탐색', 'next explore'), L(f'{left} 남음', f'in {left}')]
    return [L(f'{hb[1]} 탐색', hb[2]) if hb[3] else L('탐색하기', 'Explore'),
            next((x for x in ((L(f'{g}세대 {k}회', f'Gen {g} · {k}'), f'{g}· {k}') if g else (L(f'{k}회 남음', f'{k} left'),)) if memo_w(x) <= 11), str(k))]


# 서식지(2026-11-10 사용자 — 레전드 아르세우스의 지역·낚시에서) — 탐색할 곳을 고르면 그 타입 포켓몬만 나온다. 메인 화면 h 로 바꾼다.
# 열여덟 타입이 모두 어딘가에 들어가게 나눴다. 타입 자료(BATTLE)가 아직 없으면 거르지 않는다.
HABITATS = (('all', '모두', 'All', ()),
            ('grass', '풀숲', 'Grass', (_battle.GRASS, _battle.BUG, _battle.NORMAL, _battle.POISON, _battle.FAIRY)),
            ('water', '물가', 'Water', (_battle.WATER, _battle.ICE)),
            ('cave', '동굴', 'Cave', (_battle.ROCK, _battle.GROUND, _battle.STEEL, _battle.FIGHTING, _battle.FIRE, _battle.DRAGON)),
            ('sky', '하늘', 'Sky', (_battle.FLYING, _battle.PSYCHIC, _battle.GHOST, _battle.DARK, _battle.ELECTRIC)))
TYPES = {}  # 번호 → 타입 번호들 — 포켓몬 화면이 배틀 자료를 읽으면 채운다


def habitat(st):
    """지금 고른 서식지 (키, 한국어, 영어, 타입들)."""
    return next((hb for hb in HABITATS if hb[0] == st.get('habitat')), HABITATS[0])


def in_habitat(st, n):
    """n 이 지금 서식지에 나오나 — '모두'거나 타입을 모르면 늘 나온다(리전폼은 그 모습의 타입)."""
    tys = habitat(st)[3]
    t = TYPES.get(n) or TYPES.get(sp(n))
    return not tys or not t or bool(set(t) & set(tys))


# 증표(소드·실드) — 야생이 MARK_RATE 로 하나 달고 나와 이름 앞에 칭호가 붙는다(가방 상세에 그림). 날씨·시간대 증표는 뺐다
# (시간에 따른 출현은 하지 않기로, 2026-11-05). 우두머리는 늘 우두머리 증표. 칭호는 우리말로 새로 지었다.
MARK_RATE = 0.02
MARKS = {'absent-minded': ('멍한', 'the Absent-Minded'), 'angry': ('화난', 'the Angry'), 'calmness': ('차분한', 'the Calm'),
         'charismatic': ('카리스마 있는', 'the Charismatic'), 'crafty': ('꾀 많은', 'the Crafty'), 'excited': ('신난', 'the Excited'),
         'ferocious': ('사나운', 'the Ferocious'), 'flustered': ('허둥대는', 'the Flustered'), 'humble': ('겸손한', 'the Humble'),
         'intellectual': ('똑똑한', 'the Clever'), 'intense': ('열정적인', 'the Intense'), 'jittery': ('안절부절못하는', 'the Jittery'),
         'joyful': ('즐거운', 'the Joyful'), 'kindly': ('상냥한', 'the Kind'), 'peeved': ('토라진', 'the Peeved'),
         'prideful': ('거만한', 'the Proud'), 'pumped-up': ('의욕 넘치는', 'the Pumped'), 'rowdy': ('시끌벅적한', 'the Rowdy'),
         'scowling': ('찌푸린', 'the Scowling'), 'slump': ('슬럼프에 빠진', 'the Slumping'), 'smiley': ('싱글벙글한', 'the Smiley'),
         'teary': ('눈물 많은', 'the Teary'), 'thorny': ('까칠한', 'the Prickly'), 'unsure': ('망설이는', 'the Unsure'),
         'upbeat': ('쾌활한', 'the Upbeat'), 'vigor': ('기운찬', 'the Vigorous'), 'zero-energy': ('기운 없는', 'the Drained'),
         'zoned-out': ('넋 나간', 'the Zoned-Out'), 'uncommon': ('붙임성 좋은', 'the Sociable'), 'rare': ('은둔하던', 'the Recluse'),
         'alpha': ('우두머리였던', 'the Former Alpha')}
MARK_WEIGHT = {'uncommon': 6, 'rare': 1, 'alpha': 0}  # 나머지 성격 증표는 1씩 — 붙임성은 흔하게, 은둔은 드물게


def roll_mark(rng=random):
    """야생이 달고 나올 증표 — MARK_RATE 로 하나, 아니면 None."""
    if rng.random() >= MARK_RATE:
        return None
    keys = list(MARKS)
    return rng.choices(keys, weights=[MARK_WEIGHT.get(k, 1) for k in keys])[0]


def titled(mark, nm):
    """증표 칭호를 붙인 이름 — '사나운 피카츄' · 'Pikachu the Ferocious'."""
    return L(f'{MARKS[mark][0]} {nm}', f'{nm} {MARKS[mark][1]}') if mark in MARKS else nm


def mark_name(mark):
    return L(f'{MARKS[mark][0]} 증표', mark.replace('-', ' ').title() + ' Mark')


# 리본(포켓몬 HOME 처럼 포켓몬마다) — 키 → (PokeAPI 그림, 한국어, 영어). 같은 리본은 한 번만.
CHAMP_RIBBON = {3: 'hoenn-champion-ribbon', 4: 'sinnoh-champion-ribbon', 6: 'kalos-champion-ribbon', 7: 'alola-champion-ribbon',
                8: 'galar-champion-ribbon', 9: 'paldea-champion-ribbon'}  # 그 밖의 세대는 champion-ribbon
RIBBONS = {**{f'champ{g}': (CHAMP_RIBBON.get(g, 'champion-ribbon'), f'{g}세대 챔피언 리본', f'Gen {g} Champion Ribbon') for g in range(1, 10)},
           'tower21': ('battle-tree-great-ribbon', '배틀 타워 21연승 리본', 'Tower 21-Win Ribbon'),
           'tower49': ('battle-tree-master-ribbon', '배틀 타워 49연승 리본', 'Tower 49-Win Ribbon'),
           'raid': ('legend-ribbon', '레이드 리본', 'Raid Ribbon'),
           'partner': ('best-friends-ribbon', '단짝 리본', 'Best Friends Ribbon'),
           'effort': ('effort-ribbon', '노력 리본', 'Effort Ribbon'),
           'rebirth': ('souvenir-ribbon', '환생 리본', 'Rebirth Ribbon')}
def ribbon_how():
    return L('사천왕·챔피언을 이긴 팀원 · 배틀 타워 21·49연승 · 레이드를 이긴 팀원 · 친밀도 5단계 · 개체값 여섯을 모두 15로',
             'beat a league · Tower 21/49 wins · win a raid · friendship 5 · all six IVs at 15')


def give_ribbon(st, idxs, key):
    """가방 번호들에 리본 key — 이미 있는 포켓몬은 건너뛴다. 새로 받은 수(받았으면 동료가 알린다)."""
    got = [i for i in dict.fromkeys(idxs) if 0 <= i < len(st['box']) and key not in st['box'][i].get('ribbons', [])]
    for i in got:
        st['box'][i].setdefault('ribbons', []).append(key)
    if got:
        tell(st, 'ribbon', f'{key}|{mon_name(st["box"][got[0]])}|{len(got)}')
    return len(got)


def mon_name(m):
    """가방 포켓몬의 이름 — 지어 준 이름(닉네임)이 있으면 그것."""
    return m.get('nick') or name(m['id'])


NICK_MAX = 12  # 닉네임 최대 글자 수

# 환생(2026-11-11 사용자 설계) — 도감 · 1~9세대 사천왕 · 배틀 타워 REBIRTH_TOWER 연승 …(rebirth_goals)을 모두 채우면 [환생]:
# 고른 1마리(동행)와 지난 동행들만 데리고 처음부터 — 동행은 환생마다 하나씩 쌓이고 박사·정리·합체 재료로도 안 빠진다(2026-12-15 사용자). 남는 것은 탐색 기회 · 일한 보상(연속) · 누적 기록 · 회차 기록뿐(훈장·체육관·타워도 리셋).
# 혜택은 매 환생 모두: 동행(세대 제한 없이 출전, 환생 리본) · 이로치 ×2^환생수(기본 확률이 1/8 에 닿으면 멈춤) · 우두머리 ×2 ·
# 출발 보급(마스터볼 1 · 하이퍼볼 5).
# 2026-12-14 사용자 — 진화로만 얻는 종(새 회차마다 414번, 동료 경험치로 약 81일) 때문에 도감은 세대마다 · 특수 모습은 전체 REBIRTH_PCT %,
# 대신 진화와 무관한 조건을 더했다(회차마다 다시 센다): 연구 ★ · 훈장 · 리본 종류(동행 것은 빼고) · 레이드 포획 · 개체값 만점.
REBIRTH_TOWER, REBIRTH_SHINY_CAP, REBIRTH_ALPHA = 100, 5, 2
REBIRTH_PCT, REBIRTH_RESEARCH, REBIRTH_BADGES, REBIRTH_RIBBONS, REBIRTH_RAIDS, REBIRTH_PERFECT = 90, 200, 46, 10, 10, 30  # 훈장 46 = 100% 훈장(세대 완성 9 · 리전폼 완성) 빼고 전부
REBIRTH_SUPPLY = (('master', 1), ('hyper', 5))
KEEP_ON_REBIRTH = ('used', 'extra', 'rewarded', 'reward_since', 'super_earned', 'weekly', 'habitat', 'forms_boxed', 'news', 'life', 'runs', 'acq2', 'daily',
                   'potion', 'potion_base', 'potion_full')  # acq2: 획득 재설계 이전은 한 번만 · 물약 병은 탐색 기회처럼 이어진다(2026-12-14 사용자)


def run_stat(st, today=None):
    """이번 회차 기록 {'start', 'caught', 'wins', 'explores'} — 없던 저장은 남은 기록으로 어림해 시작한다."""
    r = st.get('run')
    if r is None:
        r = st['run'] = {'start': st.get('reward_since') or today or datetime.now().astimezone().strftime('%Y-%m-%d'),
                         'caught': len(st['caught']) + len(st.get('forms', [])),
                         'wins': len(st.get('gym', {})) + len(st.get('league', {})), 'explores': st['used']}
    return r


def legends_caught(st):
    return sum(1 for n in st['caught'] if n in DEX and DEX[n][5])


def best_streak(st):
    """일한 보상의 가장 긴 연속(streak 와 같은 규칙) — 환생해도 기록(rewarded)이 남아 회차를 넘어 센다."""
    return max((streak(st, d) for d in st.get('rewarded', [])), default=0)


def rebirth_goals(st):
    """환생 조건 [(이름, 지금, 목표)] — 도감(세대마다 REBIRTH_PCT % — 지금 값은 세대마다 목표까지만 더해, 모든 세대가 차야 목표에 닿는다) ·
    특수 모습(리전폼 잡기 + 메가·거다이맥스·합체 … 만들기, 전체 REBIRTH_PCT %) · 사천왕(1~GENS 세대) · 배틀 타워 최고 연승 ·
    연구 ★ · 훈장 · 리본 종류 · 레이드 포획 · 개체값 만점."""
    rg = rebirth_gens(st)
    fneed = math.ceil((len(FORMS) + len(SPECIALS)) * REBIRTH_PCT / 100)
    fhave = len(set(st.get('forms', [])) & set(FORMS)) + len(set(st.get('specials', [])) & set(SPECIALS))
    return [(L('도감', 'Pokédex'), sum(min(a, b) for _, a, b in rg), sum(b for *_, b in rg)),
            (L('특수 모습', 'Forms'), min(fhave, fneed), fneed),
            (L('사천왕', 'Leagues'), sum(1 for g in range(1, GENS + 1) if str(g) in st.get('league', {})), GENS),
            (L('배틀 타워', 'Tower'), min(tower_state(st)['best'], REBIRTH_TOWER), REBIRTH_TOWER),
            (L('연구 ★', 'Research ★'), min(len(st.get('researched', [])), REBIRTH_RESEARCH), REBIRTH_RESEARCH),
            (L('훈장', 'Medals'), min(sum(1 for b in st.get('badges', {}) if rebirth_medal(b)), REBIRTH_BADGES), REBIRTH_BADGES),
            (L('리본 종류', 'Ribbon kinds'), min(len({r for m in st['box'] if not m.get('companion') for r in m.get('ribbons', [])}), REBIRTH_RIBBONS), REBIRTH_RIBBONS),
            (L('레이드 포획', 'Raid catches'), min(st.get('raids', 0), REBIRTH_RAIDS), REBIRTH_RAIDS),
            (L('개체값 만점', 'Perfect IVs'), min(sum(1 for m in st['box'] if m.get('iv') == [15] * 6 and not m.get('companion')), REBIRTH_PERFECT), REBIRTH_PERFECT)]


def rebirth_gens(st):
    """세대마다 (세대, 잡은 종, 환생 목표 — 그 세대 종의 REBIRTH_PCT %)."""
    caught = set(st['caught']) & set(DEX)
    return [(g, sum(1 for n in caught if gen(n) == g), gen_target(g)) for g in range(1, GENS + 1)]


def rebirth_medal(b):
    """환생 훈장 수에 드는 훈장 — 100% 훈장(세대 완성 gen1~9 · 리전폼 완성)은 빼고(2026-12-14 사용자)."""
    return not re.fullmatch(r'gen\d', b) and b != 'form_all'


def can_rebirth(st):
    """환생 조건을 다 채웠거나, 1회용 표시(rebirth_pass — 2026-12-14 사용자가 규칙을 바꾸며 한 번 열어 둠)가 있으면.
    표시는 KEEP_ON_REBIRTH 에 없어 환생하면 사라진다."""
    return bool(DEX) and (bool(st.get('rebirth_pass')) or all(a >= b for _, a, b in rebirth_goals(st)))


def rebirth(st, i, t, today=None):
    """가방 i 번째(새 동행)와 지난 동행들만 데리고 처음부터 — 성공하면 True. 누적·회차 기록에 이번 회차를 더하고, 혜택을 준다."""
    if not can_rebirth(st) or not 0 <= i < len(st['box']):
        return False
    today = today or datetime.now().astimezone().strftime('%Y-%m-%d')
    m = dict(st['box'][i])
    m['companion'] = True
    box = [m] + [dict(o) for j, o in enumerate(st['box']) if o.get('companion') and j != i]  # 지난 동행도 모두 — 환생마다 쌓인다(2026-12-15 사용자)
    r, life = run_stat(st, today), dict(st.get('life', {}))
    for k, v in (('caught', r['caught']), ('wins', r['wins']), ('explores', r['explores']),
                 ('shiny', len(st['shiny'])), ('legend', legends_caught(st))):
        life[k] = life.get(k, 0) + v
    runs = st.get('runs', []) + [{'start': r['start'], 'end': today}]
    keep = {k: st[k] for k in KEEP_ON_REBIRTH if k in st}
    n = st.get('rebirth', 0) + 1
    st.clear()
    st.update(new_state())
    st.update(keep)
    st.update(life=life, runs=runs, rebirth=n, run={'start': today, 'caught': 0, 'wins': 0, 'explores': 0}, box=box,
              team=list(range(min(len(box), _battle.TEAM_MAX))))
    for key, k in REBIRTH_SUPPLY:
        st[key] += k
    for c in box:  # 동행은 도감에 '잡음'으로(리전폼은 리전폼 목록에)
        if c['id'] in FORMS:
            _mark(st, 'forms_seen', c['id'])
            _mark(st, 'forms', c['id'])
        elif c['id'] in DEX:
            _mark(st, 'seen', c['id'])
            _mark(st, 'caught', c['id'])
            if c.get('shiny'):
                _mark(st, 'shiny', c['id'])
    set_partner(st, t, 0)
    give_ribbon(st, [0], 'rebirth')
    tell(st, 'rebirth', f'{n}|{mon_name(m)}')
    return True


def old_pool(st):
    """이전 세대(열린 세대보다 아래 전부)와 지금 세대에서 계열을 다 잡은 야생 종 — 잡은 종도 나온다(같은 모습이 가방에 있으면 볼로 바뀐다), 전설·환상 포함.
    모든 세대를 다 채웠으면 전 세대에서. 그 세대 종의 리전폼(FORMS 번호)도 함께 — 진화형 폼도 야생에서 바로."""
    cur = wild_pool(st)
    top = opened_gen(st) if cur else GENS + 1
    done = [n for n in DEX if gen(n) == top and wild_ok(n) and n not in cur]  # 지금 세대에서 계열을 다 잡은 종도 — 안 그러면
    # 그 세대를 다 채울 때까지 다시 못 만났다(이로치도 못 노림, 2026-11-09 사용자)
    return [n for n in DEX if gen(n) < top and wild_ok(n)] + done + [p for p, (sp, _) in FORMS.items() if gen(sp) < top]


ROMAN = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX']


def shiny_rate(st, n, base=SHINY_RATE):
    """그 세대의 빛나는 부적이 있으면 이로치 2배 — 세대를 완성하면 그 세대 부적을 받는다."""
    return base * 2 ** min(st.get('rebirth', 0), REBIRTH_SHINY_CAP) * (2 if gen(n) in st.get('charms', []) else 1)


def gen_done(st, g):
    return sum(1 for n in st['caught'] if gen(n) == g) >= GEN_SIZE[g]


def _final_evolved(st):
    """가방에서 진화를 거쳐 최종 모습이 된 포켓몬 수."""
    return sum(1 for m in st['box'] if not evo_next(m['id']) and depth(m['id']) > 0)


# 볼 훈장(2026-12-14 사용자 — 잡은 마릿수 · 일한 날 · 하이퍼볼 교환 훈장을 바꿈) 번호 → (기록, 칸, 목표):
# 이번 회차에 던진 볼(throw) · 바꾼 볼(exchange — 'bp' 는 쓴 BP) · 박사에게 보낸 마릿수('sent', 칸 없음)
BALL_GOALS = {'catch_ball': ('thrown', 'balls', 200), 'catch_super': ('thrown', 'super', 100), 'catch_hyper': ('thrown', 'hyper', 20),
              'catch_master': ('thrown', 'master', 10), 'trade_poke': ('sent', None, 200), 'trade_super': ('swaps', 'balls', 100),
              'trade_hyper': ('swaps', 'super', 50), 'trade_master': ('swaps', 'hyper', 10), 'trade_bp': ('swaps', 'bp', 500)}


def ball_goal(st, b):
    """볼 훈장의 진행 (지금, 목표)."""
    rec, k, n = BALL_GOALS[b]
    return (st.get(rec, 0) if k is None else st.get(rec, {}).get(k, 0)), n


# 훈장 (번호, 한국어, 영어, 조건) — 업적. 체육관에서 이겨 받는 것은 '배지'(st['gym'])로 따로다
BADGES = [(b, ko, en, (lambda b: lambda st: ball_goal(st, b)[0] >= BALL_GOALS[b][2])(b)) for b, ko, en in (
    ('catch_ball', '몬스터볼 200회 사용', '200 Poké Balls thrown'), ('catch_super', '슈퍼볼 100회 사용', '100 Great Balls thrown'),
    ('catch_hyper', '하이퍼볼 20회 사용', '20 Ultra Balls thrown'), ('catch_master', '마스터볼 10회 사용', '10 Master Balls thrown'))] + \
    [(f'gen{g}', f'{g}세대 완성', f'Gen {g} done', (lambda g: lambda st: g in GEN_SIZE and gen_done(st, g))(g)) for g in range(1, 10)] + [
    ('shiny1', '첫 이로치', 'First shiny', lambda st: len(st['shiny']) >= 1),
    ('shiny5', '이로치 5', '5 shinies', lambda st: len(st['shiny']) >= 5),
    ('legend', '첫 전설', 'First legendary', lambda st: any(DEX[n][5] == 1 for n in st['caught'])),
    ('myth', '첫 환상', 'First mythical', lambda st: any(DEX[n][5] == 2 for n in st['caught'])),
    ('evo1', '첫 진화', 'First evolution', lambda st: st['evolved'] >= 1),
    ('final10', '최종 진화 10', '10 fully evolved', lambda st: _final_evolved(st) >= 10)] + \
    [(b, ko, en, (lambda b: lambda st: ball_goal(st, b)[0] >= BALL_GOALS[b][2])(b)) for b, ko, en in (
        ('trade_poke', '포켓몬→몬스터볼 200회', '200 Pokémon to Poké Balls'), ('trade_super', '몬스터볼→슈퍼볼 100회', '100 Great Ball swaps'),
        ('trade_hyper', '슈퍼볼→하이퍼볼 50회', '50 Ultra Ball swaps'), ('trade_master', '하이퍼볼→마스터볼 10회', '10 Master Ball swaps'),
        ('trade_bp', 'BP 교환 500', '500 BP spent on balls'))] + \
    [(f'conquer{g}', f'{g}세대 지방 정복', f'Gen {g} gyms cleared',
      (lambda g: lambda st: all(f'gym:{g}-{i}' in st.get('gym', {}) for i in range(8)))(g)) for g in range(1, 10)] + \
    [(f'champ{g}', f'{g}세대 챔피언', f'Gen {g} champion', (lambda g: lambda st: str(g) in st.get('league', {}))(g))
     for g in range(1, 10)] + [
    ('form1', '첫 리전폼', 'First regional form', lambda st: len(st.get('forms', [])) >= 1),
    ('form_all', '리전폼 완성', 'All regional forms', lambda st: bool(FORMS) and len(st.get('forms', [])) >= len(FORMS)),
    ('fuse1', '첫 합체', 'First fusion', lambda st: st.get('fusions', 0) >= 1),
    ('research1', '첫 연구 완료', 'First research', lambda st: len(st.get('researched', [])) >= 1),
    ('research10', '연구 10', '10 researched', lambda st: len(st.get('researched', [])) >= 10),
    ('research50', '연구 50', '50 researched', lambda st: len(st.get('researched', [])) >= 50),
    ('alpha1', '첫 우두머리', 'First alpha', lambda st: any(m.get('alpha') for m in st['box'])),
    ('raid1', '첫 레이드 포획', 'First raid catch', lambda st: st.get('raids', 0) >= 1),
    ('mega1', '첫 메가진화', 'First Mega Evolution', lambda st: any(SPECIALS.get(p, (0, ''))[1] == 'mega' for p in st.get('specials', []))),
    ('gmax1', '첫 거다이맥스', 'First Gigantamax', lambda st: any(SPECIALS.get(p, (0, ''))[1] == 'gmax' for p in st.get('specials', [])))] + \
    [(f'tower{k}', f'타워 {k}연승', f'Tower {k} wins', (lambda k: lambda st: st.get('tower', {}).get('best', 0) >= k)(k)) for k in (7, 21, 49, 100)]


def badge_name(bid):
    """훈장 이름, 또는 체육관 배지('gym:세대-관') 이름."""
    if bid.startswith('gym:'):
        g, i = map(int, bid[4:].split('-'))
        return L(f'{g}세대 {i + 1}관 배지', f'Gen {g} gym {i + 1} badge')
    return next((L(ko, en) for b, ko, en, _ in BADGES if b == bid), bid)  # 지운 훈장(옛 소식에 남은 번호)은 번호 그대로


def check_badges(st, today=None):
    """새로 이룬 훈장을 날짜와 함께 적고, 세대를 완성했으면 그 세대 부적을, 지방을 정복했으면 알을 준다. 새 훈장 번호들."""
    today = today or datetime.now().astimezone().strftime('%Y-%m-%d')
    if st.get('super_earned') is None:  # 세기 시작 전 받은 슈퍼볼은 받은 날 수로
        st['super_earned'] = len(st['rewarded'])
    new = [b for b, _, _, ok in BADGES if b not in st['badges'] and ok(st)]
    for b in new:
        st['badges'][b] = today
        tell(st, 'badge', b)
        if b.startswith('gen') and int(b[3:]) not in st['charms']:
            st['charms'].append(int(b[3:]))
            tell(st, 'charm', b[3:])
        if b.startswith('champ'):  # 사천왕·챔피언을 처음 이기면 마스터볼 — 세대의 마지막 콘텐츠 둘이 마스터볼 하나씩
            st['master'] += 1
        if b.startswith('conquer'):  # 지방 정복 — 마스터볼 1개와 알(가방엔 제한이 없어 늘 받는다 · 관마다는 이상한사탕 1개 — fight)
            st['master'] += 1
            give_egg(st)
    return new


def boxed(st, shiny=None):
    """가방에 있는 종 — 출현 확률은 이로치·기본 모습을 가리지 않고(이로치 뮤만 있어도 뮤를 가진 것 — 2026-12-21 사용자), True·False 를 주면
    그쪽만(진화 갈래 고르기)."""
    return {m['id'] for m in st['box'] if shiny is None or bool(m.get('shiny')) == shiny}


def wild_odds(st):
    """이번 탐색의 후보와 가중치 — base_odds 에, 야생을 다 잡은 세대면 잡기 연구가 남은 그 세대 전설·환상을 더한다. 한 번 잡으면 후보에서 빠져
    3번 잡기 연구를 섞기 탐색(5번 중 1번)으로만 채워야 했다(2026-12-23 사용자). 몫은 섞기와 같은 최소치 — 한 종 5%, 합쳐 25%."""
    odds = base_odds(st)
    g = gen(odds[0][0]) if odds else 0
    if not g or wild_left(st, g):  # 아직 못 잡은 야생이 있으면 그것부터 — 전설은 차례가 되면 나온다
        return odds
    legs = sorted(catch_wanted(st, [n for n in DEX if gen(n) == g and wild_ok(n) and in_habitat(st, n)]) - {n for n, _ in odds})
    share = min(OLD_LEGEND_MIN, OLD_LEGEND_MIN_EACH * len(legs))
    return odds + [(n, sum(w for _, w in odds) * share / (1 - share) / len(legs)) for n in legs]


def base_odds(st):
    """이번 탐색의 후보와 가중치 [(번호, 가중치)] — 가방에 없는 앞쪽 WINDOW 마리는 1, 그 사이에 낀 가방 속 종은
    BOXED_WEIGHT. 가방 속 종은 진화형을 동료 진화로만 얻으니 나와 봐야 볼로 바뀔 뿐인데, 그대로 두면 맨 앞 칸을
    막아 같은 포켓몬만 나왔다(진화 전 스타팅 3종이 4칸 중 3칸). 아예 빼지는 않고 드물게만 나오게 한다."""
    pool, inbag = [n for n in wild_pool(st) if in_habitat(st, n)], boxed(st)
    fresh = [n for n in pool if n not in inbag and not evo_wild(n)][:WINDOW]
    bag = lambda n: BOXED_WEIGHT if n in inbag else 1  # noqa: E731 — 가방에 없는 종이 10배
    if pool and not fresh and all(n in st['caught'] for n in pool):  # 진화형만 비었고 진화시킬 포켓몬은 이미 가방에 — 그 몇 종만 거듭 나올 까닭이 없다.
        g = gen(pool[0])  # 그 세대 야생 전체에서 고르게(2026-12-22 사용자 — 2세대 96/100 에서 넷이 20%씩, 리아코 20마리). 다 채운 전설은 섞기 쪽(old_pool)에
        return [(n, bag(n)) for n in DEX if gen(n) == g and wild_ok(n) and in_habitat(st, n) and (n in pool or not is_legend(n))]
    if not fresh:  # 남은 게 전부 가방 속 종·이전 세대 진화형이면 그것들 전부에서(진화형도 막히지 않게 보통 몫) — 앞 WINDOW 마리만 쓰니
        return [(n, bag(n)) for n in pool]  # 3세대 41종이 다 가방에 있을 때 스타팅 3종·포챠나만 돌아가며 나왔다(2026-11-09)
    front = pool[:pool.index(fresh[-1]) + 1]
    return [(n, (EVO_WILD_WEIGHT if evo_wild(n) else 1) * bag(n)) for n in front]


def evo_wild(n):
    """이전 세대 종에서 진화하는 종(이브이 → 에브이·블래키, 골뱃 → 크로뱃) — 원작은 진화로만 얻지만, 진화로만 묶으면
    세대마다 십수 마리를 동료로 하나씩 키워야 해서 풀숲에도 EVO_WILD_WEIGHT 로 드물게 나온다(2026-10-28 정함)."""
    pre = DEX[n][3]
    return bool(pre) and gen(pre) < gen(n)


STAT_KO, STAT_EN = ('체', '공', '방', '특공', '특방', '스'), ('HP', 'Atk', 'Def', 'SpA', 'SpD', 'Spe')  # 개체값 순서 = _battle.calc 능력치 순서


def roll_iv(rng=random, floor=0, n=6):
    """개체값 [HP, 공, 방, 특공, 특방, 스피드] 0~15 — 배틀 능력치에 더해진다(_battle.calc). 2026-11-06 공·방·체 셋에서 여섯으로."""
    return [floor + int(rng.random() * (16 - floor)) for _ in range(n)]


def iv_of(m):
    return tuple(m.get('iv', (0,) * 6))


def iv_pct(m):
    return round(sum(iv_of(m)) / 90 * 100)


def iv_text(m, full=True):
    """full: '체13 공15 방14 특공8 특방3 스10 (70%)', 아니면 '개체값 70%'(목록 — 2026-11-06 사용자). 모두 15 면 ★."""
    pct = iv_pct(m)
    head = ' '.join(L(f'{k}{v}', f'{e}{v}') for k, e, v in zip(STAT_KO, STAT_EN, iv_of(m))) + f' ({pct}%)' if full else \
        L(f'개체값 {pct}%', f'IV {pct}%')
    return head + (' ★' if pct == 100 else '')


def name(n):
    """종 이름 — 리전폼 번호면 '알로라 라타타'처럼(한국어 폼 이름은 PokeAPI 에 일부만 있어 지방 이름을 붙여 만든다)."""
    if n in FUSIONS:
        return L(FUSIONS[n][2], FUSIONS[n][3])
    if n in ALT_FORMS:
        return L(ALT_FORMS[n][2], ALT_FORMS[n][3])
    if n in SPECIALS:  # '메가리자몽 X' · '거다이맥스 우라오스(연격의 태세)' · '원시 가이오가' · '울트라네크로즈마'
        s, kind, _, letter, extra = SPECIALS[n]
        ex = SPECIAL_EXTRA.get(extra, (extra, extra)) if extra else None
        if kind == 'ultra':
            return L('울트라네크로즈마', 'Ultra Necrozma')
        ko = f'{SPECIAL_KIND[kind][0]}{DEX[s][1]}' if kind == 'mega' else f'{SPECIAL_KIND[kind][0]} {DEX[s][1]}'
        return L(ko + (f' {letter.upper()}' if letter else '') + (f'({ex[0]})' if ex else ''),
                 f'{SPECIAL_KIND[kind][1]} {DEX[s][6]}' + (f' {letter.upper()}' if letter else '') + (f' ({ex[1]})' if ex else ''))
    if n in FORMS:
        sp, ident = FORMS[n]
        part = ident.split('-')
        r, b = REGION[part[0]], BREED.get(part[1]) if len(part) > 1 else None
        return L(f'{r[0]} {DEX[sp][1]}' + (f'({b[0]})' if b else ''), f'{r[1]} {DEX[sp][6]}' + (f' ({b[1]})' if b else ''))
    return L(DEX[n][1], DEX[n][6])


def catch_rate(n):
    if DEX[n][5]:
        return 0.2 if DEX[n][5] == 1 else 0.15
    return 0.35 + 0.35 * DEX[n][4] / 255  # 원작 포획률이 높을수록 잘 잡힌다 — 35~70%(2026-10-21 최대 90→70%, 마스터볼을 넣으며)


def total_tokens(root=ROOT):
    t = 0
    for f in glob.glob(f'{root}/usage/*.json'):
        try:
            with open(f, encoding='utf-8') as fh:
                t += int(json.load(fh).get('gained') or 0)
        except (OSError, ValueError, TypeError):
            pass
    return t


def new_state():
    return {'used': 0, 'box': [], 'partner': None, 'potion': 0, 'potion_base': 0, 'seen': [], 'caught': [], 'wild': None, 'balls': 0,
            'super': 0, 'hyper': 0, 'master': 0, 'shiny': [], 'rewarded': [], 'reward_since': None, 'news': [],
            'badges': {}, 'charms': [], 'evolved': 0, 'thrown': {}, 'swaps': {}, 'super_earned': None, 'eggs': [], 'showcase': [],
            'gym': {}, 'team': [], 'league': {}, 'weekly': None, 'candy': 0, 'forms': [], 'forms_seen': [],
            'research': {}, 'researched': [], 'raid': None, 'items': {}, 'specials': []}  # forms_boxed 는 load 가 처음 옮길 때 적는다


def load(root=ROOT):
    try:
        with open(f'{root}/pokemon.json', encoding='utf-8') as f:
            raw = json.load(f)
            st = {**new_state(), **raw, **({} if 'thrown' in raw else {'thrown': dict(TRADE_UNLOCK.values())})}  # 던진 볼 기록 전(2026-12-14) 저장은 교환이 열린 채로
    except FileNotFoundError:
        return new_state()
    except (OSError, ValueError) as e:  # 깨졌거나 잠깐 못 읽음 — 빈 상태로 덮어쓰면 진행이 다 사라진다(2026-10-30)
        if isinstance(e, ValueError) and not os.path.exists(f'{root}/pokemon.json.bad'):
            shutil.copy(f'{root}/pokemon.json', f'{root}/pokemon.json.bad')
        return {**new_state(), '_broken': True}  # save() 가 이 상태는 쓰지 않는다 — 파일이 다시 읽히면 그대로 이어진다
    ids = {b for b, *_ in BADGES}  # 지운 훈장(2026-12-14 사용자)은 옛 저장에서 뺀다 — 훈장 수·장식 그림이 깨지지 않게(체육관 배지는 그대로)
    st['badges'] = {b: d for b, d in st['badges'].items() if b in ids}
    st['showcase'] = [b for b in st['showcase'] if (b in ids or b.startswith('gym:')) and not b.startswith('gen')]  # 도감 훈장은 첫 줄 자동(2026-12-14 사용자)
    if not st.get('forms_boxed'):  # 리전폼이 가방에 들어가기 전(2026-10-28)에 잡은 것 — 한 번만 가방에 넣는다(개체값은 아래에서)
        inbag = {m['id'] for m in st['box']}
        st['box'] += [{'id': p} for p in st.get('forms', []) if p in FORMS and p not in inbag]
        st['forms_boxed'] = True
    if 'potion' not in raw:  # 물약 병 전(2026-12-14 사용자) 저장 — 쌓아 둔 진화 경험치(가방에 남긴 몫 + 동료 몫)로 병을 채워 시작한다.
        # 동료 몫의 (t - base) 는 potion_base = base 로 그대로 이어져 t 없이도 한 번만 센다 — 옛 'xp'·'base' 는 남겨 두고 읽지 않는다
        st['potion'], st['potion_base'] = min(POTION_MAX, sum(m.get('xp', 0) for m in st['box'])), st.get('base', 0)
    for b in FUSE_ITEMS:  # 합체 도구를 연구 상으로 바꾸기 전(2026-11-05)에 이미 연구를 끝냈으면 — 한 번 챙겨 준다
        if b in st.get('researched', []) and not st.get('items', {}).get(f'fuse:{b}'):
            st.setdefault('items', {})[f'fuse:{b}'] = 1
    if not st['research']:  # 연구를 넣기 전(2026-10-30)에 잡은 것 — 가방 마릿수를 잡은 횟수로(상은 주지 않는다)
        for m in st['box']:
            if m['id'] in DEX:
                r = st['research'].setdefault(str(m['id']), {})
                r['c'] = r.get('c', 0) + 1
    LEVEL_CAP[0] = level_cap(st)
    for n in st['caught']:  # 얻은 종은 잡기 최소 1 — 진화로 얻어도 0이던 옛 저장(2026-11-09 전). 기준이 바뀌어
        if n in DEX:  # 과제를 다 채운 종(2026-12-12 앞 세대 진화형 등)은 여기서 바로 연구 완료
            r = st['research'].setdefault(str(n), {})
            r['c'] = max(1, r.get('c', 0))
            research_award(st, n)
    if not st.get('acq2'):  # 2026-11-12 획득 재설계 — 한 번만(도구가 소모되니 불러올 때마다 주면 무한히 채워진다)
        items, _ = st.setdefault('items', {}), st.setdefault('specials', [])
        for b in FUSE_ITEMS:  # 써도 남던 합체 도구 → 합체 모습마다 하나
            if items.pop(f'fuse:{b}', 0):
                for f, (base, *_) in FUSIONS.items():
                    if base == b:
                        give_item(st, f'stone:{f}')
        for m in st['box']:  # 이미 만든 합체 모습도 도감 항목으로
            if m['id'] in FUSIONS:
                _mark(st, 'specials', m['id'])
        for n in st.get('researched', []):  # 연구 완료로 새로 받게 된 것 — 모습별 다이수프·구슬, 아직 없는 모습 바꾸기 도구
            if n in DEX and not st.get('rebirth'):  # 연구 아이템은 0회차만
                give_stones(st, n, ('gmax', 'primal'))
                for p, (s, kind, *_) in SPECIALS.items():
                    if s == n and kind == 'alt' and not items.get(f'stone:{p}'):
                        give_item(st, f'stone:{p}')
        st['acq2'] = True
    for i, m in enumerate(st['box']):  # 개체값을 넣기 전(2026-10-28)에 잡은 것 — 저장될 때까지 같은 값이 나오게 자리·종으로 고정
        floor = max(IV_FLOOR if DEX[sp(m['id'])][5] else 0, ALPHA_IV if m.get('alpha') else 0)
        if 'iv' not in m:
            m['iv'] = roll_iv(random.Random(f'{i}:{m["id"]}'), floor)
        elif len(m['iv']) == 3:  # 2026-11-06 [공, 방, 체] → [HP, 공, 방] + 새로 뽑은 특공·특방·스피드
            a, d, h = m['iv']
            m['iv'] = [h, a, d] + roll_iv(random.Random(f'iv6:{i}:{m["id"]}'), floor, 3)
    return st


def save(st, root=ROOT):
    if st.get('_broken'):
        return
    os.makedirs(root, exist_ok=True)
    p = f'{root}/pokemon.json'
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(p + '.tmp', p)


def tickets(st, t):
    return t // ENCOUNTER_EVERY + st.get('extra', 0) - st['used']


def genwait_news(st):
    """챔피언은 이겼는데 야생 종이 남았거나 도감이 목표에 모자라 닫힌 세대 — 막고 있는 세대(열린 가장 높은 세대)만 소식으로 한 번
    (2026-11-09 · 2026-12-14 규칙). 새로 알렸으면 True — 부르는 쪽이 저장한다(load 에서 알리면 저장 전까지 불러올 때마다 또 알렸다)."""
    told, g = st.setdefault('genwait', []), opened_gen(st)
    if g >= GENS or str(g) not in st.get('league', {}) or g in told:
        return False
    told.append(g)
    tell(st, 'genwait', f'{g}|{len(wild_left(st, g))}|{gen_short(st, g)}')
    return True


def potion(st, t):
    """물약 병에 지금 든 양 — 마지막으로 쓴 때(potion_base)의 양 + 그 뒤 쌓인 토큰, POTION_MAX 까지(넘친 토큰은 안 쌓인다)."""
    return min(POTION_MAX, st['potion'] + max(0, t - st['potion_base']))


def potion_full(st, t):
    """병이 가득 차면 한 번 알린다 — 그 뒤 토큰은 버려지니(2026-12-14 사용자). 쓰면(use_potion) 다시 알릴 수 있다. 새로 알렸으면 True."""
    if st.get('potion_full') or potion(st, t) < POTION_MAX:
        return False
    st['potion_full'] = True
    tell(st, 'potion')
    return True


def dupe_balls(n):
    """박사에게 보낼 때 받는 볼 — 흔할수록 적고 전설·환상은 5개. 리전폼은 원래 종 기준."""
    n = sp(n)
    if DEX[n][5]:
        return 5
    cap = DEX[n][4]
    return 1 if cap >= 190 else 2 if cap >= 90 else 3 if cap >= 45 else 4


def opened_evolutions(st, n):
    """지금 열린 세대 안의 다음 모습들(가방 상태와 무관)."""
    g = opened_gen(st)
    return [c for c in evo_next(n) if gen(c) <= g]


def evolutions(st, n, shiny=False):
    """진화할 수 있는 다음 모습들 — 열린 세대 안에서. 갈래가 여럿이면 도감에 아직 없는 모습 먼저(물약 목록이 '→ 미등록' 으로 보여 주는 그것,
    2026-12-14 사용자), 없으면 가방에 아직 없는 모습, 다 있으면 전부. 같은 모습이 여럿이어도 된다(2026-10-28 중복 포획부터)."""
    opts, inbag = opened_evolutions(st, n), boxed(st, bool(shiny))  # 이로치는 이로치끼리
    new = [] if shiny else [c for c in opts if c not in inbag and c not in st['caught'] and c not in st.get('forms', [])]
    return new or [c for c in opts if c not in inbag] or opts


def new_evos(st, n, top, have):
    """n 의 다음 모습 중 열린 세대(top) 안에서 도감(have = 잡은 종 + 리전폼)에 없는 것 — 물약·사탕 목록의 맨 위 묶음과 '→ 이름'."""
    return [c for c in evo_next(n) if gen(c) <= top and c not in have]


def need_xp(n):
    """물약으로 진화할 때 드는 양(STAGE_XP). 진화형이 없으면 None."""
    return STAGE_XP[min(depth(n), 1)] if evo_next(n) else None


def _mark(st, key, n):
    if n not in st[key]:
        st[key].append(n)


def explore(st, t, rng=random):
    if st['wild'] or tickets(st, t) <= 0:
        return None
    hg = hunt_gen(st)  # 세대를 골랐으면 그 세대에서만
    odds, old = ([], hunt_pool(st, hg)) if hg else (wild_odds(st), [n for n in old_pool(st) if in_habitat(st, n)])
    if not odds and not old:
        return None
    st['used'] += 1
    run_stat(st)['explores'] += 1
    bump(st, 'explore')
    if old and (not odds or rng.random() < OLD_GEN_RATE):
        n = old_pick(old, rng, boxed(st), catch_wanted(st, old))
    else:
        n = rng.choices([n for n, _ in odds], weights=[w for _, w in odds])[0]
    shiny = rng.random() < shiny_rate(st, n)  # 리전폼도 이로치·우두머리(2026-11-06 사용자 — 전엔 따로 모으던 시절 규칙으로 없었다)
    alpha = not DEX[sp(n)][5] and rng.random() < ALPHA_RATE * (REBIRTH_ALPHA if st.get('rebirth') else 1)
    mark = 'alpha' if alpha else roll_mark(rng)
    cb = {'cherish': CHERISH_BALLS} if DEX[sp(n)][5] else {}  # 전설·환상은 프레셔스볼(2026-12-15 사용자)
    if n in FORMS:  # 리전폼 — 다른 종처럼 이미 있어도 만나서 잡는다(개체값·박사)
        ill = illusion(st) if FORMS[n][0] in ZORUA else None  # 히스이 조로아·조로아크도 환영으로
        if not ill:
            _mark(st, 'forms_seen', n)
        st['wild'] = {'id': FORMS[n][0], 'form': n, 'balls': BALLS, **cb, **({'shiny': True} if shiny else {}),
                      **({'alpha': True, 'tries': 0} if alpha else {}), **({'disguise': ill} if ill else {}), **({'mark': mark} if mark else {})}
        return ill or n, 0
    # 메타몽은 다른 포켓몬으로 변신해, 조로아·조로아크는 내 포켓몬의 환영으로 나온다 — 잡아야 정체가 드러난다
    disguise = rng.choice(disguises(st)) if n == DITTO else illusion(st) if n in ZORUA else None
    if not (n in ZORUA and disguise):  # 환영은 내 포켓몬 모습이라 새로 본 것이 없다
        _mark(st, 'seen', disguise or n)
    st['wild'] = {'id': n, 'balls': BALLS, **cb, **({'shiny': True} if shiny else {}), **({'alpha': True, 'tries': 0} if alpha else {}),
                  **({'disguise': disguise} if disguise else {}), **({'mark': mark} if mark else {})}
    if disguise:
        return disguise, 0
    return n, 0


def set_partner(st, t, i):
    st['partner'] = i  # 진화 경험치는 물약 병으로 옮겨 동료와 상관없다(2026-12-14 사용자)


FRIEND_LV = (10, 25, 45, 70, 100)  # 친밀도 1~5단계의 누적 점수 — 5단계면 단짝 리본, 능력치엔 상관없다(2026-12-14 사용자)
FRIEND_WIN, FRIEND_LOSE, FRIEND_TEAM, FRIEND_WORK, FRIEND_HATCH = 2, 1, 3, 5, 2  # 동료가 받는 점수 — 야생 승·패 · 이긴 팀 · 일한 보상 · 부화(2026-12-14 사용자)
# 야생 배틀 레벨 하한(2026-12-14 사용자 — 늘 Lv15 라 너무 쉬웠다): 36 + 2×(열린 세대 − 1), 종족값 합 WILD_STRONG_BST 이상은 −WILD_STRONG_CUT
# (울트라비스트·패러독스 — 전설이 아닌데 세다). 실측(세대마다 수천 판): 그 세대 상한까지 키운 최종형 동료가 일반 야생에 98.7~99.9% 이긴다.
WILD_LV_BASE, WILD_LV_STEP, WILD_STRONG_BST, WILD_STRONG_CUT = 36, 2, 570, 10


def friend_lv(m):
    """가방 포켓몬의 친밀도 단계 0~5 — 점수(m['friend'])는 포켓몬마다라 동료를 바꿔도 남는다(2026-12-14 사용자)."""
    return sum(m.get('friend', 0) >= k for k in FRIEND_LV)


def hearts(m):
    """친밀도 단계 — 찬 만큼 ♥, 빈 칸은 점. ♡ 는 작은 글씨에서 ♥ 와 구분이 안 됐다(2026-12-22 사용자)."""
    return '♥' * friend_lv(m) + '·' * (len(FRIEND_LV) - friend_lv(m))


def put_hearts(scr, y, x, text, m, attr=0):
    """하트가 든 글 — 찬 하트는 빨갛게, 빈 점은 흐리게 덧그린다. 잘려서 하트가 다 안 보이면 글만."""
    end, at = put(scr, y, x, text, attr), text.rfind(hearts(m))
    if at >= 0:
        x += memo_w(text[:at])
        for ch in hearts(m):
            x = put(scr, y, x, ch, curses.color_pair(3) | curses.A_BOLD if ch == '♥' else curses.A_DIM)  # 줄 색(금색)과 섞으면 색 번호가 어긋난다
    return end


def with_hearts(text, m, room):
    """동료 고르기 줄 끝에 친밀도 하트 — 다 들어갈 때만, 아니면 줄 그대로(이름을 자르지 않게, 2026-12-15)."""
    t = text + ' ' + hearts(m)
    return t if memo_w(t) <= room else text


def friend_text(m):
    """메인 동료 둘째 줄 — '친밀도 ♥···· 다음 12/25', 5단계면 '단짝'. 하트는 전체 단계, 숫자는 다음 하트까지라 '다음' 을 붙인다(2026-12-21 시안 A)."""
    f, lv = m.get('friend', 0), friend_lv(m)
    return L('친밀도 ', 'Friendship ') + hearts(m) + ' ' + (L(f'다음 {f}/{FRIEND_LV[lv]}', f'next {f}/{FRIEND_LV[lv]}') if lv < len(FRIEND_LV) else L('단짝', 'best friends'))


def bag_label(st, t):
    """오른쪽 [가방] 버튼 두 줄 — 물약 병이 찬 비율(2026-12-14 사용자: 동료 이름 아래 게이지가 동료의 진화 게이지처럼 보였다)과
    그 양으로 되는 진화 수(가장 싼 진화로 — 2% 만 보면 빈 병 같지만 진화는 되던 것, 2026-12-21 시안 A)."""
    pt = potion(st, t)
    return L('가방', 'bag') + (' 🧪' + (L('가득', 'full') if pt >= POTION_MAX else f'{int(pt * 100 / POTION_MAX)}%')) + \
        '\n' + L(f'진화 {pt // STAGE_XP[0]}번', f'evolve ×{pt // STAGE_XP[0]}')


def befriend(st, k):
    """지금 동료의 친밀도 +k — 5단계가 되면 단짝 리본 한 번(소식은 give_ribbon, 2026-12-14 사용자). 동료가 없으면 0."""
    i = st['partner']
    if i is None:
        return 0
    m = st['box'][i]
    m['friend'] = m.get('friend', 0) + k
    if friend_lv(m) >= len(FRIEND_LV):
        give_ribbon(st, [i], 'partner')
    return k


def wild_fight(st, rng=random):
    """야생과 동료의 일대일 자동 배틀(2026-12-14 사용자) — 야생은 막 잡은 그 종의 레벨(진화 단계 · 경험치 0)·개체값, 우두머리는 ALPHA_BOOST.
    이기면 볼을 던질 수 있고(포획 확률은 그대로) 지면 야생은 도망친다(본 것은 남는다). (이겼나, 친밀도, 배틀 기록 — 화면이 한 줄씩) ·
    동료가 없거나 배틀 자료가 없거나 레이드 보스면 None — 배틀 없이 예전처럼 잡는다(막히지 않게)."""
    w, i = st['wild'], st['partner']
    if not BATTLE_DATA:
        d = _battle.load()
        if d:
            BATTLE_DATA.append(d)
    d = BATTLE_DATA[0] if BATTLE_DATA else None
    if not w or w.get('raid') or i is None or not d:
        return None
    m, n = st['box'][i], w.get('form') or w['id']
    if any(x not in d['stats'] or x not in d['types'] for x in (m['id'], n)):
        return None
    floor = max(IV_FLOOR if DEX[w['id']][5] else 0, ALPHA_IV if w.get('alpha') else 0)
    foe = (n, wild_level(st, n, d, box_level(m)), roll_iv(rng, floor)) + alpha_x(w)
    won, ev = _battle.battle(d, fighters(st, [(i, m['id'], box_level(m))]), [foe], rng)
    if w.get('disguise'):  # 메타몽·조로아의 변신 — 배틀 화면에도 변신한 모습으로(잡아야 정체가 드러난다)
        ev = [disguised(e, n, w['disguise']) for e in ev]
    if not won:
        st['wild'] = None
    return won, befriend(st, FRIEND_WIN if won else FRIEND_LOSE), ev


def wild_result(pn, wn, won, k, w):
    """야생 배틀 결과 한 줄 — 메인 화면 💬 줄(tw, 62칸 패널이면 44칸)에 ♥+k 까지 한 줄로(2026-12-15 — 전엔 접혀 ♥ 가 잘렸다).
    ♥+k 를 맨 앞에 두고, 넘치면 이름을 자른다 — 동료 이름이 먼저 줄고 야생 이름이 남는 칸을 쓴다."""
    width = max(10, (w - SIDE_W if w >= 56 else w) - 1) - memo_w('💬 ')  # 메인 화면의 tw 와 같은 식
    t = L('♥+{k} {p} 승리! 이제 잡을 수 있다', '♥+{k} {p} won! Now you can catch it') if won else \
        L('♥+{k} {p} 패배… 야생 {w} 도망', '♥+{k} {p} lost… wild {w} fled')
    room = width - memo_w(t.format(k=k, p='', w=''))
    p = fit(pn, room - (0 if won else min(memo_w(wn), room // 2)))
    return t.format(k=k, p=p, w=fit(wn, room - memo_w(p)))


def wild_level(st, n, d, mine):
    """야생 배틀 레벨 — 막 잡은 그 종의 레벨(box_level), 일반 종은 세대 하한까지 올린다(전설·환상은 그대로).
    올린 몫은 동료 레벨 mine 을 넘지 않는다 — 친밀도를 올리려 둔 약한 동료도 예전처럼 이길 수 있게(2026-12-14 사용자).
    이전 세대 풀에서 나온 종도 지금 세대 하한(같은 풀숲에서 레벨이 들쭉날쭉하지 않게)."""
    lv = box_level({'id': n})
    if DEX[sp(n)][5]:
        return lv
    floor = WILD_LV_BASE + WILD_LV_STEP * (opened_gen(st) - 1) - (WILD_STRONG_CUT if sum(d['stats'][n]) >= WILD_STRONG_BST else 0)
    return max(lv, min(floor, mine))


def disguised(e, real, show):
    """배틀 기록 한 줄에서 상대 쪽 종 번호 real 을 show 로 — send·faint 는 상대 자신, hit 는 상대가 칠 때 공격종·맞을 때 맞은종."""
    e = list(e)
    if e[0] in ('send', 'faint') and e[1] == 'foe' and e[2] == real:
        e[2] = show
    elif e[0] == 'hit':
        j = 2 if e[1] == 'foe' else 3
        e[j] = show if e[j] == real else e[j]
    return tuple(e)


def catch_chance(st, kind):
    """지금 야생에 kind 볼을 던졌을 때 잡힐 확률(0~1) — throw 와 같은 식. 레이드볼은 하이퍼볼과 같은 2배, 마스터볼은 1,
    우두머리는 절반, 전설·환상에 몬스터볼·슈퍼볼은 0(던질 수 없다), 프레셔스볼은 CHERISH_RATE 고정."""
    w = st['wild']
    if w.get('raid'):
        return min(1.0, catch_rate(w['id']) * BALL_BONUS['hyper'])
    if kind == 'cherish':
        return CHERISH_RATE.get(DEX[w['id']][5], 0.0)
    if kind == 'master':
        return 1.0
    if DEX[w['id']][5] and kind not in ('hyper', 'master'):
        return 0.0
    return min(1.0, catch_rate(w['id']) * BALL_BONUS[kind] * (0.5 if w.get('alpha') else 1))


def throw(st, t, rng=random, kind='ball'):
    """볼 하나(kind: ball · super · hyper · master · cherish). 'caught' / 'missed' / 'fled' · 볼이 없으면 None ·
    전설·환상에 하이퍼볼·마스터볼·프레셔스볼이 아니면 'needhyper'(볼을 쓰지 않는다 — 가방에서 바꿔 와 다시 던지게).
    프레셔스볼은 만날 때 받은 w['cherish'] 에서 — 전설·환상에만(2026-12-15 사용자)."""
    w = st['wild']
    if w and w.get('raid'):  # 레이드 보스 — 레이드볼(만날 때 받은 RAID_BALLS 개)만, 하이퍼볼과 같은 2배
        if kind != 'ball':
            return 'raidonly'
        if w['balls'] <= 0:
            return None
        w['balls'] -= 1
        if rng.random() < catch_chance(st, 'ball'):
            raid_done(st)
            st['raids'] = st.get('raids', 0) + 1
            return _caught(st, t, w, rng)
        if w['balls'] <= 0:
            raid_done(st)
            st['wild'] = None
            return 'fled'
        return 'missed'
    if not w or (w['balls'] + st['balls'] if kind == 'ball' else (w.get('cherish', 0) if DEX[w['id']][5] else 0) if kind == 'cherish' else st[kind]) <= 0:
        return None
    if DEX[w['id']][5] and kind not in ('hyper', 'master', 'cherish'):
        return 'needhyper'
    if kind == 'cherish':
        w['cherish'] -= 1
    elif kind != 'ball':
        st[kind] -= 1
    elif w['balls'] > 0:  # 만날 때 받은 볼부터, 다 쓰면 보유 볼
        w['balls'] -= 1
    else:
        st['balls'] -= 1
    kk, th = 'balls' if kind == 'ball' else kind, st.setdefault('thrown', {})  # 교환 칸을 여는 기록(TRADE_UNLOCK) — 만날 때 받은 볼도 던진 몬스터볼
    if kind != 'cherish':  # 프레셔스볼은 어느 볼 기록(훈장·교환 칸)에도 안 센다(2026-12-15 사용자)
        th[kk] = th.get(kk, 0) + 1
    if kind == 'master' or rng.random() < catch_chance(st, kind):
        return _caught(st, t, w, rng)
    if w.get('alpha'):  # 우두머리는 ALPHA_TRIES 번 안에 못 잡으면 도망
        w['tries'] = w.get('tries', 0) + 1
        if w['tries'] >= ALPHA_TRIES:
            st['wild'] = None
            return 'fled'
    usable = w.get('cherish', 0) + st['hyper'] + st['master'] if DEX[w['id']][5] else w['balls'] + st['balls'] + st['super'] + st['hyper'] + st['master']
    if usable <= 0:  # 전설·환상엔 프레셔스볼·하이퍼볼·마스터볼만 셈 — 몬스터볼이 남아도 던질 수 없다
        st['wild'] = None
        return 'fled'
    return 'missed'


DITTO = 132
ZORUA = (570, 571)  # 조로아·조로아크 — 환영(illusion)


def illusion(st):
    """조로아·조로아크의 환영 — 원작처럼 팀의 마지막 포켓몬, 팀이 없으면 동료 모습(가방 번호 그대로 — 리전폼·메가도). 없으면 None."""
    i = st['team'][-1] if st.get('team') else st['partner']
    return None if i is None else st['box'][i]['id']


def disguises(st):
    """메타몽이 변신할 모습 — 열린 세대에서 야생으로 나오는 일반 포켓몬(전설·환상·메타몽 빼고)."""
    g = opened_gen(st)
    return [c for c in DEX if c != DITTO and not DEX[c][5] and wild_ok(c) and gen(c) <= g]


def shown(w):
    """야생이 화면에 보이는 번호 — 변신한 메타몽·조로아크 환영이면 그 모습, 리전폼이면 폼 번호."""
    return w.get('disguise') or w.get('form') or w['id']


def _caught(st, t, w, rng):
    """잡았다 — 가방에 넣고(개체값 바닥: 전설·환상 IV_FLOOR · 우두머리 ALPHA_IV) 도감·연구·보상. 'caught'."""
    floor = max(IV_FLOOR if DEX[w['id']][5] else 0, ALPHA_IV if w.get('alpha') else 0)
    g0 = opened_gen(st)
    # 리전폼은 폼 번호로 가방에 — 도감 숫자(caught) 대신 리전폼 목록(forms)에 적는다
    st['box'].append({'id': w.get('form') or w['id'], 'iv': roll_iv(rng, floor),
                      **({'shiny': True} if w.get('shiny') else {}), **({'alpha': True} if w.get('alpha') else {}),
                      **({'mark': w['mark']} if w.get('mark') else {})})
    run_stat(st)['caught'] += 1
    research_bump(st, w['id'], 'c')  # 리전폼도 원래 종(w['id']) 연구에
    if w.get('form'):
        _mark(st, 'forms_seen', w['form'])  # 환영이던 히스이 조로아크는 잡을 때 처음 본다
        _mark(st, 'forms', w['form'])
    else:
        _mark(st, 'seen', w['id'])  # 변신한 메타몽은 잡을 때 처음 '봄'이 된다
        _mark(st, 'caught', w['id'])
        if w.get('shiny'):
            _mark(st, 'shiny', w['id'])
    if st['partner'] is None:
        set_partner(st, t, len(st['box']) - 1)
    st['wild'] = None
    st['balls'] += 1  # 포획 보상 — 중복이 안 나오니 볼은 여기서 쌓인다
    if rng.random() < EGG_CATCH:
        give_egg(st)  # 종류는 모듈 random 으로 — 시험의 가짜 rng 는 random() 뿐이다
    bump(st, 'catch')
    if opened_gen(st) > g0:  # 챔피언을 이긴 세대의 마지막 야생 종이나 도감 90% 째 — 다음 세대가 열린다
        tell(st, 'opengen', str(opened_gen(st)))
    return 'caught'


def trade_lock(st, k):
    """TRADES[k] 가 잠겼으면 (던질 볼, 필요, 지금 던진 수), 열렸으면 None — TRADE_UNLOCK."""
    need = TRADE_UNLOCK.get(TRADES[k][1])
    have = need and st.get('thrown', {}).get(need[0], 0)
    return (need[0], need[1], have) if need and have < need[1] else None


def exchange(st, k):
    """TRADES[k] 한 번 — 낼 볼 cost 개 → 받을 볼 1개. 바꿨으면 True(잠겼거나 모자라면 False). 교환 훈장이 낸 것마다 센다(swaps — BP 는 쓴 BP)."""
    src, dst, cost = TRADES[k]
    if trade_lock(st, k) or st.get(src, 0) < cost:
        return False
    st[src] -= cost
    st[dst] += 1
    sw = st.setdefault('swaps', {})
    sw[src] = sw.get(src, 0) + (cost if src == 'bp' else 1)
    return True


def form_rows(st):
    """[교환] 포인트 교환 목록 — 포인트가 있는 모습들(번호 순)."""
    return sorted(int(p) for p, v in st.get('rpts', {}).items() if v > 0 and int(p) in SPECIALS)


def form_exchange(st, p):
    """모습 포인트 FORM_PRICE → 그 모습 아이템 1개. 모습 포인트를 먼저 쓰고 모자라면 타워 BP 로 채운다(2026-11-12 사용자). 바꿨으면 True."""
    have, bp = st.get('rpts', {}).get(str(p), 0), st.get('bp', 0)
    if have + bp < FORM_PRICE:
        return False
    use = min(have, FORM_PRICE)
    st['rpts'][str(p)] = have - use
    st['bp'] = bp - (FORM_PRICE - use)
    give_item(st, f'stone:{p}')
    return True


def _day(at):
    return datetime.fromisoformat(at.replace('Z', '+00:00')).astimezone().strftime('%Y-%m-%d')


SHIPS = f'{ROOT}/ships'  # 모드가 성공한 git push · gh pr create/merge · 배포 스크립트를 한 건 한 파일(<ms>_<세션>.json)로 남긴다


def shipped(folder=feed.JOBS, ships=None):
    """날짜 → 내보낸 일을 한 세션들 — 실제로 성공한 push·PR·배포 명령(ships, pane-tools 모드가 적음)과, 완료 요약에
    push·PR 병합·배포 낱말이 든 세션(요약만 남는 배포 스크립트 등 — dev 에 올렸다). ships 는 진짜 jobs 를 볼 때만 기본 폴더
    (시험이 가짜 jobs 로 부를 때 진짜 기록이 섞이지 않게)."""
    out = {}
    for at, nm, state, detail in feed.feed(folder, limit=None):
        if state == 'done' and SHIP.search(detail):
            out.setdefault(_day(at), set()).add(nm)
    for f in glob.glob(f'{SHIPS if ships is None and folder == feed.JOBS else ships}/*.json') if ships or folder == feed.JOBS else ():
        ms, _, sid = os.path.basename(f)[:-5].partition('_')
        if ms.isdigit():  # shortcut: 파일은 지우지 않고 쌓인다(하루 몇 개) — 많아지면 오래된 것을 지운다
            out.setdefault(datetime.fromtimestamp(int(ms) / 1000).astimezone().strftime('%Y-%m-%d'), set()).add(sid)
    return out


def tell(st, kind, arg='', now=None):
    """동료가 말할 소식을 적어 둔다(보상·배지·알 — 세션 기록에 안 남는 것). 최근 10개만."""
    st['news'] = (st.get('news', []) + [{'at': now or datetime.now().timestamp(), 'kind': kind, 'arg': arg}])[-10:]


def _ts(at):
    return datetime.fromisoformat(at.replace('Z', '+00:00')).timestamp()


def speech(st, t, now=None, folder=feed.JOBS, awake=None):
    """허브 말풍선 (글, 경고인가) — 가장 급한 것 하나. 동료가 없으면 None.
    우선순위: needs 방치 > needs > 진화 가능 > 최근 소식(보상) > 최근 completed > 풀숲.
    awake: 깨어 있는 세션 이름들(허브가 넘긴다) — 없으면 STALE 보다 오래된 needs 는 무시."""
    if st['partner'] is None:
        return None
    now = now or datetime.now().timestamp()
    pn = mon_name(st['box'][st['partner']])
    events = feed.feed(folder, limit=None)
    since = {}
    for at, nm, state, _ in events:  # 최근 것부터 — 세션마다 가장 최근 blocked 시각
        if state == 'blocked' and nm not in since:
            since[nm] = _ts(at)
    waiting = sorted((since[nm], nm) for nm, g in feed.jobs(folder) if g == 'blocked' and nm in since
                     and (nm in awake if awake is not None else now - since[nm] < STALE))
    if waiting:
        at, nm = waiting[0]
        more = L(f' 외 {len(waiting) - 1}개', f' +{len(waiting) - 1}') if len(waiting) > 1 else ''
        if now - at >= NEEDS_NAG:
            return L(f'{pn}(이)가 {nm}{more} 세션을 콕콕 찌른다! ({int((now - at) // 60)}분째 대기)',
                     f'{pn} pokes {nm}{more}! (waiting {int((now - at) // 60)} min)'), True
        return L(f'{pn}(이)가 {nm}{more} 세션을 쳐다본다…', f'{pn} looks at {nm}{more}…'), False
    for n in reversed(st.get('news', [])):
        if now - n['at'] >= NEWS_SHOW:
            continue
        if n['kind'] == 'rebirth':  # arg: '환생 수|동행 이름'
            k, who = n['arg'].split('|', 1)
            return L(f'★{k} 환생! {who}(이)랑 함께 1세대부터 다시!', f'Rebirth ★{k}! Back to Gen 1 with {who}!'), False
        if n['kind'] == 'ribbon':  # arg: '리본|받은 포켓몬 이름|몇 마리'
            key, who, k = n['arg'].split('|')
            rb = RIBBONS.get(key, ('', key, key))
            return (L(f'{who}(이)가 {rb[1]}을 받았다!', f'{who} got the {rb[2]}!') if k == '1' else
                    L(f'팀 {k}마리가 {rb[1]}을 받았다!', f'{k} team members got the {rb[2]}!')), False
        if n['kind'] == 'super':
            return L(f'{pn}(이)가 슈퍼볼을 물어 왔다!', f'{pn} brought you a Great Ball!'), False
        if n['kind'] == 'charm':
            return L(f'빛나는 부적 {ROMAN[int(n["arg"])]}을 얻었다! ({n["arg"]}세대 이로치 2배)',
                     f'Got Shiny Charm {ROMAN[int(n["arg"])]}! (Gen {n["arg"]} shinies x2)'), False
        if n['kind'] == 'hatch':  # arg: '번호[*]' — 2026-12-07 전 소식의 '|덤 볼' 은 읽지 않는다(덤 볼을 없앴다)
            mon = n['arg'].split('|')[0]
            hn, sh = int(mon.rstrip('*')), mon.endswith('*')
            return L(f'알이 부화했다! {"✨" if sh else ""}{name(hn)}(이)가 태어났다!',
                     f'An egg hatched! {"✨" if sh else ""}{name(hn)} was born!'), False
        if n['kind'] == 'genwait':  # 챔피언은 이겼는데 그 세대 야생 종이 남았거나 도감이 목표(90%)에 모자란다
            g, k, s = (n['arg'].split('|') + ['0'])[:3]  # arg: '세대|남은 야생 종|모자란 종' — 2026-12-14 전 소식은 '세대|야생 종'
            ko = '고 '.join(([f'야생 포켓몬 {k}종(전설·환상 포함)을 마저 잡'] if k != '0' else []) + ([f'도감을 {s}종 더 채우'] if s != '0' else []))
            en = ' and '.join(([f'catch the last {k} wild species (legendaries included)'] if k != '0' else []) + ([f'catch {s} more species (90%)'] if s != '0' else []))
            return L(f'{g}세대 {ko}{"면" if s != "0" else "으면"} {int(g) + 1}세대가 열린다!', f'Gen {g}: {en} to open Gen {int(g) + 1}!'), False
        if n['kind'] == 'potion':  # 병이 가득 찼다(potion_full)
            return L('물약 병이 가득 찼다! 진화에 쓰지 않으면 토큰이 넘친다.', 'The potion bottle is full! Use it, or new tokens spill over.'), False
        if n['kind'] == 'opengen':
            return L(f'{n["arg"]}세대가 열렸다! 풀숲에서 새 포켓몬이 나온다.', f'Gen {n["arg"]} is open! New Pokémon in the tall grass.'), False
        if n['kind'] == 'streak':
            return L(f'{n["arg"]}일 연속! 탐색 기회 +{STREAK_BONUS}!', f'{n["arg"]}-day streak! +{STREAK_BONUS} explores!'), False
        if n['kind'] == 'work':
            k = int(n['arg'] or WORK_EXPLORES)
            return (L(f'주말 부스트! {pn}(이)가 신나서 탐색 기회 +{k}!', f'Weekend boost! {pn} is excited: +{k} explores!') if k > WORK_EXPLORES else
                    L(f'오늘도 일했다! {pn}(이)가 신나서 탐색 기회 +{k}!', f'Shipped today! {pn} is excited: +{k} explore!')), False
        if n['kind'] == 'daily':
            return L(f'일일 과제 달성! {pn}(이)가 신나서 탐색 기회 +{DAILY_PRIZE} · 슈퍼볼 +{DAILY_SUPER}!', f'Daily challenge done! {pn} is excited: +{DAILY_PRIZE} explore · +{DAILY_SUPER} Great Ball!'), False
        if n['kind'] == 'weekly':
            ko = '·'.join(ball_name(b, c)[0] for b, c in WEEKLY_PRIZE)
            en = ', '.join(ball_name(b, c)[1] for b, c in WEEKLY_PRIZE)
            return L(f'주간 과제 달성! {pn}(이)가 {ko}를 받아 왔다!', f'Weekly challenge done! {pn} brought {en}!'), False
        if n['kind'] == 'research':
            pz = ball_name(*RESEARCH_PRIZE)
            return L(f'{name(int(n["arg"]))} 연구 완료! {pn}(이)가 {pz[0]}를 받아 왔다!', f'{name(int(n["arg"]))} research done! {pn} brought {pz[1]}!'), False
        if n['kind'] == 'item':
            names = '·'.join(item_name(k) for k in n['arg'].split(','))
            return L(f'{pn}(이)가 {names}(을)를 찾아 왔다!', f'{pn} found {names}!'), False
        if n['kind'] == 'raid':
            return L(f'레이드 승리! 레이드볼 {RAID_BALLS}개로 {name(int(n["arg"]))}(을)를 잡자!',
                     f'Raid won! Catch {name(int(n["arg"]))} with {RAID_BALLS} Raid Balls!'), False
        if n['kind'] == 'egg':  # arg: 알 종류 km(2026-12-07 전 소식은 빈칸)
            km = n['arg']
            return L(f'{pn}(이)가 {km + "km " if km else ""}알을 안고 왔다!', f'{pn} brought {f"a {km} km" if km else "an"} egg!'), False
        if n['kind'] == 'badge' and n['arg'].startswith('conquer'):
            return L(f'{n["arg"][7:]}세대 지방 정복! {pn}(이)가 마스터볼과 알을 받아 왔다!',
                     f'Gen {n["arg"][7:]} gyms cleared! {pn} brought a Master Ball and an egg!'), False
        if n['kind'] == 'badge':
            return L(f'{pn}(이)가 새 훈장 [{badge_name(n["arg"])}]을 보고 좋아한다!',
                     f'{pn} admires the new medal [{badge_name(n["arg"])}]!'), False
        if n['kind'] == 'league':
            return L(f'{n["arg"]}세대 챔피언이 됐다! {pn}(이)가 마스터볼을 받아 왔다!', f'Gen {n["arg"]} champion! {pn} brought a Master Ball!'), False
        if n['kind'] == 'gym':
            return L(f'{pn}(이)가 [{badge_name(n["arg"])}]를 자랑한다! (이상한사탕 +1)',
                     f'{pn} shows off the [{badge_name(n["arg"])}]! (Rare Candy +1)'), False
    if any(t - e['base'] >= 0.9 * e['need'] for e in st.get('eggs', [])):
        return L('알이 흔들린다! 곧 태어날 것 같다.', 'The egg is wobbling! It will hatch soon.'), False
    for at, nm, state, detail in events:
        if now - _ts(at) >= DONE_SHOW:
            break
        if state == 'done':
            return (L(f'{pn}(이)가 박수를 친다! ({nm} 내보냄)', f'{pn} claps! ({nm} shipped)') if SHIP.search(detail) else
                    L(f'{pn}(이)가 기뻐서 뛰어오른다! ({nm} 끝)', f'{pn} jumps for joy! ({nm} done)')), False
    if st['wild'] or tickets(st, t) > 0:
        return L('풀숲이 흔들린다…', 'The tall grass rustles…'), False
    return None


def egg_steps(n):
    """그 종의 부화 걸음(hatch_counter) — 데이터에 없으면 20, 종을 안 고른 12km 알(None)은 MYSTERY_STEPS."""
    if n is None:
        return MYSTERY_STEPS
    return DEX[n][8] if len(DEX[n]) > 8 else 20


def give_egg(st, kind='wild', rng=random):
    """알 하나를 가방에(st['egg_bag'] — 개수 제한 없음, 2026-12-07 사용자). 종류(km)는 EGG_TIER_W[kind] 가중치로. 준 km."""
    km = rng.choices(_pokedata.EGG_KM, weights=EGG_TIER_W[kind])[0]
    bag = st.setdefault('egg_bag', {})
    bag[str(km)] = bag.get(str(km), 0) + 1
    tell(st, 'egg', str(km))
    return km


def egg_choices(st, km, query=''):
    """km 알로 품을 수 있는 종 — 도감에서 본 종 중 1단계·전설/환상 아님·열린 세대이고 그 종의 알 종류가 km 인 것만
    (낮은 종류는 못 고른다, 2026-12-07 사용자). 안 잡은 종 먼저, 번호순. query 는 이름 또는 번호(F 찾기)."""
    if km == MYSTERY_KM:  # 고르지 않는다 — 품으면 부화할 때 전설·환상이 정해진다
        return [None]
    top, got, q = opened_gen(st), set(st['caught']), query.lower()
    return sorted((n for n in set(st['seen']) if n in DEX and gen(n) <= top and not DEX[n][3] and not DEX[n][5]
                   and km_of(egg_steps(n)) == km and (q in name(n).lower() or q in str(n))), key=lambda n: (n in got, n))


def incubate(st, km, n, t=None):
    """가방의 km 알 하나를 n 으로 품는다 — 됐으면 None, 아니면 못 품는 까닭."""
    if len(st.setdefault('eggs', [])) >= EGG_MAX:
        return L(f'부화 칸이 다 찼다 ({EGG_MAX}/{EGG_MAX})', f'All {EGG_MAX} incubators are busy')
    if st.get('egg_bag', {}).get(str(km), 0) < 1:
        return L(f'{km}km 알이 없다', f'No {km} km egg in the bag')
    if n not in egg_choices(st, km):
        return L(f'{km}km 알로는 품을 수 없는 포켓몬이다', f"Can't incubate that from a {km} km egg")
    st['egg_bag'][str(km)] -= 1
    st['eggs'].append({'id': n, 'base': total_tokens() if t is None else t, 'need': egg_steps(n) * EGG_STEP, 'km': km})
    return None


def hatch(st, t, rng=random):
    """다 자란 알을 부화한다 — 품을 때 고른 종이 태어난다. 이로치와 개체값(최소 IV_FLOOR)은 이때 정한다. [(번호, 이로치)]."""
    out, ready = [], [e for e in st.get('eggs', []) if t - e['base'] >= e['need']]
    g0 = opened_gen(st) if ready else GENS
    for e in ready:
        st['eggs'].remove(e)
        km = egg_km(e)
        n = e['id'] or rng.choice([d for d in DEX if DEX[d][5]])  # 12km 알 — 모든 세대 전설·환상 중 무작위
        shiny = rng.random() < shiny_rate(st, n, EGG_SHINY)
        st['box'].append({'id': n, 'iv': roll_iv(rng, IV_FLOOR), **({'shiny': True} if shiny else {})})
        research_bump(st, n, 'c')
        for key in ('seen', 'caught') + (('shiny',) if shiny else ()):
            _mark(st, key, n)
        befriend(st, FRIEND_HATCH)  # 부화할 때 동료였던 포켓몬 친밀도(2026-12-14 사용자) — 막 태어나 동료가 된 것은 아님
        if st['partner'] is None:
            set_partner(st, t, len(st['box']) - 1)
        tell(st, 'hatch', f'{n}{"*" if shiny else ""}')  # 덤 볼은 없앴다(2026-12-07 사용자)
        bump(st, 'hatch')
        out.append((n, shiny))
    if ready and opened_gen(st) > g0:  # 부화로 도감 90% 를 채워 다음 세대가 열렸다(2026-12-14 사용자)
        tell(st, 'opengen', str(opened_gen(st)))
    return out


def ball_name(kind, k):
    """('balls'|'super'|'hyper'|'master'|'candy'|'extra'|'bp', 개수) → (한국어, 영어) — '몬스터볼 2개'."""
    ko, en = {'balls': ('몬스터볼', 'Poké Ball'), 'super': ('슈퍼볼', 'Great Ball'), 'hyper': ('하이퍼볼', 'Ultra Ball'),
              'master': ('마스터볼', 'Master Ball'), 'candy': ('이상한사탕', 'Rare Cand'), 'extra': ('', ''), 'bp': ('', '')}[kind]
    if kind == 'candy':
        return f'{ko} {k}개', f'{k} {en}{"ies" if int(k) > 1 else "y"}'
    if kind == 'bp':
        return f'{k} BP', f'{k} BP'
    if kind == 'extra':
        return f'탐색 +{k}', f'+{k} explore{"s" if int(k) > 1 else ""}'
    return f'{ko} {k}개', f'{k} {en}{"s" if int(k) > 1 else ""}'


def km_of(steps):
    """부화 걸음 → 알 종류(포켓몬고처럼 거리): ~10 → 2km · 15~20 → 5km · 25 → 7km · 30~40 → 10km · 50~ → 12km."""
    return 2 if steps <= 10 else 5 if steps <= 20 else 7 if steps <= 25 else 10 if steps <= 40 else 12


def egg_km(e):
    """품은 알의 종류 — 품을 때 적은 km, 옛 알(2026-12-07 전, km 없음)은 부화 걸음(need / EGG_STEP)으로."""
    return e.get('km') or km_of(e['need'] // EGG_STEP)


def egg_lines(st, t):
    """알마다 한 줄 [(품은 종 이름 또는 '???', 진행 0~1, km, 남은 토큰)] — 부화가 빠른 순. 알은 저마다 받은 때(base)부터 자란다
    ('알 2개 · 다음 부화까지'로 묶어 보이면 새 알이 옛 알을 리셋한 것처럼 보였다, 2026-11-04)."""
    out = []
    for e in sorted(st.get('eggs', []), key=lambda e: e['need'] - (t - e['base'])):
        who = name(e['id']) if 'km' in e and e['id'] else '???'  # 직접 고른 알만 이름을 — 옛 알은 부화할 때까지 모른다
        out.append((who, min(1.0, (t - e['base']) / e['need']), egg_km(e), max(0, e['need'] - (t - e['base']))))
    return out


def reward(st, folder=feed.JOBS, today=None):
    """일한 보상 — 기능을 켠 날부터, 조건을 채운 날마다 탐색 +WORK_EXPLORES(하루 한 번), 평일 STREAK_DAYS 일 연속마다
    +STREAK_BONUS 더. 새로 보상한 날 수."""
    today = today or datetime.now().astimezone().strftime('%Y-%m-%d')
    st['reward_since'] = st.get('reward_since') or today
    got = 0
    for day, names in sorted(shipped(folder).items()):
        if day >= st['reward_since'] and day not in st['rewarded'] and len(names) >= SUPER_SESSIONS:
            st['rewarded'].append(day)  # 자르지 않는다 — 잘린 날을 '안 받은 날'로 보고 다시 줬다(2026-10-30)
            gain = WEEKEND_EXPLORES if datetime.strptime(day, '%Y-%m-%d').weekday() >= 5 else WORK_EXPLORES
            st['extra'] = st.get('extra', 0) + gain
            st['super_earned'] = (st.get('super_earned') or 0) + 1  # 일한 날 수(훈장) — 예전 이름 그대로
            got += 1
            tell(st, 'work', str(gain))
            bump(st, 'ship')
            befriend(st, FRIEND_WORK)  # 일한 날마다 동료 친밀도(2026-12-14 사용자)
            k = streak(st, day)
            if k % STREAK_DAYS == 0:
                st['extra'] += STREAK_BONUS
                tell(st, 'streak', str(k))
    return got


def streak(st, day):
    """day 까지 보상받은 날의 연속 일수 — 쉰 주말은 건너뛰고(끊지 않음) 일한 주말은 센다(2026-11-11 사용자). 오늘(평일)을
    아직 안 했어도 그 전날까지 이어졌으면 센다."""
    got, d, n, first = set(st['rewarded']), datetime.strptime(day, '%Y-%m-%d'), 0, True
    for _ in range(4000):  # ponytail: 10년쯤이면 충분 — 무한 루프 방지
        if d.weekday() >= 5 and d.strftime('%Y-%m-%d') not in got:
            d -= timedelta(days=1)
            continue
        if d.strftime('%Y-%m-%d') in got:
            n += 1
        elif not first:
            break
        first, d = False, d - timedelta(days=1)
    return n


def form_note(n):
    """'꼬렛의 알로라 모습' · '리자몽의 메가 모습' — 도감 상세에서 분류·설명이 없는 모습에."""
    if n in FORMS:
        s, region = FORMS[n][0], REGION[FORMS[n][1].split('-')[0]]
        return L(f'{name(s)}의 {region[0]} 모습', f'{region[1]} form of {name(s)}')
    s, kind = SPECIALS[n][0], SPECIALS[n][1]
    if kind in ('alt', 'fuse'):
        return L(f'{name(s)}의 {"합체" if kind == "fuse" else "다른"} 모습 — 도구: {item_name(f"stone:{n}")}',
                 f'{"Fused" if kind == "fuse" else "Alternate"} form of {name(s)} — tool: {item_name(f"stone:{n}")}')
    k = {'ultra': ('울트라버스트', 'Ultra Burst'), 'primal': ('원시회귀', 'Primal Reversion')}.get(kind, SPECIAL_KIND[kind])
    return L(f'{name(s)}의 {k[0]} 모습', f'{k[1]} form of {name(s)}')


# 합체 도구(기본 종 → 이름) — 합체 모습마다 'stone:<합체 모습>' 하나씩, 쓰면 재료 포켓몬과 함께 사라진다(2026-11-12 사용자)
FUSE_ITEMS = {646: ('유전자쐐기', 'DNA Splicers'), 800: ('네크로플러스', 'N-Solarizer/Lunarizer'), 898: ('끈의 줄', 'Reins of Unity')}


def bag_items(st):
    """가방 화면 — [(키, 개수)]. 물약 병(늘 — 양은 화면이 t 로 센다)과 가진 것만: 이상한사탕 · 알(egg:<km>, 종류 순) · 병뚜껑 · 특수 모습 아이템(stone:<모습>) · 옛 범용 다이수프."""
    items = st.get('items', {})
    out = [('potion', None)] + ([('candy', st['candy'])] if st.get('candy') else []) + \
        [(f'egg:{km}', c) for km in _pokedata.EGG_KM if (c := st.get('egg_bag', {}).get(str(km), 0)) > 0] + \
        [(k, items[k]) for k in ('gcap', 'cap') if items.get(k)] + \
        ([('soup', items['soup'])] if items.get('soup') else []) + \
        sorted(((k, c) for k, c in items.items() if c > 0 and k.startswith('stone:')), key=lambda kc: (bool(stone_why(st, kc[0])), int(kc[0].split(':')[1])))
    return out  # 지금 못 쓰는 모습 도구는 맨 뒤 — 화면의 구역과 같은 순서(2026-12-22 사용자)


def stone_why(st, key):
    """모습 도구를 지금 못 쓰는 까닭 — 쓸 수 있으면 ''."""
    p = int(key.split(':')[1])
    if p not in SPECIALS:
        return ''
    s, kind, g = SPECIALS[p][:3]
    if opened_gen(st) < g:
        return L(f'{g}세대가 열리면', f'opens with Gen {g}')
    if kind != 'ultra' and need_research(st, s):
        return need_research(st, s)
    ids = {}  # 같은 종은 한 마리만 — change_options 는 모습 162개를 훑는다
    for i, m in enumerate(st['box']):
        if sp(m['id']) == s or kind == 'ultra' and m['id'] in ULTRA_BASE:
            ids.setdefault(m['id'], i)
    why = [o[3] for i in ids.values() for o in change_options(st, i) if o[0] == p]
    return '' if '' in why else why[0] if why else L(f'{name(s)}{jo(name(s), "이", "가")} 있으면', f'needs {name(s)}') if not ids else L('재료가 있으면', 'needs its partner')


def bag_sections(st, t, rows):
    """가방 화면의 줄 [('head', 글) | ('row', 아이템 번호, 쓰임)] — 구역 제목이 지금 할 만한지를 한 번만 말한다."""
    og, have = opened_gen(st), set(st['caught']) | set(st.get('forms', []))
    fresh = sum(bool(new_evos(st, n, og, have)) for n in {m['id'] for m in st['box'] if not m.get('shiny')})
    eggs, free = egg_lines(st, t), EGG_MAX - len(st.get('eggs', []))
    span = {2: (5, 10), 5: (15, 20), 7: (25, 25), 10: (30, 40), 12: (MYSTERY_STEPS, MYSTERY_STEPS)}
    out, last = [], None
    for k, (key, _) in enumerate(rows):
        why = stone_why(st, key) if key.startswith('stone:') else ''
        if key in ('potion', 'candy'):
            head = L(f'진화 · 새 종 {fresh}', f'Evolve · {fresh} new')
            use = L(f'{potion(st, t) // STAGE_XP[0]}번 쓸 양', f'enough for {potion(st, t) // STAGE_XP[0]}') if key == 'potion' else L('물약 없이 바로', 'no potion needed')
        elif key.startswith('egg:'):
            head = L(f'알 · 부화 칸 {free}개 비었다', f'Eggs · {free} incubators free') if free > 0 else \
                L(f'알 · 부화 칸 다 참 · {fmt_tok(eggs[0][3])} 뒤 빈다', f'Eggs · incubators full · {fmt_tok(eggs[0][3])} to go')
            a, b = (fmt_tok(x * EGG_STEP) for x in span[int(key[4:])])
            use = L('부화 ', 'hatches ') + (a if a == b else f'{a}~{b}') + (L(' · 전설·환상 무작위', ' · random legend') if int(key[4:]) == MYSTERY_KM else '')
        elif key in ('gcap', 'cap'):
            head = L('특훈', 'Training')
            use = L('능력치 하나를 15로', 'one IV to 15') if key == 'gcap' else L('능력치 하나를 1씩 올린다', 'raises one IV by 1')
        else:
            head, use = (L('지금은 못 쓴다', 'Not usable yet'), why) if why else (L('모습', 'Forms'), L('쓰면 사라진다', 'used up'))
        if head != last:
            out.append(('head', head))
            last = head
        out.append(('row', k, use))
    return out


def item_targets(st, key, query='', g=0):
    """그 아이템을 쓸 수 있는 포켓몬 [(가방 번호, 바꾸기 화면의 칸 번호들, 지금 쓸 수 있나, 못 쓰는 까닭)] — 레벨 높은 것부터,
    g 세대만(0 전체). 이름으로 찾으면 세대와 상관없이 개체값 높은 것부터(2026-12-14 사용자 — 물약 쓸 때 세대별로 넘기고, 찾으면 좋은 개체부터).
    이상한사탕·물약은 진화할 수 있는 포켓몬(물약 몫은 화면·쓸 때 센다) — 찾기가 아니면 진화형을 아직 도감에 못 채운 것을 도감 순서로
    맨 위에(2026-12-14 사용자 — 새 종부터 진화시키게), 그 밖엔 change_options 에 그 아이템 칸이 있는 포켓몬(합체는 합체 상대가 가방에 있는 기본 포켓몬)."""
    out, q, have = [], query.lower(), set(st['caught']) | set(st.get('forms', []))
    top = opened_gen(st) if key in ('candy', 'potion') else 0  # 한 번만 — 포켓몬마다 다시 세면 1,040마리에 3.8초, 키마다 렉(2026-12-11 사용자)
    for i in bag_order(st, None, 2) if q else bag_order(st, g or None, 1):
        m = st['box'][i]
        if q not in name(m['id']).lower():  # 이름 찾기
            continue
        if key in ('candy', 'potion'):
            if any(gen(c) <= top for c in evo_next(m['id'])):  # evolutions() 가 비지 않음과 같다(열린 세대 안의 다음 모습)
                out.append((i, [], True, '', not m.get('shiny') and bool(new_evos(st, m['id'], top, have))))  # 이로치는 갈래를 이로치끼리 고른다
            continue
        opts = change_options(st, i)
        ks = [k for k, o in enumerate(opts) if o[1] == ('item', key) or o[1][0] == 'mon' and key == f'stone:{o[0]}']  # 합체 칸은 재료가 포켓몬
        if ks:
            ok = [k for k in ks if opts[k][2]]
            out.append((i, ks, bool(ok), '' if ok else opts[ks[0]][3]))
    if key in ('candy', 'potion'):
        if not q:  # 안정 정렬 — 새 진화가 있는 것은 도감 순(같은 종은 개체값 높은 것부터 — 어느 것을 진화시킬지 고르게), 나머지는 레벨 순 그대로
            out.sort(key=lambda r: (0, sp(st['box'][r[0]]['id']), -sum(iv_of(st['box'][r[0]]))) if r[4] else (1, 0, 0))
        out = [r[:4] for r in out]
    return out


def item_name(key):
    """아이템 이름 — 'stone:<모습>'(메가스톤·구슬·울트라네크로Z) · 'soup'(다이수프) · 'cap'·'gcap'(은색·금색 병뚜껑)."""
    if key == 'soup':
        return L('다이수프', 'Max Soup')
    if key in ('cap', 'gcap'):
        return L('은색 병뚜껑', 'Bottle Cap') if key == 'cap' else L('금색 병뚜껑', 'Gold Bottle Cap')
    if key == 'candy':
        return L('이상한사탕', 'Rare Candy')
    if key == 'potion':
        return L('물약', 'Potion')
    if key.startswith('egg:'):  # 가방의 알 — 종류별(2026-12-07)
        return L(f'알({key[4:]}km)', f'{key[4:]} km egg')
    if key.startswith('fuse:'):  # 2026-11-12 전 저장의 합체 도구(load 가 stone:<합체 모습> 으로 옮긴다)
        return L(*FUSE_ITEMS[int(key[5:])])
    p = int(key.split(':')[1])
    if p in ALT_FORMS:
        return L(ALT_FORMS[p][4], ALT_FORMS[p][5])
    if p in FUSIONS:  # '유전자쐐기(블랙큐레무)' — 합체 모습마다 따로
        return L(f'{FUSE_ITEMS[FUSIONS[p][0]][0]}({name(p)})', f'{FUSE_ITEMS[FUSIONS[p][0]][1]} ({name(p)})')
    s, kind, _, letter, extra = SPECIALS.get(p, (0, '', 0, '', ''))
    if kind == 'gmax':  # '다이수프(거다이맥스 리자몽)' — 모습마다 따로(2026-11-12 사용자)
        return L(f'다이수프({name(p)})', f'Max Soup ({name(p)})')
    if kind == 'primal':
        return L(*PRIMAL_ORB[s])
    if kind == 'ultra':
        return L('울트라네크로Z', 'Ultranecrozium Z')
    ex = SPECIAL_EXTRA.get(extra, (extra, extra)) if extra else None
    return L(f'{DEX[s][1]}나이트' + letter.upper() + (f'({ex[0]})' if ex else ''), f'{DEX[s][6]}ite' + (f' {letter.upper()}' if letter else '') + (f' ({ex[1]})' if ex else '')) \
        if s in DEX else key


def give_item(st, key, k=1):
    st.setdefault('items', {})[key] = st['items'].get(key, 0) + k


def tower_prize(st, streak, rng=random):
    """배틀 타워 streak 연승의 상(TOWER_PRIZES) — 알은 그 연승의 가중치로(EGG_TIER_W, 결과 줄은 가방의 알 수 차이로 보인다),
    이상한사탕은 가방 아이템이 아니라 st['candy'] 에(주간 과제와 같은 자리), 나머지는 아이템."""
    for every, prize in TOWER_PRIZES:
        if streak % every == 0:
            for key, k in prize:
                if key == 'egg':
                    give_egg(st, every, rng)
                elif key == 'candy':
                    st['candy'] = st.get('candy', 0) + k
                else:
                    give_item(st, key, k)


def give_stones(st, n, kinds=None):
    """그 종의 특수 모습 아이템을 모습마다 하나씩 — 메가스톤(X·Y 따로)·다이수프·구슬·울트라네크로Z·모습 바꾸기·합체 도구.
    연구 완료가 기본 경로(2026-11-12 사용자 — 한 번만, 더 잡아도 또 주지 않는다). 쓰는 건 그 세대가 열린 뒤(change_options)."""
    keys = [f'stone:{p}' for p, (s, kind, *_) in SPECIALS.items() if s == n and (kinds is None or kind in kinds)]
    for key in keys:
        give_item(st, key)
    if keys:
        tell(st, 'item', ','.join(keys))


def research_goals(n):
    """그 종의 연구 과제 {'c': 잡기, 'e': 진화, 'w': 배틀 승리} — 진화형이 없으면 진화 과제는 없다.
    특수 모습은 그 모습의 도감에 따로 {'m': 만들기 1, 'w': 배틀 승리}(2026-10-30)."""
    if n in SPECIALS:
        return {'m': 1, 'w': RESEARCH_WIN}
    # (잡기, 배틀 승리): 환상 > 전설 > 진화형(세대 무관 — 진화해서 얻어도 잡기, _evolve) > 일반 기본형(2026-12-12 사용자).
    # 진화형을 '야생에 나오나'로 나눴더니 앞 세대에서 진화하는 70종(핫삼 …)이 5로 남아 못 끝냈고, 1로 하니 진화 한 번이면 끝이라 2.
    c, w = (MYTH_RESEARCH if DEX[n][5] == 2 else LEGEND_RESEARCH if DEX[n][5] else EVOLVED_RESEARCH if DEX[n][3]
            else (RESEARCH_CATCH, RESEARCH_WIN))
    return {'c': c, 'e': 1 if n in CHILDREN else 0, 'w': w}


def research_done(st, n):
    r = st.get('research', {}).get(str(n), {})
    if n in st.get('researched', []):  # 한 번 끝낸 연구는 기준이 올라가도(2026-12-12) ★ 그대로
        return True
    return (n in DEX or n in SPECIALS) and all(r.get(k, 0) >= v for k, v in research_goals(n).items())


def research_award(st, n):
    """과제를 다 채웠는데 아직 완료 전이면 연구 완료 — 도감 ★, RESEARCH_PRIZE, 그 종의 특수 모습 아이템(모습마다 1, 환생 0회차만). 이번에 완료했나."""
    if not research_done(st, n) or n in st.setdefault('researched', []):
        return False
    st['researched'].append(n)
    st[RESEARCH_PRIZE[0]] += RESEARCH_PRIZE[1]
    tell(st, 'research', str(n))
    if not st.get('rebirth'):  # 아이템은 0회차에만 — 환생 뒤엔 진행이 빨라 레이드 RP 로만(2026-11-12 사용자, 속도 조절)
        give_stones(st, n)
    return True


def research_bump(st, n, key):
    """연구 기록 하나 — 과제를 다 채우면 연구 완료(도감 ★)와 RESEARCH_PRIZE. 특수 모습은 따로, 리전폼·합체 모습 번호는 세지 않는다."""
    if n not in DEX and n not in SPECIALS:
        return
    r = st.setdefault('research', {}).setdefault(str(n), {})
    r[key] = r.get(key, 0) + 1
    research_award(st, n)  # 더 모으려면 모습 레이드 → [교환](2026-11-12 사용자 — 5마리마다 또 주던 것은 뺐다)


def research_text(st, n):
    """'연구 — 잡기 3/5 · 진화 0/1 · 배틀 승리 1/3' (다 채웠으면 ★ 연구 완료)."""
    r = st.get('research', {}).get(str(n), {})
    names = {'c': L('잡기', 'catch'), 'e': L('진화', 'evolve'), 'm': L('만들기', 'make'), 'w': L('배틀 승리', 'battle wins')}
    parts = [f'{names[k]} {min(r.get(k, 0), v)}/{v}' for k, v in research_goals(n).items() if v]
    return (L('★ 연구 완료 — ', '★ Research done — ') if research_done(st, n) else L('연구 — ', 'Research — ')) + ' · '.join(parts)


def raid_key(now=None):
    """전설 레이드는 매일 바뀐다(2026-11-12 사용자 — 전엔 주마다) — 날짜가 키. 옛 저장의 주 키('2026-W43')도 raid_boss 가 그대로 받는다."""
    return (now or datetime.now().astimezone()).strftime('%Y-%m-%d')


def raid_boss(st, key=None):
    """오늘의 전설 레이드 (세대, 보스) — 열린 세대 중 전설이 있는 세대에서, 날짜로 정한다(같은 날은 같은 보스). 없으면 None."""
    key = key or raid_key()
    gens = [g for g in range(1, opened_gen(st) + 1) if any(gen(n) == g and DEX[n][5] == 1 for n in DEX)]
    if not gens:
        return None
    rng = random.Random(f'raid:{key}')
    g = rng.choice(gens)
    return g, rng.choice(sorted(n for n in DEX if gen(n) == g and DEX[n][5] == 1))


def raid_state(st, key=None):
    """오늘 레이드 기록 {'week'(날짜 키), 'won', 'done', 'pending'} — 날이 바뀌면 새로."""
    key = key or raid_key()
    if not st.get('raid') or st['raid'].get('week') != key:
        old = st.get('raid') or {}
        st['raid'] = {'week': key, 'won': False, 'done': False, 'pending': False}
        late = old.get('late') or (old.get('week') if old.get('pending') else None)
        if late:  # 어제 이기고 아직 못 만난 보스 — 날이 바뀌어도 한 번은 내준다(raid_release)
            st['raid']['late'] = late
    return st['raid']


def raid_cost(st, i):
    """레이드 도전 1번에 쓰는 탐색 — 전설 레이드(i == 'R')는 하루 첫 도전이 무료, 지고 다시 하면 RAID_COST(2026-11-26 사용자 —
    하루 1승 제한에 이기기도 어렵고 이겨도 레이드볼 3개로 못 잡으면 끝이라). 모습 레이드는 늘 RAID_COST."""
    return 0 if i == 'R' and not raid_state(st).get('tried') else RAID_COST


def raid_done(st):
    """만난 레이드 보스가 끝남(잡음·도망·놓아줌) — 그 보스의 주 기록에만 적는다. 주가 바뀐 뒤면 이번 주 레이드는 그대로 남는다."""
    r = st.get('raid')
    if r and st['wild'].get('week', r.get('week')) == r.get('week'):
        r['done'] = True


def raid_release(st):
    """이긴 레이드 보스를 포획 기회로 — 다른 야생과 만나는 중이면 그게 끝날 때까지 기다린다. 내줬으면 True — 부른 쪽이 저장한다
    (안 하면 다음에 파일을 다시 읽을 때 보스가 사라져, '앗! 야생'만 보이고 눌러도 안 열렸다 — 2026-12-13)."""
    r = st.get('raid')
    wk = r and (r.get('late') or (r['week'] if r.get('pending') else None))
    if wk and not st['wild']:
        boss = raid_boss(st, wk)[1]
        st['wild'] = {'id': boss, 'balls': RAID_BALLS, 'raid': True, 'week': wk,
                      **({'shiny': True} if random.random() < shiny_rate(st, boss, RAID_SHINY) else {})}
        _mark(st, 'seen', boss)
        if r.get('late'):
            del r['late']
        else:
            r['pending'] = False
        return True
    return False


def week_key(now=None):
    """'2026-W43' — 월요일에 바뀐다."""
    y, w, _ = (now or datetime.now().astimezone()).isocalendar()
    return f'{y}-W{w:02d}'


def weekly(st, key=None):
    """이번 주 과제 {'key','kind','n','done'} — 주가 바뀌었으면 새로 고른다(주 번호로 정해져 두 PC 가 같은 과제)."""
    key = key or week_key()
    w = st.get('weekly')
    if not w or w.get('key') != key:
        w = st['weekly'] = {'key': key, 'kind': WEEKLY[zlib.crc32(key.encode()) % len(WEEKLY)][0], 'n': 0, 'done': False}
    if w['kind'] == 'ship':  # 보상받은 날 목록에서 이번 주 날짜를 센다 — 과제가 생기기 전 이번 주 날도 들어간다
        w['n'] = sum(1 for d in st.get('rewarded', []) if week_key(datetime.strptime(d, '%Y-%m-%d')) == key)
    return w


def day_key(now=None):
    """'2026-11-19' — 자정에 바뀐다(일일 과제)."""
    return (now or datetime.now().astimezone()).strftime('%Y-%m-%d')


def daily(st, key=None):
    """오늘 과제 {'key','kind','n','done'} — 날이 바뀌었으면 새로 고른다(날짜로 정해져 두 PC 가 같은 과제)."""
    key = key or day_key()
    dy = st.get('daily')
    if not dy or dy.get('key') != key:
        dy = st['daily'] = {'key': key, 'kind': DAILY[zlib.crc32(('day:' + key).encode()) % len(DAILY)][0], 'n': 0, 'done': False}
    return dy


def daily_row(st):
    """오늘 과제 한 줄 — weekly_row 와 같은 꼴, 이뤘으면 None."""
    dy = daily(st)
    _, goal, ko, en = next(x for x in DAILY if x[0] == dy['kind'])
    return None if dy['done'] else (L('일일', 'Day'), L(ko, en).format(n=goal), min(dy['n'], goal), goal,
                                    L(f'탐색·슈퍼 +{DAILY_PRIZE}', f'exp·Great +{DAILY_PRIZE}'))


def today_row(st, today, done):
    """오늘 일한 보상 한 줄(done: 오늘 일을 내보낸 세션 수) — 받았으면 None."""
    gain = WEEKEND_EXPLORES if datetime.strptime(today, '%Y-%m-%d').weekday() >= 5 else WORK_EXPLORES
    return None if today in st['rewarded'] else (L('오늘', 'Now'), L(f'push·PR·배포 ({streak(st, today) + 1}일째)', f'push/PR/deploy (day {streak(st, today) + 1})'), min(done, SUPER_SESSIONS), SUPER_SESSIONS,
                                                 L(f'탐색 +{gain}', f'explore +{gain}'))


def task_line(row, width):
    """과제 한 줄을 width 칸에 — '주간 풀숲 15번 탐색             3/15 사탕·탐색 +5'. 한 수와 상은 줄마다 같은 자리에, 할 일이 길면 끝을 자른다."""
    tag, what, n, goal, prize = row
    tail = f' {n}/{goal} ' + prize + ' ' * (12 - memo_w(prize))
    what = fit(tag + ' ' + what, width - memo_w(tail))
    return what + ' ' * (width - memo_w(what) - memo_w(tail)) + tail


def bump(st, kind, k=1, key=None, day=None):
    """kind 일이 일어났다 — 오늘·이번 주 과제가 그 종류면 세고, 목표를 채우면 상을 준다."""
    dy = daily(st, day)
    if dy['kind'] == kind and not dy['done']:
        dy['n'] += k
        if dy['n'] >= next(g for kd, g, _, _ in DAILY if kd == kind):
            dy['done'] = True
            st['extra'] = st.get('extra', 0) + DAILY_PRIZE  # 받은 탐색은 tickets 에 더해진다
            st['super'] += DAILY_SUPER
            tell(st, 'daily')
    w = weekly(st, key)
    if w['kind'] != kind or w['done']:
        return
    if kind != 'ship':  # ship 은 weekly() 가 다시 센다
        w['n'] += k
    if w['n'] >= next(g for kd, g, _, _ in WEEKLY if kd == kind):
        w['done'] = True
        for b, c in WEEKLY_PRIZE:
            st[b] = st.get(b, 0) + c  # extra(받은 탐색)는 tickets 에 더해진다
        tell(st, 'weekly')


def weekly_row(st):
    """이번 주 과제 한 줄 (이름표, 할 일, 한 수, 목표, 상) — 이룬 과제는 None(메인에서 숨긴다, 2026-12-14 사용자), 월요일에 다시 보인다."""
    w = weekly(st)
    _, goal, ko, en = next(x for x in WEEKLY if x[0] == w['kind'])
    prize = L('사탕·탐색', 'Candy·exp') + f' +{dict(WEEKLY_PRIZE)["extra"]}'  # 사탕은 늘 1개
    return None if w['done'] else (L('주간', 'Week'), L(ko, en).format(n=goal), min(w['n'], goal), goal, prize)


def dex_hint(st, n):
    """못 잡은 포켓몬을 얻는 길 — 잡았으면 ''."""
    if n in st['caught']:
        return ''
    if not wild_ok(n):  # 전설보다 먼저 — 솔가레오처럼 진화로만 얻는 전설을 야생에서 잡는 것처럼 적었다(2026-12-01 사용자)
        pre = DEX[n][3]
        pn = name(pre) if pre in st['seen'] else '???'
        return L(f'진화 — {pn}에서', f'evolve from {pn}')
    if DEX[n][5]:
        return L('전설 — 하이퍼볼·마스터볼' if DEX[n][5] == 1 else '환상 — 하이퍼볼·마스터볼',
                 'legendary — Ultra/Master' if DEX[n][5] == 1 else 'mythical — Ultra/Master')
    if evo_wild(n):
        pre = DEX[n][3]
        pn = name(pre) if pre in st['seen'] else '???'
        return L(f'진화 — {pn}에서 · 야생은 드묾', f'evolve from {pn} · rare in the wild')
    return L('야생', 'wild')


def dex_ids(st, g, query=''):
    """도감 한 쪽의 종 번호들 — g 세대, 0 이면 열린 세대 전부(전체 도감, 2026-11-26 사용자).
    query 는 번호나 본 종의 이름에 든 글자 — 못 본 종은 ??? 라 이름으로는 찾지 않는다."""
    og, q = opened_gen(st) if g == 0 else g, query.strip().lower()
    return [n for n in DEX if (gen(n) <= og if g == 0 else gen(n) == g)
            and (not q or q in f'{n:04d}' or n in st['seen'] and q in name(n).lower())]


def dex_page(st, dg, query='', miss=False):
    """도감 한 쪽의 번호들 — 0 전체 · 1~GENS 세대 · 그 뒤 리전폼 · 특수 모습. miss 면 아직 못 가진 것만(Tab).
    그리기 · Enter · 상세의 ←→ 가 모두 이 목록을 쓴다 — 커서와 줄이 어긋나지 않게."""
    if dg > GENS:
        q = query.strip().lower()
        ids = [p for p in (SPECIALS if dg == GENS + 2 else FORMS)
               if not q or q in f'{sp(p):04d}' or (p in SPECIALS or p in st['forms_seen']) and q in name(p).lower()]
    else:
        ids = dex_ids(st, dg, query) if dg <= opened_gen(st) else []
    return [n for n in ids if not have_kind(st, n)] if miss else ids


def dex_pages(st):
    """←→ 로 넘기는 쪽들 — 잠긴 세대는 바로 다음 하나만(왜 잠겼는지 보라고), 그 뒤는 건너뛴다(2026-12-22 사용자)."""
    return [*range(min(GENS, opened_gen(st) + 1) + 1), GENS + 1] + ([GENS + 2] if SPECIALS else [])


def gen_block(st, g):
    """g 세대가 다음 세대를 막고 있는 까닭 하나 — 다 늘어놓으면 이미 채운 조건까지 읽게 된다."""
    if str(g) not in st.get('league', {}):
        return L(f'{g}세대 챔피언을 이기면 열린다', f'Beat the Gen {g} champion to open it')
    if gen_short(st, g):
        return L(f'{g}세대 도감을 {gen_short(st, g)}마리 더 채우면 열린다', f'{gen_short(st, g)} more Gen {g} species to open it')
    return L(f'{g}세대 야생 {len(wild_left(st, g))}종을 더 잡으면 열린다', f'Catch {len(wild_left(st, g))} more wild Gen {g} species to open it')


def evo_from(n):
    """진화해서 n 이 되는 모습들 — 진화 전 종, 또는 그 종의 리전폼(나이킹은 가라르 나옹에서만)."""
    pre = DEX[n][3]
    return [p for p in [pre] + [f for f in FORMS if FORMS[f][0] == pre] if n in evo_next(p)]


def dex_todo(st, n, bag):
    """도감 줄의 '다음 할 일' — 못 가진 것은 얻는 길, 가진 것은 아직 못 채운 연구만. bag 은 종 → 가방에 있는 수(한 번만 센다)."""
    if have_kind(st, n):
        if n in FORMS:
            return ''
        if research_done(st, n):
            return L('★ 연구 끝', '★ researched')
        r = st.get('research', {}).get(str(n), {})
        nm = {'c': L('잡기', 'catch'), 'e': L('진화', 'evolve'), 'm': L('만들기', 'make'), 'w': L('승리', 'win')}
        return ' · '.join(f'{nm[k]} {r.get(k, 0)}/{v}' for k, v in research_goals(n).items() if r.get(k, 0) < v)
    if n in SPECIALS:
        g, key = SPECIALS[n][2], f'stone:{n}'
        return L(f'{g}세대가 열리면', f'opens with Gen {g}') if opened_gen(st) < g else \
            L(f'{item_name(key)} {st.get("items", {}).get(key, 0)}개', f'{item_name(key)} ×{st.get("items", {}).get(key, 0)}')
    if n in FORMS:
        s = FORMS[n][0]
        return L(f'{gen(s)}세대를 넘기면', f'once Gen {gen(s)} is behind you') if gen(s) >= (opened_gen(st) if wild_pool(st) else GENS + 1) else \
            L('이전 세대 탐색', 'earlier-gen explore') + (L(' · 하이퍼볼·마스터볼', ' · Ultra/Master') if DEX[s][5] else '')
    if not wild_ok(n):
        src = evo_from(n)
        pn = name(src[0]) if src and have_seen(st, src[0]) else '???'
        c = sum(bag.get(p, 0) for p in src)
        return L(f'{pn}{jo(pn, "을", "를")} 진화', f'evolve {pn}') + (L(f' · {c}마리 있음', f' · {c} in bag') if c else '')
    return dex_hint(st, n)


def have_seen(st, n):
    return n in st['forms_seen'] if n in FORMS else n in st.get('specials', []) if n in SPECIALS else n in st['seen']


def dex_ways(st, n, bag):
    """못 가진 것을 얻는 법 [(이름, 글)] — 목록 아래 두 줄과 못 본 종의 상세가 함께 쓴다."""
    if n not in DEX or wild_ok(n):
        return [(L('얻는 법', 'How'), dex_todo(st, n, bag))]
    src = evo_from(n)
    pn = name(src[0]) if src and have_seen(st, src[0]) else '???'
    ms = [m for m in st['box'] if m['id'] in src]
    best = max(ms, key=lambda m: (sum(iv_of(m)), box_level(m)), default=None)
    fork = src and sum(1 for c in evo_next(src[0]) if gen(c) <= opened_gen(st) and c not in st['caught']) > 1
    return [(L('얻는 법', 'How'), L(f'{pn}{jo(pn, "을", "를")} 진화시킨다', f'evolve {pn}') + (L(' — 아직 없는 모습 중 하나가 된다', ' — becomes one you lack') if fork else '')),
            (L('지금 가방', 'In bag'), L(f'{pn} {len(ms)}마리 · Lv{box_level(best)} {iv_pct(best)}%', f'{pn} ×{len(ms)} · Lv{box_level(best)} {iv_pct(best)}%') if best else
             L(f'{pn} 없음', f'no {pn}'))] + \
        ([(L('드는 양', 'Cost'), L(f'물약 {fmt_tok(need_xp(src[0]))} 또는 이상한사탕 1개', f'{fmt_tok(need_xp(src[0]))} potion or a Rare Candy'))] if src else [])


def dex_summary(st, g):
    """'야생에서 남은 것 N · 진화로만 M · 전설·환상 K' — 풀숲 후보 이름은 뺐다(못 본 종은 ??? 라 오류처럼 보였다, 2026-11-11 사용자)."""
    left = [n for n in dex_ids(st, g) if n not in st['caught']]
    leg = sum(1 for n in left if DEX[n][5] and wild_ok(n))
    evo = sum(1 for n in left if not wild_ok(n))  # 진화로만 얻는 전설(솔가레오 등)도 여기
    return L(f'야생에서 남은 것 {len(left) - leg - evo} · 진화로만 {evo} · 전설·환상 {leg}',
             f'Wild left {len(left) - leg - evo} · evolve-only {evo} · legendary {leg}')


def use_candy(st, t, rng=random, i=None):
    """이상한사탕 — 가방 i 번째(없으면 동료)가 진화할 수 있는 모습이 있으면 물약 없이 바로 진화. 진화한 번호 · 못 쓰면 None.
    가방에서 아무 포켓몬에게나 쓴다(2026-11-05 — 가방이 아이템 화면이 되며)."""
    i = st['partner'] if i is None else i
    if st.get('candy', 0) <= 0 or i is None:
        return None
    m = st['box'][i]
    if not evolutions(st, m['id'], m.get('shiny')):
        return None
    st['candy'] -= 1
    return _evolve(st, t, rng, i)


def use_potion(st, t, i, rng=random):
    """물약 — 가방 i 번째가 진화할 수 있고 병에 그 진화 몫(need_xp)이 있으면 그만큼 덜어 진화. 진화한 번호 · 못 쓰면 None.
    병은 쓸 때 정산한다(지금 양 − 몫, 기준 t). 단짝 리본은 친밀도 5단계로 옮겼다(befriend, 2026-12-14 사용자)."""
    m = st['box'][i]
    if not evolutions(st, m['id'], m.get('shiny')) or potion(st, t) < need_xp(m['id']):
        return None
    st['potion'], st['potion_base'] = potion(st, t) - need_xp(m['id']), t
    st.pop('potion_full', None)  # 다시 가득 차면 또 알린다
    return _evolve(st, t, rng, i)


def _evolve(st, t, rng, i=None):
    mon = st['box'][st['partner'] if i is None else i]
    g0 = opened_gen(st)
    research_bump(st, sp(mon['id']), 'e')  # 리전폼은 원래 종 연구에(배틀 승리·포획과 같이)
    mon['id'] = rng.choice(evolutions(st, mon['id'], mon.get('shiny')))  # 이로치는 이로치로 진화
    st['evolved'] = st.get('evolved', 0) + 1
    bump(st, 'evolve')
    research_bump(st, sp(mon['id']), 'c')  # 진화해서 얻은 것도 그 종을 얻은 것 — 진화형 연구의 '잡기'
    if mon['id'] in FORMS:  # 리전폼으로 진화 — 리전폼 목록에
        _mark(st, 'forms_seen', mon['id'])
        _mark(st, 'forms', mon['id'])
        return mon['id']
    _mark(st, 'seen', mon['id'])
    _mark(st, 'caught', mon['id'])
    if mon.get('shiny'):
        _mark(st, 'shiny', mon['id'])
    if opened_gen(st) > g0:  # 진화로 도감 90% 를 채워 다음 세대가 열렸다(2026-12-14 사용자)
        tell(st, 'opengen', str(opened_gen(st)))
    return mon['id']


def fmt_tok(n):
    return f'{n / 1e6:.2f}M' if n >= 1e6 else f'{n / 1e3:.0f}k' if n >= 1e3 else str(n)


def dex_total(st):
    """도감 전체 (채운 칸, 전체 칸) — 종 + 리전폼 + 특수 모습(2026-11-12 사용자 — 특수 모습도 도감 항목)."""
    return (len(set(st['caught']) & set(DEX)) + len(set(st.get('forms', [])) & set(FORMS)) + len(set(st.get('specials', [])) & set(SPECIALS)),
            len(DEX) + len(FORMS) + len(SPECIALS))


def dex_text(st):
    g, (have_all, total) = (opened_gen(st) if current_gen(st) else None), dex_total(st)
    if g is None:
        return L(f'도감 완성! {have_all}/{total}', f'Pokédex complete! {have_all}/{total}')
    have = sum(1 for n in set(st['caught']) if gen(n) == g)
    return L(f'도감 {g}세대 {have}/{GEN_SIZE[g]} · 전체 {have_all}/{total}',
             f'Dex Gen {g} {have}/{GEN_SIZE[g]} · total {have_all}/{total}')


def move_focus(btns, focus, key):
    """방향키로 버튼 고르기 — ←→ 는 앞뒤 버튼(끝에서 돌아온다), ↑↓ 는 위·아래 줄에서 가로 위치가 가장 가까운 버튼.
    btns: [(y, x, 끝, act, 글)] 그린 순서. 위·아래에 버튼 줄이 없으면 그대로."""
    if not btns:
        return focus
    acts = [b[3] for b in btns]
    i = acts.index(focus) if focus in acts else 0
    if key in (curses.KEY_LEFT, curses.KEY_RIGHT):
        return acts[(i + (1 if key == curses.KEY_RIGHT else -1)) % len(acts)]
    y, x = btns[i][0], btns[i][1]
    rows = [b for b in btns if (b[0] > y if key == curses.KEY_DOWN else b[0] < y)]
    if not rows:
        return acts[i]
    ny = min(rows, key=lambda b: abs(b[0] - y))[0]
    return min((b for b in rows if b[0] == ny), key=lambda b: abs(b[1] - x))[3]


def summary(root=ROOT, awake=None):
    """허브용 몇 줄: (글, 강조여부 — 'warn' 이면 노랑, 진행률 또는 None). awake: 깨어 있는 세션 이름들."""
    if not DEX:  # 아직 도감을 안 받았다 — 받는 건 pokemon 화면이 한다
        return [(L('포켓몬 데이터 없음 — [ pokemon ] 을 열면 받아 옵니다',
                   'No Pokédex yet — open [ pokemon ] to download it'), False, None)]
    st, t = load(root), total_tokens(root)
    if st.get('_broken'):
        return [(L('저장 파일을 읽지 못함 — pokemon.json 을 확인하세요(덮어쓰지 않음)',
                   "Can't read pokemon.json — check it (not overwritten)"), 'warn', None)]
    fresh = not st.get('reward_since') or st.get('super_earned') is None
    if reward(st) + len(hatch(st, t)) + len(check_badges(st)) + potion_full(st, t) + genwait_news(st) or fresh:  # 허브가 켜져 있으면 포켓몬 화면을 안 열어도 보상이 들어온다 · 켠 날은 처음에 적어 둔다
        save(st, root)
    lines = []
    if st['partner'] is None:
        lines.append((L('동료 없음 — [ pokemon ] 에서 탐색해 잡아 보세요',
                        'No partner — explore and catch one in [ pokemon ]'), False, None))
    else:
        n, pt = st['box'][st['partner']]['id'], potion(st, t)  # 동료 줄엔 물약 병(2026-12-14 사용자 — 동료 진화 게이지 대신)
        lines.append((L(f'동료 {name(n)} · 물약 {fmt_tok(pt)}/{fmt_tok(POTION_MAX)}', f'Partner {name(n)} · potion {fmt_tok(pt)}/{fmt_tok(POTION_MAX)}'),
                      pt >= POTION_MAX, pt / POTION_MAX))
    k = tickets(st, t)
    nxt = fmt_tok(ENCOUNTER_EVERY - t % ENCOUNTER_EVERY)
    extra = L('야생 포켓몬이 기다리는 중!', 'A wild Pokémon is waiting!') if st['wild'] else \
        L(f'탐색 {k}회 가능', f'{k} explore{"" if k == 1 else "s"} ready') if k > 0 else \
        L(f'다음 탐색까지 {nxt}', f'next explore in {nxt}')
    lines.append((f'{dex_text(st)} · {extra}', bool(st['wild'] or k > 0), None))
    said = speech(st, t, awake=awake)
    if said:  # ' · ' 는 허브가 줄을 나누는 표시라 쓰지 않는다
        lines.insert(1, ('💬 ' + said[0].replace(' · ', ', '), 'warn' if said[1] else False, None))
    return lines


def partner_id(root=ROOT):
    """허브에 그림을 띄울 동료의 번호 — 없으면 None."""
    return partner_id_of(load(root))


def partner_id_of(st):
    if st['partner'] is None:
        return None
    return art_of(st['box'][st['partner']])


def has_shiny(st, n):
    """이 종·모습의 이로치를 가졌나 — 이로치 기록(st['shiny'])은 종 번호뿐이라, 리전폼·특수 모습은 가방에서 본다.
    shortcut: 다른모습을 도구로 되돌리면 그 모습의 이로치 표시도 사라진다 — 영구히 남기려면 모습별 이로치 기록을 따로 둔다."""
    return n in st['shiny'] or any(m['id'] == n and m.get('shiny') for m in st['box'])


def art_of(m):
    """가방 항목(또는 번호) → 그림 번호: 이로치면 이로치 그림, 리전폼·합체·특수 모습이면 'form:번호'(번호가 이로치 자리와 겹쳐서) —
    이로치 리전폼·합체·특수 모습은 'form:shiny/번호'(PokeAPI 에 이로치 그림이 있다)."""
    n, shiny = (m['id'], m.get('shiny')) if isinstance(m, dict) else (m, False)
    if n in FORMS or n in FUSIONS or n in SPECIALS:
        return f'form:shiny/{n}' if shiny else f'form:{n}'
    return n + (_pokedata.SHINY if shiny else 0)


# ── 화면 ──
INFO = {}  # 도감 상세(_pokedata.DETAIL) — 상세 화면을 처음 열 때 읽는다
KITTY = SIXEL = False  # 진짜 그림을 놓을 수 있나 — __main__ 이 curses 를 켜기 전에 _gfx 로 정한다


def battle_info(st, n):
    """도감 상세의 배틀 정보 줄들 — 종족값(합계)과 가방에서의 레벨, 약점(×4 는 따로), 반감·무효. 데이터가 없으면 [].
    배틀 데이터는 체육관을 처음 열 때 받는다 — 아직 안 받았으면 여기서는 받지 않고 안내만."""
    d = _battle.load() if not BATTLE_DATA else BATTLE_DATA[0]
    if d and not BATTLE_DATA:
        BATTLE_DATA.append(d)
    if not d:
        return [L('배틀 정보는 체육관을 한 번 열면 보인다.', 'Open the gyms once to see battle stats.')]
    if (n in FORMS or n in SPECIALS) and n not in d['stats']:  # 리전폼 자료를 넣기 전에 받은 파일 — 한 번 다시 받는다
        try:
            d = BATTLE_DATA[0] = _battle.ensure()
        except Exception:  # 네트워크 오류 — 배틀 정보 없이
            return []
    if n not in d['stats'] or n not in d['types']:
        return []
    bs = d['stats'][n]
    lvs = [box_level(m) for m in st['box'] if m['id'] == n]
    head = L('종족값 ', 'Stats ') + ' '.join(f'{k}{v}' for k, v in zip(L('H 공 방 특공 특방 S', 'H A B C D S').split(), bs)) + \
        f' ({sum(bs)})' + (L(f' · 가방 Lv{max(lvs)}', f' · bag Lv{max(lvs)}') if lvs else '')
    tn = lambda t: L(*d['tnames'].get(t, ['?', '?']))  # noqa: E731
    f = {t: _battle.factor(d, t, d['types'][n]) for t in range(1, 19)}
    weak = [tn(t) + ('(×4)' if f[t] >= 4 else '') for t in sorted(f, key=lambda t: -f[t]) if f[t] > 1]
    resist = [tn(t) for t in f if 0 < f[t] < 1]
    immune = [tn(t) for t in f if f[t] == 0]
    # 항목 이름과 목록은 붙는 빈칸(\xa0)으로 — 접을 때 '무효'와 '독'이 다른 줄로 갈라지지 않게(fold 는 '·' 뒤에서 접는다)
    return [head, L('약점\xa0', 'Weak\xa0') + ('·'.join(weak) or L('없음', 'none')),
            L('반감\xa0', 'Resist\xa0') + ('·'.join(resist) or L('없음', 'none')) + (L(' · 무효\xa0', ' · Immune\xa0') + '·'.join(immune) if immune else '')]


BATTLE_DATA = []  # battle.json 을 한 번만 읽어 둔다


def draw_info(scr, st, n, h, w, gold):
    """도감 상세: 이름 · 분류 · 타입, 잡았으면 키 · 몸무게 · 설명, 아래에 그림(이로치를 잡았으면 보통·이로치 나란히).
    그림은 Sixel·Kitty 가 되면 원본 도트로 — 놓을 그림 (방식, y, x, 키, 데이터, 칸, 줄)을 돌려주고, 화면을 그린 뒤 놓는다."""
    if not INFO or (n in FORMS or n in SPECIALS) and str(n) not in INFO:  # 리전폼 자료가 없는 옛 파일이면 ensure_detail 이 다시 받는다
        put(scr, 1, 1, L('PokeAPI 에서 도감 상세를 받는 중…', 'Downloading Pokédex details from PokeAPI…'), curses.A_DIM)
        scr.refresh()
        try:
            with open(_pokedata.ensure_detail(), encoding='utf-8') as f:
                INFO.update(json.load(f))
            scr.move(1, 0)
            scr.clrtoeol()  # '받는 중…' 글자가 이름 줄에 남지 않게
        except Exception as e:  # 네트워크 오류 등 — 죽지 말고 보여 준다
            put(scr, 2, 1, f'{type(e).__name__}: {e}')
            return
    form, spec = FORMS.get(n), SPECIALS.get(n)  # 리전폼·특수 모습 — 타입·키·몸무게·종족값은 그 모습 것, 도감 설명은 없다
    d, sh, caught, unseen = INFO.get(str(n)), has_shiny(st, n), have_kind(st, n), not have_seen(st, n)  # 못 봤으면 실루엣(2026-11-11 사용자)
    bag = collections.Counter(m['id'] for m in st['box'])
    state = L('못 봄', 'not seen') if unseen else (L('만듦', 'made') if spec else L('잡음', 'caught')) if caught else L('봄', 'seen')
    put(scr, 1, w - 1 - memo_w(state), state, curses.A_DIM)
    end = w - 2 - memo_w(state)
    tags = [f'No.{sp(n):04d}', L('리전폼', 'Regional form') if form else L('특수 모습', 'Special form') if spec else L(f'{gen(n)}세대', f'Gen {gen(n)}')] + \
        ([L('/'.join(d[2]), '/'.join(d[3]))] if d and not unseen else [])
    x = put(scr, 1, 1, fit('???' if unseen else ('✨' if sh else '') + name(n), end - 1), curses.A_DIM if unseen else gold if sh else curses.A_BOLD)
    put_tags(scr, 1, x + 2, [(tg, curses.A_DIM) for tg in tags], end)
    if unseen:  # 실루엣과 얻는 법만
        ok, art = info_pic(scr, art_of(n), 2, 3, 1, 12, 2 * STAGE_ROWS, _pokedata.img_id(art_of(n)))
        y = 3
        for label, text in dex_ways(st, n, bag):
            put(scr, y, 15, label, curses.A_DIM)
            y = para(scr, y, text, w, x=26)
        note = f'{form_note(n)}. ' if spec else ''
        para(scr, max(y, 3 + STAGE_ROWS) + 1, note + L('만나면 이름·타입·설명이 드러난다.', 'Meet it to reveal its name, type and entry.') if not spec else
             note + L('만들면 드러난다.', 'Make it to reveal it.'), w, curses.A_DIM)
        return art if ok else None
    two = w >= 56  # 좁으면 상자를 한 줄로 쌓고, 안 들어가는 것부터 접는다
    lw = (w - 2) // 2 if two else w - 2
    sids = [art_of(n)] + ([art_of({'id': n, 'shiny': True})] if sh else [])  # 이로치를 잡았으면 나란히(2026-11-09 사용자) — 리전폼은 'form:번호'(2026-11-12)
    info_box(scr, 2, 1, lw, L('모습', 'Looks'), [], STAGE_ROWS)
    half, art = (lw - 4) // len(sids), None
    for k, sid in enumerate(sids):
        ok, a = info_pic(scr, sid, False, 3, 3 + k * half, half, 2 * STAGE_ROWS, _pokedata.img_id(sid))
        if not ok:
            put(scr, 3, 3, L('그림 받는 중…', 'Loading the picture…'), curses.A_DIM)
        art = join_art(art, a)
    iw = lw - 4  # 상자 안 글 폭
    if not caught:
        right = (L('얻는 법', 'How to get it'), [(ln, 0) for _, text in dex_ways(st, n, bag) for ln in fold(text, iw)] +
                 [(ln, curses.A_DIM) for ln in fold(L('잡으면 상성이 보인다', 'Catch it for matchups'), iw)])
        info_box(scr, 2 if two else 4 + STAGE_ROWS, 1 + lw if two else 1, lw, *right, STAGE_ROWS)
        return art
    if form:
        res = [(ln, 0) for ln in fold(form_note(n), iw)]
    else:
        r, goals = st.get('research', {}).get(str(n), {}), {k: v for k, v in research_goals(n).items() if v}
        nm = {'c': L('잡기', 'Catch'), 'e': L('진화', 'Evolve'), 'm': L('만들기', 'Make'), 'w': L('배틀 승리', 'Wins')}
        res = [(cell(nm[k], 10) + bar(r.get(k, 0) / v, 9) + cell(f'{min(r.get(k, 0), v)}/{v}', iw - 19, True), 0) for k, v in goals.items()]
        res += [(L('★ 연구 완료', '★ Research done'), curses.A_BOLD)] if research_done(st, n) else \
            [('', 0)] * (len(res) < 3) + [(L(f'모두 채우면 슈퍼볼 {RESEARCH_PRIZE[1]}개', f'Finish for {RESEARCH_PRIZE[1]} Great Balls'), curses.A_DIM)]
    ms = [m for m in st['box'] if m['id'] == n]
    mine = [(L(f'{len(ms)}마리 · Lv{max(map(box_level, ms))} · {max(map(iv_pct, ms))}%', f'{len(ms)} · Lv{max(map(box_level, ms))} · {max(map(iv_pct, ms))}%') if ms else
             L('가방에 없다', 'None in the bag'), 0)]
    if d:
        mine += [(L(f'키 {d[4] / 10:g}m · 몸무게 {d[5] / 10:g}kg', f'{d[4] / 10:g} m · {d[5] / 10:g} kg'), curses.A_DIM)] + \
            ([(L(d[0], d[1]), curses.A_DIM)] if L(d[0], d[1]) else [])
    bi = battle_info(st, n)  # [종족값 · 약점 · 반감/무효] — 자료가 없으면 안내 한 줄이나 []
    match = [(ln, 0 if j == 1 else curses.A_DIM) for j, text in enumerate(bi) if j or len(bi) == 1
             for part in text.replace(L(' · 무효', ' · Immune'), L('\n무효', '\nImmune')).split('\n') for ln in fold(part, iw)]
    boxes = [(L('연구', 'Research') if not form else L('이 모습', 'This form'), res), (L('가방', 'Bag'), mine)] + ([(L('상성', 'Matchups'), match)] if match else [])
    if two:
        info_box(scr, 2, 1 + lw, lw, *boxes[0], STAGE_ROWS)
        y, rows = 4 + STAGE_ROWS, max(len(b[1]) for b in boxes[1:])
        for k, b in enumerate(boxes[1:]):
            info_box(scr, y, 1 + k * lw, lw, *b, rows)
        y += rows + 2
    else:
        y = 4 + STAGE_ROWS
        for title, lines in boxes:
            if y + len(lines) + 2 <= h - 1:
                y = info_box(scr, y, 1, lw, title, lines, len(lines))
    if len(bi) > 1 and y + 3 <= h - 1:
        bs = BATTLE_DATA[0]['stats'][n]
        y = info_box(scr, y, 1, 2 * lw if two else lw, L(f'종족값 합 {sum(bs)}', f'Base stats {sum(bs)}'),
                  [(fit(' '.join(L(f'{a}{v}', f'{b}{v}') for a, b, v in zip(STAT_KO, STAT_EN, bs)), (2 * lw if two else lw) - 4), 0)], 1)
    text = (L(d[6], d[7]) if d else '') or (form_note(n) + '.' if spec else '')
    for ln in fold(text, w - 2)[:max(0, h - 1 - y)] if text else []:
        put(scr, y, 1, ln)
        y += 1
    return art


def info_pic(scr, sid, gray, y, x, width, room, key):
    """도감 상세 그림 하나를 (y, x) 부터 width 칸 · room 줄 안 가운데에 — (받았나, 놓을 그림 또는 None).
    Sixel·Kitty 는 놓을 그림을 돌려주고, 아니면 ▀▄ 칸으로 바로 그린다. key 는 Kitty 이미지 번호의 바탕.
    그림은 남은 줄의 절반 높이 — 가로·세로가 절반이라 넓이 1/4(2026-11-10 사용자: 24줄 패널에서 23칸×11줄이 너무 컸다)."""
    room = max(2, room // 2)
    if SIXEL:  # 원본 도트를 정수 배로 — ▀▄ 칸은 평균·256색이라 흐리고 색이 틀렸다(2026-10-21)
        cw_, ch_ = _gfx.cell_px()
        # 그림이 바깥 터미널 아래 끝을 넘으면 터미널 전체가 밀려 올라갔다(2026-10-21 실제 화면). 칸 크기를 잘못 알아
        # 두 배로 그려져도 넘지 않게, 남은 줄의 절반 · 최대 8줄로.
        below = _gfx.rows_below(y)
        room = max(0, min(room, 8, (below - 1) // 2 if below else room))
        if room < 2:  # 위에서 절반으로 줄였으니 2줄까지는 그린다(3줄 기준이면 작은 패널에서 그림이 사라졌다)
            return True, None
        six = _pokedata.sprite_sixel_fit(sid, gray, int(width * cw_), int(room * ch_))
        if not six:
            return False, None
        cols, rows = math.ceil(six[1] / cw_), math.ceil(six[2] / ch_)
        return True, ('six', y, x + max(0, (width - cols) // 2), (sid, gray, width, room), six[0], cols, rows)
    if KITTY:
        png = _pokedata.sprite_png(sid, gray)
        if not png:
            return False, None
        cols = _gfx.kitty_cols(png[1], png[2], room)
        while cols > width and room > 1:  # 나란히 놓으면 폭이 절반 — 칸을 넘지 않게 줄인다
            room -= 1
            cols = _gfx.kitty_cols(png[1], png[2], room)
        return True, ('kitty', y, x + max(0, (width - cols) // 2), key * 3 + gray, png[0], cols, room)
    if curses.COLORS >= 256:
        grid = _pokedata.sprite(sid, room * 2, width - 2)
        if not grid:
            return False, None
        _pokedata.draw_sprite(scr, y, x + max(0, (width - len(grid[0])) // 2), grid, gray)
    return True, None

SHOWCASE_MAX = 12  # 2026-11-05 사용자: 메인 맨 위 한 줄에 12개까지 — 2026-12-14 부터 둘째 줄(첫 줄은 도감 훈장 자동)
# 훈장 → PokeAPI 도구 그림(sprites/items/<이름>.png) — 2026-10-21 미리보기로 보여 드린 짝. 지방 정복은 그 지방 이야기의
# 상징물(처음엔 8관 배지 그림을 썼더니 훈장과 배지가 같은 그림이 됐다).
MEDAL_ART = {'catch_ball': 'poke-ball', 'catch_super': 'great-ball', 'catch_hyper': 'ultra-ball', 'catch_master': 'master-ball',
             'trade_poke': 'lapoke-ball', 'trade_super': 'lagreat-ball', 'trade_hyper': 'laultra-ball', 'trade_master': 'premier-ball',
             'trade_bp': 'beast-ball', **{f'gen{g}': f'shiny-charm-{g}' for g in range(1, 10)},  # 세대 완성 = 빛나는 부적 + 금색 로마 숫자(_pokedata.charm_numeral, 2026-11-09 사용자)
             'shiny1': 'star-piece', 'shiny5': 'comet-shard', 'legend': 'red-chain', 'myth': 'gracidea',
             'evo1': 'rare-candy', 'final10': 'exp-share', 'conquer1': 'poke-flute', 'conquer2': 'rainbow-wing', 'conquer3': 'red-orb',
             'conquer4': 'adamant-orb', 'conquer5': 'light-stone', 'conquer6': 'zygarde-cube', 'conquer7': 'sun-flute',
             'conquer8': 'rusted-sword', 'conquer9': 'scarlet-book', 'champ1': 'relic-copper', 'champ2': 'relic-silver',
             'champ3': 'relic-gold', 'champ4': 'relic-vase', 'champ5': 'relic-band', 'champ6': 'relic-statue',
             'champ7': 'pearl-string', 'champ8': 'big-pearl', 'champ9': 'relic-crown',
             'form1': 'galarica-twig', 'form_all': 'galarica-wreath', 'fuse1': 'dna-splicers',
             'research1': 'scope-lens', 'research10': 'poke-radar', 'research50': 'old-amber', 'alpha1': 'kings-rock',
             'raid1': 'wishing-piece', 'mega1': 'mega-ring', 'gmax1': 'dynamax-band',
             'tower7': 'choice-band', 'tower21': 'choice-scarf', 'tower49': 'choice-specs', 'tower100': 'leftovers'}


def art_id(key):
    """훈장 번호 또는 체육관 배지('gym:세대-관') → 그림 번호(_pokedata). 리전폼 그림('form:번호')은 그대로."""
    if key.startswith(('form:', 'ribbon:', 'mark:')):
        return key
    if key.startswith('gym:'):
        g, i = map(int, key[4:].split('-'))
        return _pokedata.BADGE + _battle.GYMS[g][i][1]
    return 'item:' + MEDAL_ART[key]


def owned(st, key):
    """그 훈장·배지를 가졌나."""
    return key in st.get('gym', {}) if key.startswith('gym:') else key in st['badges']


def badge_art(st, keys, y, x, rows, per_row=0):
    """훈장·배지 그림들을 한 장으로 (y, x) 에 rows 줄 높이로 놓을 그림(per_row 를 주면 그 개수씩 줄을 나눠 쌓는다)
    — main 이 화면을 그린 뒤 놓는다. 못 그리면 None."""
    if not keys or not (SIXEL or KITTY):
        return None
    ids = [art_id(k) for k in keys]
    cw_, ch_ = _gfx.cell_px()
    img = _pokedata.strip_image(ids, int(rows * ch_), 'six' if SIXEL else 'png', per_row)
    if not img:
        return None
    cols = math.ceil(img[1] / cw_)
    if SIXEL:
        return ('six', y, x, ('badges', tuple(ids), rows, per_row), img[0], cols, rows)
    return ('kitty', y, x, 100000 + zlib.crc32(repr((ids, per_row)).encode()) % 100000, img[0], cols, rows)


def bag_text(m, room):
    """가방·교환 목록 한 줄(표시 뒤) — 늘 '이름 Lv · 공 방 체 (%)'(도감번호·경험치는 빼기로, 2026-11-03 사용자).
    room 칸보다 길면 이름 끝을 '…'로 줄여 개체값이 늘 보이게 — 팔데아 켄타로스(블레이즈종)에서 잘렸다."""
    cw = lambda t: sum(map(memo.cw, t))  # noqa: E731
    nm = mon_name(m)
    tail = f' Lv{box_level(m)} · {iv_text(m, False)}'
    if cw(nm + tail) <= room:
        return nm + tail
    while nm and cw(nm + '…' + tail) > room:
        nm = nm[:-1]
    return nm + '…' + tail


def mon_art(n, y, w, x=1, rows=2, max_cols=None, flip=False):
    """메인 화면의 포켓몬 그림(동료·팀 칸) — 그림 번호 n 을 (y, x) 에 화면에서 rows 줄로 보이게. Sixel 은 실제로
    SIXEL_SCALE 배 크게 그려지니 그만큼 작게 요청한다. max_cols 칸을 넘으면 줄인다. 못 놓거나 좁으면 None."""
    if n is None or w < 44 or rows < 1 or not (SIXEL or KITTY):
        return None
    cw_, ch_ = _gfx.cell_px()
    if SIXEL:
        six = _pokedata.sprite_sixel(n, False, max(ch_ // 2, int(rows * ch_ / SIXEL_SCALE)), flip)
        return six and ('six', y, x, ('mon', n, y, x, rows, flip), six[0], math.ceil(six[1] / cw_), rows)
    png = _pokedata.sprite_png(n, flip=flip)  # 같은 포켓몬이 두 칸에 있어도 따로 놓이게 자리도 번호에
    if not png:
        return None
    cols = _gfx.kitty_cols(png[1], png[2], rows)
    while max_cols and cols > max_cols and rows > 1:
        rows -= 1
        cols = _gfx.kitty_cols(png[1], png[2], rows)
    return ('kitty', y, x, 400000 + (_pokedata.img_id(n) * 2 + flip) % 100000 * 10 + (y * 7 + x + rows) % 10, png[0], cols, rows)


SIDE_W = 14  # 메인 화면 오른쪽 버튼 열 폭
TEAM_ART_MAX = 10  # 팀 칸 그림의 가장 큰 높이(줄) — 실제로는 칸 폭(mon_art 의 max_cols)이 먼저 막는다


def wrap_widths(widths, w, start=1):
    """버튼 폭들을 w 칸 패널에 줄 단위로 나눈다 — [[번호…], …]. 한 줄에 안 들어가면 다음 줄로(좁은 패널에서 잘리지 않게)."""
    rows, x = [[]], start
    for i, bw in enumerate(widths):
        if rows[-1] and x + bw > w:
            rows.append([])
            x = start
        rows[-1].append(i)
        x += bw
    return rows if rows[0] else []


def team_layout(free, graphics=True, cap=TEAM_ART_MAX):
    """메인 화면 팀 3×2 가 쓸 수 있는 줄 수 free → (칸 높이, 그림 줄 수). 칸 = 그림 + 이름 + 개체값 (+ 남으면 빈 줄 하나).
    패널 크기에 맞춰 정한다(2026-11-05 사용자 — 고정 6줄이면 22줄 패널에서 아래 글이 잘렸다). 그림 놓을 자리가 없으면 글만 2줄.
    cap: 칸 폭으로 그릴 수 있는 그림 높이 — 폭이 먼저 막히면 그만큼만 잡아 그림과 이름 사이가 벌어지지 않게."""
    ch = free // 2
    if not graphics or ch < 3:
        return 2, 0
    art = min(TEAM_ART_MAX, cap, ch - 2)
    return min(ch, art + 3), art


def memo_w(text):
    return sum(map(memo.cw, text))


def fit(text, width):
    """text 를 width 칸 안으로 — 넘치면 끝을 '…'로."""
    if memo_w(text) <= width:
        return text
    while text and memo_w(text + '…') > width:
        text = text[:-1]
    return text.rstrip() + '…'


def box_button(scr, y, x, width, label, a, btns, navbtns, tall=True, attr=curses.A_BOLD, heavy=False):
    """네모 버튼 하나 — tall 이면 상자(글 줄 수 + 2줄), 아니면 첫 글 한 줄. label 의 줄바꿈은 여러 줄. heavy 는 굵은 테두리(주 버튼).
    클릭은 상자 전체. navbtns 의 글은 줄 목록 — 고르면 그 줄들이 반전된다. 다음 y."""
    inner = width - 2
    v = '┃' if heavy else '│'
    lines = []
    for lab in label.split('\n')[:None if tall else 1]:
        lab = fit(lab, inner)
        pad = inner - memo_w(lab)  # 한글은 2칸 — str.center 는 글자 수로 맞춰 어긋난다
        lines.append(v + ' ' * (pad // 2) + lab + ' ' * (pad - pad // 2) + v)
    hh = len(lines) + 2 if tall else 1
    if tall:
        put(scr, y, x, ('┏' + '━' * inner + '┓') if heavy else ('┌' + '─' * inner + '┐'), 0 if heavy else curses.A_DIM)
        put(scr, y + hh - 1, x, ('┗' + '━' * inner + '┛') if heavy else ('└' + '─' * inner + '┘'), 0 if heavy else curses.A_DIM)
    for j, line in enumerate(lines):
        put(scr, y + tall + j, x, line, attr)
    btns.extend((r, x, x + width - 1, a) for r in range(y, y + hh))
    navbtns.append((y + tall, x, x + width - 1, a, lines))
    return y + hh


def side_buttons(scr, side, x0, y, h, btns, navbtns):
    """오른쪽 네모 버튼 열 — 줄이 넉넉하면 상자, 모자라면 1줄씩. side: [(글, act)]."""
    tall = h - 1 - y >= sum(len(lb.split('\n')) + 2 for lb, _ in side)
    for label, a in side:
        y = box_button(scr, y, x0, SIDE_W - 1, label, a, btns, navbtns, tall)


BALL_ORDER = [('cherish', '프레셔스볼', 'Cherish'), ('ball', '몬스터볼', 'Poké'), ('super', '슈퍼볼', 'Great'), ('hyper', '하이퍼볼', 'Ultra'), ('master', '마스터볼', 'Master')]


def ball_choices(st):
    """만남 화면 ② — [(볼, 개수, 던질 수 있나)]. 레이드는 레이드볼만, 전설·환상은 프레셔스볼·하이퍼볼·마스터볼만."""
    w = st['wild']
    if w.get('raid'):
        return [('ball', w['balls'], w['balls'] > 0)]
    legend = DEX[w['id']][5]
    out = [('cherish', w['cherish'], w['cherish'] > 0)] if 'cherish' in w else []  # 프레셔스볼은 맨 위 — default_ball 이 먼저 고른다(2026-12-15 사용자)
    for kind, *_ in BALL_ORDER[1:]:
        k = w['balls'] + st['balls'] if kind == 'ball' else st[kind]  # 만날 때 받은 볼과 가진 볼을 합쳐 — 받은 3개만 보이다 351 로 뛰었다(2026-12-21)
        out.append((kind, k, k > 0 and not (legend and kind in ('ball', 'super'))))
    return out


def default_ball(st, now=None):
    """고른 볼 — now 를 그대로 쓸 수 있으면 그것, 아니면 던질 수 있는 가장 싼 볼(마스터볼은 저절로 고르지 않는다)."""
    ok = [kind for kind, _, can in ball_choices(st) if can]
    if now in ok:
        return now
    return next((kind for kind in ok if kind != 'master'), None)


SIXEL_SCALE = 1.6  # 이 터미널은 Sixel 을 알려 준 칸보다 이만큼 크게 그린다 — 8줄로 놓은 가이오가가 13줄로 보였다(2026-11-05 스크린샷)


def big_art(n, cy, cx, rows, max_cols=None):
    """만남 화면 ① 그림 — 화면에 실제로 보일 크기의 가운데가 (cy, cx) 에 오게, rows 줄 높이로 요청해 놓는다.
    Sixel 은 실제로 SIXEL_SCALE 배 크게 그려지니 그만큼 왼쪽·위로 당긴다. 옆으로 넓은 포켓몬(가이오가)이 실제로 max_cols 칸을
    넘으면 높이를 줄인다. 못 놓으면 None."""
    if n is None or not (SIXEL or KITTY):
        return None
    cw_, ch_ = _gfx.cell_px()
    if SIXEL:
        six = _pokedata.sprite_sixel(n, False, int(rows * ch_))
        if not six:
            return None
        cols = math.ceil(six[1] / cw_)
        if max_cols and cols * SIXEL_SCALE > max_cols:
            px = max(ch_, int(rows * ch_ * max_cols / (cols * SIXEL_SCALE)))
            six, rows = _pokedata.sprite_sixel(n, False, px), px / ch_
            cols = math.ceil(six[1] / cw_)
        y, x = max(2, round(cy - rows * SIXEL_SCALE / 2)), max(1, round(cx - cols * SIXEL_SCALE / 2))
        return ('six', y, x, ('big', n, y, x, rows), six[0], cols, math.ceil(rows))
    png = _pokedata.sprite_png(n)
    if not png:
        return None
    cols = _gfx.kitty_cols(png[1], png[2], rows)
    if max_cols and cols > max_cols:
        rows = max(1, rows * max_cols // cols)
        cols = _gfx.kitty_cols(png[1], png[2], rows)
    return ('kitty', max(2, cy - rows // 2), max(1, cx - cols // 2), 500000 + _pokedata.img_id(n) % 100000, png[0], cols, rows)


WHEEL_STEP = 3  # 휠 한 번에 움직이는 줄
WHEEL_VIEWS = ('trade', 'change', 'dex', 'badges', 'gyms', 'slotpick', 'bag', 'use', 'raids', 'trainer')  # 휠을 받는 목록 화면


def list_step(i, n, key, step=1, page=10):
    """목록 커서 이동 — ↑↓ 한 칸은 끝에서 반대쪽 끝으로 넘어가고(2026-12-08 사용자), 휠(step>1)·PgUp/PgDn 은 끝에서 멈춘다.
    n 은 마지막으로 그린 줄 수(0 이면 아직 모름 — 넘기지 않고 그대로 움직인다, 그릴 때 잘린다)."""
    d = {curses.KEY_UP: -step, curses.KEY_DOWN: step, curses.KEY_PPAGE: -page, curses.KEY_NPAGE: page}.get(key, 0)
    if n > 0 and step == 1 and key in (curses.KEY_UP, curses.KEY_DOWN):
        return (i + d) % n
    return max(0, min(n - 1, i + d)) if n > 0 else i + d


B5 = getattr(curses, 'BUTTON5_PRESSED', 0)  # 아래 휠 — 리눅스 ncurses(마우스 v2)엔 있고 macOS ncurses 6.0(v1)엔 없다


def wheel_dir(mb, pos, last, b5=B5):
    """마우스 이벤트 → 휠 -1(위) · 1(아래) · 0. BUTTON5 가 없는 v1 에선 아래 휠이 REPORT_MOUSE_POSITION 으로 오는데 마우스
    움직임도 같은 비트라, 자리(pos)가 직전 이벤트(last)와 같을 때만 휠로 — 움직임은 칸이 바뀔 때만 온다. 전엔 움직임마다 목록
    커서가 3칸씩 내려가 알 목록에서 엉뚱한 종(무장조 → 무우마)을 품었다(2026-12-11 사용자). BUTTON5 가 있으면 위치 알림을 아예 안 켠다."""
    if mb & (curses.BUTTON1_PRESSED | curses.BUTTON1_CLICKED):
        return 0
    if mb & curses.BUTTON4_PRESSED:
        return -1
    if b5:
        return 1 if mb & b5 else 0
    return 1 if mb & curses.REPORT_MOUSE_POSITION and pos == last else 0


def wild_ball_step(st, picked, key):
    """만남 화면 ↑↓ — 던질 볼을 바로 위·아래 것으로(던질 수 있는 것만, 끝에서 멈춤). 포커스는 [던지기]·[도망]에 그대로 —
    전엔 ↑ 로 볼 목록에 올라가 고른 뒤 다시 [던지기]로 내려와야 했다(2026-11-10 사용자)."""
    ok = [kind for kind, _, can in ball_choices(st) if can]
    if not ok:
        return picked
    i = ok.index(picked) if picked in ok else 0
    return ok[max(0, min(len(ok) - 1, i + (-1 if key == curses.KEY_UP else 1)))]


def move_geo(btns, focus, key):
    """메인 화면 방향키 — ↑↓ 는 같은 열(가로가 겹치는 버튼)에서 위·아래, ←→ 는 왼·오른쪽에서 높이가 가장 가까운 것.
    팀 칸과 오른쪽 버튼 열 사이를 ←→ 로 오간다. btns: [(y, x, 끝, act, 글)]."""
    if not btns:
        return focus
    cur = next((b for b in btns if b[3] == focus), btns[0])
    y, x, e = cur[0], cur[1], cur[2]
    if key in (curses.KEY_UP, curses.KEY_DOWN):
        down = key == curses.KEY_DOWN
        cands = [b for b in btns if (b[0] > y if down else b[0] < y) and b[1] < e and b[2] > x and b[3] != 'close']  # [닫기]는 q·클릭으로만
        if not cands:  # 버튼 열은 한 바퀴 돈다 — 주 버튼 ↑ 는 체육관, 체육관 ↓ 는 주 버튼(2026-12-22 사용자)
            ring = {'explore': 'gyms', 'encounter': 'gyms'} if not down else {'gyms': next((b[3] for b in btns if b[3] in ('explore', 'encounter')), None)}
            to = ring.get(cur[3])
            return to if any(b[3] == to for b in btns) else cur[3]
        return min(cands, key=lambda b: (abs(b[0] - y), abs(b[1] - x)))[3] if cands else cur[3]
    right = key == curses.KEY_RIGHT
    cands = [b for b in btns if (b[1] > x if right else b[1] < x) and b[3] not in (cur[3], 'close')]  # → Enter 로 게임이 닫혔다(2026-12-22 사용자)
    return min(cands, key=lambda b: (abs(b[0] - y), abs(b[1] - x)))[3] if cands else cur[3]


def typed_char(key):
    """getkey 값이 검색어에 넣을 글자인가 — 방향키·Enter 같은 curses 특수키(KEY_MIN~KEY_MAX)와 제어 문자는 아니다.
    전엔 방향키(259 = 'ă')도 '출력 가능한 글자'로 판정돼 검색어에 들어갔다(2026-11-05)."""
    return 32 < key < 0x110000 and not curses.KEY_MIN <= key <= curses.KEY_MAX and chr(key).isprintable()


def pick_list(st, query='', sort=1):
    """팀 칸에 넣을 후보 가방 번호들 — 이름에 query 가 든 것, SORTS[sort] 순(처음은 레벨 높은 것부터)."""
    q = query.lower()
    return [i for i in bag_order(st, None, sort) if q in name(st['box'][i]['id']).lower() or q in st['box'][i].get('nick', '').lower()]


def slot_rows(st, k, query='', sort=1):
    """팀 k 번째 자리 고르기 목록 — 후보들, 그 자리가 차 있고 찾는 중이 아니면 맨 끝에 None(비우기).
    비우기를 맨 위에 두었더니 이름을 치고 바로 Enter 하면 넣는 대신 빠졌다(2026-11-05)."""
    filled = k >= 0 and k < len([j for j in st.get('team', []) if j < len(st['box'])])  # k == -1 은 동료 고르기
    rows = [i for i in pick_list(st, query, sort) if k != -2 or not st['box'][i].get('companion')]  # 환생 고르기엔 새 동행만 — 지난 동행은 저절로 간다
    return rows + ([None] if filled and not query else [])


def set_slot(st, k, i):
    """팀 k 번째 자리에 가방 i 번째를(None 이면 비우기) — 이미 팀에 있으면 두 자리를 맞바꾼다. 결과 메시지."""
    team = [j for j in st.setdefault('team', []) if j < len(st['box'])]
    if i is None:
        if k < len(team):
            gone = team.pop(k)
            st['team'] = team
            return L(f'{name(st["box"][gone]["id"])}(을)를 팀에서 뺐다.', f'Took {name(st["box"][gone]["id"])} off the team.')
        return ''
    if i in team:
        j = team.index(i)
        if k < len(team):
            team[j], team[k] = team[k], team[j]
        st['team'] = team
        return L(f'{name(st["box"][i]["id"])}의 자리를 옮겼다.', f'Moved {name(st["box"][i]["id"])}.')
    if k < len(team):
        team[k] = i
    elif len(team) < _battle.TEAM_MAX:
        team.append(i)
    st['team'] = team
    return L(f'{name(st["box"][i]["id"])}(을)를 팀에 넣었다.', f'{name(st["box"][i]["id"])} joined the team.')


def egg_art(km, y, w):
    """알 그림 한 줄 높이 — (y, 1). 직접 그린 그림(_pokedata.egg_px)이라 받을 것이 없다. 못 놓거나 좁으면 None."""
    if w < 44 or not (SIXEL or KITTY):
        return None
    cw_, ch_ = _gfx.cell_px()
    img = _pokedata.egg_image(km, int(ch_), 'six' if SIXEL else 'png')
    cols = math.ceil(img[1] / cw_)
    return ('six', y, 1, ('egg', km, y), img[0], cols, 2) if SIXEL else ('kitty', y, 1, 300000 + km * 100 + y, img[0], cols, 1)  # 같은 종류 알이 둘이어도 따로 놓이게 줄도 번호에


def join_art(a, b):
    """그림 둘을 한 번에 놓을 하나로 — 화면엔 그림 자리가 하나뿐이라(장식 배지 + 동료). 하나가 None 이면 다른 하나."""
    if not a or not b:
        return a or b
    more = list(a[7]) if len(a) > 7 else []  # 셋째부터는 a 에 이미 붙은 것 뒤로
    if a[0] == 'six':  # 열쇠에 모두 담아야 어느 쪽이 바뀌어도 다시 놓인다
        return ('six', a[1], a[2], (a[3], b[3]), a[4], a[5], a[6], more + [(b[1], b[2], b[4])])
    return (*a[:7], more + [b[1:]])


def badge_goal(st, b):
    """못 받은 배지의 진행 (지금, 목표) — 셀 수 없는 것(첫 전설 등)은 None."""
    if b in BALL_GOALS:
        return ball_goal(st, b)
    if b.startswith('research'):
        return len(st.get('researched', [])), int(b[8:])
    if b.startswith('gen'):
        g = int(b[3:])
        return (sum(1 for n in st['caught'] if gen(n) == g), GEN_SIZE[g]) if g in GEN_SIZE else None
    if b.startswith('conquer'):
        return sum(f'gym:{b[7:]}-{i}' in st.get('gym', {}) for i in range(8)), 8
    if b == 'form_all':
        return (len(st.get('forms', [])), len(FORMS)) if FORMS else None
    return {'shiny1': (len(st['shiny']), 1), 'shiny5': (len(st['shiny']), 5), 'evo1': (st['evolved'], 1),
            'final10': (_final_evolved(st), 10),
            **{f'tower{k}': (st.get('tower', {}).get('best', 0), k) for k in (7, 21, 49, 100)}}.get(b)


def dex_medals(st):
    """메인 장식 첫 줄 — 받은 'N세대 완성' 훈장(= 빛나는 부적)을 세대 순으로. 고르지 않아도 받으면 걸린다(2026-12-14 사용자)."""
    return [f'gen{g}' for g in range(1, 10) if f'gen{g}' in st['badges']]


def draw_showcase(scr, st, y, w):
    """포켓몬 화면 맨 위(2026-12-14 사용자) — ① 도감 훈장(dex_medals, 자동 — 하나도 없으면 줄을 접는다) ② 훈장·체육관에서 고른 장식(SHOWCASE_MAX).
    그림은 글자 한 칸 높이(2026-10-21 사용자: 2줄은 너무 크다). (다음에 쓸 줄, 놓을 그림) — 그림을 못 그리면 글자로."""
    gens, shown = dex_medals(st), [b for b in st.get('showcase', []) if owned(st, b)]
    gap = 2 if SIXEL else 1  # Sixel 은 SIXEL_SCALE 배(1.6줄)로 그려져 한 줄 띄워야 다음 줄과 안 겹친다
    y2 = y + (gap if gens else 0)
    a1, a2 = badge_art(st, gens, y, 1, 1), badge_art(st, shown, y2, 1, 1)
    if gens and not a1:
        put(scr, y, 1, '✦' + ' '.join(ROMAN[int(b[3:])] for b in gens))
    if not shown:
        put(scr, y2, 1, fit(L('훈장·체육관에서 장식할 것을 고르세요', 'Pick medals or gym badges to show'), w - 2), curses.A_DIM)
    elif not a2:
        put(scr, y2, 1, fit('  '.join(badge_name(b) for b in shown), w - 2))
    return y2 + (gap if shown else 1), join_art(a1, a2)


MEDAL_GROUPS = [  # 훈장 화면 왼쪽 분류 (한국어, 영어, 훈장 번호 앞부분들) — 어디에도 안 맞는 새 훈장은 '기타'로
    ('볼 던지기', 'Throws', ('catch',)), ('도감', 'Pokédex', ('gen',)), ('이로치', 'Shinies', ('shiny',)),
    ('전설·환상', 'Legends', ('legend', 'myth')), ('진화', 'Evolution', ('evo', 'final')), ('볼 교환', 'Ball swaps', ('trade',)),
    ('지방 정복', 'Conquests', ('conquer',)), ('챔피언', 'Champions', ('champ',)),
    ('특수 모습', 'Forms', ('form', 'fuse', 'mega', 'gmax')), ('연구', 'Research', ('research',)),
    ('배틀·레이드', 'Battles', ('alpha', 'raid', 'tower'))]


def medals_near(st, k=3):
    """아직 못 받은 훈장 중 진행률이 높은 k 개 — 시작도 안 한 것과 아직 안 열린 세대는 뺀다."""
    og, out = opened_gen(st), []
    for b, _, _, _ in BADGES:
        g = re.fullmatch(r'(?:gen|conquer)(\d)', b)
        goal = None if owned(st, b) or g and int(g[1]) > og else badge_goal(st, b)
        if goal and goal[0] > 0:
            out.append((-goal[0] / goal[1], b))
    return [b for _, b in sorted(out, key=lambda x: x[0])[:k]]


def medal_groups(st):
    """훈장 화면 왼쪽 열 [(이름, [번호…])] — 있는 훈장을 다시 모은 셋(곧 받을 것 · 장식 중(체육관 배지 포함) · 받은 것), 그 아래 MEDAL_GROUPS
    분류(2026-11-05 사용자). 처음 열면 맨 위 '곧 받을 것' — 진행률 높은 셋, 셀 것이 없으면 접는다(2026-12-22 사용자)."""
    ids = [b for b, _, _, _ in BADGES]
    near = medals_near(st)
    out = [(L('곧 받을 것', 'Next up'), near)] if near else []
    out += [(L('장식 중', 'Showing'), [b for b in st.get('showcase', []) if owned(st, b)]), (L('받은 것', 'Earned'), [b for b in ids if b in st['badges']])]
    used = set()
    for ko, en, pre in MEDAL_GROUPS:
        grp = [b for b in ids if b.startswith(pre) and b not in used]
        used.update(grp)
        if grp:
            out.append((L(ko, en), grp))
    rest = [b for b in ids if b not in used]
    return out + ([(L('기타', 'Other'), rest)] if rest else [])


GYM_COST, LEAGUE_COST = 2, 4  # 체육관 · 사천왕 도전 1회에 쓰는 탐색 기회
# 레벨 상한 — 배틀 경험치로 오르는 레벨은 _battle.XP_LEVEL_CAP(40)까지였는데, 체육관·사천왕 상대는 세대마다 +5 라 6세대부터는
# 최종 진화형(최대 Lv79)으로도 챔피언(Lv88~103)을 넘을 수 없었다(2026-11-25 사용자). 열린 세대가 LV_BASE_GEN 을 넘을 때마다
# LV_PER_GEN 씩(5세대 52 · 9세대 64 → 최종 진화형 최대 Lv91 · Lv103). 쌓인 경험치는 상한을 넘어도 남아 있어 상한이 오르면 바로 오른다.
LV_PER_GEN, LV_BASE_GEN = 3, 1  # 2세대부터 세대마다 +3(2026-11-25 사용자)
LEVEL_CAP = [_battle.XP_LEVEL_CAP]  # 지금 저장의 상한 — load() 가 정한다(box_level 은 저장 없이 불리는 곳이 많다)


def level_cap(st):
    return _battle.XP_LEVEL_CAP + LV_PER_GEN * max(0, opened_gen(st) - LV_BASE_GEN)
GYM_WIN_XP, GYM_LOSE_XP = 60, 30  # 팀원마다 받는 배틀 경험치(이기면 + 체육관 순서 × 10)


def box_level(m):
    # 더 진화하지 않는 전설·환상은 3단계 최종 진화형과 같은 단계(+24) — 진화가 없어 최대 레벨이 24 낮아 전설이 약했다(2026-11-27 사용자)
    n = m['id']
    return _battle.level(2 if is_legend(n) and not evo_next(n) else depth(n), m.get('bxp', 0), LEVEL_CAP[0])


def team_of(st, g=None):
    """팀 [(가방 번호, 종, 레벨)] — 가방 순서가 아니라 넣은 순서. g 를 주면 그 세대 포켓몬만(체육관·사천왕 출전)."""
    return [(i, st['box'][i]['id'], box_level(st['box'][i])) for i in st.get('team', [])
            if i < len(st['box']) and (g is None or gen(st['box'][i]['id']) == g or st['box'][i].get('companion'))]


SORTS = [('도감번호', 'No.'), ('레벨', 'level'), ('개체값', 'IV'), ('이름', 'name')]  # 가방 정렬(Tab) — 0 이 기본


def bag_order(st, g=None, sort=0):
    """가방 번호들을 보이는 순서로 — g 세대만(None 이면 전체), SORTS[sort] 기준(레벨·개체값은 높은 것부터,
    이름은 지금 언어로 — 한글은 유니코드 순서가 곧 ㄱㄴㄷ 순). 같으면 도감번호, 그다음 잡은 순서."""
    box = st['box']
    by = [lambda m: 0, lambda m: -box_level(m), lambda m: -sum(iv_of(m)), lambda m: name(m['id']).lower()][sort]
    return sorted((i for i, m in enumerate(box) if g is None or gen(m['id']) == g), key=lambda i: (by(box[i]), box[i]['id'], i))


def fighters(st, team):
    """team_of 결과 → 배틀에 넣을 [(종, 레벨, 개체값[, HP 배수, 능력치 배수])] — 우두머리는 ALPHA_BOOST."""
    return [(n, lv, iv_of(st['box'][k])) + alpha_x(st['box'][k]) for k, n, lv in team]


def alpha_x(m):
    """배틀 튜플 꼬리 — 우두머리면 (HP 배수 1, ALPHA_BOOST), 아니면 ()."""
    return (1, ALPHA_BOOST) if m.get('alpha') else ()


def _drop(st, gone):
    """가방에서 gone(번호 집합)을 빼고 동료·팀 번호를 당겨 맞춘다. 옛 번호 → 새 번호 표."""
    where = {}
    for i in range(len(st['box'])):
        if i not in gone:
            where[i] = len(where)
    st['box'] = [m for i, m in enumerate(st['box']) if i not in gone]
    if st['partner'] is not None:
        st['partner'] = where[st['partner']]
    st['team'] = [where[i] for i in st.get('team', []) if i in where]
    return where


def change_options(st, i):
    """가방 i 번째가 바뀔 수 있는 모습들 [(모습, 재료, 할 수 있나, 못 하는 까닭)] — 재료는 ('mon', 가방 번호)(합체 상대) 또는
    ('item', 키). 레벨·경험치·개체값은 그대로 이어진다. 아이템(합체 도구 포함)은 쓰면 사라진다(2026-11-12 사용자).
    조건: 그 세대가 열림 · 기본 종 연구 완료(need_research) · 그 모습 아이템.
    합체·메가 등은 되돌릴 수 없다 — 모습 바꾸기(ALT_FORMS)만 바뀐 모습에 기본 모습으로 되돌리는 칸이 붙는다(같은 도구 하나 더)."""
    m, out, items = st['box'][i], [], st.get('items', {})
    for f, j in fuse_options(st, i):  # 합체 도구(그 합체 모습 것)가 있어야 — 연구 완료나 [교환]에서
        why = need_research(st, m['id']) or ('' if items.get(f'stone:{f}', 0) > 0 else L(f'{item_name(f"stone:{f}")} 없음', f'no {item_name(f"stone:{f}")}'))
        out.append((f, ('mon', j), not why, why))
    now_alt = m['id'] in ALT_FORMS
    for p, (s, kind, g, *_) in SPECIALS.items():
        if kind == 'fuse':  # 합체는 위에서(재료가 포켓몬)
            continue
        if kind == 'alt':  # 기본 모습에서, 또는 같은 종의 다른 모습에서(로토무 가전끼리)
            if p == m['id'] or sp(m['id']) != s or not (m['id'] == s or now_alt):
                continue
        elif (m['id'] not in ULTRA_BASE) if kind == 'ultra' else m['id'] != s:
            continue
        key = f'stone:{p}'
        if kind == 'gmax' and not items.get(key) and items.get('soup'):  # 그 모습 다이수프가 없으면 옛 범용 다이수프
            key = 'soup'
        why = L(f'{g}세대가 열리면', f'opens with Gen {g}') if opened_gen(st) < g else need_research(st, s) or \
            ('' if items.get(key, 0) > 0 else L('재료 없음', 'no material'))
        out.append((p, ('item', key), not why, why))
    if now_alt:  # 기본 모습으로 — 지금 모습의 도구로
        key = f'stone:{m["id"]}'
        has = st.get('items', {}).get(key, 0) > 0
        out.append((sp(m['id']), ('item', key), has, '' if has else L('재료 없음', 'no material')))
    iv, items = iv_of(m), st.get('items', {})  # 병뚜껑(배틀 타워 상) — 특훈: 은색은 고른 하나 +1, 금색은 고른 하나를 15로(2026-11-06 사용자)
    for kind, key in (('iv', 'cap'), ('ivmax', 'gcap')):
        out += [((kind, k), ('item', key), True, '') for k in range(6) if iv[k] < 15 and items.get(key, 0) > 0]
    return out


def need_research(st, s):
    """특수 모습으로 바꾸려면 기본 종(합체는 본체) 연구를 마쳐야 한다(2026-11-12 사용자) — 못 했으면 까닭, 했으면 ''."""
    return '' if s in st.get('researched', []) else L(f'{name(s)} 연구를 마치면', f'finish {name(s)}\'s research')


def opt_name(f):
    """바꾸기 화면 한 칸의 이름 — 모습 번호면 그 이름, ('iv', k) 면 은색 특훈('공 +1'), ('ivmax', k) 면 금색('공 15로')."""
    if isinstance(f, tuple):
        ko, en = ('HP', '공격', '방어', '특공', '특방', '스피드')[f[1]], ('HP', 'Attack', 'Defense', 'Sp. Atk', 'Sp. Def', 'Speed')[f[1]]
        return L(f'{ko} +1', f'{en} +1') if f[0] == 'iv' else L(f'{ko} 15로', f'{en} to 15')
    return name(f)


def cap_max(st, i, f):
    """은색 병뚜껑을 그 능력치에 한 번에 쓸 수 있는 개수 — 15까지 남은 칸과 가진 개수 중 작은 쪽(2026-11-10 사용자)."""
    return max(0, min(15 - iv_of(st['box'][i])[f[1]], st.get('items', {}).get('cap', 0)))


def change(st, i, k, n=1):
    """change_options 의 k 번째로 바꾼다 — 바뀐 모습 번호 · 못 하면 None. 가방 번호가 당겨질 수 있다(합체 상대가 빠지면).
    n: 은색 병뚜껑을 그 능력치에 몇 개 쓰나(1 ~ cap_max) — 능력치마다 하나씩 되풀이하던 걸 한 번에(2026-11-10 사용자)."""
    opts = change_options(st, i)
    if not 0 <= k < len(opts) or not opts[k][2]:
        return None
    f, (what, ref), _, _ = opts[k]
    if isinstance(f, tuple):  # 특훈 — 모습은 그대로, 개체값만
        n = max(1, min(n, cap_max(st, i, f))) if f[0] == 'iv' else 1
        st['items'][ref] -= n
        m = st['box'][i]
        m['iv'] = [(min(15, v + n) if f[0] == 'iv' else 15) if j == f[1] else v for j, v in enumerate(iv_of(m))]
        if all(v == 15 for v in m['iv']):
            give_ribbon(st, [i], 'effort')
        return f
    if what == 'mon':
        i = _drop(st, {ref})[i]  # 합체 상대는 사라진다(2026-10-30 — 분리 없음, 다른 모습은 재료를 다시 모아서)
        st['fusions'] = st.get('fusions', 0) + 1
        ref = f'stone:{f}'  # 합체 도구도 사라진다(2026-11-12)
    st['items'][ref] -= 1
    if f in SPECIALS:  # 기본 모습으로 되돌릴 때는 도감·연구에 세지 않는다
        _mark(st, 'specials', f)
        research_bump(st, f, 'm')
    st['box'][i]['id'] = f
    return f


def fuse_options(st, i):
    """가방 i 번째(기본: 큐레무·네크로즈마·버드렉스, 합체 전)와 합칠 재료 [(합체 모습, 재료 가방 번호)] — 재료 종마다 하나,
    동료·합체한 것은 빼고 팀 밖에서 개체값·경험치가 낮은 것부터(개체값·레벨은 기본을 따르니 재료는 아까운 걸 쓰지 않게).
    이로치·우두머리는 맨 뒤 — 그 종에 다른 개체가 없을 때만 쓴다(2026-12-17 사용자 — 재료의 이로치는 합체 모습에 안 남는다).
    아직 가방에 없는 합체 모습이 앞."""
    m = st['box'][i]
    out = []
    for f, (base, part, _, _) in FUSIONS.items():
        if m['id'] != base:
            continue
        cands = [j for j, o in enumerate(st['box']) if o['id'] == part and j not in (i, st['partner']) and not o.get('companion')]
        if cands:
            out.append((f, min(cands, key=lambda j: (bool(st['box'][j].get('shiny') or st['box'][j].get('alpha')), j in st.get('team', []),
                                                    sum(iv_of(st['box'][j])), st['box'][j].get('bxp', 0)))))
    have = {o['id'] for o in st['box']}
    return sorted(out, key=lambda o: o[0] in have)


def unsendable(st, i):
    """가방 i 번째를 박사에게 못 보내는 까닭 — 보낼 수 있으면 ''. send_away 와 같은 규칙."""
    m = st['box'][i]
    return L('동료', 'partner') if i == st['partner'] else L('팀', 'team') if i in st.get('team', []) else L('이로치', 'shiny') if m.get('shiny') else \
        L('우두머리', 'alpha') if m.get('alpha') else L('동행', 'companion') if m.get('companion') else L('만든 모습', 'made') if made(m) else ''


def trade_rows(st, dup=False, query=''):
    """[교환] 박사에게 — [(종, 그 종의 가방 번호들(개체값 높은 것부터), 그중 보낼 수 있는 번호들)], 도감 순.
    dup 이면 중복 정리로 보낼 것이 있는 종만이고 셋째 칸은 정리로 갈 것(2026-12-22 사용자 — 박사에게와 중복 정리를 한 화면으로)."""
    q, by, go = query.strip().lower(), {}, set(tidy_targets(st)) if dup else None
    for i, m in enumerate(st['box']):
        by.setdefault(m['id'], []).append(i)
    out = []
    for n in sorted(by, key=lambda n: (sp(n), n)):
        if q and q not in name(n).lower() and q not in f'{sp(n):04d}':
            continue
        send = [i for i in by[n] if (i in go if dup else not unsendable(st, i))]
        if send:
            out.append((n, sorted(by[n], key=lambda i: (-sum(iv_of(st['box'][i])), -box_level(st['box'][i]), i)), send))
    return out


def grid_step(i, n, cols, key, step=1, page=1):
    """칸 목록(한 줄 cols 칸)에서 커서 이동 — 맨 윗줄에서 ↑ 면 None(탭으로 올라간다), 휠·PgUp 은 끝에서 멈춘다."""
    if key in (curses.KEY_LEFT, curses.KEY_RIGHT):
        return max(0, min(n - 1, i + (1 if key == curses.KEY_RIGHT else -1)))
    if key == curses.KEY_UP and step == 1 and i < cols:
        return None
    d = {curses.KEY_UP: -step, curses.KEY_DOWN: step, curses.KEY_PPAGE: -page, curses.KEY_NPAGE: page}[key] * cols
    return i + d if 0 <= i + d < n else i % cols if d < 0 else n - 1 if i // cols < (n - 1) // cols else i


def made(m):
    """재료를 써서 만든 모습(합체·메가 등)인가 — 되돌릴 수 없으니 박사에게도, [정리]로도 보내지 않는다."""
    return m['id'] in FUSIONS or m['id'] in SPECIALS


def send_away(st, idxs):
    """가방의 idxs 번째들을 박사에게 — 동료·팀·동행·이로치·우두머리는 빼고. 하나마다 dupe_balls 만큼 몬스터볼.
    가방 번호가 당겨지니 동료·팀 번호도 맞춰 옮긴다. (보낸 마릿수, 받은 볼)."""
    keep = {st['partner']} | set(st.get('team', []))
    gone = {i for i in idxs if 0 <= i < len(st['box']) and i not in keep and not st['box'][i].get('shiny')
            and not st['box'][i].get('alpha') and not st['box'][i].get('companion') and not made(st['box'][i])}
    if not gone:
        return 0, 0
    k = sum(dupe_balls(st['box'][i]['id']) for i in gone)
    _drop(st, gone)
    st['balls'] += k
    st['sent'] = st.get('sent', 0) + len(gone)
    return len(gone), k


def tidy_key(st, i):
    """중복 정리에서 x 로 뺀 포켓몬을 알아보는 열쇠 — 키를 누를 때마다 저장 파일을 다시 읽어 객체가 바뀌므로, 가방 번호와 내용으로."""
    return i, json.dumps(st['box'][i], sort_keys=True)


def skip_after(st, skip):
    """보낸 뒤의 뺀 표시 — 가방 번호가 당겨졌으니 내용으로 다시 찾는다. 비웠더니 s 를 더 누르면 빼 둔 포켓몬까지 갔다(2026-12-22)."""
    kept = {k[1] for k in skip}
    return {key for i in range(len(st['box'])) if (key := tidy_key(st, i))[1] in kept} if kept else set()


def tidy_targets(st):
    """[정리]로 보낼 가방 번호 — 같은 종(이로치 빼고)이 둘 이상이면 개체값이 가장 좋은 것, 배틀 경험치가 가장 많은 것만
    남긴다(동료·팀은 send_away 가 지킨다)."""
    groups = {}
    for i, m in enumerate(st['box']):
        if not m.get('shiny') and not m.get('alpha') and not m.get('companion') and not made(m):
            groups.setdefault(m['id'], []).append(i)
    out = []
    for ids in groups.values():
        if len(ids) < 2:
            continue
        box = st['box']
        keep = {max(ids, key=lambda i: (sum(iv_of(box[i])), box[i].get('bxp', 0))),
                max(ids, key=lambda i: (box[i].get('bxp', 0), sum(iv_of(box[i]))))}
        out += [i for i in ids if i not in keep]
    keep = {st['partner']} | set(st.get('team', []))
    return [i for i in out if i not in keep]


def toggle_team(st, i):
    """가방 i 번째를 팀에 넣거나 뺀다(최대 6). 결과 메시지."""
    team = st.setdefault('team', [])
    nm = name(st['box'][i]['id'])
    if i in team:
        team.remove(i)
        return L(f'{nm}(을)를 팀에서 뺐다.', f'{nm} left the team.')
    if len(team) >= _battle.TEAM_MAX:
        return L(f'팀은 {_battle.TEAM_MAX}마리까지 — 하나를 빼고 넣자.', f'Up to {_battle.TEAM_MAX} — remove one first.')
    team.append(i)
    return L(f'{nm}(을)를 팀에 넣었다! ({len(team)}/{_battle.TEAM_MAX})', f'{nm} joined the team! ({len(team)}/{_battle.TEAM_MAX})')


def tower_state(st):
    """배틀 타워 기록 {'streak': 지금 연승, 'best': 최고, 'run': 도전 중인가, 'seed': 이번 도전의 상대 순서}."""
    return st.setdefault('tower', {'streak': 0, 'best': 0, 'run': False, 'seed': 0})


def tower_opp(st, s=None):
    """s 연승째 상대 3마리 [(종, 레벨, 개체값)] — 열린 세대 최종 진화형(전설 빼고), 7연승마다 한 단계 강해진다.
    7번째 판(6, 13, …)은 레벨 +3, 49번째 판(48, 97, …)은 '타워 타이쿤' — 하나가 전설. 이번 도전(seed) 안에서는 늘 같은 상대."""
    tw = tower_state(st)
    s = tw['streak'] if s is None else s
    tier, g = s // 7, opened_gen(st)
    rng = random.Random(f'tower:{tw["seed"]}:{s}')
    pool = sorted(n for n in DEX if n not in CHILDREN and not DEX[n][5] and gen(n) <= g)
    team = rng.sample(pool, TOWER_SIZE)
    if s % 49 == 48:
        team[-1] = rng.choice(sorted(n for n in DEX if DEX[n][5] == 1 and gen(n) <= g) or pool)
    return [(n, tower_lv(s + 1), (min(15, 6 + tier),) * 6) for n in team]


def tower_lv(no):
    """no 번째 상대의 레벨 — 7연승마다 한 단계, 7번째 판은 +3."""
    return TOWER_LV0 + (no - 1) // 7 * TOWER_LV_STEP + (3 if no % 7 == 0 else 0)


def tower_loot(a, b):
    """a~b연승 사이에 받는 상 {'egg','cap','gcap','candy','bp': 개수} — TOWER_PRIZES · TOWER_BP 그대로."""
    out = collections.Counter()
    for n in range(a, b + 1):
        for every, prize in TOWER_PRIZES:
            if n % every == 0:
                out.update(dict(prize))
        if n % TOWER_BP[0] == 0:
            out['bp'] += TOWER_BP[1]
    return out


def loot_text(loot, short=False):
    """상 글 — '알 2 · 은색 병뚜껑 2 · 이상한사탕 1', short 는 표의 '알2·은2·사탕'. 'egg:5' 처럼 종류를 알면 알(5km)."""
    many = lambda k: str(k) if k > 1 else ''  # noqa: E731
    if short:
        nm = {'egg': L('알', 'egg'), 'cap': L('은', 'cap'), 'gcap': L('금', 'gold'), 'candy': L('사탕', 'candy'), 'bp': 'BP'}
        return '·'.join(nm[k] + (many(loot[k]) if k in ('egg', 'candy') else str(loot[k])) for k in nm if loot.get(k))
    nm = {'cap': L('은색 병뚜껑', 'Bottle Cap'), 'gcap': L('금색 병뚜껑', 'Gold Bottle Cap'), 'candy': L('이상한사탕', 'Rare Candy'), 'bp': 'BP'}
    eggs = [item_name(k) + (f' {v}' if v > 1 else '') for k, v in loot.items() if k.startswith('egg:')] + ([f'{L("알", "egg")} {many(loot["egg"])}'.strip()] if loot.get('egg') else [])
    return ' · '.join(eggs + [f'{nm[k]} {loot[k]}' for k in nm if loot.get(k)] + ([L(f'경험치 +{loot["xp"]}', f'XP +{loot["xp"]}')] if loot.get('xp') else []))


def tower_rows(streak, n, skip=0):
    """앞 상대 표의 줄 [(첫 판, 마지막 판)] n 개까지 — 다음 보상까지는 한 판씩, 그 뒤는 7판씩. TOWER_AHEAD 판 앞까지만."""
    goal = (streak // 7 + 1) * 7
    out = [(k, k) for k in range(streak + 1 + skip, goal + 1)]
    while len(out) < n and goal + 7 <= streak + TOWER_AHEAD:
        out.append((goal + 1, goal + 7))
        goal += 7
    return out[:n]


def tower_eff(mode, mr, pr, mine=True):
    """그 판에 실제로 나갈 팀의 승률 — mode 는 Tab 으로 고른 것(None 추천 · 'mine' 내 팀 · 'safe' 내 팀, 100% 가 아닌 판만 추천)."""
    return mr if mine and (mode == 'mine' or mode == 'safe' and win_pct(mr) == '100%') else pr


def side_left(ev, side, n):
    """배틀 기록에서 side('me'·'foe') n 마리의 남은 체력 평균(0~1) — 안 나온 포켓몬은 가득."""
    left = []
    for e in ev:
        if e[0] == 'send' and e[1] == side:
            left.append(e[6] / e[4] if e[4] else 0)
        elif e[0] == 'hit' and e[1] != side and left:
            left[-1] = max(0, e[6]) / e[7]
    return (sum(left) + max(0, n - len(left))) / n if n else 0


def ahead_child(tx, st, d, nos):
    """앞 상대들의 (판, 내 팀 승률, 추천 팀 승률)을 가까운 판부터 하나씩 보낸다 — 화면 프로세스에서 하면 4초 동안 키가 밀린다."""
    sys.stderr = open(os.devnull, 'w')
    try:
        os.nice(10)
        for no in nos:
            tower_state(st)['streak'] = no - 1  # 갈라진 프로세스의 사본이라 저장에는 닿지 않는다
            _, cands, opp = rec_inputs(d, st, (0, 'T'))
            pick = _battle.recommend(d, cands, opp, size=TOWER_SIZE)
            tx.send((no, *(gym_rate(d, fighters(st, gym_side(st, 0, 'T', p)), 0, 'T', st) for p in (None, pick))))
    except BaseException:
        pass
    tx.close()


def ahead_start(st, d, nos):
    ctx = multiprocessing.get_context('fork')
    rx, tx = ctx.Pipe(duplex=False)
    p = ctx.Process(target=ahead_child, args=(tx, st, d, nos), daemon=True)
    p.start()
    tx.close()
    return p, rx


def ahead_take(out, job):
    """온 만큼 받는다 — 끝났으면 None, 아니면 일감 그대로."""
    p, rx = job
    try:
        while rx.poll():
            no, mr, pr = rx.recv()
            out[no] = (mr, pr)
        return job
    except (EOFError, OSError):
        rx.close()
        p.join()
        return None


def ahead_stop(job):
    p, rx = job
    p.kill()  # rec_stop 과 같은 까닭 — terminate 면 자식이 게임 화면을 닫는다(2026-12-22 사용자, 타워에서 레벨이 오를 때마다 튕겼다)
    p.join()
    rx.close()


def raid_forms(st, kind):
    """모습 레이드 kind('M'·'X'·'A')에 나올 모습들 — 기본 종(합체는 본체)을 잡아 봤고 그 세대가 열린 것."""
    og = opened_gen(st)
    return [p for p, (s, _, g, *_) in SPECIALS.items() if raid_kind(p) == kind and g <= og and s in st['caught']]


def raid_lock(st, kind):
    """모습 레이드에 나올 모습이 없을 때 까닭 — '6세대가 열리면' · '기본 포켓몬을 잡으면'."""
    gs = [g for p, (_, _, g, *_) in SPECIALS.items() if raid_kind(p) == kind]
    g = min(gs, default=0)
    return L(f'{g}세대가 열리면', f'opens with Gen {g}') if gs and opened_gen(st) < g else L('기본 포켓몬을 잡으면', 'catch the base Pokémon')


def raid_level(g):
    """레이드 보스 레벨 — 그 세대 8관 레벨 + 2, 다만 지금 키울 수 있는 최고 레벨(최종 진화형)보다 RAID_LV_GAP 낮은 데까지."""
    return min(12 + 7 * 7 + (min(g, GENS) - 1) * 5 + _battle.OPP_LV_BONUS + 2, _battle.level(2, 10 ** 9, LEVEL_CAP[0]) - RAID_LV_GAP)


def rec_inputs(d, st, gsel):
    """[추천] 재료 — (미리 계산 열쇠, 후보, 상대). 열쇠는 상대·후보가 같으면 같다(배틀 뒤 경험치·병뚜껑으로 바뀌면 다시 계산)."""
    cands = [(k, m['id'], box_level(m), iv_of(m)) + alpha_x(m) for k, m in enumerate(st['box'])
             if gsel[1] in ('R', 'T') or gsel[1] in FORM_RAIDS or gen(m['id']) == gsel[0] or m.get('companion')]
    opp = gym_opp(d, *gsel, st)
    return (gsel, hash(repr(opp)), hash(repr(cands))), cands, opp


def rec_run(d, cands, opp, gsel):
    return _battle.recommend(d, cands, opp, size=TOWER_SIZE if gsel[1] == 'T' else _battle.TEAM_MAX, league=gsel[1] == 'L')


def rec_child(tx, d, cands, opp, gsel):
    """따로 뜬 프로세스에서 [추천]을 계산해 보낸다(실패는 False). 스레드로 돌 때는 화면과 GIL 을 나눠 써
    계산하는 동안 키 반응이 6배 느렸다 — 레이드·타워 렉(2026-12-18 사용자)."""
    signal.signal(signal.SIGTERM, signal.SIG_DFL)  # 물려받은 curses 종료 처리기가 부모의 화면을 닫지 않게(rec_stop)
    sys.stderr = open(os.devnull, 'w')  # 자식의 오류 글이 게임 화면에 찍히지 않게
    try:
        os.nice(10)
        tx.send(rec_run(d, cands, opp, gsel))
    except BaseException:
        tx.send(False)


def rec_start(out, k, d, cands, opp, gsel):
    """k 의 [추천]을 뒤에서 시작 — 받을 때까지 out[k] 는 None. 일감 (열쇠, 프로세스, 받는 끝)."""
    ctx = multiprocessing.get_context('fork')
    rx, tx = ctx.Pipe(duplex=False)
    p = ctx.Process(target=rec_child, args=(tx, d, cands, opp, gsel), daemon=True)
    p.start()
    tx.close()
    out[k] = None
    return k, p, rx


def rec_take(out, job, wait=False):
    """끝난 일감의 결과를 out 에 받고 None — 아직이면 일감을 그대로. wait 면 끝날 때까지 기다린다."""
    k, p, rx = job
    if not rx.poll(60 if wait else 0):
        if wait:  # 1분 넘게 답이 없다 — 끊고 [추천]이 그 자리에서 한다
            rec_stop(out, job)
            return None
        return job
    try:
        out[k] = rx.recv()
    except (EOFError, OSError):  # 결과 없이 죽었다 — 실패로 두어 다시 돌지 않게
        out[k] = False
    rx.close()
    p.join()
    return None


def rec_stop(out, job):
    """다른 상대로 넘어갔다 — 하던 계산을 끊고 자리를 비운다(그 상대로 돌아오면 다시)."""
    k, p, rx = job
    p.kill()  # terminate(SIGTERM)는 자식이 물려받은 curses 처리기를 불러 게임 화면이 닫혔다 — '튕김'(2026-12-22 사용자)
    p.join()
    rx.close()
    if out.get(k) is None:
        out.pop(k, None)


def gym_opp(d, g, i, st=None):
    """체육관 상대 — 전설·환상은 나오지 않는다. i 가 'L' 이면 사천왕·챔피언 팀들 [[(종, 레벨)] × 5],
    'R' 이면 오늘의 전설 레이드 보스 하나, 'M'·'X'·'A' 면 모습 레이드 보스(g 가 그 모습 번호)
    [(종, raid_level, 개체값 15, HP ×RAID_HP[, 능력치 배수])]."""
    if i == 'T':
        return tower_opp(st)
    if i == 'R':
        return [(raid_boss(st)[1], raid_level(g), (15,) * 6, RAID_HP)]
    if i in FORM_RAIDS:
        return [(g, raid_level(SPECIALS[g][2]), (15,) * 6, RAID_HP, GMAX_BOOST if i == 'X' else 1)]
    gen_of, final = {n: gen(n) for n in DEX if not DEX[n][5]}, {n for n in DEX if n not in CHILDREN}
    return _battle.league_teams(d, g, gen_of, final) if i == 'L' else _battle.gym_team(d, g, i, gen_of, final)


def attack_note(d, n, foes):
    """추천 줄의 공격 — n 이 상대들(종 번호)에게 쓰는 타입과 배율, 타입마다 최소~최대(드래곤×2 · 물×0.5~4). 모두 무효면 발버둥.
    추천에 땅 타입이 끼어 있어 땅 공격을 하는 줄 알았다(2026-11-27 사용자 — 메가한카리아스는 레쿠쟈에 드래곤×2)."""
    by = {}
    for f in foes:
        t, x = _battle.best_attack(d, n, f)
        by.setdefault(t if x else 0, []).append(x or 1.0)
    return '·'.join((L(*d['tnames'].get(t, ['?', '?'])) if t else L('발버둥', 'Struggle')) +
                    (f'×{min(xs):g}' if min(xs) == max(xs) else f'×{min(xs):g}~{max(xs):g}') for t, xs in by.items())


def gym_rate(d, team, g, i, st=None):
    """그 체육관(또는 사천왕 연전) 승률."""
    opp = gym_opp(d, g, i, st)
    r = _battle.league_rate(d, team, opp) if i == 'L' else _battle.win_rate(d, team, opp)
    if r < 0.9:
        return r
    # 거의 이기는 쪽은 더 많이 돌려 센다 — 200판으로는 0.2% 지는 상대도 100% 로 보였다(2026-12-22 사용자)
    return _battle.league_rate(d, team, opp, runs=400) if i == 'L' else _battle.win_rate(d, team, opp, runs=1000)


def win_pct(r):
    """승률 글 — 내림이라 한 판이라도 졌으면 100% 라고 하지 않는다."""
    return f'{int(r * 100 + 1e-9)}%'


def gym_rows(st):
    """체육관 목록 [(세대, 관 또는 'L' · 'R')] — 맨 위는 이번 주 레이드(잡거나 놓치면 다음 주까지 빠진다),
    한 세대 8관을 모두 이기면 그 아래 사천왕·챔피언이 열린다."""
    raid = raid_boss(st)
    return ([(raid[0], 'R')] if raid and not raid_state(st)['done'] else []) + ([(0, 'T')] if st.get('league') else []) + \
        [(g, i) for g in gym_gens(st) for i in list(range(8)) + (['L'] if f'conquer{g}' in st['badges'] else [])]


def gym_left(st):
    """체육관 화면 왼쪽 열 [('R', 전설 세대) · ('T', 0) · ('G', 세대)] — [레이드](안에 전설·메가진화·거다이맥스·다른 모습) ·
    배틀 타워 · 열린 세대들(2026-11-05 · 11-12 사용자)."""
    raid = raid_boss(st)
    return [('R', raid[0] if raid else 0)] + ([('T', 0)] if st.get('league') else []) + [('G', g) for g in gym_gens(st)]


def gym_right(st, g, kind='G'):
    """체육관 화면 오른쪽 열 — g 세대 1~8관, 8관을 모두 이기면 사천왕·챔피언 [(세대, 관 또는 'L')].
    kind 'R' 이면 [레이드] 안의 네 칸 [(세대, 'R') 전설(오늘 보스가 있으면) · (0, 'M'·'X'·'A')],
    모습 레이드(kind 'M'·'X'·'A')면 그 레이드의 모습들 [(모습, kind)] — 레이드 목록 화면(view 'raids')."""
    if kind == 'R':
        return ([(g, 'R')] if raid_boss(st) else []) + [(0, k) for k in FORM_RAIDS]
    if kind in FORM_RAIDS:
        return [(p, kind) for p in raid_forms(st, kind)]
    return [(g, i) for i in range(8)] + ([(g, 'L')] if f'conquer{g}' in st['badges'] else [])


def gym_start(st):
    """체육관을 열 때 왼쪽에서 고를 줄 — 아직 못 이긴 관·사천왕이 남은 가장 앞 세대, 다 이겼으면 가장 뒤 세대."""
    left = gym_left(st)
    gens = [k for k, (kind, _) in enumerate(left) if kind == 'G']
    for k in gens:
        g = left[k][1]
        if any(f'gym:{g}-{i}' not in st.get('gym', {}) for i in range(8)) or str(g) not in st.get('league', {}):
            return k
    return gens[-1] if gens else 0


def gym_gens(st):
    """도전할 수 있는 세대 — 도감이 열린 세대까지."""
    return range(1, opened_gen(st) + 1)


def team_key(i):
    """도전할 팀을 기억하는 PC 설정 이름 — 배틀 타워와 그 밖(체육관·사천왕·레이드)을 따로."""
    return 'team_tower' if i == 'T' else 'team_gym'


def use_mine(i, mine, mr=1.0):
    """i 에 내 팀으로 나갈까 — 사용자가 Tab 으로 고른 그대로(처음엔 추천 팀). 승률을 보고 알아서 골랐더니 누가 나갈지 알 수 없었고
    95% 넘는다고 내 팀이 나가 졌다(2026-12-22 사용자). 나갈 수 있는 내 팀이 없을 때만 추천 팀. 타워엔 셋째 설정 'safe' —
    내 팀으로 싸우되 100% 가 아닌 판만 추천 팀(2026-12-23 사용자가 고름, 직접 켰을 때만)."""
    mode = _lang.get(team_key(i))
    return bool(mine) and (mode == 'mine' or i == 'T' and mode == 'safe' and win_pct(mr) == '100%')


def gym_side(st, g, i, pick=None):
    """그 상대에게 나갈 팀 [(가방 번호, 종, 레벨)] — pick(가방 번호들)을 주면 메인 팀 대신 그 배틀에만 쓴다(2026-12-22 사용자)."""
    src = st if pick is None else {'box': st['box'], 'team': pick}
    return team_of(src)[:TOWER_SIZE] if i == 'T' else team_of(src, None if i == 'R' or i in FORM_RAIDS else g)  # 레이드·타워는 모든 세대


def gym_cost(st, i):
    """그 도전에 쓰는 탐색 기회."""
    return LEAGUE_COST if i == 'L' else raid_cost(st, i) if i == 'R' or i in FORM_RAIDS else (0 if tower_state(st)['run'] else TOWER_COST) if i == 'T' else GYM_COST


def gym_won(st, g, i):
    """이긴 날 — 아직이거나 이겨도 남지 않는 곳(타워·레이드)은 ''."""
    return st.get('league', {}).get(str(g), '') if i == 'L' else st.get('gym', {}).get(f'gym:{g}-{i}', '') if isinstance(i, int) else ''


def gym_next(st, g):
    """g 세대에서 커서를 둘 칸 — 아직 못 이긴 첫 관(또는 사천왕), 다 이겼으면 마지막 칸."""
    right = gym_right(st, g)
    return next((k for k, gi in enumerate(right) if not gym_won(st, *gi)), len(right) - 1)


def fight(st, t, d, g, i, rng=random, today=None, pick=None):
    """체육관 도전 — 탐색 GYM_COST 회를 쓰고 자동 배틀. 팀원 모두 배틀 경험치를 받고, 처음 이기면 그 관의 배지
    와 이상한사탕 1개(마스터볼은 한 세대 8관을 모두 이겼을 때 지방 정복 훈장과 함께 — check_badges).
    (이겼나, 기록, 처음 이겼나) · 도전할 수 없으면 (None, 이유, False). 결과는 기록을 보여 주기 전에 바로 적용한다."""
    raid = i == 'R' or i in FORM_RAIDS
    team, cost = gym_side(st, g, i, pick), gym_cost(st, i)
    if i == 'R' and raid_state(st)['won']:
        return None, L('이번 주 레이드는 이미 이겼다 — 메인 화면에서 레이드볼로 잡자.', 'You already beat this raid — catch it with Raid Balls on the main screen.'), False
    if not team:
        return None, L(f'나갈 수 있는 {g}세대 포켓몬이 없다.' if i != 'T' else '나갈 포켓몬이 없다.', f'No Gen {g} Pokémon can enter.' if i != 'T' else 'No Pokémon can enter.'), False
    if tickets(st, t) < cost:
        return None, L(f'탐색 기회가 {cost}번 있어야 도전할 수 있다.', f'You need {cost} explores to challenge.'), False
    st['used'] += cost
    if i == 'R':
        raid_state(st)['tried'] = True  # 오늘 무료 도전은 썼다
    if i == 'T' and not tower_state(st)['run']:  # 새 도전 — 연승 0부터. 상대 순서(seed)는 지난 도전이 끝날 때 미리 뽑아 두었다 —
        tower_state(st).update(run=True, streak=0)  # 여기서 뽑으면 준비 화면·추천·승률의 상대와 첫 판 상대가 달랐다(2026-11-25 사용자, 20번 중 20번)
    mine = fighters(st, team)
    won, ev = (_battle.gauntlet(d, mine, gym_opp(d, g, i, st), rng) if i == 'L' else _battle.battle(d, mine, gym_opp(d, g, i, st), rng))
    for k, n, _ in team:
        st['box'][k]['bxp'] = st['box'][k].get('bxp', 0) + (GYM_WIN_XP + 10 * (8 if i in ('L', 'T') or raid else i) if won else GYM_LOSE_XP)
        if won:
            research_bump(st, n if n in SPECIALS else sp(n), 'w')  # 특수 모습은 그 모습 도감에, 리전폼은 원래 종에
    day, first = today or datetime.now().astimezone().strftime('%Y-%m-%d'), False
    if won and st['partner'] in [k for k, _, _ in team]:
        befriend(st, FRIEND_TEAM)  # 동료가 이긴 팀에 있으면 친밀도(체육관·사천왕·타워·레이드, 2026-12-14 사용자)
    if won:
        bump(st, 'gym')
        run_stat(st)['wins'] += 1
    if won and i == 'L':
        give_ribbon(st, [k for k, _, _ in team], f'champ{g}')
    if i == 'T':  # 타워 — 이기면 연승 +1(TOWER_PRIZES 마다 상), 지면 도전 끝
        tw = tower_state(st)
        if won:
            tw['streak'] += 1
            tw['best'] = max(tw['best'], tw['streak'])
            if tw['streak'] % TOWER_BP[0] == 0:  # 10연승마다 BP — [교환]에서 모습 포인트에 보탠다
                st['bp'] = st.get('bp', 0) + TOWER_BP[1]
            if f'tower{tw["streak"]}' in RIBBONS:
                give_ribbon(st, [k for k, _, _ in team], f'tower{tw["streak"]}')
            tower_prize(st, tw['streak'], rng)
        else:
            tw.update(run=False, streak=0, seed=rng.randrange(1 << 30))  # 다음 도전의 상대 순서 — 준비 화면에 바로 보인다
    elif won and i == 'R':  # 레이드 — 레이드볼 RAID_BALLS 개로 잡을 기회(다른 야생과 만나는 중이면 그게 끝난 뒤)
        r = raid_state(st)
        r['won'], r['pending'] = True, True
        give_ribbon(st, [k for k, _, _ in team], 'raid')
        raid_release(st)
        tell(st, 'raid', str(raid_boss(st)[1]))
    elif i in FORM_RAIDS:  # 모습 레이드 — 이기면 그 모습 포인트 20~30, 져도 1~10(2026-11-12 사용자)
        pts = st.setdefault('rpts', {})
        pts[str(g)] = pts.get(str(g), 0) + rng.randint(*(RAID_WIN_PTS if won else RAID_LOSE_PTS))
    elif won and i == 'L' and str(g) not in st.setdefault('league', {}):
        st['league'][str(g)] = day  # 챔피언 훈장(마스터볼)은 check_badges 가
        tell(st, 'league', str(g))
        if g < GENS and not gen_done(st, g):
            if not wild_left(st, g) and not gen_short(st, g):
                tell(st, 'opengen', str(g + 1))
            else:
                st.setdefault('genwait', []).append(g)  # load 가 또 알리지 않게
                tell(st, 'genwait', f'{g}|{len(wild_left(st, g))}|{gen_short(st, g)}')
        first = True
    elif won and i != 'L' and f'gym:{g}-{i}' not in st.setdefault('gym', {}):
        st['gym'][f'gym:{g}-{i}'] = day
        st['candy'] = st.get('candy', 0) + 1  # 관을 처음 이길 때마다 이상한사탕(2026-12-07 사용자 — 전엔 하이퍼볼)
        tell(st, 'gym', f'gym:{g}-{i}')
        first = True
    return won, ev, first


def fold(text, width):
    """text 를 width 칸에 맞춰 빈칸에서 접은 줄들('·' 는 앞 낱말에 붙여). 폭보다 긴 낱말은 '·'·'/' 뒤에서도 접는다 — 약점 목록
    '불꽃·비행·얼음·…'처럼 빈칸 없이 이어진 줄이 통째로 잘렸다(2026-12-02 사용자). 그래도 긴 조각만 그 줄에서 잘린다."""
    cw = lambda x: sum(map(memo.cw, x))  # noqa: E731
    out, line = [], ''
    for word in text.replace(' · ', '\xa0· ').split(' '):
        parts = [x for x in re.split(r'(?<=[·/])', word) if x] if cw(word) > width else [word]
        for k, part in enumerate(parts):
            sep = '' if k else ' '
            if line and cw(line + sep + part) > width:
                out, line = out + [line], part
            else:
                line = line + sep + part if line else part
    return [x.replace('\xa0', ' ') for x in out + ([line] if line else [])]


def pack(items, width, sep=' · '):
    """[(글, 속성)] 조각을 sep 로 이어 width 칸 줄들로 — 조각은 가르지 않는다. 줄마다 [(글, 속성)](sep 는 흐리게)."""
    out, line, used = [], [], 0
    for text, a in items:
        if line and used + memo_w(sep + text) > width:
            out, line, used = out + [line], [], 0
        if line:
            line, used = line + [(sep, curses.A_DIM)], used + memo_w(sep)
        line, used = line + [(text, a)], used + memo_w(text)
    return out + ([line] if line else [])


def cell(text, n, right=False):
    """표의 한 칸 — n 칸 폭에 맞춰 자르고 채운다(한글 2칸)."""
    text = fit(text, n)
    pad = ' ' * (n - memo_w(text))
    return pad + text if right else text + pad


def info_box(scr, y, x, bw, title, lines, rows):
    """제목 붙은 상자 — lines 는 [(글, 속성)], 안쪽 rows 줄. 상자 아래 빈 줄 번호를 돌려준다."""
    put(scr, y, x, '┌' + '─' * (bw - 2) + '┐', curses.A_DIM)
    put(scr, y, x + 1, f' {title} ', curses.A_BOLD)
    for k in range(rows):
        put(scr, y + 1 + k, x, '│', curses.A_DIM)
        put(scr, y + 1 + k, x + bw - 1, '│', curses.A_DIM)
        if k < len(lines):
            put(scr, y + 1 + k, x + 2, fit(lines[k][0], bw - 4), lines[k][1])
    put(scr, y + rows + 1, x, '└' + '─' * (bw - 2) + '┘', curses.A_DIM)
    return y + rows + 2


def para(scr, y, text, w, attr=0, x=1):
    """text 를 패널 폭에 맞춰 접어 y 줄부터 쓴다 — 다음 빈 줄 번호를 돌려준다(좁은 패널에서 잘리지 않게)."""
    for line in fold(text, max(10, w - x - 1)):
        put(scr, y, x, line, attr)
        y += 1
    return y


# 기술 이름(2026-11-19 사용자 — 이름만, 승패 계산은 그대로). 공격 타입(PokeAPI 타입 번호)마다 대표 기술 셋, 같은 종은 늘 같은 기술.
# shortcut: 종마다 배우는 진짜 기술이 아니다 — 원하면 PokeAPI pokemon_moves.csv(약 11MB)를 한 번 받아 종별 표로 바꾼다
MOVE_NAMES = {1: (('몸통박치기', 'Tackle'), ('누르기', 'Body Slam'), ('파괴광선', 'Hyper Beam')),
              2: (('깨트리기', 'Brick Break'), ('인파이트', 'Close Combat'), ('파동탄', 'Aura Sphere')),
              3: (('날개치기', 'Wing Attack'), ('에어슬래시', 'Air Slash'), ('브레이브버드', 'Brave Bird')),
              4: (('독찌르기', 'Poison Jab'), ('오물폭탄', 'Sludge Bomb'), ('크로스포이즌', 'Cross Poison')),
              5: (('땅고르기', 'Bulldoze'), ('대지의힘', 'Earth Power'), ('지진', 'Earthquake')),
              6: (('원시의힘', 'Ancient Power'), ('파워젬', 'Power Gem'), ('스톤에지', 'Stone Edge')),
              7: (('연속자르기', 'Fury Cutter'), ('시저크로스', 'X-Scissor'), ('벌레의야단법석', 'Bug Buzz')),
              8: (('핥기', 'Lick'), ('섀도클로', 'Shadow Claw'), ('섀도볼', 'Shadow Ball')),
              9: (('아이언헤드', 'Iron Head'), ('러스터캐논', 'Flash Cannon'), ('코멧펀치', 'Meteor Mash')),
              10: (('불꽃세례', 'Ember'), ('화염방사', 'Flamethrower'), ('플레어드라이브', 'Flare Blitz')),
              11: (('아쿠아테일', 'Aqua Tail'), ('파도타기', 'Surf'), ('하이드로펌프', 'Hydro Pump')),
              12: (('리프블레이드', 'Leaf Blade'), ('에너지볼', 'Energy Ball'), ('솔라빔', 'Solar Beam')),
              13: (('번개펀치', 'Thunder Punch'), ('10만볼트', 'Thunderbolt'), ('번개', 'Thunder')),
              14: (('염동력', 'Confusion'), ('사이코커터', 'Psycho Cut'), ('사이코키네시스', 'Psychic')),
              15: (('얼음뭉치', 'Ice Shard'), ('냉동빔', 'Ice Beam'), ('눈보라', 'Blizzard')),
              16: (('드래곤크루', 'Dragon Claw'), ('역린', 'Outrage'), ('용성군', 'Draco Meteor')),
              17: (('기습', 'Sucker Punch'), ('깨물어부수기', 'Crunch'), ('악의파동', 'Dark Pulse')),
              18: (('매지컬샤인', 'Dazzling Gleam'), ('치근거리기', 'Play Rough'), ('문포스', 'Moonblast'))}


# 배틀 연출(2026-11-19 사용자 — '중' 단계까지): 색(기술 이름 타입 색 · "효과가 굉장했다" 강조)은 늘, 프레임(맞은 쪽 상태 상자
# 깜빡임 · HP 막대가 3프레임에 걸쳐 줄기 · 상자 위 타입 글자)은 battle_fx 가 full 일 때. 그림 칸에는 아무것도 안 그린다.
# tmux + Sixel 은 글자가 바뀔 때마다 그림이 지워져(sixel_touch 주석) 프레임마다 깜빡이니 auto 면 Sixel 에선 색만 — full 로 강제할 수 있다.
TYPE_COLOR = {1: 250, 2: 166, 3: 111, 4: 134, 5: 179, 6: 137, 7: 106, 8: 98, 9: 152, 10: 202, 11: 33, 12: 77, 13: 220,
              14: 205, 15: 117, 16: 63, 17: 95, 18: 218}  # 256색 — 원작 타입 색에 가깝게
TYPE_BASIC = {10: 1, 2: 1, 11: 4, 15: 6, 3: 6, 12: 2, 7: 2, 13: 3, 5: 3, 6: 3, 14: 5, 18: 5, 4: 5, 8: 5, 16: 4, 17: 0, 9: 7, 1: 7}  # 8색 터미널
FX_GLYPH = {10: '^', 11: '~', 12: '"', 13: '/', 15: '+', 14: '@', 16: '>', 17: '#', 18: '*', 8: '?', 2: '!', 3: 'v', 5: '=', 6: 'o', 7: ',', 4: '%', 9: '|', 1: '*'}
TYPE_PAIR0, FX_FRAMES, FX_FRAME_S = 40, 3, 0.11


def init_type_colors():
    """타입 색 짝 TYPE_PAIR0 + 타입 — 색 짝이 모자란 터미널이면 그냥 둔다(색 연출 없이 굵게만)."""
    if curses.COLOR_PAIRS <= TYPE_PAIR0 + 18:
        return
    for t, c in TYPE_COLOR.items():
        curses.init_pair(TYPE_PAIR0 + t, c if curses.COLORS >= 256 else TYPE_BASIC[t], -1)


def type_attr(t):
    return (curses.color_pair(TYPE_PAIR0 + t) if t in TYPE_COLOR and curses.COLOR_PAIRS > TYPE_PAIR0 + 18 else 0) | curses.A_BOLD


def key_waiting(scr, wait):
    """wait 초 안에 키가 오면 True — 키는 되돌려 놓아 다음 getkey 가 받는다."""
    scr.timeout(int(wait * 1000))
    try:
        k = scr.get_wch()
    except curses.error:
        return False
    curses.ungetch(k) if isinstance(k, int) else curses.unget_wch(k)
    return True


def fx_mode():
    """배틀 연출 — 'off'(없음) · 'full'(색 + 프레임) · 'lite'(색만). 설정 battle_fx: auto(기본 — Sixel 이면 lite) · full · off."""
    v = _lang.get('battle_fx', 'auto')
    return 'off' if v == 'off' else 'full' if v == 'full' or not SIXEL else 'lite'


FX_CYCLE = {'auto': 'full', 'full': 'off', 'off': 'auto'}  # 배틀 화면 x — 자동 → 전체 → 끔 → 자동(2026-11-19 사용자)
FX_LABEL = {'auto': ('자동', 'auto'), 'full': ('전체', 'full'), 'off': ('끔', 'off')}


def marked_cols(line, word):
    """line 안 word 의 시작 칸(한글 2칸) — 없으면 None."""
    i = line.find(word) if word else -1
    return None if i < 0 else sum(map(memo.cw, line[:i]))


def move_name(n, t):
    """종 n 이 타입 t 로 칠 때의 기술 이름 — 그 타입 대표 기술 중 종마다 하나(늘 같은 것). 0 은 발버둥(자기 타입이 모두 무효), 모르는 타입이면 ''."""
    if t == 0:
        return L('발버둥', 'Struggle')
    names = MOVE_NAMES.get(t)
    return L(*names[sp(n) % len(names)]) if names else ''


def cond_word(c):
    """컨디션 배수 → '컨디션 좋음' · '컨디션 나쁨' · ''(보통 — 말하지 않는다)."""
    return L('컨디션 좋음!', 'in great shape!') if c >= 1.07 else L('컨디션 나쁨…', 'off its game…') if c <= 0.93 else ''


def fight_line(ev):
    """배틀 기록 한 칸 → 화면 한 줄."""
    if ev[0] == 'trainer':
        return L(f'— 챔피언 등장! —', '— The Champion appears! —') if ev[1] == _battle.ELITE_COUNT else \
            L(f'— 사천왕 {ev[1] + 1} 등장! —', f'— Elite Four #{ev[1] + 1} appears! —')
    if ev[0] == 'send':
        cw = cond_word(ev[5]) if len(ev) > 5 else ''
        return (L(f'가라, {name(ev[2])}!', f'Go, {name(ev[2])}!') if ev[1] == 'me' else
                L(f'상대가 {name(ev[2])}(을)를 내보냈다!', f'The foe sent out {name(ev[2])}!')) + (f' {cw}' if cw else '')
    if ev[0] == 'faint':
        return L(f'{name(ev[2])}(은)는 쓰러졌다!', f'{name(ev[2])} fainted!')
    if ev[0] == 'recall':  # 공격이 무효라 대기 중인 팀원으로 바꾼다
        return L(f'{name(ev[2])}, 돌아와!', f'{name(ev[2])}, come back!')
    _, side, a, b, dmg, f, hp, top = ev[:8]
    mv = move_name(a, ev[8]) if len(ev) > 8 else ''
    eff = L('효과가 굉장했다! ', "It's super effective! ") if f > 1 else L('효과가 별로인 듯하다… ', "It's not very effective… ") \
        if 0 < f < 1 else L('효과가 없는 것 같다… ', 'It had no effect… ') if f == 0 else ''
    who = '' if side == 'me' else L('상대 ', 'Foe ')
    return L(f'{who}{name(a)}의 {mv or "공격"}! {eff}({name(b)} {hp}/{top})',
             f"{who}{name(a)} used {mv}! {eff}({name(b)} {hp}/{top})" if mv else f"{who}{name(a)} attacks! {eff}({name(b)} {hp}/{top})")


def fight_state(ev, k):
    """기록 k 칸까지 본 지금 — {'me': [종, HP, 최대, 레벨], 'foe': [...]}."""
    now = {}
    for e in ev[:k]:
        if e[0] == 'trainer':
            now.clear()
        elif e[0] == 'send':
            now[e[1]] = [e[2], e[6] if len(e) > 6 else None, e[4] if len(e) > 4 else None, e[3]]  # 최대·지금 HP 는 내보낼 때 실려 온다(교체로 다시 나오면 남은 HP)
        elif e[0] == 'hit':
            side = 'foe' if e[1] == 'me' else 'me'
            if side in now:
                now[side][1:3] = [e[6], e[7]]
    return now


def toggle_showcase(st, b):
    """장식 고르기/빼기(훈장·체육관 배지) — 가진 것만, 최대 SHOWCASE_MAX. 결과 메시지."""
    if b.startswith('gen'):  # 도감 훈장은 첫 줄에 저절로 걸린다(dex_medals, 2026-12-14 사용자)
        return L('도감 훈장은 첫 줄에 자동으로 걸립니다.', 'Pokédex medals show on the first row automatically.')
    sc = st.setdefault('showcase', [])
    if b in sc:
        sc.remove(b)
        return L(f'[{badge_name(b)}] 장식을 뺐다.', f'Removed [{badge_name(b)}].')
    if not owned(st, b):
        return L('아직 받지 않았다.', "You haven't earned that yet.")
    if len(sc) >= SHOWCASE_MAX:
        return L(f'장식은 {SHOWCASE_MAX}개까지 — 하나를 빼고 고르자.', f'Up to {SHOWCASE_MAX} — remove one first.')
    sc.append(b)
    return L(f'[{badge_name(b)}] 를 장식했다!', f'Showing [{badge_name(b)}]!')


STAGE_ROWS = 5  # 만남 화면들(발견·배틀·볼·결과·세대 개방)의 그림 높이 — 패널 구석에 작게 두고 쓰는데 14줄로 커졌다(2026-12-21 사용자). 큰 패널이어도 그대로
QUIT_HUSH = 0.8  # 메인으로 막 돌아온 뒤 이 시간(초) 안의 q·Esc 는 닫기로 치지 않는다(2026-12-22 사용자 — 자꾸 튕긴다)
KEY_HUSH = 0.4  # 새 세대가 열린 화면(세대마다 한 번)에서만 키를 받지 않는 시간(초). ✨·전설·환상 발견에도 걸었더니 Enter 가 씹힌다고 해서 뺐다(2026-12-22 사용자).
# 그 전엔 새 종·볼·결과 화면에도 걸었더니
# Enter 0.15초 연타에 한 마리 11번(4번이면 되는데)이라 렉처럼 느껴졌다(2026-12-22 사용자)


def bar(frac, width, on='█', off='░'):
    f = round(max(0.0, min(1.0, frac)) * width)
    return on * f + off * (width - f)


def jo(nm, a, b):
    """받침에 맞는 조사 — jo('뮤츠', '이', '가') → '가'. 한글로 안 끝나면(메가뮤츠 X) 앞의 마지막 한글로."""
    c = next((c for c in reversed(nm) if '가' <= c <= '힣'), None)
    return a if c and (ord(c) - 0xAC00) % 28 else b


def have_kind(st, n):
    """n 을 잡은 적이 있나 — 도감·리전폼·특수 모습."""
    return n in st['caught'] or n in st.get('forms', []) or n in st.get('specials', [])


def wild_tags(st, wd, d=None, gold=0):
    """야생 이름 아래 한 줄 [(글, 속성)] — ✨ 처음 보는 색 · 우두머리 · 새 종/가진 종 · 전설/환상 · 타입. 변신한 야생은 겉모습으로 적어
    정체를 흘리지 않는다(2026-12-21 시안 A — 볼을 아낄지 정할 정보가 없었다)."""
    n, out = shown(wd), []
    if wd.get('shiny') and not wd.get('disguise'):
        out.append((L('✨ 가진 색', '✨ owned colour') if any(m['id'] == n and m.get('shiny') for m in st['box']) or n in st['shiny'] else
                    L('✨ 처음 보는 색', '✨ a new colour'), gold))
    if wd.get('alpha'):
        out.append((L('◆ 우두머리', '◆ alpha'), curses.A_BOLD))
    out.append((L('가진 종', 'owned'), 0) if have_kind(st, n) else (L('새 종', 'NEW'), curses.A_BOLD))
    if DEX[sp(n)][5]:
        out.append((L('환상', 'mythical') if DEX[sp(n)][5] == 2 else L('전설', 'legendary'), curses.A_BOLD))
    return out + type_tags(d, n)


def type_tags(d, n):
    """타입 이름들 [(글, 타입 색)] — 배틀 자료가 없으면 []."""
    return [(L(*(d.get('tnames', {}).get(tp, ['?', '?'])[:2])), type_attr(tp)) for tp in (d or {}).get('types', {}).get(n, [])]


def put_tags(scr, y, x, tags, end):
    """태그들을 ' · ' 로 이어 end 칸 앞까지 — 안 들어가는 것부터 뺀다."""
    for j, (text, attr) in enumerate(tags):
        if x + (3 if j else 0) + memo_w(text) > end:
            break
        x = put(scr, y, put(scr, y, x, ' · ', curses.A_DIM) if j else x, text, attr)
    return x


def wild_special(st, wd):
    """배틀 전에 발견 화면에서 멈출 야생인가 — 새 종 · ✨ · 전설·환상 · 우두머리(가진 일반 종은 멈추지 않는다, 2026-12-21 시안 A)."""
    n = shown(wd)
    return not have_kind(st, n) or bool(wd.get('shiny') and not wd.get('disguise')) or bool(DEX[sp(n)][5]) or bool(wd.get('alpha'))


def wild_name(wd):
    """화면에 적는 야생 이름 — ✨ · ◆ · 증표 칭호까지."""
    return ('✨' if wd.get('shiny') and not wd.get('disguise') else '') + ('◆' if wd.get('alpha') else '') + \
        (name(shown(wd)) if wd.get('alpha') else titled(wd.get('mark'), name(shown(wd))))


def met_text(wd):
    """등장 문구 — 만남마다 한 번만 나온다."""
    nm = wild_name(wd)
    if wd.get('raid'):
        return L(f'레이드 보스 {nm}{jo(nm, "이", "가")} 나타났다!', f'Raid boss {nm} appeared!')
    return L(f'앗! {"붉은 눈의" if wd.get("alpha") else "야생의"} {nm}{jo(nm, "이", "가")} 나타났다!', f'Oh! {"An alpha" if wd.get("alpha") else "A wild"} {nm} appeared!')


def put_steps(scr, h, w, now, tail=''):
    """만남 화면들 맨 아래 — '발견 ─ [배틀] ─ 포획' 과 오른쪽에 조작 안내."""
    x = 1
    for j, nm in enumerate((L('발견', 'found'), L('배틀', 'battle'), L('포획', 'catch'))):
        x = put(scr, h - 1, put(scr, h - 1, x, ' ─ ', curses.A_DIM) if j else x, f'[{nm}]' if j == now else nm, curses.A_BOLD if j == now else curses.A_DIM)
    if tail and x + 1 + memo_w(tail) < w:
        put(scr, h - 1, w - 1 - memo_w(tail), tail, curses.A_DIM)


def frame(scr, y, x, hh, ww, attr=curses.A_DIM):
    """(y, x) 에 hh×ww 둥근 테두리 — 안은 비워 둔다."""
    put(scr, y, x, '╭' + '─' * (ww - 2) + '╮', attr)
    for r in range(y + 1, y + hh - 1):
        put(scr, r, x, '│', attr)
        put(scr, r, x + ww - 1, '│', attr)
    put(scr, y + hh - 1, x, '╰' + '─' * (ww - 2) + '╯', attr)


def hp_box(scr, y, x, ww, label, lv, hp, top, mine, rev=False, attr=0):
    """배틀 상태 — 테두리 없이 이름·레벨, HP 막대(반 넘으면 녹색 · 5분의 1 넘으면 노랑 · 그 밑 빨강), 내 쪽만 숫자(2026-12-21 시안 A)."""
    lvt = f' Lv.{lv}'
    x2 = put(scr, y, x, fit(label, ww - len(lvt)), curses.A_BOLD | attr | (curses.A_REVERSE if rev else 0))  # rev: 맞은 순간 깜빡임
    put(scr, y, x2, lvt + ' ' * (x + ww - x2 - len(lvt)))
    frac = hp / top if top else 0
    color = curses.color_pair(1 if frac > 0.5 else 2 if frac > 0.2 else 3)
    x2 = put(scr, y + 1, x, 'HP ', curses.A_BOLD)
    put(scr, y + 1, x2, bar(frac, x + ww - x2), color | curses.A_BOLD)
    if mine:
        put(scr, y + 2, x, f'{hp}/{top}'.ljust(ww))


def main(scr):
    curses.curs_set(0)
    scr.keypad(True)
    scr.timeout(2000)
    # 위치 보고까지 받아야 아래 휠이 읽힌다 — macOS ncurses 6.0 은 아래 휠을 REPORT_MOUSE_POSITION 으로만 넘기고, 이게 없으면
    # getmouse 가 실패했다(2026-12-08 가상 터미널 실측). 터미널 모드는 그대로 1000(누름만)이라 마우스 이동 신호는 오지 않는다.
    curses.mousemask(curses.ALL_MOUSE_EVENTS | (0 if B5 else curses.REPORT_MOUSE_POSITION))  # 위치 알림은 아래 휠을 그걸로만 받는 PC 에서만(wheel_dir)
    curses.mouseinterval(0)
    curses.start_color()
    curses.use_default_colors()
    feed.init_colors()
    init_type_colors()
    gold = curses.color_pair(feed.NEEDS_PAIR) | curses.A_BOLD  # 이로치 이름 — 256색 220(#ffd700)
    view, top, msg, dg, sel = 'main', 0, '', 0, 0  # dg: 도감 쪽(0 전체 · 세대 · 리전폼 · 특수 모습) · sel: 가방·도감에서 커서가 놓인 줄
    was_view, home_at = 'main', 0  # 직전 화면 · 메인으로 돌아온 시각
    info, dmiss = None, False  # 도감 상세로 보고 있는 번호 · 도감에서 못 가진 것만(Tab)
    gsel, battle_now, wr_cache, confirm = None, None, {}, None
    trun, tlost, tsel, tcur, task = None, None, 0, 0, False  # 타워: 이어서 싸우는 중(또는 보상에서 멈춤) · 진 결과 · 위험한 판에서 고른 칸 · 표의 커서 · 새 도전을 물었나
    ahead, ahead_key, ahead_job = {}, None, None  # 타워 앞 상대들의 승률 {판: (내 팀, 추천)} · 무엇으로 계산했나 · 따로 뜬 프로세스
    gym_ok, gpick = None, 0  # 낮은 승률·이미 이긴 곳을 알고도 도전하기로 한 상대 · 팀 고르기에서 고른 쪽(0 내 팀 · 1 추천)
    rec_pre, rec_job = {}, None  # [추천] 미리 계산 — 열쇠(rec_inputs) → 팀(None 은 계산 중 · False 는 실패) · 따로 뜬 프로세스 하나
    rkind, gkeep = 'M', (0, 0)  # 레이드 목록 화면의 레이드 · 들어오기 전 체육관 화면 자리(왼쪽 줄, 오른쪽 칸)
    chg = None  # 변신 화면이 다루는 가방 번호
    use_last = {}  # 다시 열면 그 줄에서 — 알 종류(egg:km)마다 마지막으로 품은 종(같은 종 여러 개, 2026-12-16 사용자) · 'cap' 은 병뚜껑(은·금 함께)을 마지막에 쓴 (가방 번호, 종)(2026-12-17 사용자)
    ukey, chg_from, chg_only, ug = None, 'bag', [], 0  # ug: 물약·사탕 대상 목록의 세대 쪽(0 전체)  # 가방에서 고른 아이템 · 바꾸기 화면에서 돌아갈 곳
    found, got_now, hush = None, None, 0  # 발견 화면이 보여 줄 야생과 뒤이을 배틀 · 결과 화면 · 이 시각까지 온 키는 버린다(연타로 놓치지 않게)
    ball_pick = None  # 만남 화면에서 고른 볼(던지기 전까지는 고르기만)
    bag_sel, use_sel, cap_n = 0, 0, 1  # 가방·사용 화면에서 들어가기 전에 고르던 줄(돌아오면 그 줄로) · 은색 병뚜껑 쓸 개수
    pslot, query, pick_sort = 0, '', 1  # 팀 칸 고르기: 몇 번째 자리 · 이름 찾기 · 정렬(처음은 레벨순)
    mouse_at = None  # 직전 마우스 이벤트 자리(wheel_dir)
    sel_n, gsub_n = 0, 0  # 마지막으로 그린 목록 줄 수 — ↑↓ 가 끝에서 반대쪽으로 넘어갈 때 쓴다(2026-12-08 사용자)
    reborn_i = None  # 환생 때 데려갈 가방 번호
    mon_i, naming = None, None  # 포켓몬 상세 화면의 가방 번호 · 이름 짓는 중이면 입력 중인 글(아니면 None)
    searching = False  # 이름 찾기 입력 중인가 — F 로 켜고 Enter(검색어 유지)·Esc(지움)로 끈다(2026-11-05 사용자)
    gcol, gsub, gtop = 0, 0, 0  # 체육관 화면: 커서가 있는 열(0 왼쪽 · 1 오른쪽) · 오른쪽에서 고른 줄 · 오른쪽 맨 위 줄
    tm, tcol = 0, 1  # 교환 화면: 탭(0 박사에게 · 1 볼 바꾸기 · 2 포인트 교환) · 커서 자리(0 탭 · 1 종 칸이나 목록 · 2 낱마리) — 줄은 sel·top
    tdup, tsp = False, None  # 박사에게: 중복만(Tab) · 낱마리를 보고 있는 종
    tidy_skip = set()  # 중복 정리에서 x 로 뺀 포켓몬(tidy_key) — 교환 화면에 있는 동안만, 보내면 비운다(2026-11-10 사용자)
    bcat, bcol = 0, 0  # 훈장 화면: 왼쪽에서 고른 분류 · 커서가 있는 열 — 오른쪽 줄은 sel·top
    # confirm: 한 번 더 누르면 보낼 것  # 고른 체육관 · 추천 (체육관, 팀, 승률) · 배틀 재생 · 승률 캐시
    focus = None  # 고른 버튼(act) — 방향키로 옮기고 Enter 로 누른다. 단축키는 q(닫기)만 남겼다(2026-10-21)
    BATTLE = _battle.load()  # 체육관을 처음 열 때 없으면 받는다
    TYPES.update(BATTLE['types'] if BATTLE else {})  # 서식지 — 타입 자료가 없으면 거르지 않는다
    if not DEX or len(DEX[1]) < 9:  # 처음 열었거나 옛 형식(알에 쓸 베이비·부화 걸음 없음) — 도감을 받아 온다
        put(scr, 0, 0, L('PokeAPI 에서 포켓몬 도감을 받는 중…', 'Downloading the Pokédex from PokeAPI…'))
        scr.refresh()
        try:
            _pokedata.ensure()
            if not load_dex():
                raise ValueError(L('받은 도감 파일을 읽지 못했습니다', 'Could not read the downloaded Pokédex'))
        except Exception as e:  # 네트워크 오류 등 — 죽지 말고 보여 준다
            scr.erase()
            put(scr, 0, 0, L('포켓몬 도감을 받지 못했습니다:', 'Could not download the Pokédex:'), curses.A_BOLD)
            put(scr, 1, 0, f'{type(e).__name__}: {e}')
            put(scr, 3, 0, L('q 를 누르면 닫습니다', 'Press q to close'), curses.A_DIM)
            scr.refresh()
            scr.timeout(-1)
            while getkey(scr, -1) not in (ord('q'), 27):
                pass
            return
    if not FORMS:  # 리전폼 목록 — 못 받으면 리전폼 없이 돈다(다음에 열 때 다시)
        try:
            _pokedata.ensure_forms()
            load_forms()
        except Exception:
            pass
    if 10301 not in SPECIALS:  # 특수 모습 목록 — 같은 방식. 메가 지가르데 없는 옛 파일도 다시 받는다(전엔 비었을 때만 받아 옛 파일이 남았다)
        try:
            _pokedata.ensure_specials()
            load_specials()
        except Exception:
            pass
    self_path = os.path.abspath(__file__)
    code_stamp = lambda: max(os.path.getmtime(p) for p in glob.glob(os.path.join(os.path.dirname(self_path), '*.py')))  # noqa: E731
    code_mine = code_seen = code_stamp()
    code_at = time.time()
    while True:
        # 코드가 바뀌면(머지·자동 업데이트) 같은 인자로 다시 뜬다 — 열어 둔 화면이 옛 코드로 남지 않게(2026-11-05 사용자).
        # 허브와 같은 규칙: 파일이 5초 동안 안 바뀐 뒤, 새 파일에도 재시작 코드가 있을 때만. 진행은 저장 파일에 있고 화면만 처음으로.
        stamp = code_stamp()
        if stamp != code_seen:
            code_seen, code_at = stamp, time.time()
        elif stamp != code_mine and time.time() - code_at >= 5 and view == 'main':  # 하던 화면에서 메인으로 튕기지 않게, 메인에 왔을 때(2026-12-22 사용자)
            with open(self_path, encoding='utf-8') as f:
                restartable = 'os.execv(' in f.read()
            if restartable:
                if _gfx._six['key'] is not None:
                    _gfx.redraw()
                _gfx.kitty_hide(free=True)
                curses.endwin()
                os.execv(sys.executable, [sys.executable, self_path] + sys.argv[1:])
            code_mine = stamp  # 재시작 못 하는 버전이면 지금 코드로 계속
        st, t = load(), total_tokens()
        if st.get('_broken'):  # 빈 게임처럼 보여 주지 않는다 — 파일이 다시 읽히면 2초 안에 이어진다
            scr.erase()
            put(scr, 0, 0, L('저장 파일을 읽지 못했습니다 — 덮어쓰지 않고 기다립니다', "Can't read the save — waiting, not overwriting"), curses.A_BOLD)
            put(scr, 1, 0, f'{ROOT}/pokemon.json' + L(' (깨졌으면 사본: pokemon.json.bad)', ' (if corrupt, a copy: pokemon.json.bad)'))
            put(scr, 3, 0, L('q 를 누르면 닫습니다', 'Press q to close'), curses.A_DIM)
            scr.refresh()
            if getkey(scr, 2000) in (ord('q'), 27):
                return
            continue
        fresh = not st.get('reward_since') or st.get('super_earned') is None
        extra0 = st.get('extra', 0)
        got, born = reward(st), hatch(st, t)
        released = raid_release(st)
        badges = check_badges(st)
        full, wait = potion_full(st, t), genwait_news(st)
        gen_new = 'gen_seen' not in st
        if gen_new:  # 축하 화면을 본 가장 높은 세대 — 이 기능 전 저장·환생 직후는 지금 세대부터
            st['gen_seen'] = opened_gen(st)
        elif view == 'main' and not st['wild'] and opened_gen(st) > st['gen_seen']:
            st['gen_seen'], gen_new, view, focus, msg, hush = opened_gen(st), True, 'opened', None, '', time.time() + KEY_HUSH
        if got or born or badges or fresh or released or full or wait or gen_new:
            save(st)
        if born:
            msg = L('알이 부화했다! ', 'Eggs hatched! ') + ', '.join(('✨' if sh else '') + name(n) for n, sh in born)
        if got:
            k = st.get('extra', 0) - extra0  # 일한 보상은 탐색(2026-11-11) — 슈퍼볼 문구가 남아 있었다
            msg = L(f'오늘 여러 세션이 일을 내보냈다! 탐색 기회 +{k}!', f'Sessions shipped work! +{k} explores!')
        if badges:  # 방금 한 일의 문구(합체 등)는 남기고 뒤에 붙인다
            msg = (msg + ' · ' if msg else '') + L('훈장을 받았다: ', 'New medal: ') + ', '.join(badge_name(b) for b in badges)
        h, w = scr.getmaxyx()
        tight = w < 80  # 버튼 여백을 줄일 폭
        art = None
        if view == 'fight' and battle_now.get('wild') and battle_now['won'] and battle_now['k'] >= len(battle_now['ev']) and st['wild']:
            # 이긴 야생 배틀은 누를 것 없이 볼 화면으로 — [잡으러 가기] 한 단계를 없앴다(2026-12-21 시안 A). 결과는 그 화면 첫 줄에
            view, ball_pick, focus, msg = 'wild', default_ball(st), 'throw_sel', battle_now['wild']
            scr.timeout(2000)
        if view == 'wild' and not st['wild']:  # 다른 창에서 끝났다
            view = 'main'
        if view == 'fight' and battle_now['k'] < len(battle_now['ev']):
            battle_now['k'] += 1
            scr.timeout(600)  # 프레임 연출이 줄여 둔 대기를 되돌린다
            _gfx.sixel_touch()  # 기록이 한 줄 늘 때마다 tmux 가 패널을 다시 그려 Sixel 그림을 지운다 — 30초 아끼지 말고 다시 놓는다
        scr.erase()
        title = L(f' 포켓몬 · 누적 {fmt_tok(t)} 토큰 · ', f' Pokémon · {fmt_tok(t)} tokens total · ') + dex_text(st)
        if sum(map(memo.cw, title)) > w:  # 좁으면 앞의 이름·낱말을 떼고 숫자만
            title = f' {fmt_tok(t)} · ' + dex_text(st)
        put(scr, 0, 0, title + ' ' * w, curses.A_REVERSE)
        btns, navbtns = [], []  # navbtns: 방향키로 고르는 버튼들 (y, x, 끝, act, 글) — 목록 줄은 btns 에만(마우스용)
        if view == 'main':
            btns.append((0, 0, w - 1, 'trainer'))  # 맨 윗줄을 누르면 플레이어 정보(t 와 같다)

        def button(y, x, label, act):
            if w < 50:  # 아주 좁으면 '돌아가기 q' 의 q 꼬리도 뗀다(q 키는 그대로)
                label = label.removesuffix(' q')
            text = f'[{label}]' if tight else f'[ {label} ]'  # 좁은 패널이면 여백을 줄여 한 줄에 들어가게
            end = put(scr, y, x, text, curses.A_BOLD)
            btns.append((y, x, end, act))
            navbtns.append((y, x, end, act, text))
            return end + (1 if tight else 2)

        def list_foot(n, note, lines, label, hint, extra=None, at=None, back=None):
            """목록 화면(도감·가방·훈장)의 맨 아래 네 줄 — 요약과 위치 / 고른 것 / 누르면 생기는 일(또는 방금 한 일) / [Enter 가 하는 일] [돌아가기].
            어느 목록이든 같은 줄에서 읽는다(2026-12-22 시안 A)."""
            put(scr, h - 4, 1, '─' * (w - 2), curses.A_DIM)
            pos = f' {(sel if at is None else at) + 1} / {n}' if n else ''
            if note:
                put(scr, h - 4, 1, fit(note, w - 4 - memo_w(pos)) + ' ', curses.A_DIM)
            put(scr, h - 4, w - 1 - memo_w(pos), pos)
            for j, (text, attr) in enumerate([*lines[:1], (msg, curses.A_BOLD)] if msg else lines[:2]):
                put(scr, h - 3 + (j if lines else 1), 1, fit(text, w - 2), attr)
            x = button(h - 1, 1, label, 'enter') if label else 1
            if extra:  # 둘째 버튼 (글, act)
                x = button(h - 1, x, *extra)
            x = button(h - 1, x, back or L('돌아가기 q', 'back q'), 'back')
            if x + memo_w(hint) < w:
                put(scr, h - 1, x, hint, curses.A_DIM)

        def gym_plan(gs):
            """그 상대에게 (내 팀 가방 번호들, 승률, 추천 팀 또는 None(아직 계산 중), 승률)."""
            okey = repr(gym_opp(BATTLE, *gs, st)) if gs[1] == 'T' else ''  # 타워는 판마다 상대가 바뀐다

            def rate(ks):
                side = fighters(st, gym_side(st, *gs, ks))
                if not side:
                    return 0.0
                k_ = (tuple(side), *gs, okey)
                if k_ not in wr_cache:
                    wr_cache[k_] = gym_rate(BATTLE, side, *gs, st)
                return wr_cache[k_]
            mine, pick = [k for k, _, _ in gym_side(st, *gs)], rec_pre.get(rec_inputs(BATTLE, st, gs)[0]) or None
            return mine, rate(mine), pick, rate(pick) if pick else 0.0

        def tower_now():
            """다음 상대에게 지금 나갈 팀 — 저장에 있는 그대로 다시 센다(표의 숫자는 미리보기일 뿐)."""
            rk, cands, opp = rec_inputs(BATTLE, st, (0, 'T'))
            if not rec_pre.get(rk):
                if len(rec_pre) > 30:
                    rec_pre.clear()
                rec_pre[rk] = rec_run(BATTLE, cands, opp, (0, 'T'))
            mine, mr, pick, pr = gym_plan((0, 'T'))
            own = use_mine('T', mine, mr)
            return {'mine': mine, 'mr': mr, 'pick': pick or [], 'pr': pr, 'own': own, 'rate': mr if own else pr, 'opp': opp, 'mode': _lang.get('team_tower') if mine else None}

        def do_fight(gs, side):
            """한 판 싸우고 저장한다 — (배틀 화면이 쓸 기록, '') 또는 (None, 못 싸우는 까닭). side 는 그 판에만 나갈 가방 번호들(None 이면 내 팀)."""
            team = gym_side(st, *gs, side)
            pts0, tw0 = st.get('rpts', {}).get(str(gs[0]), 0), dict(tower_state(st))
            bag0 = dict(st.get('egg_bag', {}))  # 타워 상의 알 종류는 무작위 — 결과 줄에 받은 것을 그대로
            pre = {**tower_now(), 'no': tw0['streak'] + 1, 'best': tw0['best'], 'sent_mine': side is None, 'lv': max((lv for _, _, lv in team), default=0)} if gs[1] == 'T' else None
            won, ev, first = fight(st, t, BATTLE, *gs, pick=side)
            if won is None:
                return None, ev
            save(st)
            ups = [(n, lv, box_level(st['box'][k])) for k, n, lv in team if box_level(st['box'][k]) > lv]
            gain = GYM_WIN_XP + 10 * (8 if gs[1] in ('L', 'R', 'T') or gs[1] in FORM_RAIDS else gs[1]) if won else GYM_LOSE_XP
            tw = tower_state(st)
            # 기록엔 종 번호만 있어 이로치를 몰랐다(2026-11-09 이로치 가이오가가 보통 그림) — 팀의 이로치 종을 함께
            # shortcut: 같은 종이 이로치·보통 둘 다 팀에 있으면 둘 다 이로치로 그린다 — 그런 팀이 생기면 기록에 가방 번호를 싣는다
            return {'ev': ev, 'k': 0, 'won': won, 'first': first, 'xp': gain, 'ups': ups,
                    'shiny': {n for k_, n, _ in team if st['box'][k_].get('shiny')},
                    'tower': (tw['streak'], tw['best']) if gs[1] == 'T' else None, 'pre': pre, 'left': side_left(ev, 'me', len(team)),
                    'eggs': [km for km in _pokedata.EGG_KM for _ in range(st.get('egg_bag', {}).get(str(km), 0) - bag0.get(str(km), 0))],
                    'pts': (st['rpts'][str(gs[0])] - pts0, st['rpts'][str(gs[0])]) if gs[1] in FORM_RAIDS else None,
                    'key': f'champ{gs[0]}' if gs[1] == 'L' else f'gym:{gs[0]}-{gs[1]}'}, ''

        def tower_run(b=None, prev=''):
            """이어서 싸우기의 새 상태 — b 는 방금 배틀 화면으로 이긴 판(보상 판이었으면 그 결과를 보이며 멈춘 상태로)."""
            tw = tower_state(st)
            r = {'goal': (tw['streak'] // 7 + 1) * 7, 'rows': [], 'got': collections.Counter(), 'ups': {}, 'at': (tw['seed'], tw['streak'], tw['run']), 'prev': prev}
            if b:
                tower_add(r, b)
                r['goal'], r['done'] = tw['streak'], True
            return r

        def tower_add(r, b):
            """이긴 판 하나를 표와 받은 것에 더한다."""
            no = b['pre']['no']
            r['rows'].append((no, b['left']))
            r['got'].update({k: v for k, v in tower_loot(no, no).items() if k != 'egg'})
            r['got'].update(f'egg:{km}' for km in b['eggs'])
            r['got']['xp'] += b['xp']
            for n, lv0, lv1 in b['ups']:
                r['ups'][n] = (r['ups'].get(n, (lv0,))[0], lv1)

        def tower_got(r):
            ups = ''.join(f' · Lv↑ {name(n)} {a}→{b}' for n, (a, b) in r['ups'].items())  # 경험치는 맨 뒤 — 길면 거기부터 잘린다
            return (loot_text(r['got'] - collections.Counter(xp=10 ** 9)) + ups + ' · ' + loot_text({'xp': r['got']['xp']})).removeprefix(' · ')

        def gym_foot(gs, at, n, hint):
            """체육관·레이드 목록의 발치 — 상대 / 승률과 탐색 / [고른 팀으로 도전 Enter] [팀 바꾸기 Tab]. 고른 팀 앞에 ●."""
            g, i = gs
            opp, (mine, mr, pick, pr), cost = gym_opp(BATTLE, g, i, st), gym_plan(gs), gym_cost(st, i)
            foes = L('사천왕 ', 'Elite Four ') + ' · '.join(L(*BATTLE['tnames'].get(tp, ['', ''])) for tp in _battle.LEAGUE[g][:_battle.ELITE_COUNT]) + L(' → 챔피언', ' → Champion') if i == 'L' else \
                L('상대 ', 'Foe ') + ' · '.join(f'{name(n_)} Lv{lv}' for n_, lv, *_ in opp)
            own = use_mine(i, mine)
            odds = '●' * own + (L(f'내 팀 {win_pct(mr)}', f'my team {win_pct(mr)}') if mine else L('내 팀 없음', 'no team')) + ' · ' + '●' * (not own) + (L(f'추천 팀 {win_pct(pr)}', f'suggested {win_pct(pr)}') if pick else L('추천 팀 계산 중…', 'suggesting…'))
            list_foot(n, '', [(foes, 0), (L('승률 ', 'Odds ') + odds + L(f' · 탐색 {cost}회(남은 {tickets(st, t)})', f' · {cost} explores ({tickets(st, t)} left)') if w >= 56 else
                                             odds.replace(L('추천 팀', 'suggested'), L('추천', 'sug.')) + L(f' · 탐색 {cost}/{tickets(st, t)}', f' · {cost}/{tickets(st, t)}'), curses.A_DIM)],
                      L('그래도 도전 Enter', 'fight anyway Enter') if gym_ok == gs and msg else (L('내 팀으로 도전 Enter', 'fight · my team Enter') if own else L('추천 팀으로 도전 Enter', 'fight · suggested Enter')) if w >= 56 else L('도전 Enter', 'fight Enter'),
                      hint, (L('팀 바꾸기 Tab', 'switch Tab') if w >= 56 else L('팀 Tab', 'team Tab'), 'teamtab'), at=at)

        def primary(lines, act, bw=SIDE_W - 1):
            """주 버튼 — 메인·발견·배틀·볼·결과 모두 오른쪽 위 1~4줄 한자리(2026-12-21 시안 A — 화면마다 옮겨 다녔다). 좁으면 맨 아래 줄 위에
            폭 전체로. (글·그림이 쓸 오른쪽 끝, 아래 끝)."""
            if w >= 56:
                box_button(scr, 1, w - 1 - bw, bw, '\n'.join(lines), act, btns, navbtns, heavy=True)
                return w - 2 - bw, h - 1
            box_button(scr, h - 5, 1, w - 2, '\n'.join(lines), act, btns, navbtns, heavy=True)
            return w - 1, h - 5

        def stage(n, sh, y0, y1, end):
            """만남·결과의 그림 — y0 줄부터 STAGE_ROWS 줄(y1 을 넘지 않게), end 칸 앞 가운데에. 못 그리면 이름만."""
            tall_ = max(2, min(STAGE_ROWS, y1 - y0))
            a = big_art(art_of({'id': n, 'shiny': sh}), y0 + tall_ // 2, end // 2, max(2, int(tall_ / (SIXEL_SCALE if SIXEL else 1))), max(6, end - 4))
            if not a:
                put(scr, y0 + tall_ // 2, max(1, (end - memo_w(name(n))) // 2), name(n), gold if sh else curses.A_BOLD)
            return a

        if view == 'main':
            # 2026-12-21 시안 A(정돈): 맨 위 장식 · 동료(그림·이름·친밀도·💬 소식) · 팀 3×2 · 알 · 볼 · 과제 | 오른쪽에 주 버튼과 버튼 열, 맨 아래 h·g·닫기
            wide = w >= 56  # 좁으면 오른쪽 열 대신 아래에 — 주 버튼은 폭 전체, 나머지는 줄로
            x0 = lw = w - SIDE_W if wide else w
            k = tickets(st, t)
            today = datetime.now().astimezone().strftime('%Y-%m-%d')
            tasks = [r for r in (weekly_row(st), daily_row(st), today_row(st, today, len(shipped().get(today, ())))) if r]  # 이룬 줄은 숨는다(2026-12-14 사용자)
            side = [(L('도감', 'dex'), 'dex'), (bag_label(st, t), 'box'), (L('교환', 'trade'), 'trade'), (L('훈장', 'medals'), 'badges'), (L('체육관', 'gyms'), 'gyms')]
            low = [(lb.replace('\n', '·'), a) for lb, a in side] + [(L('닫기', 'close'), 'close')]
            rows_b = [] if wide else wrap_widths([memo_w(f'[{lb}]') + 1 for lb, _ in low], w)
            stop = h - 1 if wide else h - 4 - len(rows_b)  # 왼쪽 글이 쓸 수 있는 줄 끝(이 줄은 안 씀)
            if wide:
                primary(explore_label(st, t), 'encounter' if st['wild'] else 'explore')
            else:
                box_button(scr, stop, 1, w - 2, ' · '.join(explore_label(st, t)), 'encounter' if st['wild'] else 'explore', btns, navbtns, heavy=True)
            sy, art = draw_showcase(scr, st, 1, x0)
            pr = 3 if h < 36 else 4  # 동료 그림 높이 — 큰 패널이면 키운다
            note = msg or (L('과제로 탐색을 더 받을 수 있다', 'tasks give more explores') if k <= 0 and tasks and not st['wild'] else '')
            if st['partner'] is None:
                pic, px = None, 1
                put(scr, sy, 1, L('아직 동료가 없다', 'No partner yet'), curses.A_BOLD)
                put(scr, sy + 1, 1, L('탐색해서 첫 포켓몬을 잡자', 'Explore and catch your first Pokémon'))
            else:
                m = st['box'][st['partner']]
                pic = mon_art(partner_id_of(st), sy, w, 1, pr, max(8, x0 // 3))
                art = join_art(art, pic)
                px = pic[5] + 3 if pic else 1
                nx = put(scr, sy, px, L('동료', 'Partner'), gold) + 1  # 라벨은 이로치와 같은 금색(2026-12-14 사용자)
                plabel = fit(('✨' if m.get('shiny') else '') + ('◆' if m.get('alpha') else '') + mon_name(m) + f' Lv.{box_level(m)}', max(4, x0 - nx - 1))
                put(scr, sy, nx, plabel, gold if m.get('shiny') else curses.A_BOLD)
                btns.extend((sy + r, 1, x0 - 2, 'partner_pick') for r in range(2))  # 동료를 누르면 동료 고르기(2026-11-05 사용자)
                navbtns.append((sy, nx, nx + memo_w(plabel), 'partner_pick', plabel))
                put_hearts(scr, sy + 1, px, fit(friend_text(m), max(4, x0 - px - 1)), m)
            notes = fold('💬 ' + note, max(10, lw - px - 1))[:4] if note else []  # 소식은 동료가 말하는 자리에
            for j, line in enumerate(notes):
                put(scr, sy + 2 + j, px, line)
            y = sy + max(pr if pic else 2, 2 + len(notes)) + 1
            # 아래 구역(알 · 볼 · 과제)이 쓸 줄을 먼저 세고, 남은 줄로 팀 칸 크기를 정한다 — 셋이 다 빈 팀 줄은 한 줄로 접는다
            eggs = egg_lines(st, t)
            balls = L(f'몬스터\xa0{st["balls"]} · 슈퍼\xa0{st["super"]} · 하이퍼\xa0{st["hyper"]} · 마스터\xa0{st["master"]}',
                      f'Poké\xa0{st["balls"]} · Great\xa0{st["super"]} · Ultra\xa0{st["hyper"]} · Master\xa0{st["master"]}')
            tw = max(10, lw - 2)
            parts = [(L('알', 'eggs'), eggs), (L('볼', 'balls'), fold(balls, tw)), (L('과제', 'tasks'), tasks)]
            parts = [pt for pt in parts if pt[1]]
            team = [i for i in st.get('team', []) if i < len(st['box'])]
            full = [r for r in (0, 1) if len(team) > 3 * r]
            free = stop - y - sum(len(rows) for _, rows in parts) - (2 - len(full))
            graphics = w >= 44 and (SIXEL or KITTY)
            heads = free - len(parts) >= len(full) * (4 if graphics else 2)  # 구역 제목 — 팀 그림 두 줄이 들어갈 때만
            free -= len(parts) if heads else 0
            cw3 = max(10, (x0 - 1) // 3)
            cw_, ch_ = _gfx.cell_px() if graphics else (1, 2)
            cell_h, art_rows = team_layout(2 * max(0, free) // max(1, len(full)), graphics, max(1, int((cw3 - 1) * cw_ / ch_)))  # 그림은 대개 정사각형
            if h < 28 and art_rows:  # 작은 패널은 그림 2줄, 이름·개체값을 바로 아래(2026-11-10 사용자 배치)
                art_rows = min(art_rows, 2)
                cell_h = min(cell_h, art_rows + 3)
            for k_ in range(_battle.TEAM_MAX):  # 칸에서 Enter 면 그 자리에 넣을 포켓몬 고르기(slotpick)
                r, cx = k_ // 3, 1 + (k_ % 3) * cw3
                ly = y + (art_rows if r in full else 0)  # 이름 줄 — 그림 바로 아래
                if k_ < len(team):
                    mm = st['box'][team[k_]]
                    art = join_art(art, mon_art(art_of(mm), y, w, cx, art_rows, cw3 - 1))
                    label = fit(('✨' if mm.get('shiny') else '') + ('◆' if mm.get('alpha') else '') + mon_name(mm), cw3 - 7) + f' Lv.{box_level(mm)}'
                    put(scr, ly + 1, cx, iv_text(mm, False), curses.A_DIM)
                else:
                    label = L('+ 빈칸', '+ empty')
                btns.extend((yy, cx, cx + cw3 - 1, ('slot', k_)) for yy in range(y, ly + 1 + (r in full)))
                navbtns.append((ly, cx, cx + memo_w(label), ('slot', k_), label))
                put(scr, ly, cx, label, (gold if k_ < len(team) and st['box'][team[k_]].get('shiny') else 0) | (0 if k_ < len(team) else curses.A_DIM))
                if k_ % 3 == 2:
                    y += cell_h if r in full else 1
            for title_, rows in parts:
                if heads and y < stop:
                    put(scr, y, 1, title_ + ' ' + '─' * (lw - 3 - memo_w(title_)), curses.A_DIM)
                    y += 1
                for row in rows:
                    if y >= stop:
                        break
                    if rows is eggs:  # 글과 막대가 같은 방향(찬 만큼), 막대 길이는 모두 같게 — 전엔 글은 남은 양, 막대는 찬 양이라 거꾸로 읽혔다
                        who, frac, km, left = row
                        pic = egg_art(km, y, w)
                        art = join_art(art, pic)
                        put(scr, y, pic[5] + 2 if pic else 1, f'{km}km')
                        tail = f' {int(frac * 100):>3}% ' + L(f'{fmt_tok(left):>4} 남음', f'{fmt_tok(left):>4} left')
                        put(scr, y, 9, fit(who, 10))
                        put(scr, y, put(scr, y, 20, bar(frac, max(4, lw - 21 - memo_w(tail)), '▆', '▁')), tail)
                    else:
                        put(scr, y, 1, task_line(row, tw) if rows is tasks else row, curses.A_DIM if rows is tasks else 0)
                    y += 1
            where = [(L(f'h 서식지 {habitat(st)[1]}', f'h habitat {habitat(st)[2]}'), 'habitat'),
                     (L(f'g 세대 {hunt_gen(st) or "모두"}', f'g gen {hunt_gen(st) or "all"}'), 'hunt'), (L('t 내 정보', 't my info'), 'trainer')]
            x = 1
            for j, (text, a) in enumerate(where):
                x1 = put(scr, h - 1, put(scr, h - 1, x, ' · ', curses.A_DIM) if j else x, text, curses.A_DIM)
                btns.append((h - 1, x, x1, a))
                x = x1
            if wide:
                side_buttons(scr, side, x0, 5, h, btns, navbtns)
                button(h - 1, w - 2 - memo_w(L('[닫기 q]', '[close q]')) - (0 if tight else 2), L('닫기 q', 'close q'), 'close')
            else:
                for r, row in enumerate(rows_b):
                    x = 1
                    for i in row:
                        x = button(h - 1 - len(rows_b) + r, x, *low[i])
        elif view == 'found':  # 발견(2026-12-21 시안 A) — 새 종·✨·전설·우두머리는 배틀 전에 그림이 주인공인 화면에서 한 번 멈춘다
            wd = found['wd']
            sh = wd.get('shiny') and not wd.get('disguise')
            end, foot = primary([L('배틀 시작', 'Battle'), 'Enter'], 'go')
            y = para(scr, 1, met_text(wd), end, gold if sh else curses.A_BOLD)
            put_tags(scr, y, 1, found['tags'], end)
            if wd.get('alpha'):
                y += 1
                put(scr, y, 1, L(f'볼 {ALPHA_TRIES}번 안에 못 잡으면 도망친다', f'Flees after {ALPHA_TRIES} throws'), curses.A_DIM)
            pm = mon_name(st['box'][st['partner']]) if st['partner'] is not None else ''
            para(scr, min(foot - 3, y + 3 + STAGE_ROWS), L(f'동료 {pm}{jo(pm, "이", "가")} 싸운다 — 이기면 볼을 던진다', f'{pm} will fight — win and you can throw balls'), end, curses.A_DIM)
            art = stage(shown(wd), sh, y + 2, foot - 4, end)
            put_steps(scr, h, w, 0)
        elif view == 'wild':  # 볼 고르기 — 왼쪽 그림, 오른쪽 위 [던지기], 그 아래 던질 수 있는 볼과 도망
            wd, big = st['wild'], w >= 56
            sh = wd.get('shiny') and not wd.get('disguise')
            ball_pick = default_ball(st, ball_pick)
            bname = {b[0]: L(b[1].removesuffix('볼'), b[2]) for b in BALL_ORDER} | ({'ball': L('레이드', 'Raid')} if wd.get('raid') else {})
            end, foot = primary([L(f'{bname[ball_pick]} 던지기', f'Throw {bname[ball_pick]}'), L(f'잡힐 확률 {catch_chance(st, ball_pick):.0%}', f'{catch_chance(st, ball_pick):.0%} to catch')]
                                if ball_pick else [L('볼을 고르자', 'Pick a ball'), '↑↓'], 'throw_sel', 19)
            put(scr, 1, 1, fit(msg or L('야생 포켓몬이 기다리고 있다', 'It is waiting for you'), end - 2))
            put(scr, 3, 1, fit(L('야생의 ' if not wd.get('raid') else '레이드 보스 ', 'Wild ' if not wd.get('raid') else 'Raid boss ') + wild_name(wd), end - 2), gold if sh else curses.A_BOLD)
            put_tags(scr, 4, 1, wild_tags(st, wd, BATTLE, gold), end)
            rows = ball_choices(st)
            can = [(kind, k) for kind, k, ok in rows if ok]
            no = [bname[kind] for kind, k, ok in rows if not ok and k]  # 있어도 이 야생엔 못 던지는 볼
            none = [bname[kind] for kind, k, ok in rows if not k]
            runs = L('놓아주기', 'let go') if wd.get('raid') else L('도망', 'run')
            notes = []
            if wd.get('alpha'):
                left = ALPHA_TRIES - wd.get('tries', 0)
                notes.append(L(f'볼 {left}번 안에 못 잡으면 도망친다', f'Flees after {left} more throws'))
            if not ball_pick and any(kind == 'master' for kind, _ in can):  # 마스터볼은 저절로 고르지 않는다 — 전엔 '던질 볼이 없다'고 잘못 적었다
                notes.append(L(f'마스터볼 {st["master"]}개가 남았다 — ↓ 로 고르면 던진다', f'{st["master"]} Master Ball(s) left — press ↓ to pick one'))
            elif DEX[wd['id']][5] and not wd.get('raid') and not st['hyper']:
                notes.append(L('하이퍼볼이 없다' + (f' — 프레셔스 {wd["cherish"]}번이 기회' if wd.get('cherish') else ''), 'No Ultra Balls' + (f' — {wd["cherish"]} Cherish left' if wd.get('cherish') else '')))
                notes.append(L('볼을 더 얻으려면 [교환] — 야생은 기다린다', 'Swap for more in [trade] — it waits'))
            by, bx, bwid = (6, w - 20, 19) if big else (foot - len(can) - 1, 1, w - 2)
            if big:
                frame(scr, by, bx, len(can) + 2, bwid)
                by, bx, bwid = by + 1, bx + 1, bwid - 2
            for kind, k in can:
                left, right = ('● ' if kind == ball_pick else '  ') + bname[kind], f'{k} {catch_chance(st, kind):>4.0%}'
                right = right if memo_w(left + right) < bwid else str(k)
                put(scr, by, bx, left + ' ' * (bwid - memo_w(left + right)) + right, curses.A_BOLD if kind == ball_pick else 0)
                btns.append((by, bx, bx + bwid, ('ball', kind)))
                by += 1
            if big:
                for text in fold('·'.join(none) + ' 0', bwid) * bool(none) + fold(L(f'{"·".join(no)} 못 씀', f'{"/".join(no)} no use'), bwid) * bool(no):
                    by += 1
                    put(scr, by, bx, text, curses.A_DIM)
                box_button(scr, by + 2, w - 20, 19, runs + ' →', 'run', btns, navbtns)
            for j, text in enumerate(notes):
                put(scr, foot - 1 - len(notes) + j if big else 5 + j, 1, fit(text, (end if foot - 1 - len(notes) <= by + 5 else w) - 2), curses.A_DIM)
            art = stage(shown(wd), sh, 6 + (0 if big else len(notes)), foot - 2 - len(notes) if big else foot - len(can) - 2, end)
            if big:
                put_steps(scr, h, w, 2, L('↑↓ 볼 · → 도망 · q 나중에', '↑↓ ball · → run · q later'))
            else:
                x = button(h - 1, 1, runs, 'run')
                put(scr, h - 1, x, L('↑↓ 볼 · Enter 던지기', '↑↓ ball · Enter throw'), curses.A_DIM)
        elif view == 'got':  # 결과(2026-12-21 시안 A) — 잡은(놓친) 그림을 남기고 도감이 어떻게 바뀌었는지. 주 버튼이 곧 다음 탐색
            k = tickets(st, t)
            end, foot = primary([L('다시 탐색', 'Explore again'), L(f'{k}회 남음', f'{k} left')] if k > 0 else [L('메인으로', 'Main'), 'Enter'], 'explore' if k > 0 else 'back')
            put(scr, 1, 1, fit(got_now['title'], end - 2), gold if got_now['shiny'] else curses.A_BOLD)
            put(scr, 2, 1, fit(got_now['sub'], end - 2), gold if got_now['shiny'] else 0)
            lines = [x_ for text in got_now['lines'] + ([msg] if msg else []) for x_ in fold(text, max(10, end - 2))]
            y = min(5 + STAGE_ROWS, max(7, foot - 1 - len(lines)))  # 그림 바로 아래
            for j, text in enumerate(lines):
                put(scr, y + j, 1, text)
            art = stage(got_now['n'], got_now['shiny'], 4, y - 1, end)
            if w >= 56:
                y = box_button(scr, 6, w - SIDE_W, SIDE_W - 1, L('도감 보기', 'Pokédex'), ('info', got_now['n']), btns, navbtns)
                box_button(scr, y, w - SIDE_W, SIDE_W - 1, L('메인으로 q', 'main q'), 'back', btns, navbtns)
            put_steps(scr, h, w, 2 if got_now['won'] else -1, L('q 메인', 'q main'))
        elif view == 'opened':  # 세대 개방(2026-12-21 시안 A) — 전엔 허브 말풍선에만 떴다. 한 번만(st['gen_seen'])
            g, k = st['gen_seen'], tickets(st, t)
            end, foot = primary([L(f'{g}세대 탐색', f'Gen {g}'), L(f'{k}회 남음', f'{k} left')] if k > 0 else [L('메인으로', 'Main'), 'Enter'], 'explore' if k > 0 else 'back')
            put(scr, 1, 1, L(f'{g}세대가 열렸다!', f'Generation {g} is open!'), gold)
            have = sum(1 for n in st['caught'] if gen(n) == g - 1)
            put(scr, 3, 1, fit(L(f'{g - 1}세대 도감 {have}/{GEN_SIZE[g - 1]}', f'Gen {g - 1} Pokédex {have}/{GEN_SIZE[g - 1]}') + (L(' · 챔피언 ✔', ' · champion ✔') if str(g - 1) in st['league'] else ''), end - 2))
            facts = [(L('탐색', 'explore'), L(f'{g}세대 포켓몬 {GEN_SIZE[g]}종이 나온다', f'{GEN_SIZE[g]} Gen {g} species')), (L('체육관', 'gyms'), L(f'{g}세대 8곳이 열린다', f'8 Gen {g} gyms')),
                     (L('레벨', 'level'), L(f'상한 +{LV_PER_GEN}', f'cap +{LV_PER_GEN}'))]
            y = foot - 2 - len(facts)
            for j, (a, b) in enumerate(facts):
                put(scr, y + j, 1, a, curses.A_DIM)
                put(scr, y + j, 10, fit(b, end - 11))
            for j, n in enumerate([n for n in sorted((n for n in DEX if gen(n) == g and wild_ok(n)), key=order_key)][:3]):  # 맨 먼저 나올 셋 — 실루엣만
                ok_, a = info_pic(scr, art_of(n), 2, 5, 1 + j * ((end - 1) // 3), (end - 1) // 3 - 1, 2 * max(2, min(STAGE_ROWS, y - 6)), _pokedata.img_id(n))
                art = join_art(art, a)
            if w >= 56:
                y = box_button(scr, 6, w - SIDE_W, SIDE_W - 1, L(f'{g}세대 도감', f'Gen {g} dex'), ('dexgen', g), btns, navbtns)
                y = box_button(scr, y, w - SIDE_W, SIDE_W - 1, L('체육관', 'gyms'), 'gyms', btns, navbtns)
                box_button(scr, y, w - SIDE_W, SIDE_W - 1, L('메인으로 q', 'main q'), 'back', btns, navbtns)
        elif view == 'bag':  # 가방 = 아이템(2026-11-05 사용자) — 한 줄에 하나, U·Enter·클릭으로 쓸 포켓몬 고르기
            rows = bag_items(st)
            sel, sel_n = max(0, min(sel, len(rows) - 1)), len(rows)
            put(scr, 1, 1, L(f'가방 · {len(rows)}가지', f'Bag · {len(rows)} kinds'), curses.A_BOLD)
            wide = w >= 56
            put(scr, 2, 3, cell(L('이름', 'name'), 22) + cell(L('개수', 'count'), 6, True) + ('  ' + L('쓰임', 'use') if wide else ''), curses.A_DIM)
            lines, body = bag_sections(st, t, rows), max(1, h - 7)
            at = next(j for j, ln in enumerate(lines) if ln[1] == sel and ln[0] == 'row')
            top = 0 if at < body else max(0, min(max(top, at - body + 1), at, len(lines) - body))  # 구역 제목도 줄이라 화면 줄로 센다
            for j, ln in enumerate(lines[top:top + body]):
                if ln[0] == 'head':
                    put(scr, 3 + j, 1, '─' * (w - 2), curses.A_DIM)
                    put(scr, 3 + j, 1, fit(ln[1], w - 4) + ' ', curses.A_DIM)
                    continue
                key, c = rows[ln[1]]
                btns.append((3 + j, 1, w - 1, ('bagitem', ln[1])))
                text = ('▶ ' if ln[1] == sel else '  ') + cell(item_name(key), 22) + cell(fmt_tok(potion(st, t)) if key == 'potion' else str(c), 6, True) + ('  ' + ln[2] if wide else '')
                put(scr, 3 + j, 1, cell(text, w - 2), curses.A_REVERSE if ln[1] == sel else curses.A_DIM if key.startswith('stone:') and ln[2] != L('쓰면 사라진다', 'used up') else 0)
            key, use, pt = rows[sel][0], lines[at][2], potion(st, t)
            list_foot(len(rows), '', [(L(f'물약 {fmt_tok(pt)} / {fmt_tok(POTION_MAX)} ', f'Potion {fmt_tok(pt)} / {fmt_tok(POTION_MAX)} ') + bar(pt / POTION_MAX, 16) + f' {int(100 * pt / POTION_MAX)}%', 0) if key == 'potion' else
                                 (item_name(key) + f' · {use}', 0),
                                 (L(f'한 번 진화에 {fmt_tok(STAGE_XP[0])} 또는 {fmt_tok(STAGE_XP[1])}', f'{fmt_tok(STAGE_XP[0])} or {fmt_tok(STAGE_XP[1])} per evolution') if key == 'potion' else '', curses.A_DIM)],
                 L('품기 Enter', 'incubate Enter') if key.startswith('egg:') else L('누구에게 Enter', 'on whom Enter'), L('↑↓ 고르기', '↑↓ pick'))
        elif view == 'use' and ukey.startswith('egg:'):  # 가방 → 알 → 품을 종(egg_choices — F 이름·번호 찾기, 두 번 눌러 품기, 2026-12-07 사용자)
            rows, km, free = egg_choices(st, int(ukey[4:]), query), int(ukey[4:]), EGG_MAX - len(st.get('eggs', []))
            sel, sel_n, body = max(0, min(sel, len(rows) - 1)), len(rows), max(1, h - 7)
            cnt, bag = st.get('egg_bag', {}).get(str(km), 0), collections.Counter(m['id'] for m in st['box'])
            new = sum(1 for n in rows if n is not None and n not in st['caught'])
            put(scr, 1, 1, L(f'찾기: {query}▏ · Enter 확정 · Esc 지우기', f'find: {query}▏ · Enter keep · Esc clear') if searching else
                L(f'{km}km 알 {cnt}개', f'{km} km eggs ×{cnt}') + (L(f' · 새 종 {new}', f' · {new} new') if new else L(' · 모두 잡은 종', ' · all caught') if km != MYSTERY_KM else ''), curses.A_BOLD)
            right = L(f'빈 부화 칸 {free}', f'{free} free')
            if not searching:
                put(scr, 1, w - 1 - memo_w(right), right, curses.A_DIM)
            put(scr, 2, 3, L('번호 ', 'No.  ') + cell(L('이름', 'name'), 16) + cell(L('부화까지', 'hatches in'), 10, True) + cell(L('가방', 'bag'), 6, True), curses.A_DIM)
            top = max(0, min(max(top, sel - body + 1), sel, len(rows) - body))
            for k, n in enumerate(rows[top:top + body]):
                cur = top + k == sel
                text = ('▶ ' if cur else '  ') + (L('전설·환상 중 무작위', 'a random legendary or mythical') if n is None else
                    f'{n:04d} ' + cell(name(n), 16) + cell(fmt_tok(egg_steps(n) * EGG_STEP), 10, True) + cell(str(bag[n]), 6, True) + ('' if n in st['caught'] else L('  새 종', '  new')))
                btns.append((3 + k, 1, w - 1, ('userow', top + k)))
                put(scr, 3 + k, 1, cell(text, w - 2), (curses.A_REVERSE if cur else 0) | (0 if n is None or n in st['caught'] else curses.A_BOLD))
            if not rows:
                put(scr, 3, 1, L('찾는 포켓몬이 없다', 'No match') if query else L('이 단계에서 본 포켓몬이 없다', 'No seen species for this egg yet'), curses.A_DIM)
            n = rows[sel] if rows else None
            list_foot(len(rows), L(f'찾기 "{query}"', f'find "{query}"') if query and not searching else '', [
                (L(f'{name(n) if n else "무작위"} — 부화까지 {fmt_tok(egg_steps(n) * EGG_STEP)} · 개체값 {100 * IV_FLOOR // 15}% 이상', f'{name(n) if n else "Random"} — hatches in {fmt_tok(egg_steps(n) * EGG_STEP)} · IV {100 * IV_FLOOR // 15}%+') if rows else '', 0),
                (L(f'부화 칸이 다 찼다 — 가장 빠른 알 {fmt_tok(egg_lines(st, t)[0][3])} 남음', f'Incubators full — next free in {fmt_tok(egg_lines(st, t)[0][3])}') if free <= 0 else
                 L(f'품으면 알 {cnt} → {cnt - 1}개 · 빈 부화 칸 {free} → {free - 1}', f'eggs {cnt} → {cnt - 1} · free incubators {free} → {free - 1}') if rows else '', curses.A_DIM)],
                 (L('정말 품기 Enter', 'really incubate Enter') if confirm == ('use', ukey, n) else L('품기 Enter 두 번', 'incubate Enter ×2')) if rows and free > 0 else None, L('F 찾기', 'F find') if km != MYSTERY_KM else '')
        elif view == 'use':  # 가방 → 아이템 → 쓸 포켓몬(F 이름 찾기 — 자리 고르기와 같게, 2026-11-06 사용자)
            rows, pt = item_targets(st, ukey, query, ug), potion(st, t)
            pages = ukey in ('candy', 'potion')  # 진화 아이템은 ←→ 로 세대 쪽(2026-12-14 사용자)
            page = '' if not pages or query else ' ' + (L('◀ 전체 ▶', '◀ All ▶') if not ug else L(f'◀ {ug}세대 ▶', f'◀ Gen {ug} ▶'))
            put(scr, 1, 1, msg or item_name(ukey) + (f' {fmt_tok(pt)}' if ukey == 'potion' else '') + page + (L(f' — 찾기: {query}▏ · Enter 확정 · Esc 지우기', f' — find: {query}▏ · Enter keep · Esc clear') if searching else
                                                    L(f' — 누구에게 · F 찾기{f" ({query})" if query else ""}{" · ←→ 세대" if pages else ""}', f' — on whom? · F find{f" ({query})" if query else ""}{" · ←→ gen" if pages else ""}')),
                curses.A_BOLD if searching else curses.A_DIM)
            caps = ukey in ('cap', 'gcap')
            table = (pages or caps) and w >= 60  # 표 — 이름·레벨·개체값·진화하면·드는 양을 열로 맞추고 모자란 양을 적는다(2026-12-21 시안 A)
            if table:
                for x, text in ((3, L('이름', 'name')), (17, 'Lv'), (22, L('개체값', 'IV')), (30, L('낮은 능력치', 'lowest IVs') if caps else L('진화하면', 'evolves to'))) + (((45, L('드는 양', 'cost')),) if ukey == 'potion' else ()):
                    put(scr, 2, x, text, curses.A_DIM)
            y0, body = (3, h - 6) if table else (2, h - 4)
            sel = max(0, min(sel, len(rows) - 1))
            sel_n = len(rows)
            top = max(0, min(min(max(top, sel - body + 1), sel), len(rows) - body))
            og, have = (opened_gen(st), set(st['caught']) | set(st.get('forms', []))) if pages else (0, set())  # 보이는 줄만 — 세대 계산은 한 번
            for k, (i, ks, ok, why) in enumerate(rows[top:top + body]):
                mm = st['box'][i]
                cost = need_xp(mm['id']) if ukey == 'potion' else 0  # 물약은 줄마다 드는 양 — 병이 모자라면 흐리게
                nv = new_evos(st, mm['id'], og, have) if pages and not mm.get('shiny') else []  # 진화하면 새로 도감에 오를 모습(2026-12-14 사용자 — 왜 위에 있는지 보이게)
                arrow = (' → ' + '/'.join(name(c) for c in nv)) if nv else ''
                text = (f'⚔ ' if i in st.get('team', []) else '♥ ' if i == st['partner'] else '  ') + ('◆' if mm.get('alpha') else '') + \
                    (bag_text(mm, max(10, w - 13 - memo_w(arrow))) + arrow + f'  {fmt_tok(cost)}' if cost else bag_text(mm, max(10, w - 7 - memo_w(arrow))) + arrow + ('' if ok else f'  · {why}'))
                if table:
                    low = ' '.join(f'{L(STAT_KO[q_], STAT_EN[q_])}{v}' for v, q_ in sorted((v, q_) for q_, v in enumerate(iv_of(mm)))[:3])
                    text = ('⚔ ' if i in st.get('team', []) else '♥ ' if i == st['partner'] else '  ') + \
                        cell(('✨' if mm.get('shiny') else '') + ('◆' if mm.get('alpha') else '') + mon_name(mm), 13) + ' ' + cell(f'Lv{box_level(mm)}', 6) + cell(f'{iv_pct(mm):>3}%', 6) + \
                        (' ' + low if caps else cell(' ' + arrow.strip(), 15)) + (f' {fmt_tok(cost):>5}  ' + (L('가능', 'ready') if cost <= pt else L(f'{fmt_tok(cost - pt)} 부족', f'{fmt_tok(cost - pt)} short')) if cost else '')
                btns.append((y0 + k, 1, w - 1, ('userow', top + k)))
                put(scr, y0 + k, 1, text.ljust(w - 2) if top + k == sel else text,  # 이로치는 금색 — 같은 종이 여럿이면 구별이 안 됐다(2026-12-09 사용자)
                    (gold if mm.get('shiny') else 0) | (curses.A_REVERSE if top + k == sel else 0) | (0 if ok and cost <= pt else curses.A_DIM))
            if not rows:
                para(scr, 2, L('이 아이템을 쓸 수 있는 포켓몬이 없다.', 'No Pokémon can use this item.'), w, curses.A_DIM)
            else:
                mm = st['box'][rows[sel][0]]
                cost = need_xp(mm['id']) if ukey == 'potion' else 0
                put(scr, h - 3 if table else h - 2, 1, fit(iv_text(mm), w - 2), curses.A_DIM)
                if table and cost:
                    put(scr, h - 2, 1, L(f'물약 {fmt_tok(pt)} → {fmt_tok(pt - cost)}', f'potion {fmt_tok(pt)} → {fmt_tok(pt - cost)}') if cost <= pt else
                        L(f'물약이 {fmt_tok(cost - pt)} 모자란다', f'{fmt_tok(cost - pt)} more potion needed'), curses.A_DIM)
            x = button(h - 1, 1, L('쓰기', 'use'), 'use_sel')
            button(h - 1, x, L('돌아가기 q', 'back q'), 'back')
        elif view == 'trainer':  # 플레이어 정보(2026-11-11 사용자 — 환생에 필요해 넣음). 메인 맨 윗줄 클릭·t
            r, life, nb = run_stat(st), st.get('life', {}), st.get('rebirth', 0)
            put(scr, 2, 1, L('트레이너', 'Trainer'), curses.A_BOLD)
            if nb:
                put(scr, 2, 11, '★' * min(nb, 10) + (f'{nb}' if nb > 10 else ''), gold)
            tag = L(f'환생 {nb}회 · {nb + 1}회차', f'Rebirth {nb} · run {nb + 1}')
            put(scr, 2, max(12, w - 1 - memo_w(tag)), tag, curses.A_DIM)
            today_ = datetime.now().astimezone().strftime('%Y-%m-%d')
            days = (datetime.strptime(today_, '%Y-%m-%d') - datetime.strptime(r['start'], '%Y-%m-%d')).days + 1
            alphas = sum(1 for m in st['box'] if m.get('alpha'))
            ribbons = sum(len(m.get('ribbons', [])) for m in st['box'])
            rows = [(L('이번 회차', 'This run'), [L(f'{r["start"]} 시작 · {days}일째', f'started {r["start"]} · day {days}'),
                                              L(f'도감 {dex_total(st)[0]}/{dex_total(st)[1]} · 세대 {opened_gen(st)}/{GENS} · 챔피언 {len(st.get("league", {}))}',
                                                f'Dex {dex_total(st)[0]}/{dex_total(st)[1]} · Gen {opened_gen(st)}/{GENS} · Champion {len(st.get("league", {}))}'),
                                              L(f'이로치 {len(st["shiny"])} · 우두머리 {alphas} · 리본 {ribbons}', f'Shinies {len(st["shiny"])} · Alphas {alphas} · Ribbons {ribbons}')]),
                    (L('누적', 'All time'), [L(f'잡은 포켓몬 {life.get("caught", 0) + r["caught"]:,} · 이로치 {life.get("shiny", 0) + len(st["shiny"])} · 전설·환상 {life.get("legend", 0) + legends_caught(st)}',
                                             f'Caught {life.get("caught", 0) + r["caught"]:,} · Shinies {life.get("shiny", 0) + len(st["shiny"])} · Legends {life.get("legend", 0) + legends_caught(st)}'),
                                           L(f'체육관·사천왕 승리 {life.get("wins", 0) + r["wins"]:,} · 탐색 {life.get("explores", 0) + r["explores"]:,}',
                                             f'Gym/league wins {life.get("wins", 0) + r["wins"]:,} · Explores {life.get("explores", 0) + r["explores"]:,}'),
                                           L(f'일한 날 {len(st.get("rewarded", []))} · 최장 연속 {best_streak(st)}일', f'Work days {len(st.get("rewarded", []))} · Longest streak {best_streak(st)}')])]
            if nb:
                rate = SHINY_RATE * 2 ** min(nb, REBIRTH_SHINY_CAP)
                rows.append((L('환생 혜택', 'Perks'), [L(f'이로치 ×{2 ** min(nb, REBIRTH_SHINY_CAP)} (1/{round(1 / rate)} · 부적 세대 1/{round(1 / rate / 2)}) · 우두머리 ×{REBIRTH_ALPHA}',
                                                       f'Shiny ×{2 ** min(nb, REBIRTH_SHINY_CAP)} (1/{round(1 / rate)} · charm gens 1/{round(1 / rate / 2)}) · Alpha ×{REBIRTH_ALPHA}'),
                                                     L('출발 보급 — 환생마다 마스터볼 1 · 하이퍼볼 5', 'Supply — a Master Ball and 5 Ultra Balls each rebirth')]))
                comp = [m for m in st['box'] if m.get('companion')]
                if comp:
                    m = comp[0]
                    rows.append((L('동행', 'Companion'), [('✨' if m.get('shiny') else '') + mon_name(m) + (f'({name(m["id"])})' if m.get('nick') else '')
                                                         + f' Lv{box_level(m)} · ' + L(f'리본 {len(m.get("ribbons", []))}', f'{len(m.get("ribbons", []))} ribbons'),
                                                         L('모든 세대 체육관·사천왕에 나갈 수 있다', 'May enter any generation\'s gyms and leagues')]))
            # 환생 조건 — 도감 · 그 아래 세대별(2026-12-14 사용자) · 나머지는 폭에 맞춰 이어서. 채운 것은 녹색 ✔
            ok = lambda nm, a, b: (f'✔ {nm} {a}/{b}', curses.color_pair(1)) if a >= b else (f'{nm} {a}/{b}', 0)  # noqa: E731
            goals, rg = rebirth_goals(st), rebirth_gens(st)
            done = '·'.join(str(g) for g, a, b in rg if a >= b)
            gens_ = ([(L(f'✔ {done}세대', f'✔ Gen {done}'), curses.color_pair(1))] if done else []) + \
                [(L(f'{g}세대 {a}/{b}', f'Gen {g} {a}/{b}'), 0) for g, a, b in rg if a < b]
            rows.append((L('환생 조건', 'Rebirth'), [[ok(*goals[0]), (L(f'  세대마다 {REBIRTH_PCT}%', f'  {REBIRTH_PCT}% of each gen'), curses.A_DIM)]] +
                         [[('  ', 0)] + ln for ln in pack(gens_, w - 6)] + pack([ok(*g_) for g_ in goals[1:]], w - 4)))
            hist = st.get('runs', [])[-3:]
            rows.append((L('회차 기록', 'Runs'), [L(f'{len(st.get("runs", [])) - len(hist) + k + 1}회차 {x["start"]} ~ {x["end"]}', f'Run {len(st.get("runs", [])) - len(hist) + k + 1} {x["start"]} ~ {x["end"]}')
                                                 for k, x in enumerate(hist)] + [L(f'{nb + 1}회차 {r["start"]} ~ 진행 중', f'Run {nb + 1} {r["start"]} ~ now')]))
            out = []  # 그릴 줄 — 섹션 머리줄은 글(가로선 위 제목), 나머지는 [(글, 속성)] 조각(2026-12-14 사용자 — 섹션을 뚜렷이)
            for head, lines in rows:
                out += [head] + [ln if isinstance(ln, list) else [(ln, 0)] for ln in lines]
            room = max(1, h - 6)  # 3 ~ h-4 줄 — 넘치면 ↑↓·휠로 굴린다(환생 뒤엔 혜택·동행이 붙어 24줄에 안 들어간다)
            top = max(0, min(top, len(out) - room))
            more = len(out) > room
            put(scr, 1, 1, msg or L('q 돌아가기' + (' · ↑↓ 넘기기' if more else ''), 'q back' + (' · ↑↓ scroll' if more else '')), curses.A_DIM)
            for y, ln in enumerate(out[top:top + room], 3):
                if isinstance(ln, str):
                    put(scr, y, 1, '─' * (w - 2), curses.A_DIM)
                    put(scr, y, 3, f' {ln} ', curses.A_BOLD)
                    continue
                x_ = 3
                for text, a in ln:
                    if x_ < w - 1:
                        put(scr, y, x_, fit(text, w - 1 - x_), a)
                    x_ += memo_w(text)
            if top:
                put(scr, 3, w - 3, '▲', curses.A_DIM)
            if top + room < len(out):
                put(scr, h - 4, w - 3, '▼', curses.A_DIM)
            x = 1
            if can_rebirth(st):
                head = L('환생 열림', 'Rebirth open') if st.get('rebirth_pass') and not all(a >= b for _, a, b in rebirth_goals(st)) else L('모두 채웠다', 'All done')
                more = any(o.get('companion') for o in st['box'])  # 지난 동행은 저절로 함께 — 고르는 것은 1마리 더
                put(scr, h - 3, 1, fit(head + (L(' — 1마리를 더 데리고 처음부터 다시 시작할 수 있다.', ' — start over with one more Pokémon.') if more else
                                              L(' — 1마리와 함께 처음부터 다시 시작할 수 있다.', ' — start over with one Pokémon.')), w - 2), curses.color_pair(0) | curses.A_BOLD)
                x = button(h - 1, 1, L('환생', 'rebirth'), 'reborn_start')
            button(h - 1, x, L('돌아가기 q', 'back q'), 'back')
        elif view == 'reborn':  # 환생 확인 — 데려갈 1마리를 고른 뒤
            m = st['box'][reborn_i]
            comps = sum(1 for j, o in enumerate(st['box']) if o.get('companion') and j != reborn_i)
            put(scr, 2, 1, L('정말 환생할까?', 'Really start over?'), curses.A_BOLD)
            put(scr, 4, 1, fit(L('데려가는 포켓몬  ', 'Bringing  ') + ('✨' if m.get('shiny') else '') + mon_name(m) + (f'({name(m["id"])})' if m.get('nick') else '') + f' Lv{box_level(m)}'
                               + (L(f' · 지난 동행 {comps}마리', f' · {comps} past companions') if comps else ''), w - 2), gold)
            y = para(scr, 6, L(f'처음으로 돌아가는 것 — 도감·연구 · 가방(데려가는 {comps + 1}마리 빼고 {len(st["box"]) - comps - 1}마리) · 볼·도구·알 · 빛나는 부적 · 체육관 배지·사천왕·레이드 · 배틀 타워 기록(0층부터) · 훈장 · 장식',
                                 f'Reset — Pokédex and research · the bag (all {len(st["box"]) - comps - 1} but the {comps + 1} coming along) · balls, items, eggs · Shiny Charms · gym badges, leagues, raids · Battle Tower (from 0) · medals · showcase'), w)
            y = para(scr, y + 1, L(f'남는 것 — 탐색 기회 {tickets(st, t)} · 일한 보상 연속 {streak(st, datetime.now().astimezone().strftime("%Y-%m-%d"))}일 · 누적 기록',
                                   f'Kept — {tickets(st, t)} explores · work streak · all-time records'), w)
            nb = st.get('rebirth', 0) + 1
            y = para(scr, y + 1, L(f'받는 것 — ★{nb} · 이로치 ×{2 ** min(nb, REBIRTH_SHINY_CAP)} · 우두머리 ×{REBIRTH_ALPHA} · 마스터볼 1 · 하이퍼볼 5 · {mon_name(m)}에게 환생 리본 · 모든 세대 체육관에 나갈 수 있음',
                                   f'Gain — ★{nb} · shiny ×{2 ** min(nb, REBIRTH_SHINY_CAP)} · alpha ×{REBIRTH_ALPHA} · Master Ball + 5 Ultra Balls · Rebirth Ribbon · may enter any gym'), w)
            put(scr, min(y + 1, h - 3), 1, fit(L('[환생]을 누르면 바로 환생한다 — 되돌릴 수 없다', 'Pressing [rebirth] starts over — it cannot be undone'), w - 2), gold)
            x = button(h - 1, 1, L('환생', 'rebirth'), 'reborn_do')
            button(h - 1, x, L('그만두기 q', 'cancel q'), 'back')
        elif view == 'mon':  # 포켓몬 상세(2026-11-10 사용자) — 증표·리본(PokeAPI 그림)·이름 짓기. 팀 자리 고르기에서 i
            m = st['box'][mon_i]
            sh, mk, rs = m.get('shiny'), m.get('mark'), m.get('ribbons', [])
            if naming is not None:
                put(scr, 1, 1, fit(L(f'이름: {naming}▏  Enter 저장 · Esc 취소 · 비우면 원래 이름', f'Name: {naming}▏  Enter save · Esc cancel · empty = species'), w - 2), curses.A_BOLD)
            else:
                put(scr, 1, 1, fit(msg or L('N 이름 짓기 · q 돌아가기', 'N name · q back'), w - 2), curses.A_DIM)
            head = ('✨' if sh else '') + ('◆' if m.get('alpha') else '') + titled(mk, mon_name(m)) \
                + (f'  ({name(m["id"])})' if m.get('nick') else '') + f'  Lv{box_level(m)}'
            put(scr, 2, 1, fit(head, w - 2), (gold if sh else 0) | curses.A_BOLD)
            put(scr, 3, 1, fit(iv_text(m), w - 2), curses.A_DIM)
            put_hearts(scr, 4, 1, fit(L(f'친밀도 {hearts(m)}  {friend_lv(m)}단계 · {m.get("friend", 0)}점', f'Friend {hearts(m)}  Lv{friend_lv(m)} · {m.get("friend", 0)} pts'), w - 2), m)  # 2026-12-14 사용자
            put(scr, 5, 1, fit(L('증표  ', 'Mark     ') + (mark_name(mk) if mk else L('없음 — 야생이 드물게 달고 나온다', 'none — wild ones rarely carry one')), w - 2),
                0 if mk else curses.A_DIM)
            put(scr, 6, 1, L(f'리본  {len(rs)}개', f'Ribbons  {len(rs)}'), 0 if rs else curses.A_DIM)
            y = 7
            if not rs:
                y = para(scr, y, L('받는 법 — ', 'How — ') + ribbon_how(), w, curses.A_DIM)
            for r in rs[:max(0, h - 13)]:  # 그림 자리(아래 4줄)를 남기고
                put(scr, y, 3, fit('· ' + L(RIBBONS[r][1], RIBBONS[r][2]), w - 4))
                y += 1
            keys = ([f'mark:{mk}-mark'] if mk else []) + [f'ribbon:{RIBBONS[r][0]}' for r in rs]
            per = max(1, (w - 4) // 8)  # 한 줄에 몇 개 — 3줄 높이 그림이 7칸쯤
            lines = -(-len(keys) // per) if keys else 0
            rows_ = min(3 * lines, h - 3 - (y + 1))
            if keys and rows_ >= 2:
                art = badge_art(st, keys, y + 1, 2, rows_, per if lines > 1 else 0)
                if art and art[5] > w - 4:
                    art = None
            x = button(h - 1, 1, L('이름 짓기 N', 'name N'), 'nick')
            button(h - 1, x, L('돌아가기 q', 'back q'), 'back')
        elif view == 'slotpick':  # 팀 칸 Enter — 이 자리에 넣을 포켓몬 고르기(이름 찾기 · Tab 정렬)
            team = [i for i in st.get('team', []) if i < len(st['box'])]
            rows = slot_rows(st, pslot, query, pick_sort)
            head_ = (msg or (L('환생 — 데려갈 1마리', 'Rebirth — pick one to bring') if pslot == -2 else L('동료', 'Partner') if pslot == -1 else L(f'팀 {pslot + 1}번 자리', f'Team slot {pslot + 1}'))
                + (L(f' — 찾기: {query}▏ · Enter 확정 · Esc 지우기', f' — find: {query}▏ · Enter keep · Esc clear') if searching else
                   L(f' — F 찾기{f" ({query})" if query else ""} · Tab 정렬 {SORTS[pick_sort][0]} · Enter 넣기 · q 돌아가기',
                     f' — F find{f" ({query})" if query else ""} · Tab sort {SORTS[pick_sort][1]} · Enter put · q back')))
            if pslot == -2 and not msg and not searching:
                head_ = head_.replace('Enter 넣기 · q 돌아가기', 'Enter 고르기 · q 그만두기').replace('Enter put · q back', 'Enter pick · q cancel')
            put(scr, 1, 1, head_,
                curses.A_BOLD if searching else curses.A_DIM)
            body = h - 4
            sel = max(0, min(sel, len(rows) - 1))
            sel_n = len(rows)
            top = max(0, min(min(max(top, sel - body + 1), sel), len(rows) - body))
            for k, i in enumerate(rows[top:top + body]):
                if i is None:
                    text, attr = L('— 이 자리 비우기 —', '— empty this slot —'), curses.A_DIM
                else:
                    mm = st['box'][i]
                    mark = (f'⚔{team.index(i) + 1} ' if i in team else '   ') + ('✨' if mm.get('shiny') else '') + ('◆' if mm.get('alpha') else '')
                    text, attr = mark + bag_text(mm, w - 11), gold if mm.get('shiny') else 0
                    if pslot == -1:
                        text = with_hearts(text, mm, w - 2)
                btns.append((2 + k, 1, w - 1, ('pickrow', top + k)))
                if pslot == -1 and i is not None and top + k != sel:
                    put_hearts(scr, 2 + k, 1, text, mm, attr)
                else:
                    put(scr, 2 + k, 1, text.ljust(w - 2) if top + k == sel else text, attr | (curses.A_REVERSE if top + k == sel else 0))
            if not rows:
                put(scr, 2, 1, L('찾는 이름이 없다.', 'No match.'), curses.A_DIM)
            elif rows[sel] is not None:  # 고른 줄의 개체값 여섯 — 목록은 %만(2026-11-06 사용자)
                put(scr, h - 2, 1, fit(iv_text(st['box'][rows[sel]]), w - 2), curses.A_DIM)
            x = button(h - 1, 1, L('넣기', 'put'), 'pick_sel')
            x = button(h - 1, x, L('자세히 i', 'info i'), 'mon_open')
            button(h - 1, x, L('돌아가기 q', 'back q'), 'back')
        elif view == 'badges':  # 2026-11-05 사용자: 체육관처럼 두 열 — 왼쪽 장식 중·분류, 오른쪽 그 분류의 훈장
            groups = medal_groups(st)
            bcat = max(0, min(bcat, len(groups) - 1))
            lw, narrow, body = 18, w < 56, max(1, h - 7)  # 좁으면 왼쪽 열을 접고 한 열씩
            rx = 1 if narrow else lw + 3
            rw = w - rx - 1
            put(scr, 1, 1, L(f'훈장 {len(st["badges"])}/{len(BADGES)} · 장식 {len(st.get("showcase", []))}/{SHOWCASE_MAX}', f'Medals {len(st["badges"])}/{len(BADGES)} · shown {len(st.get("showcase", []))}/{SHOWCASE_MAX}'), curses.A_BOLD)
            ids, picks, lists_ = groups[bcat][1], st.get('showcase', []), len(groups) - len({x for x, _ in groups} - {L('곧 받을 것', 'Next up'), L('장식 중', 'Showing'), L('받은 것', 'Earned')})
            if not (narrow and bcol):
                put(scr, 2, 3, L('분류', 'group'), curses.A_DIM)
                gtop_ = max(0, min(bcat - body // 2, len(groups) - body))
                for k, (label, gi) in enumerate(groups[gtop_:gtop_ + body], gtop_):
                    cur = k == bcat
                    count = str(len(gi)) if k < lists_ else f'{sum(1 for b in gi if owned(st, b))}/{len(gi)}'
                    text = ('▶ ' if cur and not bcol else '● ' if cur else '  ') + cell(label, lw - 7) + cell(count, 5, True)
                    put(scr, 3 + k - gtop_, 1, text, (curses.A_REVERSE if not bcol else curses.A_BOLD) if cur else 0)
                    btns.append((3 + k - gtop_, 1, 1 + lw, ('medleft', k)))
            if not narrow or bcol:
                put(scr, 2, rx + 2, L('훈장', 'medal') if not narrow else groups[bcat][0], curses.A_DIM)
                right = L('받은 날 · 진행', 'earned · progress')
                put(scr, 2, w - 1 - memo_w(right), right, curses.A_DIM)
                sel, sel_n = max(0, min(sel, len(ids) - 1)), len(ids)
                arows = min(STAGE_ROWS, body - 7)  # 훈장 그림은 늘 목록 아래 같은 줄에 — 고를 때마다 자리가 바뀌었다
                lb = body - arows - 1 if arows >= 3 else body
                top = max(0, min(max(top, sel - lb + 1), sel, len(ids) - lb)) if bcol else 0
                for k, b in enumerate(ids[top:top + lb]):  # 받은 것은 날짜, 못 받은 것은 진행 · 📌 는 장식 중
                    cur, got, goal = bcol and top + k == sel, owned(st, b), badge_goal(st, b)
                    note = (L('자동', 'auto') if b.startswith('gen') else '📌' if b in picks else '') + '  ' + (st['badges'].get(b) or st.get('gym', {}).get(b, '')) if got else \
                        (bar(goal[0] / goal[1], 7) + ' ' if rw >= 36 else '') + cell(f'{min(goal[0], goal[1])}/{goal[1]}', 7, True) if goal else L('아직', 'not yet')
                    put(scr, 3 + k, rx, ('▶ ' if cur else '  ') + cell(badge_name(b), rw - 3 - memo_w(note)) + ' ' + note, (curses.A_REVERSE if cur else 0) | (0 if got else curses.A_DIM))
                    btns.append((3 + k, rx, w - 1, ('pin', b)))
                if top + lb < len(ids):
                    put(scr, 3 + lb, rx + 2, L(f'▼ {len(ids) - top - lb}개 더', f'▼ {len(ids) - top - lb} more'), curses.A_DIM)
                if not ids:
                    put(scr, 3, rx + 2, fit(L('아직 없다', 'nothing yet'), rw - 2), curses.A_DIM)
                if bcol and ids and owned(st, ids[sel]) and arows >= 3:
                    art = badge_art(st, [ids[sel]], h - 4 - arows, rx + 2, arows)
            if bcol and ids:
                b = ids[sel]
                goal, full = badge_goal(st, b), len(picks) >= SHOWCASE_MAX
                say = L('메인 첫 줄에 자동으로 걸린다', 'shows on the main screen by itself') if b.startswith('gen') else \
                    (L('메인 둘째 줄에 걸려 있다', 'showing on the main screen') if b in picks else L('메인 둘째 줄에 걸 수 있다', 'can show on the main screen')) if owned(st, b) else \
                    L(f'{goal[1] - goal[0]} 남았다', f'{goal[1] - goal[0]} to go') if goal and goal[1] > goal[0] else L('아직 받지 않았다', 'not earned yet')
                can = owned(st, b) and not b.startswith('gen') and (b in picks or not full)
                list_foot(len(ids), '', [(f'{badge_name(b)} · {say}', 0), (L('빈자리 없음 — 📌 를 하나 내리면 걸 수 있다', 'No room — take one 📌 down first') if full and b not in picks else
                                                                      L(f'걸린 것 {len(picks)} · 빈자리 {SHOWCASE_MAX - len(picks)}', f'{len(picks)} shown · {SHOWCASE_MAX - len(picks)} free'), curses.A_DIM)],
                     (L('내리기 Enter·P', 'take down Enter·P') if b in picks else L('걸기 Enter·P', 'show Enter·P')) if can else None, L('← 분류', '← groups'))
            else:
                list_foot(0, '', [(L('진행률이 높은 셋 · 지금 열린 세대에서 받을 수 있는 것', 'The three closest ones you can earn now') if groups[bcat][0] == L('곧 받을 것', 'Next up') else
                              L('메인 화면에 걸어 둔 훈장과 배지', 'Medals and badges on your main screen') if groups[bcat][0] == L('장식 중', 'Showing') else
                              L(f'{groups[bcat][0]} · 받은 것 {sum(1 for b in ids if owned(st, b))}', f'{groups[bcat][0]} · {sum(1 for b in ids if owned(st, b))} earned'), curses.A_DIM)],
                     L('안으로 Enter', 'open Enter') if ids else None, L('↑↓ 분류', '↑↓ groups'))
        elif view == 'gyms':  # 2026-11-05 사용자 설계: 왼쪽 레이드 · 배틀 타워 · 세대들, 오른쪽에 고른 세대의 관·사천왕
            left = gym_left(st)
            body, narrow = max(1, h - 7), w < 56  # 좁으면 한 열씩
            sel = max(0, min(sel, len(left) - 1))
            sel_n = len(left)
            lw = 18
            rx = 1 if narrow else lw + 3
            rw = w - rx - 1
            kind, g = left[sel] if left else ('G', 1)
            put(scr, 1, 1, L('배틀 타워', 'Battle Tower') if narrow and gcol and kind == 'T' else L(f'체육관 · 배지 {len(st.get("gym", {}))} · 챔피언 {len(st.get("league", {}))}', f'Gyms · {len(st.get("gym", {}))} badges · {len(st.get("league", {}))} champions'), curses.A_BOLD)
            if kind == 'G' and w >= 56:
                put(scr, 1, w - 1 - memo_w(L('P 장식', 'P show')), L('P 장식', 'P show'), curses.A_DIM)
            mark = lambda cur: '▶ ' if cur else '  '  # noqa: E731
            if not (narrow and gcol):
                top = max(0, min(max(top, sel - body + 1), sel, len(left) - body))
                for k, (kd, gg) in enumerate(left[top:top + body], top):
                    cur, tw = k == sel, tower_state(st)
                    label, count = (L('레이드', 'Raids'), '') if kd == 'R' else (L('배틀 타워', 'Tower'), str(tw['streak'])) if kd == 'T' else \
                        (L(f'{gg}세대', f'Gen {gg}') + (' 👑' if str(gg) in st.get('league', {}) else ''), f'{sum(1 for i in range(8) if gym_won(st, gg, i))}/8')
                    text = (mark(cur) if not gcol else '● ' if cur else '  ') + cell(label, lw - 7) + cell(count, 5, True)
                    put(scr, 3 + k - top, 1, text, (curses.A_REVERSE if not gcol else curses.A_BOLD) if cur else 0)
                    btns.append((3 + k - top, 1, 1 + lw, ('gymleft', k)))
            right = gym_right(st, g, kind) if kind != 'T' else [(0, 'T')]
            gsub = max(0, min(gsub, len(right) - 1))
            gsub_n = len(right)
            gsel = right[gsub] if right and (gcol or kind == 'T' and not narrow) else None
            if narrow and not gcol:
                pass
            elif kind == 'G':
                put(scr, 2, rx + 2, (cell(L('관', 'gym'), 8) if not narrow else cell(L(f'{g}세대', f'Gen {g}'), 8)) + cell(L('타입', 'type'), 10) + cell(L('상대 Lv', 'foe Lv'), 8) + L('이긴 날', 'won'), curses.A_DIM)
                for k, (gg, i) in enumerate(right[:body]):
                    cur, won = gcol and k == gsub, gym_won(st, gg, i)
                    if ('lv', gg, i) not in wr_cache:
                        opp = gym_opp(BATTLE, gg, i, st)
                        lvs = [x[1] for x in (sum(opp, []) if i == 'L' else opp)]
                        wr_cache['lv', gg, i] = f'{min(lvs)}~{max(lvs)}' if min(lvs) != max(lvs) else str(lvs[0])
                    pin = '📌' if (f'champ{gg}' if i == 'L' else f'gym:{gg}-{i}') in st.get('showcase', []) else ''
                    text = mark(cur) + cell(L('사천왕', 'Elite') if i == 'L' else L(f'{i + 1}관', f'{i + 1}'), 8) + \
                        cell(L('5연전', '5 battles') if i == 'L' else L(*BATTLE['tnames'].get(_battle.GYMS[gg][i][0], ['', ''])), 10) + cell(wr_cache['lv', gg, i], 8) + (f'{won[5:]} {pin}' if won else '')
                    put(scr, 3 + k, rx, cell(text, rw), (curses.A_REVERSE if cur else 0) | (curses.A_DIM if won and not cur else 0))
                    btns.append((3 + k, rx, w - 1, ('gymrow', k)))
                ay = 3 + len(right)
                if right[-1][1] != 'L' and ay < h - 4:
                    put(scr, ay, rx + 2, fit(cell(L('사천왕', 'Elite'), 8) + L('8관을 다 이기면', 'after all 8'), rw - 2), curses.A_DIM)
                    ay += 1
                # 이긴 관의 배지는 목록 아래에(2026-11-10 사용자) — 4개씩 두 줄, 발치에 닿지 않게 줄이고 2줄도 안 되면 생략
                won_keys = [f'gym:{g}-{i}' for i in range(8) if gym_won(st, g, i)]
                per = 4 if len(won_keys) > 4 else 0
                sx = SIXEL_SCALE if SIXEL else 1  # Sixel 은 SIXEL_SCALE 배 크게 그려진다(2026-11-11, 회사 PC 에서 화면 아래를 넘었다)
                for rows in range(min(6 if per else 3, int((h - 4 - ay) / sx)), 1, -1):
                    art = badge_art(st, won_keys, ay, rx + 2, rows, per)
                    if not art or art[5] * sx <= rw - 2:
                        break
                    art = None
            elif kind == 'R':  # 전설 · 메가진화 · 거다이맥스 · 다른 모습(2026-11-12 사용자 배치)
                put(scr, 2, rx + 2, cell(L('레이드', 'raid'), 13) + L('상대', 'boss'), curses.A_DIM)
                for k, (gg, rk) in enumerate(right):
                    cur = gcol and k == gsub
                    if rk == 'R':
                        rs = raid_state(st)
                        what, note, live = L('전설', 'Legendary'), name(raid_boss(st)[1]) + (L(' · 오늘 끝', ' · done today') if rs['done'] else L(' · 이겼다', ' · won') if rs['won'] else ''), not rs['done']
                    else:
                        n = len(raid_forms(st, rk))
                        what, note, live = L(*RAID_SUB[rk]), L(f'{n}가지', f'{n}') if n else raid_lock(st, rk), bool(n)
                    put(scr, 3 + k, rx, cell(mark(cur) + cell(what, 13) + note, rw), (curses.A_REVERSE if cur else 0) | (0 if live else curses.A_DIM))
                    btns.append((3 + k, rx, w - 1, ('gymrow', k)))
                para(scr, 4 + len(right), L(f'모든 세대 출전 · HP ×{RAID_HP}. 전설은 하루 첫 도전이 무료이고, 나머지는 이기면 RP {RAID_WIN_PTS[0]}~{RAID_WIN_PTS[1]}(지면 {RAID_LOSE_PTS[0]}~{RAID_LOSE_PTS[1]}) — RP {FORM_PRICE}이면 [교환]에서 그 모습 아이템 1개.',
                                            f'Any generation · HP ×{RAID_HP}. The legendary\'s first try each day is free; the others give {RAID_WIN_PTS[0]}-{RAID_WIN_PTS[1]} RP ({RAID_LOSE_PTS[0]}-{RAID_LOSE_PTS[1]} on a loss) — {FORM_PRICE} RP buys the item in [Trade].'), w, curses.A_DIM, rx)
            else:  # 배틀 타워 — 앞 상대 표 · 이어서 싸우기 · 위험한 판 · 진 결과(2026-12-23 시안 A)
                tw = tower_state(st)
                s0, now = tw['streak'], tower_now()
                ahead[s0 + 1] = (now['mr'], now['pr'])
                right_ = L(f'{s0}연승 · 최고 {tw["best"]}', f'{s0} wins · best {tw["best"]}')
                put(scr, 1, w - 1 - memo_w(right_), right_, curses.A_BOLD)
                mode, danger, goal = now['mode'], win_pct(now['rate']) != '100%', (s0 // 7 + 1) * 7
                mode_tx = L('●내 팀', '●my team') if mode == 'mine' else L('●내 팀, 위험하면 추천', '●my team, suggested if risky') if mode == 'safe' else L('●추천 팀', '●suggested')
                names = lambda opp: ' · '.join(name(x[0]) for x in opp)  # noqa: E731
                squad = lambda ks: ' · '.join(mon_name(st['box'][k]) for k in ks)  # noqa: E731

                def ahead_table(y0, rows, cur):
                    """[번째 Lv 내 팀 추천 보상] — 100% 는 흐리게, 아니면 굵게라 어려워지는 줄이 저절로 보인다. 묶은 줄은 가장 낮은 승률."""
                    put(scr, y0, rx, '  ' + cell(L('번째', 'no.'), 4, True) + '  Lv  ' + cell(('●' if mode else '') + L('내 팀', 'mine'), 7, True) +
                        cell(('' if mode else '●') + L('추천', 'sug.'), 7, True) + '  ' + L('보상', 'prize'), curses.A_DIM)
                    for k, (a, b) in enumerate(rows):
                        y, known = y0 + 1 + k, [ahead[n] for n in range(a, b + 1) if n in ahead]
                        full, rev = len(known) == b - a + 1, curses.A_REVERSE if k == cur else 0
                        put(scr, y, rx, cell(('▶ ' if k == cur else '  ') + cell(f'~{b}' if a != b else str(a), 4, True) + '  ' + str(tower_lv(b)), rw), rev)
                        for c in (0, 1):
                            r_ = min(x[c] for x in known) if full else None
                            tx = '…' if r_ is None else L('없음', 'none') if not c and not now['mine'] else win_pct(r_)
                            if c and mode == 'safe' and full and any(win_pct(x[0]) != '100%' for x in known):
                                tx = '●' + tx  # 이 줄엔 추천 팀이 나가는 판이 있다
                            put(scr, y, rx + 12 + 7 * c, cell(tx, 7, True), rev or (curses.A_BOLD if r_ is not None and win_pct(r_) != '100%' and (c or now['mine']) else curses.A_DIM))
                        put(scr, y, rx + 28, fit(loot_text(tower_loot(b, b) if a == b else tower_loot(b, b) - collections.Counter(bp=99), True), rw - 28), rev)
                        btns.append((y, rx, w - 1, ('towerrow', k)))

                if tlost:
                    p_, y = tlost['pre'], 2
                    put(scr, y, rx, L(f'{p_["no"] - 1}연승에서 끝 · ', f'Ended at {p_["no"] - 1} · ') + (L('새 기록', 'new best') if p_['no'] - 1 >= p_['best'] and p_['no'] > 1 else L(f'최고 {tw["best"]}', f'best {tw["best"]}')), curses.A_BOLD)
                    foe = side_left(tlost['ev'], 'foe', TOWER_SIZE)
                    put(scr, 3, rx, fit(L(f'{p_["no"]}번째 Lv{p_["opp"][0][1]} · 내 셋 Lv{p_["lv"]}', f'No. {p_["no"]} Lv{p_["opp"][0][1]} · mine Lv{p_["lv"]}'), rw), curses.A_DIM)
                    put(scr, 4, rx, fit(names(p_['opp']), rw))
                    kos, up = collections.Counter(), None
                    for e in tlost['ev']:
                        up = e[2] if e[0] == 'send' and e[1] == 'foe' else up
                        if e[0] == 'faint' and e[1] == 'me' and up:
                            kos[up] += 1
                    mine_, sug_ = L('내 팀', 'my team'), L('추천 팀', 'suggested')
                    a_, b_ = ((mine_, p_['mr']), (sug_, p_['pr'])) if p_['sent_mine'] else ((sug_, p_['pr']), (mine_, p_['mr']))
                    info = [(L('나간 팀', 'Sent'), f'{a_[0]} {win_pct(a_[1])}'), (L(f'{b_[0]}{jo(b_[0], "이", "")}면', f'If {b_[0]}'), win_pct(b_[1]) if p_['mine'] or b_[0] == sug_ else L('없음', 'none')),
                            (L('상대 체력', 'Foe HP'), bar(foe, 9) + f' {math.ceil(foe * 100)}%'), (L('쓰러뜨린 쪽', 'KOs by'), ' · '.join(f'{name(n)} {k}' for n, k in kos.items()))]
                    y = 6
                    for a, b in info:
                        put(scr, y, rx, a, curses.A_DIM)
                        y = para(scr, y, b, w, 0, rx + 13)
                    got = loot_text(tower_loot(1, p_['no'] - 1))
                    if got and y + 1 < h - 5:
                        put(scr, y + 1, rx, L('받은 것', 'Earned'), curses.A_DIM)
                        para(scr, y + 1, got, w, 0, rx + 13)
                    list_foot(0, '', [(L(f'다음 도전 첫 상대 {names(now["opp"])} Lv{now["opp"][0][1]}', f'Next run opens with {names(now["opp"])} Lv{now["opp"][0][1]}'), 0),
                                      (L(f'탐색 {TOWER_COST}회 (남은 {tickets(st, t)})', f'{TOWER_COST} explores ({tickets(st, t)} left)'), curses.A_DIM)], L('확인 Enter', 'OK Enter'), '')
                elif trun:
                    live = not trun.get('done')
                    put(scr, 2, rx, '  ' + cell(L('번째', 'no.'), 4, True) + '  Lv  ' + cell(L('남은 체력', 'HP left'), 14, True) + '  ' + L('보상', 'prize'), curses.A_DIM)
                    rows = [(no, hp) for no, hp in trun['rows']] + ([(no, None) for no in range(s0 + 1, trun['goal'] + 1)] if live else [])
                    for k, (no, hp) in enumerate(rows[-body:]):
                        cur = live and no == s0 + 1
                        put(scr, 3 + k, rx, ('▶ ' if cur else '  ') + cell(str(no), 4, True) + '  ' + cell(str(tower_lv(no)), 4) +
                            (cell(L('겨루는 중', 'fighting'), 14, True) if cur else cell('', 14) if hp is None else bar(hp, 9) + cell(f'{math.ceil(hp * 100)}%', 5, True)) +
                            '  ' + loot_text(tower_loot(no, no), True), curses.A_BOLD if cur else curses.A_DIM if hp is None else 0)
                    if live:
                        list_foot(0, L(f'{trun["goal"]}연승까지 {trun["goal"] - s0}판 · ', f'{trun["goal"] - s0} to {trun["goal"]} wins · ') + loot_text(tower_loot(s0 + 1, trun['goal'])),
                                  [(L(f'{s0 + 1}번째 {names(now["opp"])} Lv{now["opp"][0][1]}', f'No. {s0 + 1} {names(now["opp"])} Lv{now["opp"][0][1]}'), 0),
                                   (L('방금 받은 것 ', 'Just got ') + trun['prev'] if trun['prev'] else mode_tx + ' ' + squad(now['mine'] if now['own'] else now['pick']), curses.A_DIM)],
                                  L('끝까지 Enter', 'finish Enter'), '', back=L('멈추기 q', 'stop q'))
                    else:
                        list_foot(sel_n, L(f'{s0}연승 · 받은 것', f'{s0} wins · got'), [(tower_got(trun), curses.A_BOLD),
                                  (L(f'다음 {goal}연승까지 {goal - s0}판 · {mode_tx} {win_pct(now["rate"])}', f'Next: {goal - s0} to {goal} wins · {mode_tx} {win_pct(now["rate"])}'), curses.A_DIM)],
                                  L(f'{goal}연승까지 Enter', f'to {goal} Enter') if not danger else L(f'{s0 + 1}번째 고르기 Enter', f'No. {s0 + 1} Enter'), L('b 한 판', 'b one'), (L('팀 바꾸기 Tab', 'switch Tab') if w >= 56 else L('팀 Tab', 'team Tab'), 'teamtab'))
                elif danger:  # 100% 가 아닌 판 — 싸우기 전에 멈춘다. 커서는 늘 '쉬기' 에서 시작해 Enter 연타로는 나가지 않는다
                    keep, once = L('그대로', 'as set'), L('이번만', 'just once')
                    two = sorted(([(now['mr'], True)] if now['mine'] else []) + [(now['pr'], False)], reverse=True)
                    tsel = max(0, min(tsel, len(two)))
                    put(scr, 2, rx, L(f'{s0 + 1}번째 · Lv{now["opp"][0][1]}', f'No. {s0 + 1} · Lv{now["opp"][0][1]}'), curses.A_BOLD)
                    put(scr, 3, rx, fit(names(now['opp']), rw))
                    put(scr, 5, rx, cell(mark(gcol and tsel == 0) + L('여기서 쉬기', 'Rest here'), rw), curses.A_REVERSE if gcol and tsel == 0 else 0)
                    btns.append((5, rx, w - 1, ('towerpick', 0)))
                    for k, (r_, m_) in enumerate(two, 1):
                        nm_ = L('내 팀', 'my team') if m_ else L('추천 팀', 'suggested')
                        tx = L(f'{nm_} {keep}', f'{nm_} {keep}') if m_ == now['own'] else f'{once} {nm_}'
                        put(scr, 5 + k, rx, cell(mark(gcol and tsel == k) + cell(tx, 17) + cell(win_pct(r_), 5, True) + ' ' + bar(r_, 14), rw), curses.A_REVERSE if gcol and tsel == k else 0)
                        btns.append((5 + k, rx, w - 1, ('towerpick', k)))
                    y = 7 + len(two)
                    if body - y + 1 >= 3:
                        ahead_table(y, tower_rows(s0, body - y + 2, 1), -1)
                    m_ = two[tsel - 1][1] if tsel else None
                    lines = [(L(f'{s0}연승은 그대로 남는다', f'Your {s0} wins stay'), 0), (L('추천 팀 ', 'Suggested ') + squad(now['pick']), curses.A_DIM)] if not tsel else \
                        [(L(f'지면 {s0}연승이 끝난다', f'A loss ends your {s0} wins') + ('' if m_ == now['own'] else L(f' · 다음 판은 다시 {mode_tx[1:]}', f' · then back to {mode_tx[1:]}')), curses.A_BOLD), (squad(now['mine'] if m_ else now['pick']), curses.A_DIM)]
                    list_foot(len(two) + 1 if gcol else sel_n, L(f'{goal}연승까지 {goal - s0}판 · ', f'{goal - s0} to {goal} wins · ') + loot_text(tower_loot(s0 + 1, goal)), lines,
                              L(f'{s0 + 1}번째 고르기 Enter', f'No. {s0 + 1} Enter') if not gcol else L('쉬기 Enter', 'rest Enter') if not tsel else L('이 팀으로 Enter', 'send Enter'), L('t 비교', 't compare'),
                              (L('팀 바꾸기 Tab', 'switch Tab') if w >= 56 else L('팀 Tab', 'team Tab'), 'teamtab'), at=tsel if gcol else sel)
                else:
                    rows = tower_rows(s0, body)
                    tcur = max(0, min(tcur, len(rows) - 1))
                    ahead_table(2, rows, tcur if gcol else -1)
                    a, b = rows[tcur] if gcol else rows[0]
                    eff = lambda n: tower_eff(mode, *ahead[n], bool(now['mine']))  # noqa: E731
                    no = min((n for n in range(a, b + 1) if n in ahead), key=eff, default=a)  # 묶은 줄이면 가장 어려운 판
                    foes, stop = tower_opp(st, no - 1), L('확인 중…', 'checking…')
                    for n in range(s0 + 1, rows[-1][1] + 1):
                        if n not in ahead:
                            break
                        if win_pct(eff(n)) != '100%':
                            stop = L(f'{n}번째에서 멈춘다 ({win_pct(eff(n))})', f'stops at no. {n} ({win_pct(eff(n))})')
                            break
                    else:
                        stop = L(f'{rows[-1][1]}번째까지 100%', f'100% up to no. {rows[-1][1]}')
                    poor = not tw['run'] and tickets(st, t) < TOWER_COST
                    list_foot(len(rows) if gcol else sel_n, L(f'{goal}연승까지 {goal - s0}판 · ', f'{goal - s0} to {goal} wins · ') + loot_text(tower_loot(s0 + 1, goal)),
                              [(L(f'{no}번째 {names(foes)} Lv{foes[0][1]}', f'No. {no} {names(foes)} Lv{foes[0][1]}'), 0),
                               (L(f'탐색 {TOWER_COST}회가 있어야 한다 (남은 {tickets(st, t)})', f'You need {TOWER_COST} explores ({tickets(st, t)} left)') if poor else
                                ('' if tw['run'] else L(f'탐색 {TOWER_COST}회 (남은 {tickets(st, t)}) · ', f'{TOWER_COST} explores ({tickets(st, t)} left) · ')) + f'{mode_tx} — {stop}', curses.A_DIM)],
                              None if poor else L(f'{goal}연승까지 Enter', f'to {goal} Enter') if tw['run'] else L(f'새 도전 · 탐색 {TOWER_COST} Enter', f'new run · {TOWER_COST} Enter'), L('b 한 판', 'b one'),
                              (L('팀 바꾸기 Tab', 'switch Tab') if w >= 56 else L('팀 Tab', 'team Tab'), 'teamtab'), at=tcur if gcol else sel)
            if gsel and gsel[1] in FORM_RAIDS and kind == 'R':  # 모습 레이드는 목록이 한 단계 더
                n = len(raid_forms(st, gsel[1]))
                list_foot(gsub_n, '', [(L(*FORM_RAIDS[gsel[1]]), 0), (L(f'나올 모습 {n}가지', f'{n} forms') if n else raid_lock(st, gsel[1]), curses.A_DIM)], L('고르기 Enter', 'pick Enter') if n else None, L('← 뒤로', '← back'), at=gsub)
                gsel = None
            elif kind == 'T' and gsel:
                pass  # 발치까지 위에서 그렸다
            elif gsel:
                gym_foot(gsel, gsub if gcol else sel, gsub_n if gcol else sel_n, L('t 비교', 't compare'))
            else:
                list_foot(sel_n, '', [(L(f'{g}세대 체육관 — 이긴 관 {sum(1 for i in range(8) if gym_won(st, g, i))}/8', f'Gen {g} gyms — {sum(1 for i in range(8) if gym_won(st, g, i))}/8 won') if kind == 'G' else L(f'지금 {tower_state(st)["streak"]}연승 · 최고 {tower_state(st)["best"]}', f'{tower_state(st)["streak"]} wins · best {tower_state(st)["best"]}') if kind == 'T' else L('오늘의 전설과 모습 레이드', "Today's legendary and form raids"), 0)],
                          L('안으로 Enter', 'open Enter'), L('↑↓ 고르기', '↑↓ pick'))
        elif view == 'raids':  # 레이드 목록(메가진화·거다이맥스·다른 모습) — 모습과 모은 포인트, Enter 로 도전
            rows, body = raid_forms(st, rkind), max(1, h - 7)
            sel = max(0, min(sel, len(rows) - 1))
            sel_n = len(rows)
            top = max(0, min(max(top, sel - body + 1), sel, len(rows) - body))
            gsel = (rows[sel], rkind) if rows else None
            put(scr, 1, 1, L(f'{FORM_RAIDS[rkind][0]} · {len(rows)}가지', f'{FORM_RAIDS[rkind][1]} · {len(rows)}'), curses.A_BOLD)
            put(scr, 2, 3, cell(L('모습', 'form'), 24) + cell('RP', 8, True) + cell(L('아이템', 'items'), 8, True), curses.A_DIM)
            for k, p in enumerate(rows[top:top + body], top):
                pts, have = st.get('rpts', {}).get(str(p), 0), st.get('items', {}).get(f'stone:{p}', 0)
                put(scr, 3 + k - top, 1, cell(('▶ ' if k == sel else '  ') + cell(name(p), 24) + cell(f'{pts}/{FORM_PRICE}', 8, True) + cell(str(have), 8, True) + ('  ●' if p in st.get('specials', []) else ''), w - 2),
                    (curses.A_REVERSE if k == sel else 0) | (0 if pts else curses.A_DIM))
                btns.append((3 + k - top, 1, w - 1, ('gymrow', k)))
            if gsel:
                gym_foot(gsel, sel, sel_n, L('t 비교', 't compare'))
            else:
                list_foot(0, '', [], None, '')
        elif view == 'gym':  # 팀 고르기 — 내 팀 / 추천 팀(2026-12-22 사용자). 목록의 Enter 는 이길 팀을 알아서 고르니 여기는 들여다볼 때만
            g, i = gsel
            opp = gym_opp(BATTLE, g, i, st)
            tn = lambda tp: L(*BATTLE['tnames'].get(tp, ['', '']))  # noqa: E731
            y = para(scr, 1, L('배틀 타워', 'Battle Tower') if i == 'T' else L(f'{g}세대 사천왕·챔피언 5연전', f'Gen {g} Elite Four — 5 battles') if i == 'L' else
                     L(f'전설 레이드 — {name(opp[0][0])}', f'Legendary raid — {name(opp[0][0])}') if i == 'R' else L(f'{FORM_RAIDS[i][0]} — {name(g)}', f'{FORM_RAIDS[i][1]} — {name(g)}') if i in FORM_RAIDS else
                     L(f'{g}세대 {i + 1}관 — {tn(_battle.GYMS[g][i][0])} 타입', f'Gen {g} gym {i + 1} — {tn(_battle.GYMS[g][i][0])} type'), w, curses.A_BOLD)
            if i == 'L':  # 사천왕 4명(타입)과 챔피언 — 한 명씩, 길면 접는다
                for k, foes_ in enumerate(opp):
                    who = L('챔피언', 'Champ') if k == _battle.ELITE_COUNT else tn(_battle.LEAGUE[g][k])
                    y = para(scr, y, f'{who} Lv{foes_[0][1]} · ' + ' '.join(name(x[0]) for x in foes_), w, curses.A_DIM)
            else:
                y = para(scr, y, L('상대 ', 'Foe ') + ' · '.join(f'{name(n)}\xa0Lv{lv}' for n, lv, *_ in opp), w, curses.A_DIM)
            mine, mr, pick, pr = gym_plan(gsel)
            foes, end = [x[0] for x in (sum(opp, []) if i == 'L' else opp)], h - 4
            y += y < end - 9
            for k, (label, ks, rate) in enumerate(((L('내 팀', 'My team'), mine, mr), (L('추천 팀', 'Suggested team'), pick, pr))):
                cur = k == gpick
                state = L('계산 중…', 'working…') if ks is None else L('나갈 포켓몬이 없다', 'nobody can enter') if not ks else L(f'승률 {win_pct(rate)}', f'{win_pct(rate)} to win')
                if y < end:
                    put(scr, y, 1, cell(('▶ ' if cur else '  ') + cell(label, 16) + state, w - 2), curses.A_REVERSE if cur else 0)
                    btns.append((y, 1, w - 1, ('gpick', k)))
                    y += 1
                for b in (ks or []) if cur else []:  # 고른 쪽만 펼친다 — 둘 다 펼치면 사천왕 상대 줄과 겹쳤다
                    if y < end - (k == 0):
                        m = st['box'][b]
                        put(scr, y, 5, fit(cell(('✨' if m.get('shiny') else '') + mon_name(m), 16) + cell(f'Lv{box_level(m)}', 6) + attack_note(BATTLE, m['id'], foes), w - 6), curses.A_DIM)
                        y += 1
            ks, rate = (pick, pr) if gpick else (mine, mr)
            cost = gym_cost(st, i)
            list_foot(0, '', [(L('모든 세대 출전' if i in ('T', 'R') or i in FORM_RAIDS else f'{g}세대 포켓몬만 출전', 'Any generation' if i in ('T', 'R') or i in FORM_RAIDS else f'Gen {g} only') + L(f' · 탐색 {cost}회 (남은 {tickets(st, t)}회)', f' · {cost} explores ({tickets(st, t)} left)'), 0),
                              (L('추천 팀은 이 배틀에만 나간다 — 메인 팀은 그대로', 'The suggested team fights only this battle — your team stays') if gpick else L('메인 화면의 팀으로 나간다', 'Uses the team on your main screen'), curses.A_DIM)],
                      L('도전 Enter', 'fight Enter') if ks else None, '', (L('메인 팀으로 저장 s', 'save as my team s') if w >= 56 else L('저장 s', 'save s'), 'apply') if gpick and pick else None)
        elif view == 'fight':
            # 상대는 위(글 왼쪽·그림 오른쪽), 나는 아래(그림 왼쪽·글 오른쪽) — 서는 자리는 2026-11-06 사용자 결정 그대로, 상태·대사 상자의 테두리는
            # 없앴다(2026-12-21 시안 A). 주 버튼은 오른쪽 위. 그림은 Kitty·Sixel 일 때만.
            ev, k = battle_now['ev'], battle_now['k']
            now, wild_b, over = fight_state(ev, k), battle_now.get('wild'), k >= len(ev)
            end, foot = primary([L('끝까지 보기', 'Skip'), 'Enter'] if not over else
                                [L('볼 던지러', 'Throw') if wild_b and battle_now['won'] else L('메인으로', 'Main') if wild_b else (L('이어서', 'Go on') if battle_now.get('resume') else L('표로', 'Table')) if battle_now['won'] and battle_now.get('tower') else L('결과', 'Result') if battle_now.get('tower') else
                                 L('레이드로', 'Raids') if battle_now.get('pts') else L('메인으로', 'Main') if battle_now['won'] and gsel[1] == 'R' else
                                 L('다음 관', 'Next gym') if battle_now['won'] and battle_now.get('first') else L('체육관으로', 'Gyms'), 'Enter'], 'back')
            mb = foot - 4  # 대사 구역 첫 줄(가로줄) — 아래 글 2줄
            half = mb // 2  # 1 ~ half: 상대 쪽 · half+1 ~ mb-1: 내 쪽
            bw = max(16, min(24, end // 2 - 1))
            spots = {'foe': (1, 1), 'me': (mb - 4, bw + 2)}
            hit = ev[k - 1] if 0 < k <= len(ev) and ev[k - 1][0] == 'hit' else None
            pend = hit and fx_mode() == 'full' and battle_now.get('fx_k') != k  # 프레임 연출 전 — 맞은 쪽 HP 는 맞기 전 값으로
            pics, tagged = [], {}
            for side in ('foe', 'me'):
                if side not in now:
                    continue
                n, hp, top_, lv_ = now[side]
                top_ = top_ or _battle.Mon(BATTLE, n, lv_).st[0]
                if pend and side == ('foe' if hit[1] == 'me' else 'me'):
                    hp = (fight_state(ev, k - 1).get(side) or [None, None])[1]
                sh = side == 'me' and n in battle_now.get('shiny', ()) or side == 'foe' and battle_now.get('foe_shiny')
                tagged[side] = (('✨' if sh else '') + ('◆' if side == 'foe' and battle_now.get('foe_alpha') else '') + name(n), gold if sh else 0)
                hp_box(scr, *spots[side], bw, tagged[side][0], lv_, top_ if hp is None else hp, top_, side == 'me', attr=tagged[side][1])
                if side == 'foe':
                    put_tags(scr, 3, 1, battle_now.get('tags') or type_tags(BATTLE, n), bw + 2)
                x0, x1 = (bw + 2, end - 1) if side == 'foe' else (1, bw)
                rows_ = min(STAGE_ROWS, half - 1, mb - half - 1)
                y0 = 1 if side == 'foe' else mb - rows_ - 1  # 나는 상태 글 옆, 대사 바로 위
                a = mon_art(art_of({'id': n, 'shiny': sh}), y0, w, x0, max(1, rows_), x1 - x0, flip=side == 'me') if rows_ >= 2 else None
                if a:
                    wide = a[5] * (SIXEL_SCALE if a[0] == 'six' else 1)  # Sixel 은 알려 준 칸보다 크게 그려진다
                    pics.append((a[0], a[1], max(x0, round((x0 + x1 - wide) / 2)), *a[3:]))
            battle_now['geo'] = (spots, bw, tagged)  # 프레임 연출이 같은 자리에 다시 그린다
            if pics:
                one = pics[0]
                rest = tuple((p[1], p[2], p[4]) if p[0] == 'six' else p[1:] for p in pics[1:])
                art = (*one[:3], tuple(p[3] for p in pics) if one[0] == 'six' else one[3], *one[4:], rest)
            talk = [(part, j == k - 1) for j, e in enumerate(ev[:k]) for part in fold(fight_line(e), max(10, w - 3))][-2:]
            if wild_b and k <= 2:  # 야생 배틀의 첫 장면이 곧 등장 — 발견 화면에서 이미 말했으면 되풀이하지 않는다
                talk = [(met_text(battle_now['wd']), True)] if not battle_now.get('met') else []
            if over and not (wild_b and battle_now['won']):  # 이긴 야생 배틀은 결과를 볼 화면 첫 줄에 적는다
                ups = battle_now.get('ups', [])  # 받은 경험치와 레벨업을 결과 줄에 — 쌓이는 게 보이게
                gain = L(f' 경험치 +{battle_now.get("xp", 0)}', f' XP +{battle_now.get("xp", 0)}') + (
                    ' · Lv↑ ' + ', '.join(f'{name(n)} {a}→{b}' for n, a, b in ups[:2])
                    + (L(f' 외 {len(ups) - 2}', f' +{len(ups) - 2}') if len(ups) > 2 else '') if ups else '')
                tower = battle_now.get('tower')
                prize = [item_name(f'egg:{km}') for km in battle_now.get('eggs', [])] + \
                    [L(f'{item_name(key)} {k}개', f'{k} {item_name(key)}') for every, pz in TOWER_PRIZES for key, k in pz
                     if key != 'egg' and tower and tower[0] and tower[0] % every == 0]
                fp = battle_now.get('pts')
                bpg = L(f' BP +{TOWER_BP[1]} ·', f' BP +{TOWER_BP[1]} ·') if tower and tower[0] and tower[0] % TOWER_BP[0] == 0 else ''
                res = wild_b if wild_b else \
                    (L('승리! ', 'You won! ') if battle_now['won'] else L('패배… ', 'Defeat… ')) + \
                    L(f'RP +{fp[0]} (지금 {fp[1]}/{FORM_PRICE}) ·', f'RP +{fp[0]} (now {fp[1]}/{FORM_PRICE}) ·') + gain if fp else \
                    (L(f'승리! {tower[0]}연승! 남은 체력 {math.ceil(battle_now["left"] * 100)}%', f'Won! {tower[0]} in a row! {math.ceil(battle_now["left"] * 100)}% HP left') + bpg + (L(' 보상: ', ' Prize: ') + ', '.join(prize) + ' ·' if prize else '') + gain
                       if battle_now['won'] else L(f'패배… 연승 끝 (최고 {tower[1]}연승)', f'Defeat… streak over (best {tower[1]})') + gain) if tower else \
                    (L('승리! ', 'You won! ') + (L(f'[{badge_name(battle_now["key"])}]을 받았다!' if battle_now['key'].startswith('champ') else f'[{badge_name(battle_now["key"])}]를 받았다!',
                                                  f'Got the [{badge_name(battle_now["key"])}]!') + ('' if battle_now['key'].startswith('champ') else L(' 이상한사탕 +1!', ' Rare Candy +1!'))
                                                if battle_now['first'] else '') + gain) \
                    if battle_now['won'] else L('패배…', 'Defeat…') + gain
                talk = [(line, True) for line in fold(res, max(10, w - 3))[:3]]  # 길면 접는다(Lv↑ 이름이 잘렸다)
            put(scr, mb, 1, '─' * (w - 2), curses.A_DIM)
            marks = []  # 색 연출 — 마지막 기록의 기술 이름(타입 색)과 효과 문구
            if hit and fx_mode() != 'off':
                marks = [(move_name(hit[2], hit[8]) if len(hit) > 8 else '', type_attr(hit[8]) if len(hit) > 8 else 0),
                         (L('효과가 굉장했다!', "It's super effective!"), curses.color_pair(3) | curses.A_BOLD),
                         (L('효과가 별로인 듯하다…', "It's not very effective…"), curses.A_DIM)]
            for j, (line, strong) in enumerate(talk):  # 마지막 기록(접힌 줄 모두)은 굵게
                put(scr, mb + 1 + j, 1, line, curses.A_BOLD if strong else 0)
                for word, attr in marks if strong else ():
                    c0 = marked_cols(line, word)
                    if c0 is not None:
                        put(scr, mb + 1 + j, 1 + c0, word, attr)
            fxl = '' if over else L('x 연출 ', 'x effects ') + L(*FX_LABEL.get(_lang.get('battle_fx', 'auto'), FX_LABEL['auto']))
            if wild_b:
                put_steps(scr, h, w, 1, fxl)
            elif fxl:
                put(scr, h - 1, w - 1 - memo_w(fxl), fxl, curses.A_DIM)
        elif view == 'info':
            art = draw_info(scr, st, info, h, w, gold)
            x = button(h - 1, 1, L('돌아가기 q', 'back q'), 'back')
            put(scr, h - 1, x, L('←→ 앞뒤 포켓몬', '←→ prev/next'), curses.A_DIM)
            ids = dex_page(st, dg, query, dmiss)
            if info in ids:
                pos = f'{ids.index(info) + 1} / {len(ids)}'
                put(scr, h - 1, w - 1 - memo_w(pos), pos, curses.A_DIM)
        elif view == 'change':  # 가방 F — 바꿀 모습 고르기(합체·메가진화·거다이맥스·원시회귀·울트라버스트)
            opts = change_options(st, chg) if chg is not None and chg < len(st['box']) else []
            base_m = st['box'][chg]
            y = para(scr, 1, msg or L(f'{name(base_m["id"])} Lv{box_level(base_m)} · {iv_text(base_m)} — 특훈할 능력치를 고른다', f'{name(base_m["id"])} Lv{box_level(base_m)} · {iv_text(base_m)} — pick the stat to train')
                     if chg_from == 'use' and ukey in ('cap', 'gcap') else
                     msg or L(f'기본 {name(base_m["id"])} Lv{box_level(base_m)} · {iv_text(base_m)} — 레벨·개체값은 기본을 따르고 재료는 사라진다(되돌릴 수 없다)',
                                      f'Base {name(base_m["id"])} Lv{box_level(base_m)} · {iv_text(base_m)} — keeps the base\'s level and IVs, uses up the material (can\'t be undone)'), w, gold if base_m.get('shiny') and not msg else curses.A_DIM)
            shown_k = chg_only if chg_from == 'use' else list(range(len(opts)))  # 가방에서 왔으면 그 아이템 칸만(메가 줄에 커서가 놓였다)
            sel = max(0, min(sel, len(shown_k) - 1))
            sel_n = len(shown_k)
            for row, k in enumerate(shown_k):
                f, (what, ref), ok, why = opts[k]
                cost = (L('재료 ', 'material ') + f'{name(st["box"][ref]["id"])} Lv{box_level(st["box"][ref])} · {iv_text(st["box"][ref])}' if what == 'mon'
                        else L(f'{item_name(ref)} {st.get("items", {}).get(ref, 0)}개', f'{item_name(ref)} ×{st.get("items", {}).get(ref, 0)}'))
                text = f'{opt_name(f)} ← {cost}' + ('' if ok else f'  · {why}')
                if row == sel and ok and isinstance(f, tuple) and f[0] == 'iv':  # 은색 병뚜껑 — 몇 개 쓸지(←→)
                    cmax, cur = cap_max(st, chg, f), iv_of(base_m)[f[1]]
                    cap_n = max(1, min(cap_n, cmax))
                    text = L(f'{opt_name(f).split(" ")[0]} {cur} → {cur + cap_n}  ◀ {cap_n}개 ▶ ({1}~{cmax}개 · 가진 {st.get("items", {}).get("cap", 0)}개)',
                             f'{opt_name(f).split(" ")[0]} {cur} → {cur + cap_n}  ◀ {cap_n} ▶ (1–{cmax} · have {st.get("items", {}).get("cap", 0)})')
                btns.append((y + 1 + row, 1, w - 1, ('chg', k)))
                put(scr, y + 1 + row, 1, text.ljust(w - 2) if row == sel else text,
                    (gold if base_m.get('shiny') and not isinstance(f, tuple) else 0) | (curses.A_REVERSE if row == sel else 0) | (0 if ok else curses.A_DIM))
            x = button(h - 1, 1, L('바꾸기', 'change'), 'chg_sel')
            x = button(h - 1, x, L('돌아가기 q', 'back q'), 'back')
            if chg_from == 'use' and ukey == 'cap':
                put(scr, h - 1, x, L('↑↓ 능력치 · ←→ 개수', '↑↓ stat · ←→ how many'), curses.A_DIM)
        elif view == 'trade':  # 위쪽 탭 셋(박사에게 · 볼 바꾸기 · 포인트 교환). 박사에게는 종 칸 + 고른 종의 낱마리(2026-12-22 사용자, 시안 C)
            wide, body, x = w >= 56, max(1, h - 7), 1
            for k, label in enumerate((L('박사에게', 'Professor'), L('볼 바꾸기', 'Swap balls'), L('포인트 교환', 'Points'))):
                text = f'[{label}]' if k == tm else f' {label} '
                end = put(scr, 1, x, text, (curses.A_BOLD | (curses.A_REVERSE if not tcol else 0)) if k == tm else curses.A_DIM)
                btns.append((1, x, end, ('tradeleft', k)))
                x = end + 1
            mark = lambda cur: '▶ ' if cur else '  '  # noqa: E731
            if tm == 0:
                rows = trade_rows(st, tdup, query)
                skip = {i for _, _, go in rows for i in go if tidy_skip and tidy_key(st, i) in tidy_skip} if tdup else set()
                goes = [i for _, _, go in rows for i in go if i not in skip]
                balls = sum(dupe_balls(st['box'][i]['id']) for i in goes)
                at = next((k for k, r in enumerate(rows) if r[0] == tsp), None) if tcol == 2 else sel
                if tcol == 2 and at is None:  # 고르던 종이 사라졌다(다 보냈거나 다른 창에서)
                    tcol, at, sel = 1, 0, 0
                at = max(0, min(at, len(rows) - 1))
                head = L(f'{len(goes)}마리 · {len(rows)}종', f'{len(goes)} · {len(rows)} species')
                if searching:
                    put(scr, 2, 1, L(f'찾기: {query}▏ · Enter 확정 · Esc 지우기', f'find: {query}▏ · Enter keep · Esc clear'), curses.A_BOLD)
                else:
                    put(scr, 2, 1, head + (f' · "{query}"' if query else ''), curses.A_DIM)
                    tab = L(' 모두 [중복만] Tab', ' all [duplicates] Tab') if tdup else L('[모두] 중복만  Tab', '[all] duplicates  Tab')
                    put(scr, 2, w - 1 - memo_w(tab), tab, curses.A_BOLD if tdup else curses.A_DIM)
                    btns.append((2, w - 1 - memo_w(tab), w - 1, 'trdup'))
                cols, gr = 3 if wide else 2, body // 2 + 1
                cw_, n_rows = (w - 2) // cols, (len(rows) + cols - 1) // cols
                gtop = max(0, min(max(gtop, at // cols - gr + 1), at // cols, n_rows - gr))
                for k, (n, ids, go) in enumerate(rows[gtop * cols:(gtop + gr) * cols], gtop * cols):
                    left = [i for i in go if i not in skip]
                    cur = k == at
                    text = ('● ' if cur and tcol == 2 else mark(cur and tcol == 1)) + cell(name(n), cw_ - 9) + cell(('✕' if not left else f'-{len(left)}') if tdup else f'×{len(ids)}', 5, True)
                    y_, x_ = 3 + k // cols - gtop, 1 + k % cols * cw_
                    put(scr, y_, x_, text, curses.A_REVERSE if cur and tcol == 1 else curses.A_BOLD if cur else curses.A_DIM if not left else 0)
                    btns.append((y_, x_, x_ + cw_ - 1, ('trsp', k)))
                if not rows:
                    put(scr, 3, 1, L(f'"{query}" — 찾는 포켓몬이 없다', f'"{query}" — no match') if query else
                        L('정리할 것이 없다 — 같은 종이 둘 이상이면 여기 모인다', 'Nothing to tidy — duplicates gather here') if tdup else L('보낼 포켓몬이 없다', 'No Pokémon to send'), curses.A_DIM)
                    sel_n = 0
                    list_foot(0, '', [], None, '')
                else:
                    n, ids, go = rows[at]
                    y_, mr = 3 + gr, body - gr - 1
                    put(scr, y_, 1, '─' * (w - 2), curses.A_DIM)
                    more = L(f' ▼ {n_rows - gtop - gr}줄 더', f' ▼ {n_rows - gtop - gr} more') if n_rows > gtop + gr else ''
                    put(scr, y_, 1, L(f'{name(n)} {len(ids)}마리 ', f'{name(n)} ×{len(ids)} '), curses.A_BOLD)
                    put(scr, y_, w - 1 - memo_w(more), more, curses.A_DIM)
                    if tcol == 2:
                        sel = max(0, min(sel, len(ids) - 1))
                    else:
                        sel = at
                    sel_n = len(ids) if tcol == 2 else len(rows)
                    mtop = max(0, min(sel - mr // 2, len(ids) - mr)) if tcol == 2 else 0
                    for k, i in enumerate(ids[mtop:mtop + mr], mtop):
                        m, cur = st['box'][i], tcol == 2 and k == sel
                        why, ball = unsendable(st, i), L(f'볼 +{dupe_balls(n)}', f'+{dupe_balls(n)} ball')
                        state = (L('✕ 뺌', '✕ keep') if i in skip else L(f'보냄 {ball}', f'send {ball}') if i in go else why or L('남김', 'stays')) if tdup else why or ball
                        ivs = iv_text(m).split(' (')[0]
                        text = mark(cur) + cell(f'Lv{box_level(m)}', 6) + cell(f'{iv_pct(m)}%', 4, True) + '  ' + (cell(ivs, w - 29) if wide else cell('', w - 29)) + cell(state, 13, True)
                        put(scr, y_ + 1 + k - mtop, 1, text, (curses.A_REVERSE if cur else 0) | (gold if m.get('shiny') else 0) | (0 if i in go and i not in skip else curses.A_DIM))
                        btns.append((y_ + 1 + k - mtop, 1, w - 1, ('trrow', k)))
                    if tcol == 2:
                        i = ids[sel]
                        m, why, left = st['box'][i], unsendable(st, i), len(ids) - 1
                        lines = [(f'{mon_name(m)} Lv{box_level(m)} · {iv_text(m).removesuffix(" ★")}', 0),
                                 (L(f'박사에게 보내지 않는다 — {why}', f'never sent — {why}') if why else
                                  (L('빼 두었다 — 정리에서 남는다', 'kept — tidy leaves it') if i in skip else L('정리하면 보낸다 — Enter 로 뺀다', 'tidy sends it — Enter to keep') if i in go else L('가장 좋은 것이라 남는다', 'the best one — it stays')) if tdup else
                                  L(f'보내면 몬스터볼 +{dupe_balls(n)} · ' + (f'{left}마리 남는다' if left else '하나도 안 남는다'), f'+{dupe_balls(n)} Poké Balls · ' + (f'{left} left' if left else 'none left')), curses.A_DIM if why or left or tdup else curses.A_BOLD)]
                        label = None if why or tdup and i not in go else (L('다시 넣기 Enter', 'send it Enter') if i in skip else L('빼기 Enter', 'keep Enter')) if tdup else \
                            L('정말 보내기 Enter', 'really send Enter') if confirm and confirm[0] == 'send' else L('보내기 Enter 두 번', 'send Enter ×2')
                        list_foot(len(ids), '', lines, label, L('← 종 고르기', '← species'))
                    else:
                        left, stay = [i for i in go if i not in skip], [i for i in ids if i not in go or i in skip]
                        best = '·'.join(f'{iv_pct(st["box"][i])}%' for i in stay[:3]) + ('…' if len(stay) > 3 else '')
                        lines = [(L(f'{name(n)} {len(ids)}마리 중 {len(left)}마리를 보낸다 · 남는 것 {best}', f'{name(n)}: sends {len(left)} of {len(ids)} · stays {best}'), 0),
                                 (L(f'모두 {len(goes)}마리 → 몬스터볼 +{balls}', f'{len(goes)} in all → +{balls} Poké Balls') + (L(f' · 뺀 것 {len(skip)}', f' · {len(skip)} kept') if skip else ''), curses.A_DIM)] if tdup else \
                            [(L(f'{name(n)} · 보낼 수 있는 것 {len(go)}마리', f'{name(n)} · {len(go)} can be sent') + (L(f' · 못 보내는 것 {len(ids) - len(go)}', f' · {len(ids) - len(go)} protected') if len(ids) > len(go) else ''), 0),
                             (L(f'한 마리에 몬스터볼 +{dupe_balls(n)}', f'+{dupe_balls(n)} Poké Balls each'), curses.A_DIM)]
                        sure = confirm and confirm[0] == 'sendall'
                        list_foot(len(rows), '', lines, L('고르기 Enter', 'pick Enter'), L('x 종 빼기', 'x keep species') if tdup else L('F 찾기', 'F find'),
                                  ((L('정말 보내기 s', 'really send s') if sure else L(f'{len(goes)}마리 보내기 s', f'send {len(goes)} s')), 'sendall') if tdup and goes else None)
            elif tm == 1:  # 볼 바꾸기 — 한 단계 위 볼로
                bn = lambda kind: 'BP' if kind == 'bp' else L(ball_name(kind, 1)[0].rsplit(' ', 1)[0], ball_name(kind, 1)[1].split(' ', 1)[1])  # noqa: E731
                put(scr, 2, 3, cell(L('내는 것', 'give'), 15) + cell(L('받는 것', 'get'), 14) + L('상태', 'status'), curses.A_DIM)
                sel, sel_n = max(0, min(sel, len(TRADES) - 1)), len(TRADES)
                for k, (src, dst, cost) in enumerate(TRADES):
                    cur, lk, hv = tcol and k == sel, trade_lock(st, k), st.get(src, 0)
                    state = L(f'{bn(lk[0])} 던짐 {lk[2]}/{lk[1]}', f'{bn(lk[0])} thrown {lk[2]}/{lk[1]}') if lk else L(f'{cost - hv} 모자람', f'{cost - hv} short') if hv < cost else \
                        L(f'가진 {hv} · {hv // cost}번', f'have {hv} · {hv // cost}×')
                    put(scr, 3 + k, 1, cell(mark(cur) + cell(f'{bn(src)} {cost}', 12) + '→  ' + cell(f'{bn(dst)} 1', 14) + state, w - 2), (curses.A_REVERSE if cur else 0) | (curses.A_DIM if lk or hv < cost else 0))
                    btns.append((3 + k, 1, w - 1, ('swap', k)))
                para(scr, 4 + len(TRADES), L(f'지금 몬스터 {st["balls"]} · 슈퍼 {st["super"]} · 하이퍼 {st["hyper"]} · 마스터 {st["master"]} · BP {st.get("bp", 0)}',
                                             f'Now Poké {st["balls"]} · Great {st["super"]} · Ultra {st["hyper"]} · Master {st["master"]} · BP {st.get("bp", 0)}'), w, curses.A_DIM)
                src, dst, cost = TRADES[sel]
                can = not trade_lock(st, sel) and st.get(src, 0) >= cost
                list_foot(len(TRADES), '', [(L(f'{bn(src)} {cost} → {bn(dst)} 1', f'{cost} {bn(src)} → 1 {bn(dst)}'), 0),
                                           (f'{bn(src)} {st.get(src, 0)} → {st.get(src, 0) - cost} · {bn(dst)} {st[dst]} → {st[dst] + 1}' if can else '', curses.A_DIM)],
                          L('바꾸기 Enter', 'swap Enter') if can else None, L('←→ 탭', '←→ tab'))
            else:  # 포인트 교환 — 모습 레이드 포인트(+ 타워 BP) FORM_PRICE → 그 모습 아이템(2026-11-12 사용자). BP 는 모자란 만큼만 채운다
                rows, bp = form_rows(st), st.get('bp', 0)
                put(scr, 2, 3, cell(L('모습', 'form'), 24) + cell('RP', 5, True) + cell(L('가진 것', 'have'), 9, True), curses.A_DIM)
                sel, sel_n = max(0, min(sel, len(rows) - 1)), len(rows)
                top = max(0, min(max(top, sel - body + 1), sel, len(rows) - body))
                for k, p in enumerate(rows[top:top + body], top):
                    cur, pts = tcol and k == sel, st['rpts'][str(p)]
                    put(scr, 3 + k - top, 1, cell(mark(cur) + cell(name(p), 24) + cell(str(pts), 5, True) + cell(str(st.get('items', {}).get(f'stone:{p}', 0)), 9, True), w - 2),
                        (curses.A_REVERSE if cur else 0) | (0 if pts + bp >= FORM_PRICE else curses.A_DIM))
                    btns.append((3 + k - top, 1, w - 1, ('fexch', k)))
                if not rows:
                    para(scr, 3, L('RP 가 없다 — 체육관 [레이드]의 메가진화·거다이맥스·다른 모습에서 모은다.',
                                   'No RP yet — earn it in the Mega, Gigantamax and Form raids under [Raids] at the gyms.'), w, curses.A_DIM)
                    list_foot(0, '', [], None, L('←→ 탭', '←→ tab'))
                else:
                    pts = st['rpts'][str(rows[sel])]
                    use = min(pts, FORM_PRICE)
                    can = pts + bp >= FORM_PRICE
                    list_foot(len(rows), '', [(L(f'{item_name(f"stone:{rows[sel]}")} 1개 — RP {FORM_PRICE}', f'{item_name(f"stone:{rows[sel]}")} — {FORM_PRICE} RP'), 0),
                                              ((L(f'RP {use}', f'{use} RP') + (L(f' + 모자란 만큼 BP {FORM_PRICE - use}', f' + {FORM_PRICE - use} BP to fill') if use < FORM_PRICE else '')) if can else
                                               L(f'{FORM_PRICE - pts - bp} 모자란다 — RP {pts} · BP {bp}', f'{FORM_PRICE - pts - bp} short — RP {pts} · BP {bp}'), curses.A_DIM)],
                              L('받기 Enter', 'get Enter') if can else None, L('←→ 탭', '←→ tab'),
                              (L('정말 버리기 x', 'really drop x') if confirm and confirm[0] == 'rpdrop' else L('버리기 x', 'drop x'), 'rpdrop'))
        else:  # 도감 — 전체 · 세대 · 리전폼 · 특수 모습이 모두 같은 표(2026-12-22 시안 A)
            og, pages = opened_gen(st), dex_pages(st)
            dg = dg if dg in pages else 0
            ids, pool = dex_page(st, dg, query, dmiss), dex_page(st, dg)  # pool 은 찾기·Tab 과 상관없이 이 쪽 전부 — 숫자 세기
            have = sum(have_kind(st, n) for n in pool)
            done_r = len(set(pool) & set(st.get('researched', [])))
            title = L('전체', 'All') if dg == 0 else L('리전폼', 'Regional') if dg == GENS + 1 else L('특수 모습', 'Special') if dg == GENS + 2 else L(f'{dg}세대', f'Gen {dg}')
            head = f'{"◀" if dg != pages[0] else " "} {title} {"▶" if dg != pages[-1] else " "}  ' + (L(f'{"만듦" if dg == GENS + 2 else "잡음"} {have}/{len(pool)}', f'{have}/{len(pool)}') if pool else '')
            tab = (L(f' 모두 [못 가진 것 {len(pool) - have}] Tab', f' all [missing {len(pool) - have}] Tab') if dmiss else L(f'[모두] 못 가진 것 {len(pool) - have}  Tab', f'[all] missing {len(pool) - have}  Tab'))
            if searching:
                put(scr, 1, 1, L(f'찾기: {query}▏ · Enter 확정 · Esc 지우기', f'find: {query}▏ · Enter keep · Esc clear'), curses.A_BOLD)
            else:
                if done_r and memo_w(head + f' · ★ {done_r}' + tab) <= w - 4:
                    head += f' · ★ {done_r}'
                put(scr, 1, 1, head, curses.A_BOLD)
                if pool:
                    tab = tab if memo_w(head + tab) <= w - 4 else L('[못 가진 것] Tab', '[missing] Tab') if dmiss else L('[모두] Tab', '[all] Tab')
                    x = w - 1 - memo_w(tab)
                    put(scr, 1, x, tab, curses.A_BOLD if dmiss else curses.A_DIM)
                    btns.append((1, x, w - 1, 'dexmiss'))
            wide, body, y0 = w >= 56, max(1, h - 7), 3
            put(scr, 2, 5, L('번호 ', 'No.  ') + cell(L('이름', 'name'), 15 if wide else 12) + (cell(L('가방', 'bag'), 5, True) if wide else '') + '  ' + L('다음 할 일', 'next'), curses.A_DIM)
            sel, sel_n = max(0, min(sel, len(ids) - 1)), len(ids)
            top = max(0, min(max(top, sel - body + 1), sel, len(ids) - body))
            bag = collections.Counter(m['id'] for m in st['box'])  # 한 번만 — 줄마다 가방을 훑으면 1,000×1,000
            shinies = set(st['shiny']) | {m['id'] for m in st['box'] if m.get('shiny')}
            for k, n in enumerate(ids[top:top + body]):  # 글은 보이는 줄만 만든다
                cur, got = top + k == sel, have_kind(st, n)
                nm = name(n) if have_seen(st, n) or n in SPECIALS else (L(*REGION[FORMS[n][1].split('-')[0]]) + ' ???') if n in FORMS else '???'
                text = ('▶ ' if cur else '  ') + ('● ' if got else '○ ' if have_seen(st, n) else '  ') + f'{sp(n):04d} ' + cell(nm, 15 if wide else 12) + \
                    (cell(str(bag[n]) if got else '', 5, True) if wide else '') + '  '
                attr = (curses.A_REVERSE if cur else 0) | (0 if got else curses.A_BOLD)
                put(scr, y0 + k, 1, cell(text, w - 2), attr | (gold if n in shinies else 0))  # 이로치를 잡은 종은 도감에서도 금색
                todo = dex_todo(st, n, bag)
                while memo_w(todo) > w - 2 - memo_w(text) and ' · ' in todo:  # 좁으면 뒤 조각부터 뺀다 — 아래 두 줄에 다 있다
                    todo = todo.rsplit(' · ', 1)[0]
                put(scr, y0 + k, 1 + memo_w(text), fit(todo, w - 2 - memo_w(text)), attr if cur or not got else curses.A_DIM)
                btns.append((y0 + k, 1, w - 1, ('info', n)))
            if not ids:
                para(scr, 3, L(f'"{query}" — 찾는 포켓몬이 없다.', f'"{query}" — no match.') if query else gen_block(st, dg - 1) if og < dg <= GENS else
                     L('이 쪽은 다 모았다!', 'All collected on this page!'), w)
            note = L(f'찾기 "{query}" {len(ids)}마리', f'find "{query}" {len(ids)}') if query else '' if not pool else dex_summary(st, dg) if dg <= GENS and have < len(pool) else \
                L(f'지금 나올 수 있는 폼 {sum(1 for n in pool if not have_kind(st, n) and gen(FORMS[n][0]) < og)}', f'{sum(1 for n in pool if not have_kind(st, n) and gen(FORMS[n][0]) < og)} can appear now') if dg == GENS + 1 else ''
            lines = []
            if ids:
                n = ids[sel]
                who = f'{sp(n):04d} ' + (name(n) if have_seen(st, n) or n in SPECIALS else '???')
                ways = dex_ways(st, n, bag)
                mine = [m for m in st['box'] if m['id'] == n]
                lines = [(who + ' · ' + (ways[0][1] if not have_kind(st, n) else form_note(n) if n in FORMS else L('★ 연구 완료', '★ Research done') if research_done(st, n) else research_text(st, n)), 0),
                         (' · '.join(x[1] for x in ways[1:]) if not have_kind(st, n) else L(f'가방에 {len(mine)}마리 · 가장 높은 Lv{max(map(box_level, mine))} · 개체값 {max(map(iv_pct, mine))}%', f'{len(mine)} in bag · top Lv{max(map(box_level, mine))} · IV {max(map(iv_pct, mine))}%') if mine else
                          L('가방에는 없다', 'none in the bag'), curses.A_DIM)]
            list_foot(len(ids), note, lines, L('자세히 Enter', 'details Enter') if ids else None, L('←→ 세대 · F 찾기', '←→ gen · F find'))
        acts = [b[3] for b in navbtns]
        if 'enter' in acts:  # 목록 화면 — 첫 버튼이 늘 Enter 가 하는 일
            focus = 'enter'
        elif focus not in acts:  # 처음이거나 그 버튼이 사라졌으면 — 메인은 풀숲 탐색, 그 밖엔 돌아가기·닫기가 아닌 첫 버튼
            focus = next(a for a in ('encounter', 'explore') if a in acts) if view in ('main', 'got', 'opened') and {'encounter', 'explore'} & set(acts) else next((a for a in acts if a not in ('back', 'close')), acts[0] if acts else None)
        for by, bx, _, a, text in navbtns:
            if a == focus and view != 'info' and not (view in ('dex', 'badges', 'trade', 'gyms', 'raids', 'gym') and (a != 'enter' or view == 'trade' and not tcol)):  # 체육관·교환·훈장은 키가 두 열 목록을 움직이니 아래 버튼은 고른 것처럼 보이지 않게(마우스로만)
                for j, line in enumerate(text if isinstance(text, list) else [text]):  # 상자 버튼은 글 줄마다
                    put(scr, by + j, bx, line, curses.A_BOLD | curses.A_REVERSE)
        if _gfx._six['key'] is not None and (not art or art[0] != 'six' or _gfx._six['key'] != art[3]):
            _gfx.redraw()  # 전 그림을 지운다 — tmux 가 화면 전체를 다시 그리게(빈칸으로 덮으면 크기가 어긋날 때 조각이 남았다)
        if _gfx._placed[0] is not None and (not art or art[0] != 'kitty'):
            _gfx.kitty_hide()
        scr.refresh()
        if art and art[0] == 'six':
            _gfx.sixel_show(*art[1:])
        elif art:
            _gfx.kitty_show(*art[1:])
        if view == 'fight' and 'geo' in battle_now:  # 프레임 연출 — 새로 맞은 기록 한 번, 쓴 시간만큼 다음 대기를 줄여 0.6초 간격 유지
            k_, ev_ = battle_now['k'], battle_now['ev']
            hit = ev_[k_ - 1] if 0 < k_ <= len(ev_) and ev_[k_ - 1][0] == 'hit' else None
            if hit and fx_mode() == 'full' and battle_now.get('fx_k') != k_:
                battle_now['fx_k'] = k_
                side = 'foe' if hit[1] == 'me' else 'me'
                was = fight_state(ev_, k_ - 1).get(side)
                if was and len(hit) > 8:
                    (spots, bw, tagged), t0 = battle_now['geo'], time.time()
                    label, lat = tagged[side]
                    n_, hp0, _, lv_ = was
                    hp0 = hit[7] if hp0 is None else hp0
                    for f in range(FX_FRAMES):
                        hp_box(scr, *spots[side], bw, label, lv_, round(hp0 - (hp0 - hit[6]) * (f + 1) / FX_FRAMES), hit[7], side == 'me', rev=f == 0, attr=lat)
                        put(scr, spots[side][0] + 3, spots[side][1], (FX_GLYPH.get(hit[8], '*') * (2 * f + 2))[:bw - 4], type_attr(hit[8]))
                        scr.refresh()
                        if key_waiting(scr, FX_FRAME_S):  # 누른 키가 있으면 연출을 접고 바로 받는다(2026-12-22 사용자)
                            break
                    put(scr, spots[side][0] + 3, spots[side][1], ' ' * bw)  # 글자 효과를 지운다
                    scr.refresh()
                    scr.timeout(max(60, 600 - int((time.time() - t0) * 1000)))

        multiprocessing.active_children()  # 끝난 자식(배지 그림·추천)을 거둔다 — 좀비가 남지 않게
        done = False
        if rec_job:  # 뒤 계산이 끝났으면 받아 둔다(어느 화면이든)
            rec_job = rec_take(rec_pre, rec_job)
            done = not rec_job  # 방금 끝났다 — 이미 그린 '계산 중' 을 바로 고쳐 그린다
        need = None
        if view in ('gyms', 'raids', 'gym') and gsel and BATTLE:  # 커서가 놓인 상대의 추천 팀 — 따로 뜬 프로세스에서
            try:  # 레이드는 후보가 가방 전체라 누를 때 4~10초 멈췄다(2026-12-17 사용자)
                need = rec_inputs(BATTLE, st, gsel)
            except Exception:  # 아직 못 여는 상대 등 — 도전할 때와 같게 그 자리에서 다룬다
                pass
            need = need if need and need[0] not in rec_pre else None
        # 커서가 0.25초 멈추면 시작한다 — 줄마다 띄웠다 끊으면 목록을 훑을 때 버벅인다. 계산 중에는 끝나는 대로 보이게 자주 깬다
        if view != was_view:
            was_view, home_at = view, time.time() if view == 'main' else 0
        if ahead_job:
            ahead_job = ahead_take(ahead, ahead_job)
        fighting = view == 'gyms' and trun and not trun.get('done')
        if view == 'gyms' and gsel == (0, 'T') and BATTLE and not fighting:  # 앞 상대들의 승률 — 뒤에서, 가까운 판부터
            tw, side_ = tower_state(st), repr(fighters(st, gym_side(st, 0, 'T')))
            k_ = (tw['seed'], opened_gen(st), hash(side_), hash(repr([(m['id'], box_level(m), iv_of(m)) for m in st['box']])))
            nos = list(range(tw['streak'] + 1, tw['streak'] + TOWER_AHEAD + 1))
            if k_ != ahead_key:
                if ahead_job:
                    ahead_stop(ahead_job)
                if not ahead_key or k_[:3] != ahead_key[:3]:  # 상대나 내 팀이 바뀌었다 — 레벨만 올랐으면 옛 숫자를 두고 덮어쓴다
                    ahead.clear()
                ahead_key, ahead_job = k_, ahead_start(st, BATTLE, nos)
            elif not ahead_job and (nos := [n for n in nos if n not in ahead]):
                ahead_job = ahead_start(st, BATTLE, nos)
        poll = 1 if done and view in ('gyms', 'raids', 'gym') else int(TOWER_PACE * 1000) if fighting else view in ('gyms', 'raids', 'gym') and (250 if need or rec_job or ahead_job else 0)
        if poll:
            scr.timeout(poll)
        key = getkey(scr, poll or 2000)
        if poll:
            scr.timeout(2000)
        if need and key == -1:
            if rec_job:  # 앞 상대를 아직 계산 중 — 지금 고른 상대가 먼저(리그 20초가 다음 상대를 막지 않게)
                rec_stop(rec_pre, rec_job)
            if len(rec_pre) > 30:
                rec_pre.clear()
            rec_job = rec_start(rec_pre, need[0], BATTLE, need[1], need[2], gsel)
        wheel, mx, my, mb = 0, -1, -1, 0
        if key == curses.KEY_MOUSE:  # 휠: 위는 BUTTON4, 아래는 macOS ncurses 6.0(마우스 v1)에 BUTTON5 가 없어 REPORT_MOUSE_POSITION 으로
            try:  # 온다(2026-12-08 가상 터미널로 실측) — 전엔 아래 휠을 못 받았고, 위 휠은 맨 윗줄만 옮겨 그릴 때 되돌려졌다
                _, mx, my, _, mb = curses.getmouse()
            except curses.error:
                pass
            wheel, mouse_at = wheel_dir(mb, (mx, my), mouse_at), (mx, my)
            if wheel:  # 목록이 있는 화면에서만 — 메인·만남 화면에선 버튼 고르기가 움직이지 않게 버린다
                key = (curses.KEY_UP if wheel < 0 else curses.KEY_DOWN) if view in WHEEL_VIEWS else -1
        if key != -1 and time.time() < hush:  # 화면이 막 바뀌었다 — 앞 화면에 누른 연타를 버린다
            key = -1
        step = WHEEL_STEP if wheel else 1
        if key == curses.KEY_MOUSE and mb & (curses.BUTTON1_PRESSED | curses.BUTTON1_CLICKED) and any(a == 'enter' and my == by and x0 <= mx < x1 for by, x0, x1, a in btns):
            key = ord('\n')  # 목록 화면의 첫 버튼 = Enter
        if view == 'main' and key in (ord('q'), 27) and time.time() - home_at < QUIT_HUSH:  # 하위 화면에서 q 를 두 번 눌러도 게임까지 닫히지 않게
            key = -1
        if view == 'found' and key in (ord('q'), 27):  # 만남을 버리지 않게 — q 도 배틀로
            key = ord('\n')
        if view == 'fight' and key in (ord('x'), ord('X')):  # 연출 단계 — PC 설정 battle_fx: 자동 → 전체 → 끔
            _lang.put('battle_fx', FX_CYCLE.get(_lang.get('battle_fx', 'auto'), 'auto'))
            key = -1
        if key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_LEFT, curses.KEY_RIGHT, curses.KEY_PPAGE, curses.KEY_NPAGE):
            curses.flushinp()  # 화면을 그리는 게 느릴 때 쌓인 방향키를 버린다 — 손을 떼도 계속 움직였다(2026-11-05)
        if key != -1:
            _gfx.sixel_touch()  # 키로 화면이 바뀌면 그림을 다시 놓는다
            fresh_st = load()  # 키를 기다린 2초 사이 허브가 저장했을 수 있다(부화·보상) — 그 위에 적용해야 덮어쓰지 않는다
            if not fresh_st.get('_broken'):
                st = fresh_st
        act = {ord('q'): 'back' if view != 'main' else 'close', 27: 'back' if view != 'main' else 'close'}.get(key)
        lists = view in ('trade', 'change', 'dex', 'badges', 'gyms', 'slotpick', 'bag', 'use', 'raids')  # ↑↓ 는 목록 줄을, ←→ 는 아래 버튼을 고른다
        if view == 'mon' and naming is not None:  # 이름 짓는 중 — 글자는 이름으로(q 도), Enter 저장 · Esc 취소
            if key == 27:
                naming, act, key = None, None, -1
            elif key in (ord('\n'), ord('\r'), curses.KEY_ENTER):
                nick = naming.strip()
                if nick:
                    st['box'][mon_i]['nick'] = nick
                else:
                    st['box'][mon_i].pop('nick', None)
                save(st)
                msg = L(f'이름을 {mon_name(st["box"][mon_i])}(으)로 정했다.', f'Named {mon_name(st["box"][mon_i])}.')
                naming, act, key = None, None, -1
            elif key in (curses.KEY_BACKSPACE, 127, 8):
                naming, act, key = naming[:-1], None, -1
            elif typed_char(key) or key == 32:
                naming, act, key = (naming + chr(key))[:NICK_MAX], None, -1
            else:
                act = None
        elif view == 'mon' and key in (ord('n'), ord('N')):
            naming, act, key = st['box'][mon_i].get('nick', ''), None, -1
        elif view == 'slotpick' and not searching and key in (ord('i'), ord('I')):
            act, key = 'mon_open', -1
        elif view == 'main' and key in (ord('t'), ord('T')):  # 플레이어 정보
            act, key = 'trainer', -1
        elif view == 'main' and key in (ord('h'), ord('H'), ord('g'), ord('G')):  # 서식지(2026-11-10 사용자) · 탐색할 세대(2026-12-21 사용자)
            act, key = 'habitat' if key in (ord('h'), ord('H')) else 'hunt', -1
        elif view in ('slotpick', 'use', 'dex', 'trade') and searching:  # 찾는 중 — 글자는 검색어로, 방향키는 그대로 줄 이동
            if key == 27:  # Esc — 검색어를 지우고 찾기 끝
                query, searching, sel, top, act, key = '', False, 0, 0, None, -1
            elif key in (ord('\n'), ord('\r'), curses.KEY_ENTER):  # Enter — 검색어는 두고 찾기 끝(넣기는 다음 Enter)
                searching, act, key = False, None, -1
            elif key in (curses.KEY_BACKSPACE, 127, 8):
                query, sel, top, act = query[:-1], 0, 0, None
            elif typed_char(key):  # 방향키 같은 curses 특수키(KEY_MIN~KEY_MAX)는 글자가 아니다 — 전엔 검색어로 들어갔다
                query, sel, top, act = query + chr(key), 0, 0, None
        elif view in ('slotpick', 'use', 'dex') and key in (ord('f'), ord('F')):  # F 찾기
            searching, act, key = True, None, -1
        elif view == 'slotpick':  # 평소 — 방향키 줄 이동 · Enter 넣기 · Tab 정렬 · q/Esc 돌아가기
            if key == 9:
                pick_sort, sel, top = (pick_sort + 1) % len(SORTS), 0, 0
        if view == 'change' and chg_from == 'use' and ukey == 'cap':  # 은색 병뚜껑 — ←→ 는 쓸 개수(아래 버튼 대신)
            if key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                cap_n, key = max(1, cap_n + (1 if key == curses.KEY_RIGHT else -1)), -1  # 위쪽 끝은 그릴 때 cap_max 로 자른다
                confirm = None
            elif key in (curses.KEY_UP, curses.KEY_DOWN):
                cap_n, confirm = 1, None
        enter = key in (ord('\n'), ord('\r'), curses.KEY_ENTER)
        on_tower = view == 'gyms' and bool(left_ := gym_left(st)) and left_[max(0, min(sel, len(left_) - 1))][0] == 'T' and BATTLE
        if trun and not on_tower:
            trun = None
        if on_tower and trun and not trun.get('done') and (key == -1 or enter):  # 이어서 싸우기 — 한 바퀴에 한 판, Enter 면 멈출 곳까지 바로
            while True:
                stale = False
                for _ in range(2):  # 키 없이 도니 싸우기 바로 앞에서 다시 읽는다 — 추천 계산(45ms)을 먼저 채워 두고 한 번 더 읽어, 그사이 허브가
                    fresh_st = load()  # 저장한 부화·보상이나 다른 창의 배틀을 덮어쓰지 않게(두 번째는 계산이 캐시에 있어 몇 ms)
                    if fresh_st.get('_broken'):
                        stale = True
                        break
                    st = fresh_st
                    tw, now = tower_state(st), tower_now()
                if stale:
                    break
                if (tw['seed'], tw['streak'], tw['run']) != trun['at']:
                    trun, msg = None, L('다른 창에서 바뀌었다', 'Changed in another window')
                    break
                if win_pct(now['rate']) != '100%':  # 싸우기 전에 멈춘다 — 화면 글과 같은 기준
                    trun, gcol, tsel = None, 1, 0
                    break
                b_, why = do_fight((0, 'T'), None if now['own'] else list(now['pick']))
                if not b_:
                    trun, msg = None, why
                    break
                if not b_['won']:
                    trun, tlost, gcol = None, b_, 1
                    break
                tower_add(trun, b_)
                tw = tower_state(st)
                trun['at'] = (tw['seed'], tw['streak'], tw['run'])
                if tw['streak'] >= trun['goal']:
                    trun['done'] = True
                    break
                if not enter:
                    break
            act, key = None, -1
        elif on_tower and key not in (-1, curses.KEY_MOUSE):
            tw, now = tower_state(st), tower_now()
            danger, prev = win_pct(now['rate']) != '100%', ''
            quit_ = key in (ord('q'), 27)
            if trun:
                if not trun.get('done') and quit_:
                    act, key, msg = None, -1, L(f'{tw["streak"]}연승에서 멈췄다', f'Stopped at {tw["streak"]} wins')
                elif enter:
                    prev = loot_text(trun['got'] - collections.Counter(xp=10 ** 9))
                trun = None
            if key != -1 and not enter:
                task, msg = False, ''
            if tlost and not quit_:
                if enter or key == curses.KEY_LEFT:
                    tlost, gcol, tcur, msg = None, 0, 0, ''
                key = key if not gcol and key in (curses.KEY_UP, curses.KEY_DOWN) else -1
            elif key == 9:
                act, key = 'teamtab', -1
            elif key in (ord('t'), ord('T')):
                act, key = 'gymteam', -1
            elif key == curses.KEY_LEFT:
                gcol, key = 0, -1
            elif not gcol and (key == curses.KEY_RIGHT or enter and (danger or w < 56)):
                gcol, tsel, tcur, key = 1, 0, 0, -1
            elif gcol and key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_PPAGE, curses.KEY_NPAGE):
                if danger:
                    tsel = list_step(tsel, 2 + bool(now['mine']), key, step)
                else:
                    tcur = list_step(tcur, len(tower_rows(tw['streak'], max(1, h - 7))), key, step)
                key = -1
            elif enter and danger:
                if tsel:
                    two = sorted(([(now['mr'], True)] if now['mine'] else []) + [(now['pr'], False)], reverse=True)
                    act = ('towerfight', two[min(tsel, len(two)) - 1][1])
                else:
                    gcol = 0
                key = -1
            elif key in (ord('b'), ord('B')):  # 한 판만 배틀 장면으로 — 위험한 판이면 고르는 칸으로
                if danger:
                    gcol, tsel = 1, 0
                else:
                    act = ('towerfight', now['own'], 'one')
                key = -1
            elif enter:
                if not tw['run'] and not task and tickets(st, t) >= TOWER_COST:  # 새 도전은 한 번 더 — 진 뒤 연타로 탐색이 나가지 않게
                    task, msg = True, L(f'탐색 {TOWER_COST}회를 쓴다 — 한 번 더 Enter', f'Spends {TOWER_COST} explores — Enter again')
                elif tw['run'] or tickets(st, t) >= TOWER_COST:
                    task, msg, trun = False, '', tower_run(prev=prev)
                key = -1
        if view == 'gyms':  # 두 열 — ←→ 로 열을 오가고, 오른쪽에선 ↑↓ 가 관을 고른다. q·Esc 는 오른쪽이면 왼쪽으로
            left = gym_left(st)
            kind, g = left[max(0, min(sel, len(left) - 1))] if left else ('G', 1)
            enter, k0 = key in (ord('\n'), ord('\r'), curses.KEY_ENTER), key
            if not gcol and (key == curses.KEY_RIGHT or enter) and kind != 'T':  # 안으로 — 세대는 아직 못 이긴 첫 관에
                gcol, gsub, key = 1, gym_next(st, g) if kind == 'G' else 0, -1
            elif key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                gcol, key = gcol if key == curses.KEY_RIGHT else 0, -1
            elif gcol and key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_PPAGE, curses.KEY_NPAGE):
                gsub, key = list_step(gsub, gsub_n, key, step, h - 7), -1
            elif key in (ord('p'), ord('P')) and kind == 'G':
                gi = gym_right(st, g)[gsub] if gcol else (g, 'L')
                act, key = ('pin', f'champ{g}' if gi[1] == 'L' else f'gym:{g}-{gi[1]}'), -1
            elif enter:
                fr = gym_right(st, g, 'R')[gsub][1] if kind == 'R' else ''
                act, key = ('raidlist', fr) if fr in FORM_RAIDS else 'challenge', -1
            if k0 != -1 and key != curses.KEY_MOUSE and act != 'challenge':
                msg = ''
        if view == 'raids' and key in (ord('\n'), ord('\r'), curses.KEY_ENTER):
            act, key = 'challenge', -1
        if view in ('gyms', 'raids') and gsel and key in (ord('t'), ord('T')):
            act, key = 'gymteam', -1
        if view in ('gyms', 'raids') and gsel and key == 9:
            act, key = 'teamtab', -1
        if view == 'gym':
            if key in (curses.KEY_UP, curses.KEY_DOWN):
                gpick, msg = 1 - gpick, ''
                if gsel[1] != 'T':  # 타워는 Tab 으로만 바꾼다 — 여기서 고르는 건 이번 판만
                    _lang.put(team_key(gsel[1]), None if gpick else 'mine')
            elif key in (ord('\n'), ord('\r'), curses.KEY_ENTER):
                act = 'challenge'
            elif key in (ord('s'), ord('S')) and gpick:
                act = 'apply'
            key = key if key == curses.KEY_MOUSE else -1
        if view == 'badges':  # 두 열 — ←→ 열 · 왼쪽 ↑↓ 는 분류 · 오른쪽 ↑↓ 는 훈장(lists) · Enter·P 장식 · q·Esc 는 오른쪽이면 왼쪽으로
            groups = medal_groups(st)
            ids = groups[max(0, min(bcat, len(groups) - 1))][1] if groups else []
            if key == curses.KEY_RIGHT:
                if not bcol and ids:
                    bcol, sel, top = 1, 0, 0
                key = -1
            elif key == curses.KEY_LEFT:
                bcol, key = 0, -1
            elif not bcol and key in (curses.KEY_UP, curses.KEY_DOWN):
                bcat, sel, top, msg = list_step(bcat, len(groups), key, step), 0, 0, ''
                key = -1
            elif key in (ord('q'), 27) and bcol:
                bcol, act, key = 0, None, -1
            elif key in (ord('\n'), ord('\r'), curses.KEY_ENTER, ord('p'), ord('P')):
                if not bcol:
                    bcol, sel, top, act = (1, 0, 0, None) if ids else (0, sel, top, None)
                else:
                    act = ('pin', ids[max(0, min(sel, len(ids) - 1))]) if ids else None
                key = -1
        if view == 'trade' and not searching and key != curses.KEY_MOUSE:  # tcol 0 탭 줄 · 1 종 칸(또는 목록) · 2 고른 종의 낱마리(tsp)
            rows = trade_rows(st, tdup, query) if tm == 0 else TRADES if tm == 1 else form_rows(st)
            go, arrow, k0 = key in (ord('\n'), ord('\r'), curses.KEY_ENTER), key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_PPAGE, curses.KEY_NPAGE), key
            one = next((r for r in rows if r[0] == tsp), None) if tm == 0 and tcol == 2 else None
            if tcol == 0 or tm and key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                if key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                    tm, sel, top, gtop, key = (tm + (1 if key == curses.KEY_RIGHT else -1)) % 3, 0, 0, 0, -1
                elif go or key == curses.KEY_DOWN:
                    tcol, sel, key = 1, 0, -1
                elif arrow:
                    key = -1
            elif tm:
                if key == curses.KEY_UP and step == 1 and sel == 0:
                    tcol, key = 0, -1
                elif go:
                    act, key = ('fexch' if tm == 2 else 'swap', sel), -1
                elif key in (ord('x'), ord('X')) and tm == 2 and rows:
                    act, key = 'rpdrop', -1
            elif key in (ord('f'), ord('F')):
                tcol, searching, act, key = 1, True, None, -1
            elif key == 9:
                act, key = 'trdup', -1
            elif key in (ord('s'), ord('S')) and tdup:  # 한꺼번에 보내기는 Enter 가 아니라 s 두 번 — Enter 연타로 수백 마리가 가지 않게
                act, key = 'sendall', -1
            elif tcol == 1 and rows:
                sel = max(0, min(sel, len(rows) - 1))
                if arrow or key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                    to = grid_step(sel, len(rows), 3 if w >= 56 else 2, key, step, (h - 7) // 2 + 1)
                    tcol, sel, key = (0, sel, -1) if to is None else (1, to, -1)
                elif go:  # 들어가면 — 모두: 보낼 수 있는 것 중 개체값이 가장 낮은 줄, 중복만: 맨 위
                    n, ids, can = rows[sel]
                    tcol, tsp, key = 2, n, -1
                    sel = 0 if tdup else max(k for k, i in enumerate(ids) if i in can)
                elif key in (ord('x'), ord('X')) and tdup:  # 그 종을 통째로 — 하나라도 보낼 것이 있으면 모두 빼고, 다 뺐으면 다시 넣는다
                    ks = {tidy_key(st, i) for i in rows[sel][2]}
                    tidy_skip, key = tidy_skip - ks if ks <= tidy_skip else tidy_skip | ks, -1
            elif one:
                if key == curses.KEY_LEFT or key in (ord('q'), 27):
                    tcol, sel, act, key = 1, rows.index(one), None, -1
                elif go or key in (ord('x'), ord('X')) and tdup:
                    i = one[1][max(0, min(sel, len(one[1]) - 1))]
                    if not tdup:
                        act = 'send'
                    elif i in one[2]:
                        tidy_skip ^= {tidy_key(st, i)}
                    key = -1
            if k0 != -1 and act not in ('send', 'sendall', 'rpdrop'):  # 다른 키를 누르면 확인과 앞 결과를 지운다
                confirm, msg = None, ''
        if view == 'use' and ukey in ('candy', 'potion') and key in (curses.KEY_LEFT, curses.KEY_RIGHT):  # 세대 쪽 — 찾기는 지운다(도감처럼)
            ug, top, sel, query, searching, confirm, key = (ug + (1 if key == curses.KEY_RIGHT else -1)) % (opened_gen(st) + 1), 0, 0, '', False, None, -1
        if view == 'dex' and key in (curses.KEY_LEFT, curses.KEY_RIGHT):
            pages = dex_pages(st)
            dg, top, sel = pages[max(0, min(len(pages) - 1, (pages.index(dg) if dg in pages else 0) + (1 if key == curses.KEY_RIGHT else -1)))], 0, 0
            query, searching = '', False  # 쪽을 바꾸면 찾기는 지운다
        elif view == 'info' and key in (curses.KEY_LEFT, curses.KEY_RIGHT):  # 들어온 목록 그대로 앞뒤로 — 나가면 커서가 보던 종에 있다(2026-12-22 사용자)
            ids = dex_page(st, dg, query, dmiss)
            if info in ids:
                sel = (ids.index(info) + (1 if key == curses.KEY_RIGHT else -1)) % len(ids)
                info = ids[sel]
        elif view == 'trainer' and key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_PPAGE, curses.KEY_NPAGE):  # 넘칠 때 줄을 굴린다 — 끝은 그릴 때 맞춘다
            top = max(0, top + {curses.KEY_UP: -step, curses.KEY_DOWN: step, curses.KEY_PPAGE: 6 - h, curses.KEY_NPAGE: h - 6}[key])
        elif lists and key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_PPAGE, curses.KEY_NPAGE):
            if view in ('bag', 'use', 'badges', 'raids'):  # 줄을 옮기면 앞 줄의 결과·확인 문구를 지운다
                msg, confirm = '', None
            sel = list_step(sel, sel_n, key, step, h - 4)
        elif view == 'wild' and key in (curses.KEY_UP, curses.KEY_DOWN):  # ↑↓ 는 던질 볼을 바로 바꾼다, ←→ 는 던지기·도망(2026-11-10 사용자)
            ball_pick, msg = wild_ball_step(st, default_ball(st, ball_pick), key), ''
        elif view == 'wild' and key in (curses.KEY_LEFT, curses.KEY_RIGHT):
            focus = 'throw_sel' if key == curses.KEY_LEFT else 'run'
        elif key in (curses.KEY_LEFT, curses.KEY_RIGHT, curses.KEY_UP, curses.KEY_DOWN):
            focus = (move_geo if view in ('main', 'wild') else move_focus)(navbtns, focus, key)
        if key in (ord('\n'), ord('\r'), curses.KEY_ENTER):
            if view == 'dex':
                ids = dex_page(st, dg, query, dmiss)
                act = ('info', ids[min(sel, len(ids) - 1)]) if ids else None  # 못 본 포켓몬도 실루엣으로
            elif view == 'slotpick':
                act = ('pickrow', sel)
            elif view == 'bag':
                act = ('bagitem', sel)
            elif view == 'use':
                act = ('userow', sel)
            elif view == 'fight':
                act = 'back'  # 기록을 끝까지 → 한 번 더 누르면 나간다
            elif view != 'info':
                act = focus
        if key == curses.KEY_MOUSE and mb & (curses.BUTTON1_PRESSED | curses.BUTTON1_CLICKED):
            act = next((a for by, x0, x1, a in btns if my == by and x0 <= mx < x1), None)
            focus = act if act in acts else focus
            if isinstance(act, tuple) and act[0] in ('userow', 'chg'):  # 두 번 눌러 확정하는 줄 — 커서도 클릭한 줄로(클릭 뒤 Enter 가 커서 줄을 골랐다, 2026-12-11)
                sel = act[1] if act[0] == 'userow' or chg_from != 'use' else chg_only.index(act[1]) if act[1] in chg_only else sel
        if view == 'dex' and (act == 'dexmiss' or key == 9):  # Tab — 모두 ↔ 못 가진 것. 고르던 종이 남아 있으면 커서도 그대로
            ids, dmiss, act = dex_page(st, dg, query, dmiss), not dmiss, None
            n, new = ids[min(sel, len(ids) - 1)] if ids else None, dex_page(st, dg, query, dmiss)
            sel, top = new.index(n) if n in new else 0, 0
        if act == 'trdup' and view == 'trade':  # Tab — 모두 ↔ 중복만. 고르던 종이 남아 있으면 커서도 그대로
            rows = trade_rows(st, tdup, query)
            n = tsp if tcol == 2 else rows[min(sel, len(rows) - 1)][0] if rows else None
            tdup, tcol, act = not tdup, 1, None
            sel = next((k for k, r in enumerate(trade_rows(st, tdup, query)) if r[0] == n), 0)
        if act == 'close':
            break
        if act == 'chg_sel' and view == 'change':
            act = ('chg', chg_only[sel] if chg_from == 'use' and 0 <= sel < len(chg_only) else sel)
        if isinstance(act, tuple) and act[0] == 'chg' and view == 'change':
            opts = change_options(st, chg) if chg is not None and chg < len(st['box']) else []
            k = act[1]
            if not 0 <= k < len(opts):
                msg = ''
            elif not opts[k][2]:
                msg = L(f'아직 못 바꾼다 — {opts[k][3]}', f'Not yet — {opts[k][3]}')
            elif confirm != ('chg', chg, k):  # 되돌릴 수 없으니 한 번 더 눌러야 바뀐다
                confirm = ('chg', chg, k)
                cn = max(1, min(cap_n, cap_max(st, chg, opts[k][0]))) if isinstance(opts[k][0], tuple) and opts[k][0][0] == 'iv' else 1
                msg = L(f'{opt_name(opts[k][0]).split(" ")[0]} — {item_name(opts[k][1][1])} {cn}개를 쓴다. 한 번 더 누르면 특훈한다',
                        f'{opt_name(opts[k][0]).split(" ")[0]} — uses {cn} {item_name(opts[k][1][1])}. Press again') \
                    if isinstance(opts[k][0], tuple) else L(f'{opt_name(opts[k][0])}(으)로 바꾼다 — 도구는 사라지고, 같은 도구가 또 있으면 되돌릴 수 있다. 한 번 더 누르면 바뀐다',
                        f'Change into {opt_name(opts[k][0])} — the tool is used up; another one changes it back. Press again') \
                    if opts[k][0] in ALT_FORMS or st['box'][chg]['id'] in ALT_FORMS else L(f'{opt_name(opts[k][0])}(으)로 바꾼다 — 재료는 사라지고 되돌릴 수 없다. 한 번 더 누르면 바뀐다',
                        f'Change into {opt_name(opts[k][0])} — the material is used up and it can\'t be undone. Press again')
            else:
                mon, before = st['box'][chg], name(st['box'][chg]['id'])
                f = change(st, chg, k, cap_n)
                save(st)
                msg = L(f'특훈 완료! {before} — {iv_text(mon)}', f'Hyper Training done! {before} — {iv_text(mon)}') if isinstance(f, tuple) else \
                    L(f'오잉!? {before}의 모습이… {name(f)}(으)로 바뀌었다!', f'What? {before} became {name(f)}!')
                view, confirm, top, cap_n = 'bag', None, 0, 1
                sel = max(0, min(bag_sel, len(bag_items(st)) - 1))  # 가방에서 고르던 아이템으로(다 썼으면 가까운 줄)
            act = None
        if act == 'rpdrop' and view == 'trade' and tm == 2 and (rows := form_rows(st)):  # 남은 RP 버리기 — x 두 번(2026-12-22 사용자)
            p = rows[max(0, min(sel, len(rows) - 1))]
            pts = st['rpts'][str(p)]
            if confirm != ('rpdrop', p, pts):  # 되돌릴 수 없으니 한 번 더 — 그사이 RP 가 늘었으면 다시 묻는다
                confirm, msg = ('rpdrop', p, pts), L(f'한 번 더 x — RP {pts}을 버린다, 되돌릴 수 없다', f"x again to drop {pts} RP — can't be undone")
            else:
                st['rpts'].pop(str(p))
                save(st)
                confirm, msg = None, L(f'{name(p)} RP {pts}을 버렸다.', f'Dropped {pts} RP of {name(p)}.')
            act = None
        if act in ('send', 'sendall') and view == 'trade':
            rows = trade_rows(st, act == 'sendall' or tdup, query)  # 화면에 보이는 것 그대로 — 적힌 수 = 실제로 줄어드는 수
            one = next((r for r in rows if r[0] == tsp), None)
            idxs = [i for r in rows for i in r[2] if tidy_key(st, i) not in tidy_skip] if act == 'sendall' else \
                [i for i in [one[1][max(0, min(sel, len(one[1]) - 1))]] if i in one[2]] if one and tcol == 2 else []
            what = (act, tuple(tidy_key(st, i) for i in idxs))
            if not idxs:
                msg, confirm = '', None
            elif confirm != what:  # 되돌릴 수 없으니 한 번 더 눌러야 보낸다 — 그사이 가방이 바뀌었으면 다시 묻는다
                confirm = what
                msg = L('한 번 더 Enter — 되돌릴 수 없다', "Enter again — can't be undone") if act == 'send' else \
                    L(f'{len(idxs)}마리를 보낸다 — 한 번 더 s, 되돌릴 수 없다', f"Send {len(idxs)} — s again, can't be undone")
            else:
                k, balls = send_away(st, idxs)
                save(st)
                confirm, tidy_skip = None, skip_after(st, tidy_skip)
                msg = L(f'박사에게 {k}마리를 보냈다! 몬스터볼 +{balls}', f'Sent {k} to the Professor! Poké Balls +{balls}')
                if act == 'send' and tsp not in {r[0] for r in trade_rows(st, tdup, query)}:  # 그 종에 더 보낼 것이 없으면 종 칸으로
                    tcol, sel = 1, next((k for k, r in enumerate(rows) if r[0] == tsp), 0)
        elif act is not None and not (isinstance(act, tuple) and act[0] == 'userow'):  # 가방 사용도 두 번 눌러야 — 그 확인은 지우지 않는다
            confirm = None
        if isinstance(act, tuple) and act[0] == 'fexch':  # 포인트 교환 — 한 번에 하나
            rows = form_rows(st)
            if 0 <= act[1] < len(rows):
                p = rows[act[1]]
                ok = form_exchange(st, p)
                if ok:
                    save(st)
                msg = L(f'{item_name(f"stone:{p}")}를 받았다! (남은 RP {st["rpts"][str(p)]} · BP {st.get("bp", 0)})',
                        f'Got {item_name(f"stone:{p}")}! (RP {st["rpts"][str(p)]} left · BP {st.get("bp", 0)})') if ok else \
                    L(f'RP {FORM_PRICE}이 있어야 한다 — 지금 RP {st["rpts"][str(p)]} + 채울 BP {st.get("bp", 0)}',
                      f'You need {FORM_PRICE} RP — have {st["rpts"][str(p)]} RP + {st.get("bp", 0)} BP to fill')
            act = None
        if isinstance(act, tuple) and act[0] == 'swap':
            src, dst, cost = TRADES[act[1]]
            lk, ok = trade_lock(st, act[1]), exchange(st, act[1])
            if ok:
                save(st)
            msg = '' if lk else L(f'{ball_name(src, cost)[0]}를 {ball_name(dst, 1)[0]}로 바꿨다! (지금 {st[dst]}개)',  # 잠긴 칸은 '잠김 37/100' 으로 충분 — 안내문 없음(2026-12-14 사용자)
                                  f'Swapped {ball_name(src, cost)[1]} for {ball_name(dst, 1)[1]}! (now {st[dst]})') if ok else \
                L(f'{ball_name(src, cost)[0]}가 있어야 바꿀 수 있다 (지금 {st.get(src, 0)})', f'You need {ball_name(src, cost)[1]} (have {st.get(src, 0)})')
            act = None
        if act == 'badges' and view == 'main':  # 맨 위 묶음(곧 받을 것)부터 — 셋 다 비었으면 첫 분류
            view, top, sel, msg, bcol = 'badges', 0, 0, '', 0
            bcat = next((k for k, (_, ids) in enumerate(medal_groups(st)) if ids), 0)
        if act == 'gyms' and view in ('main', 'opened'):
            if BATTLE is None:  # 처음 — 종족값·타입·상성을 받아 온다
                put(scr, 1, 1, L('PokeAPI 에서 배틀 데이터를 받는 중…', 'Downloading battle data from PokeAPI…'), curses.A_DIM)
                scr.refresh()
                try:
                    BATTLE = _battle.ensure()
                    TYPES.update(BATTLE['types'] if BATTLE else {})
                except Exception as e:  # 네트워크 오류 등
                    msg, act = L('배틀 데이터를 받지 못했다: ', 'Could not download battle data: ') + f'{type(e).__name__}: {e}', None
            if BATTLE is not None:  # 아직 못 이긴 관이 남은 가장 앞 세대에서 시작
                trun, tlost, tsel, tcur, task = None, None, 0, 0, False
                view, top, sel, msg, gcol, gym_ok = 'gyms', 0, gym_start(st), '', 1, None  # 바로 다음에 이길 관에서 — Enter 가 도전
                gsub = gym_next(st, gym_left(st)[sel][1])
        if act == 'use_sel' and view == 'use':
            act = ('userow', sel)
        if isinstance(act, tuple) and act[0] == 'bagitem' and view == 'bag':
            rows = bag_items(st)
            if 0 <= act[1] < len(rows):
                bag_sel = act[1]  # 돌아오면 이 아이템에(2026-11-10 사용자 — 전엔 맨 위로 갔다)
                view, ukey, sel, top, msg, confirm, query, searching, ug = 'use', rows[act[1]][0], 0, 0, '', None, '', False, 0
                last = use_last.get('cap' if ukey == 'gcap' else ukey)
                if ukey.startswith('egg:') and ukey in use_last and last in (er := egg_choices(st, int(ukey[4:]))):
                    sel = er.index(last)
                elif ukey in ('cap', 'gcap') and last and last[0] < len(st['box']) and st['box'][last[0]]['id'] == last[1]:  # 놓아주기·진화로 어긋났으면 맨 위
                    sel = next((r for r, row in enumerate(item_targets(st, ukey)) if row[0] == last[0]), 0)
                elif ukey == 'potion':  # 줄 순서는 그대로(새 모습 먼저), 커서만 지금 쓸 수 있는 첫 줄에서(2026-12-21 시안 A)
                    pt = potion(st, t)
                    sel = next((r for r, row in enumerate(item_targets(st, ukey)) if need_xp(st['box'][row[0]]['id']) <= pt), 0)
                focus = 'use_sel'  # 가방의 [돌아가기] 강조가 넘어와 Enter 가 나갈 것처럼 보였다(2026-11-06 사용자) — Enter 는 늘 쓰기
            act = None
        if isinstance(act, tuple) and act[0] == 'userow' and view == 'use' and ukey.startswith('egg:'):
            km, rows = int(ukey[4:]), egg_choices(st, int(ukey[4:]), query)
            if 0 <= act[1] < len(rows):
                n = rows[act[1]]
                if confirm != ('use', ukey, n) and len(st.get('eggs', [])) < EGG_MAX:  # 되돌릴 수 없으니 한 번 더
                    confirm = ('use', ukey, n)
                    msg = L(f'{km}km 알을 품을까 — 한 번 더 누르면 품는다', f'Incubate the {km} km egg? Press again') if n is None else \
                        L(f'{km}km 알로 {name(n)}{jo(name(n), "을", "를")} 품을까 — 한 번 더 누르면 품는다', f'Incubate {name(n)} from a {km} km egg? Press again')
                else:
                    confirm, why = None, incubate(st, km, n, t)
                    msg = why or (L(f'{km}km 알을 품기 시작했다!', f'Started incubating the {km} km egg!') if n is None else
                                  L(f'{name(n)}의 알을 품기 시작했다!', f'Started incubating {name(n)}!'))
                    if not why:
                        save(st)
                        use_last[ukey] = n
                        view, top = 'bag', 0
                        sel = max(0, min(bag_sel, len(bag_items(st)) - 1))  # 가방에서 고르던 줄로
            act = None
        if isinstance(act, tuple) and act[0] == 'userow' and view == 'use':
            rows = item_targets(st, ukey, query, ug)
            if 0 <= act[1] < len(rows):
                i, ks, ok, why = rows[act[1]]
                before = name(st['box'][i]['id'])
                if not ok:
                    msg = L(f'아직 못 쓴다 — {why}', f'Not yet — {why}')
                elif ukey == 'potion' and potion(st, t) < need_xp(st['box'][i]['id']):
                    short = fmt_tok(need_xp(st['box'][i]['id']) - potion(st, t))
                    msg = L(f'물약이 {short} 모자라다', f'{short} more potion needed')
                elif ukey == 'cap' or ukey != 'candy' and len(ks) > 1:  # 고를 게 더 있다(병뚜껑 능력치·개수, 합체 상대 둘) — 바꾸기 화면에서
                    use_sel = act[1]
                    if ukey in ('cap', 'gcap'):
                        use_last['cap'] = (i, st['box'][i]['id'])
                    view, chg, chg_from, chg_only, sel, top, msg, confirm, cap_n = 'change', i, 'use', ks, 0, 0, '', None, 1
                elif confirm != ('use', ukey, i):  # 되돌릴 수 없으니 한 번 더
                    confirm = ('use', ukey, i)
                    msg = L(f'{before}에게 {item_name(ukey)} — 한 번 더 누르면 쓴다(도구는 사라진다)', f'{item_name(ukey)} on {before} — press again (uses up the tool)') \
                        if ukey.startswith('stone:') and int(ukey[6:]) in ALT_FORMS else L(f'{before}에게 {item_name(ukey)} — 한 번 더 누르면 쓴다(되돌릴 수 없다)', f'{item_name(ukey)} on {before} — press again (can\'t be undone)')
                else:
                    confirm = None
                    if ukey in ('candy', 'potion'):
                        n = use_candy(st, t, i=i) if ukey == 'candy' else use_potion(st, t, i)
                        msg = L(f'오잉!? {before}의 모습이… {name(n)}(으)로 진화했다!', f'What? {before} evolved into {name(n)}!') if n else ''
                    else:
                        f = change(st, i, ks[0])
                        msg = L(f'특훈 완료! {before} — {iv_text(st["box"][i])}', f'Hyper Training done! {before} — {iv_text(st["box"][i])}') if isinstance(f, tuple) else \
                            L(f'오잉!? {before}의 모습이… {name(f)}(으)로 바뀌었다!', f'What? {before} became {name(f)}!')
                    save(st)
                    view, top = 'bag', 0
                    sel = max(0, min(bag_sel, len(bag_items(st)) - 1))  # 가방에서 고르던 아이템으로
            act = None
        if act == 'habitat' and view == 'main':
            ks = [hb[0] for hb in HABITATS]
            st['habitat'] = ks[(ks.index(habitat(st)[0]) + 1) % len(ks)]
            hb = habitat(st)
            tn = [(BATTLE or {}).get('tnames', {}).get(tp, ['', '']) for tp in hb[3]]
            msg = (L(f'서식지: {hb[1]} — {"·".join(x[0] for x in tn)} 타입만 나온다', f'Habitat: {hb[2]} — only {"/".join(x[1] for x in tn)} types')
                   if hb[3] else L('서식지: 모두 — 타입을 가리지 않는다', 'Habitat: all — any type can appear'))
            save(st)
            act = None
        if act == 'hunt' and view == 'main':  # 모든 세대 → 야생을 다 잡은 세대들 → 모든 세대
            gs = [0] + hunt_gens(st)
            st['hunt'] = gs[(gs.index(hunt_gen(st)) + 1) % len(gs)]
            msg = hunt_text(st) if len(gs) > 1 else L('고를 세대가 아직 없다 — 야생 포켓몬(전설·환상 포함)을 다 잡은 세대만 골라 탐색할 수 있다.',
                                                      'No generation to pick yet — catch every wild Pokémon of one (legendaries too) to explore it alone.')
            save(st)
            act = None
        if act == 'partner_pick' and view == 'main':
            view, pslot, query, pick_sort, sel, top, msg, searching = 'slotpick', -1, '', 1, 0, 0, '', False
            act = None
        if act == 'encounter' and view == 'main' and st['wild']:
            view, ball_pick, focus, msg = 'wild', default_ball(st, ball_pick), 'throw_sel', met_text(st['wild']) if st['wild'].get('raid') else ''
        if act == 'go' and view == 'found':
            view, battle_now, msg, act = 'fight', found['b'], '', None
            scr.timeout(600)  # 기록을 한 줄씩 — 체육관 배틀과 같게
        if isinstance(act, tuple) and act[0] == 'dexgen':
            view, dg, sel, top, msg, query, searching, dmiss, act = 'dex', act[1], 0, 0, '', '', False, False, None
        if view == 'wild' and isinstance(act, tuple) and act[0] == 'ball':
            can = dict((kind, c) for kind, _, c in ball_choices(st)) if st['wild'] else {}
            if can.get(act[1]):
                ball_pick, msg, focus = act[1], '', 'throw_sel'  # 고르기만 — 던지기는 ③
            else:
                msg = L('그 볼은 지금 던질 수 없다.', "You can't throw that ball now.")
            act = None
        if view == 'wild' and act == 'throw_sel':
            act = {'ball': 'throw'}.get(ball_pick, ball_pick) if ball_pick else None
            if act is None:
                msg = L('던질 볼을 먼저 고르자.', 'Pick a ball first.')
        if view == 'wild' and not st['wild']:
            view = 'main'
        if act == 'trainer' and view == 'main':
            view, msg, act, top = 'trainer', '', None, 0
        if act == 'reborn_start' and view == 'trainer' and can_rebirth(st):
            view, pslot, query, pick_sort, sel, top, msg, searching, act = 'slotpick', -2, '', 1, 0, 0, '', False, None
        if act == 'reborn_do' and view == 'reborn':
            nm_ = mon_name(st['box'][reborn_i])
            if rebirth(st, reborn_i, t):
                save(st)
                view, msg, focus, sel, top = 'main', L(f'✨ 환생했다! ★{st["rebirth"]} · {nm_}(이)랑 함께 1세대부터 다시. 마스터볼 1 · 하이퍼볼 5를 받았다.',
                                                     f'✨ Reborn! ★{st["rebirth"]} · back to Gen 1 with {nm_}. Got a Master Ball and 5 Ultra Balls.'), None, 0, 0
            act = None
        if act == 'mon_open' and view == 'slotpick':
            rows_ = slot_rows(st, pslot, query, pick_sort)
            if rows_ and 0 <= sel < len(rows_) and rows_[sel] is not None:
                view, mon_i, naming, msg = 'mon', rows_[sel], None, ''
            act = None
        if act == 'nick' and view == 'mon':
            naming, act = st['box'][mon_i].get('nick', ''), None
        if act == 'pick_sel' and view == 'slotpick':
            act = ('pickrow', sel)
        if isinstance(act, tuple) and act[0] == 'slot' and view == 'main':
            view, pslot, query, pick_sort, sel, top, msg, searching = 'slotpick', act[1], '', 1, 0, 0, '', False
            act = None
        if isinstance(act, tuple) and act[0] == 'pickrow' and view == 'slotpick':
            rows = slot_rows(st, pslot, query, pick_sort)
            if 0 <= act[1] < len(rows) and pslot == -2 and rows[act[1]] is not None:  # 환생 — 데려갈 1마리
                view, reborn_i = 'reborn', rows[act[1]]
            elif 0 <= act[1] < len(rows) and pslot == -1:  # 동료 고르기
                set_partner(st, t, rows[act[1]])
                msg = L(f'{name(st["box"][rows[act[1]]]["id"])}(을)를 데리고 다닙니다.', f'{name(st["box"][rows[act[1]]]["id"])} is now your partner.')
                save(st)
                view = 'main'
            elif 0 <= act[1] < len(rows):
                msg = set_slot(st, pslot, rows[act[1]])
                save(st)
                view = 'main'
            act = None
        if act == 'teamtab' and gsel:  # Tab — 내 팀 ↔ 추천 팀. 고른 대로 계속 간다(PC 설정)
            mine, act, gym_ok, trun, task, tsel = gym_plan(gsel)[0], None, None, None, False, 0  # 팀이 바뀌면 낮은 승률은 다시 묻는다
            msg = '' if mine else L('나갈 수 있는 내 팀이 없어 추천 팀으로 나간다', 'None of your team can enter, so the suggested team goes')
            if gsel[1] == 'T':  # 추천 → 내 팀 → 내 팀(위험하면 추천) → 추천
                _lang.put('team_tower', {None: 'mine', 'mine': 'safe'}.get(_lang.get('team_tower')) if mine else None)
            else:
                _lang.put(team_key(gsel[1]), None if not mine or use_mine(gsel[1], mine) else 'mine')
        if act == 'gymteam' and gsel:  # 팀 비교 — 지금 고른 팀에서 시작
            view, gpick, msg = 'gym', 0 if use_mine(gsel[1], *gym_plan(gsel)[:2]) else 1, ''
        if isinstance(act, tuple) and act[0] == 'towerfight' and gsel == (0, 'T'):  # 배틀 장면으로 한 판 — 위험한 판을 골랐거나 b
            b_, msg = do_fight(gsel, None if act[1] else list(tower_now()['pick']))
            if b_:
                battle_now, view, trun = {**b_, 'resume': len(act) < 3}, 'fight', None
                scr.timeout(600)
            act = None
        if act == 'apply' and view == 'gym' and (pick := gym_plan(gsel)[2]):
            st['team'] = list(pick)
            save(st)
            msg = L('추천 팀을 메인 팀으로 저장했다.', 'Saved the suggested team as your team.')
        if act == 'challenge' and gsel and view in ('gyms', 'raids', 'gym'):
            mine, mr, pick, pr = gym_plan(gsel)
            if not pick and (gpick if view == 'gym' else not use_mine(gsel[1], mine, mr)):  # 추천이 아직이면 — 하던 계산을 기다리거나 여기서 한다
                put(scr, h - 2, 1, cell(L('추천 팀을 계산하는 중…', 'Working out a team…'), w - 2), curses.A_BOLD)
                scr.refresh()
                rk, cands, opp = rec_inputs(BATTLE, st, gsel)
                if rec_job and rec_job[0] == rk:
                    rec_job = rec_take(rec_pre, rec_job, wait=True)
                if not rec_pre.get(rk):
                    rec_pre[rk] = rec_run(BATTLE, cands, opp, gsel)
                mine, mr, pick, pr = gym_plan(gsel)
            own = not gpick if view == 'gym' else use_mine(gsel[1], mine, mr) or not pick
            side, rate = (None, mr) if own else (list(pick or []), pr)
            team = gym_side(st, *gsel, side)
            free = gsel[1] == 'R' and raid_state(st)['won']  # 이미 이긴 전설 레이드 — 까닭만 말한다(fight)
            ask = '' if gym_ok == gsel or not team or free or tickets(st, t) < gym_cost(st, gsel[1]) else \
                L(f'이길 확률이 {win_pct(rate)} — 그래도 하려면 한 번 더 Enter', f'{win_pct(rate)} to win — Enter again to try') if rate < (1 if gsel[1] == 'T' else 0.5) else \
                L('이미 이긴 곳 — 다시 하려면 한 번 더 Enter', 'Already beaten — Enter again to replay') if gym_won(st, *gsel) else ''
            if ask:  # Enter 연타로 탐색 기회가 새지 않게 — 한 번 답하면 그 상대에게는 질 때까지 다시 묻지 않는다
                gym_ok, msg = gsel, ask
            else:
                b_, msg = do_fight(gsel, side)
                if b_:
                    gym_ok = gsel if b_['won'] and gsel[1] != 'T' else None  # 타워는 판마다 상대가 바뀐다 — 첫 승 뒤 경고가 도전 내내 꺼져 9% 판에도 그냥 나갔다(2026-12-22)
                    battle_now, view = b_, 'fight'
                    scr.timeout(600)  # 기록을 한 줄씩 — getkey 는 이 값을 따른다(빠뜨리면 키를 누를 때까지 멈춘다)
        if act in ('dex', 'box', 'trade'):
            view, top, dg, msg, sel = 'bag' if act == 'box' else act, 0, 0, '', 0  # 가방은 아이템 화면(2026-11-05) · 도감은 전체 쪽부터(2026-11-26 사용자)
            query, searching, dmiss = '', False, False
            tm, tcol, tidy_skip, tdup, gtop = 0, 1, set(), False, 0
        elif isinstance(act, tuple) and act[0] == 'medleft':  # 훈장 왼쪽 열 클릭 — 그 분류로
            bcat, bcol, sel, top, msg = act[1], 0, 0, 0, ''
        elif isinstance(act, tuple) and act[0] == 'tradeleft':  # 교환 왼쪽 열 클릭 — 그 일로
            tm, tcol, sel, top, gtop, confirm, msg = act[1], 1, 0, 0, 0, None, ''
        elif isinstance(act, tuple) and act[0] == 'trsp':  # 교환의 종 칸 클릭 — 그 종을 고른다
            tcol, sel, confirm, msg = 1, act[1], None, ''
        elif isinstance(act, tuple) and act[0] == 'trrow':  # 낱마리 줄 클릭 — 그 줄을 고른다(보내기는 Enter 두 번)
            if tcol != 2:
                rows = trade_rows(st, tdup, query)
                tsp = rows[max(0, min(sel, len(rows) - 1))][0] if rows else None
            tcol, sel, confirm, msg = 2, act[1], None, ''
        elif act == 'back' and view == 'fight' and battle_now['k'] < len(battle_now['ev']):
            battle_now['k'] = len(battle_now['ev'])  # 먼저 끝까지 보여 주고, 한 번 더 누르면 나간다
        elif act == 'back' and view == 'fight' and battle_now.get('wild'):  # 야생 배틀이 끝남 — 이겼으면 만남 화면(볼 고르기), 졌으면 메인에 결과 한 줄
            scr.timeout(2000)
            if st['wild']:
                view, ball_pick, focus, msg = 'wild', default_ball(st), 'throw_sel', battle_now['wild']
            else:
                view, top, sel, msg = 'main', 0, 0, ''  # 진 결과는 배틀 화면에서 이미 봤다
        elif act == 'back' and view == 'fight':  # 체육관 배틀이 끝남 — 있던 목록으로. 처음 이겼으면 커서는 다음 관에(2026-12-22 사용자, 전엔 메인으로)
            scr.timeout(2000)  # 배틀 화면이 줄여 둔 갱신 주기를 되돌린다
            view, msg = 'raids' if battle_now.get('pts') else 'gyms', ''
            if battle_now['won'] and (gsel[1] == 'R' or opened_gen(st) > st.get('gen_seen', 9)):  # 레이드볼로 잡을 보스 · 새 세대 축하는 메인에서
                view, top, sel = 'main', 0, 0
            elif battle_now.get('tower'):  # 졌으면 결과, 위험한 판을 이겼으면 이어서, 보상 판이었으면 받은 것부터
                tcur, tsel, task = 0, 0, False
                if not battle_now['won']:
                    tlost, gcol = battle_now, 1
                elif battle_now['tower'][0] % 7 == 0:
                    trun = tower_run(battle_now)
                elif battle_now.get('resume'):
                    trun = tower_run()
            elif battle_now['first']:
                sel = gym_start(st) if gsel[1] == 'L' else sel
                gcol, gsub = 1, gym_next(st, gym_left(st)[sel][1])
        elif act == 'back':
            back_to = {'info': 'dex', 'gym': 'raids' if gsel and gsel[1] in FORM_RAIDS else 'gyms', 'raids': 'gyms', 'change': chg_from, 'slotpick': 'trainer' if pslot == -2 else 'main', 'use': 'bag', 'bag': 'main', 'mon': 'slotpick',
                       'trainer': 'main', 'reborn': 'slotpick'}.get(view, 'main')  # 한 단계 위로
            if view == 'mon':
                msg, naming = '', None
            if view == 'use':  # 아이템 상세에서 나오면 고르던 아이템으로(2026-11-10 사용자)
                sel, top, msg, confirm = max(0, min(bag_sel, len(bag_items(st)) - 1)), 0, '', None
            elif view == 'change' and chg_from == 'use':  # 능력치·개수 고르기에서 나오면 고르던 포켓몬으로 — 쓰기 확인 문구는 지운다
                sel, top, cap_n, msg, confirm = use_sel, 0, 1, '', None
            if view == 'raids':  # 체육관의 [레이드] 칸으로
                sel, gsub, gcol = gkeep[0], gkeep[1], 1
            elif view == 'gym' and back_to == 'raids':  # 레이드 목록의 그 모습 줄로
                rows = raid_forms(st, rkind)
                sel, top = rows.index(gsel[0]) if gsel[0] in rows else 0, 0
            elif back_to == 'trainer':  # 환생 동행 고르기에서 — 그 목록이 굴린 top 이 트레이너 화면에 남지 않게
                top = 0
            view = back_to
        elif isinstance(act, tuple) and act[0] == 'raidlist':  # [레이드] 안의 메가진화·거다이맥스·다른 모습 → 그 레이드 목록
            if raid_forms(st, act[1]):
                gkeep = (sel, [k for _, k in gym_right(st, 0, 'R')].index(act[1]))
                view, rkind, sel, top, msg = 'raids', act[1], 0, 0, ''
            else:
                msg = L(f'{RAID_SUB[act[1]][0]} 레이드는 {raid_lock(st, act[1])} 나온다.', f'{RAID_SUB[act[1]][1]} raids — {raid_lock(st, act[1])}.')
        elif isinstance(act, tuple) and act[0] == 'gymleft':  # 체육관 왼쪽 열 클릭 — 그 줄로(세대면 오른쪽에 관들이 바뀐다)
            sel, gcol, gsub, gtop = act[1], 0, 0, 0
        elif isinstance(act, tuple) and act[0] == 'gymrow':  # 체육관·레이드 목록의 줄 클릭 — 그 줄을 고른다(도전은 버튼이나 Enter)
            msg = ''
            if view == 'raids':
                sel = act[1]
            else:
                gcol, gsub = 1, act[1]
        elif isinstance(act, tuple) and act[0] == 'gpick':
            gpick = act[1]
            if gsel[1] != 'T':
                _lang.put(team_key(gsel[1]), None if gpick else 'mine')
        elif isinstance(act, tuple) and act[0] == 'towerrow':
            gcol, tcur, msg = 1, act[1], ''
        elif isinstance(act, tuple) and act[0] == 'towerpick':
            gcol, tsel, msg = 1, act[1], ''
        elif isinstance(act, tuple) and act[0] == 'pin':
            msg = toggle_showcase(st, act[1])
            save(st)
        elif isinstance(act, tuple) and act[0] == 'info':
            view, info = 'info', act[1]
            ids = dex_page(st, dg, query, dmiss)
            sel = ids.index(info) if info in ids else sel  # 클릭으로 들어가도 돌아오면 그 줄
        elif view in ('main', 'wild', 'got', 'opened') and act in ('explore', 'throw', 'super', 'hyper', 'master', 'cherish', 'run'):
            if act == 'explore' and view == 'got' and opened_gen(st) > st.get('gen_seen', 9):
                view = 'main'  # 방금 포획으로 새 세대가 열렸다 — 탐색보다 축하 화면이 먼저(메인에 들어서면 뜬다)
            elif act == 'explore':
                got = explore(st, t)
                if not got:
                    view = 'main'
                    msg = '' if st['wild'] else L('탐색 기회가 없다 — 토큰을 쓰면 다시 생긴다', 'No explores left — they come back as you spend tokens') if tickets(st, t) <= 0 else \
                        L(f'{habitat(st)[1]}엔 지금 나올 포켓몬이 없다 — h 로 서식지를 바꾸자', f'Nothing left in {habitat(st)[2]} — press h to change habitat')
                elif got[1]:
                    msg = L(f'또 {name(got[0])}! 이미 가방에 있어서 몬스터볼 {got[1]}개로 바꿨다.',
                            f'{name(got[0])} again! Already in your bag, so it became {got[1]} Poké Ball(s).')
                else:
                    wd0, tags = dict(st['wild']), wild_tags(st, st['wild'], BATTLE, gold)
                    stop_ = wild_special(st, wd0)
                    fought = wild_fight(st)  # 동료가 야생과 먼저 싸운다 — 지면 도망친다(2026-12-14 사용자). 결과는 여기서 정해지고 화면은 순서대로 보여 준다
                    if fought:
                        pm = st['box'][st['partner']]
                        battle_now = {'ev': fought[2], 'k': 0, 'won': fought[0], 'first': False, 'xp': 0, 'ups': [], 'key': '',
                                      'wild': wild_result(mon_name(pm), wild_name(wd0), fought[0], fought[1], w), 'wd': wd0, 'tags': tags, 'met': stop_,
                                      'shiny': {pm['id']} if pm.get('shiny') else set(), 'foe_shiny': bool(wd0.get('shiny') and not wd0.get('disguise')), 'foe_alpha': bool(wd0.get('alpha'))}
                        msg = ''
                        if stop_:
                            view, found, focus = 'found', {'wd': wd0, 'tags': tags, 'b': battle_now}, 'go'
                        else:
                            view = 'fight'
                            scr.timeout(600)  # 기록을 한 줄씩 — 체육관 배틀과 같게
                    else:  # 배틀 없이 바로 볼 화면(첫 포켓몬 · 배틀 자료 없음)
                        view, ball_pick, focus, msg = 'wild', default_ball(st), 'throw_sel', met_text(wd0)
            elif act in ('throw', 'super', 'hyper', 'master', 'cherish') and st['wild']:
                n, eggs0, ditto, dsh = shown(st['wild']), sum(st.get('egg_bag', {}).values()), st['wild'].get('disguise'), st['wild'].get('shiny')
                real, wd0, tags = st['wild'].get('form') or st['wild']['id'], dict(st['wild']), wild_tags(st, st['wild'], None, 0)
                known, shiny0 = have_kind(st, real), real in st['shiny'] or any(m['id'] == real and m.get('shiny') for m in st['box'])
                d0 = sum(1 for c in st['caught'] if gen(c) == gen(sp(real)))
                r = throw(st, t, kind={'throw': 'ball'}.get(act, act))
                msg = {'missed': L('아깝다! 볼에서 빠져나왔다.', 'Argh! It broke free.'),
                       'raidonly': L('레이드 보스에겐 레이드볼만 던질 수 있다.', 'Only Raid Balls work on a raid boss.'),
                       'needhyper': L(f'{name(n)}{jo(name(n), "은", "는")} 하이퍼볼·마스터볼로만 잡힌다', f'Only an Ultra or Master Ball works on {name(n)}'),
                       None: L('그 볼이 없다.', "You don't have that ball.")}.get(r, '')
                if r in ('caught', 'fled'):  # 결과 화면 — 전엔 그림이 사라지고 메인의 한 줄로 끝났다(2026-12-21 시안 A)
                    if r == 'caught':
                        m = st['box'][-1]
                        nm = ('✨' if dsh else '') + ('◆' if m.get('alpha') else '') + name(real)
                        g_ = gen(sp(real))
                        lines = []
                        if ditto:  # 정체 공개 — 그림도 진짜 모습으로 바뀐다
                            lines.append(L(f'…어라? {name(n)}의 모습이 흐물흐물 녹아내린다… 정체는 {nm}!', f'…Huh? {name(n)} is melting away… it was {nm}!') if sp(real) == DITTO else
                                         L(f'…앗! {name(n)}의 모습이 일그러진다… 환영이 풀렸다! 정체는 {nm}!', f'…Huh? {name(n)} is warping… the illusion breaks! It was {nm}!'))
                        egg_n = sum(st.get('egg_bag', {}).values()) - eggs0
                        lines += [f'Lv.{box_level(m)} · {iv_text(m, False)}', L('받은 것  몬스터볼 +1', 'Got  Poké Ball +1') + (L(' · 알 +1', ' · egg +1') if egg_n > 0 else ''), research_text(st, sp(real))]
                        sub_ = L('✨ 처음 보는 색', '✨ a new colour') if dsh and not shiny0 else \
                            (L('새 종', 'NEW') + (f' · {g_}' + L('세대 도감', ' gen Pokédex') + f' {d0} → {d0 + 1}' if real in DEX else L(' · 리전폼', ' · regional form'))) if not known else \
                            L(f'가진 종 · 가방 {sum(x_["id"] == real for x_ in st["box"])}마리', f'owned · {sum(x_["id"] == real for x_ in st["box"])} in the bag')
                        got_now = {'n': real, 'shiny': bool(dsh), 'won': True, 'title': L('잡았다! ', 'Gotcha! ') + nm, 'sub': sub_, 'lines': lines}
                    else:
                        nm = wild_name(wd0)
                        got_now = {'n': n, 'shiny': bool(dsh and not ditto), 'won': False, 'title': L(f'{nm}{jo(nm, "은", "는")} 도망쳐 버렸다…', f'{nm} ran away…'),
                                   'sub': ' · '.join(x_ for x_, _ in tags), 'lines': []}
                    view, focus = 'got', None
            elif act == 'run' and st['wild']:
                if st['wild'].get('raid'):  # 레이드 보스를 놓아주면 그 주 레이드는 끝
                    raid_done(st)
                msg, st['wild'], view = L('무사히 도망쳤다', 'Got away safely'), None, 'main'
            save(st)


def selftest():
    global DEX
    import struct
    import tempfile

    def unlock(st, top, mark='x'):  # top 세대까지 열기 — 아래 세대 챔피언 승리 + 그 세대 야생 종 전부 + 도감 목표(gen_target)까지 뒤 번호부터(opened_gen)
        st['league'] = {**st.get('league', {}), **{str(g): mark for g in range(1, top)}}
        st['caught'] = st['caught'] + [n for n in DEX if gen(n) < top and wild_ok(n) and n not in st['caught']]
        for g in range(1, top):
            st['caught'] += [n for n in reversed(DEX) if gen(n) == g and n not in st['caught']][:gen_short(st, g)]  # 시험이 쓰는 앞 번호(스타팅 등)는 비워 둔다
        return st
    import zlib
    assert len(DEX) == 1025 and GENS == 9 and GEN_SIZE[1] == 151
    root = tempfile.mkdtemp()
    os.makedirs(f'{root}/usage')
    for sid, g in (('a', 20000), ('b', 15000), ('c', None)):
        with open(f'{root}/usage/{sid}.json', 'w') as f:
            json.dump({'gained': g} if g is not None else {}, f)
    t = total_tokens(root)
    assert t == 35000, t
    st = new_state()
    # 순서: 1세대 처음엔 스타팅·피카츄·이브이, 전설·환상은 맨 끝
    pool = wild_pool(st)
    assert set(pool[:5]) <= {1, 4, 7, 25, 133}, pool[:5]
    assert pool[-5:] and all(DEX[n][5] for n in pool[-5:]) and pool[-1] == 151  # 마지막은 환상 뮤
    assert 2 not in pool and 25 in pool  # 이상해풀은 진화로만, 피카츄는 진화 전(피츄)이 2세대라 야생에서
    # 연구 잡기 목표: 진화형은 세대와 상관없이 1(핫삼·블래키·이상해풀), 진화 전 단계 없는 일반 종 5, 전설 1(2026-12-12)
    gw = [(research_goals(n)['c'], research_goals(n)['w']) for n in (212, 2, 123, 150, 151, 791)]  # 핫삼·이상해풀·스라크·뮤츠·뮤·솔가레오
    assert gw == [EVOLVED_RESEARCH, EVOLVED_RESEARCH, (5, 3), LEGEND_RESEARCH, MYTH_RESEARCH, LEGEND_RESEARCH], gw
    rr = tempfile.mkdtemp()  # 옛 저장: 핫삼이 잡기 2·승리 3 — 불러오면 바로 연구 완료, 옛 기준으로 끝낸 뮤츠(잡기 1)는 ★ 그대로
    save({**new_state(), 'caught': [212, 150], 'researched': [150], 'research': {'212': {'c': 2, 'w': 3}, '150': {'c': 1, 'w': 3}}}, rr)
    lr = load(rr)
    assert 212 in lr['researched'] and research_done(lr, 150) and research_text(lr, 150).startswith('★')
    ob = tempfile.mkdtemp()  # 던진 볼 기록 전 저장(2026-12-14) — 교환 칸이 모두 열린 채로. 기록이 있는 저장은 그대로
    with open(f'{ob}/pokemon.json', 'w', encoding='utf-8') as f:
        json.dump({k: v for k, v in new_state().items() if k != 'thrown'}, f)
    assert load(ob)['thrown'] == {'balls': 200, 'super': 100, 'hyper': 20} and all(trade_lock(load(ob), k) is None for k in range(len(TRADES)))
    save({**new_state(), 'thrown': {'balls': 3}}, ob)
    assert load(ob)['thrown'] == {'balls': 3} and trade_lock(load(ob), 0) == ('balls', 200, 3) and new_state()['thrown'] == {}
    # 물약 병 전 저장(2026-12-14 사용자) — 가방에 남긴 진화 경험치 + 동료 몫(xp + t − base)으로 병을 채운다: 한 번만 세고, 넘치면 POTION_MAX
    old = {k: v for k, v in new_state().items() if k not in ('potion', 'potion_base')}
    with open(f'{ob}/pokemon.json', 'w', encoding='utf-8') as f:
        json.dump({**old, 'box': [{'id': 1, 'xp': 1_000}, {'id': 4, 'xp': 20_000}], 'partner': 0, 'base': 500}, f)
    mg_ = load(ob)
    assert potion(mg_, 800) == 1_000 + 300 + 20_000
    save(mg_, ob)
    assert potion(load(ob), 800) == 21_300 and potion(load(ob), 900) == 21_400  # 다시 불러도 두 번 세지 않는다
    with open(f'{ob}/pokemon.json', 'w', encoding='utf-8') as f:
        json.dump({**old, 'box': [{'id': 1, 'xp': 1_500_000}, {'id': 4, 'xp': 900_000}], 'partner': 0, 'base': 0}, f)
    assert load(ob)['potion'] == POTION_MAX and potion(load(ob), 10**9) == POTION_MAX
    # 지운 훈장(2026-12-14 사용자)은 불러올 때 받은 것·장식에서 빠진다 — 체육관 배지 장식은 그대로 · 옛 소식의 번호는 이름 대신 번호로
    save({**new_state(), 'badges': {'catch1': 'd', 'super10': 'd', 'catch_ball': 'd', 'gen1': 'd'}, 'gym': {'gym:1-0': 'd'},
          'showcase': ['catch1', 'gym:1-0', 'gen1', 'catch_ball', 'hyper1'], 'exchanged': 3}, ob)
    lo = load(ob)  # 도감 훈장(gen1)은 받은 것엔 남고 장식에선 빠진다 — 첫 줄 자동(2026-12-14 사용자)
    assert lo['badges'] == {'catch_ball': 'd', 'gen1': 'd'} and lo['showcase'] == ['gym:1-0', 'catch_ball'] and lo['swaps'] == {} and badge_name('super1') == 'super1'
    assert tickets(st, t) == 1
    rng = random.Random(7)
    n, k = explore(st, t, rng)
    assert n in pool[:WINDOW] and k == 0 and st['wild'] and tickets(st, t) == 0
    assert explore(st, t, rng) is None  # 기회 없음
    # 반드시 잡히는 난수로 포획 → 첫 포획은 자동으로 동료
    st['wild'] = {'id': 1, 'balls': 3}
    assert throw(st, t, type('R', (), {'random': lambda s: 0.0})()) == 'caught'
    assert st['partner'] == 0 and 1 in st['caught']
    assert st['balls'] == 1  # 포획 보상
    # 빗나가기 3번이면 도망
    st['wild'], st['balls'] = {'id': 19, 'balls': 3}, 0
    never = type('R', (), {'random': lambda s: 0.99})()
    assert [throw(st, t, never) for _ in range(3)] == ['missed', 'missed', 'fled'] and st['wild'] is None
    # 보유 볼이 있으면 기본 3개를 다 써도 도망가지 않고 이어 던진다
    st['wild'], st['balls'] = {'id': 19, 'balls': 3}, 2
    assert [throw(st, t, never) for _ in range(5)] == ['missed'] * 4 + ['fled'] and st['balls'] == 0
    # 이미 가방에 있는 종이 나오면 볼로 바뀐다: 흔함 1 · 스타팅급 3 · 전설 5
    assert (dupe_balls(10), dupe_balls(1), dupe_balls(144), dupe_balls(151)) == (1, 3, 5, 5)
    dup = new_state()
    dup['box'], dup['caught'] = [{'id': 25, 'xp': 0}], [25]
    # 가방 속 피카츄는 앞쪽에 남되 1/10 — 새 종 WINDOW 마리는 그대로 1
    # 이전 세대 진화형(에브이 196 · 블래키 197)은 1/10 — 다른 것이 다 잡히고 그것만 남으면 보통 확률로(막히지 않게)
    ev = unlock(new_state(), 2)
    g2 = [n for n in DEX if gen(n) == 2]
    ev['caught'] = [n for n in DEX if gen(n) == 1]
    order = [n for n in sorted((n for n in g2 if wild_ok(n)), key=order_key)]
    later = [n for n in order[order.index(197) + 1:] if not evo_wild(n) and not DEX[n][5]][:2]  # 순서상 둘 뒤에 오는 일반 종
    ev['caught'] += [n for n in g2 if n not in (196, 197, *later)]
    o = dict(wild_odds(ev))
    assert evo_wild(196) and evo_wild(169) and not evo_wild(152) and not evo_wild(153), o
    assert later and o.get(196) == EVO_WILD_WEIGHT and o.get(197) == EVO_WILD_WEIGHT and all(o.get(n) == 1 for n in later), o
    ev['caught'] += later
    assert dict(wild_odds(ev)) == {196: 1, 197: 1}
    ev['box'] = [{'id': n, 'xp': 0} for n in wild_pool(ev)]  # 후보가 다 가방에 있어도 앞 WINDOW 마리가 아니라 후보 전부에서
    ev['caught'] = [n for n in ev['caught'] if n not in (152, 155, 158)]  # 스타팅 셋을 다시 후보로 — 다섯 마리(> WINDOW)
    ev['box'] += [{'id': n, 'xp': 0} for n in (152, 155, 158)]
    assert len(wild_pool(ev)) > WINDOW and dict(wild_odds(ev)) == {n: BOXED_WEIGHT for n in wild_pool(ev)}, wild_odds(ev)  # 다 가방에 — 서로 같은 몫
    sp_ = unlock(new_state(), 2)  # 2세대 야생을 다 잡아 가방에 있고 스타팅 최종 진화형만 비었을 때 — 스타팅 셋만 돌지 않고 2세대 전체에서 고르게
    sp_['caught'] += [n for n in DEX if gen(n) == 2 and n not in (154, 157, 160)]
    sp_['box'] = [{'id': n} for n in sp_['caught']]
    od_ = dict(base_odds(sp_))  # 잡기 연구가 남은 전설을 더하기 전
    assert len(wild_pool(sp_)) == 3 and len(od_) > 50 and set(od_.values()) == {BOXED_WEIGHT} and all(gen(n) == 2 and not is_legend(n) for n in od_), len(od_)
    sp_['caught'].remove(196)  # 아직 못 잡은 종이 남아 있으면 그쪽이 먼저
    assert set(wild_odds(sp_)) == {(n, BOXED_WEIGHT) for n in wild_pool(sp_)}
    assert dex_hint(ev, 196) == L('진화 — ???에서 · 야생은 드묾', 'evolve from ??? · rare in the wild')
    odds = dict(wild_odds(dup))
    assert odds[25] == BOXED_WEIGHT and sorted(odds.values()).count(1) == WINDOW, odds
    dup['box'] = []
    assert dict(wild_odds(dup)).get(25) == 1  # 진화시켜 가방에서 빠지면 다시 보통 확률
    dup['box'] = [{'id': 25, 'xp': 0}]
    pick = type('R', (), {'choices': lambda s, xs, weights: [25], 'random': lambda s: 0.5})()
    assert explore(dup, ENCOUNTER_EVERY, pick) == (25, 0) and dup['wild']['id'] == 25  # 같은 종도 만나서 잡는다
    assert throw(dup, ENCOUNTER_EVERY, type('R', (), {'random': lambda s: 0.0})()) == 'caught' and [m['id'] for m in dup['box']] == [25, 25]
    assert dup['box'][1]['iv'] == [0] * 6 and len(dup['box'][0].get('iv', [])) == 0  # 개체값은 잡을 때(가짜 난수 0 → 0)
    # 개체값: 0~15, 바닥값, 불러올 때 옛 포켓몬에 고정된 값
    assert all(0 <= v <= 15 for _ in range(200) for v in roll_iv()) and min(min(roll_iv(floor=IV_FLOOR)) for _ in range(200)) >= IV_FLOOR
    lr = tempfile.mkdtemp()
    save({**new_state(), 'box': [{'id': 25, 'xp': 0}, {'id': 150, 'xp': 0}, {'id': 19, 'xp': 0, 'iv': [15, 3, 7], 'alpha': True}]}, lr)
    assert load(lr)['box'][0]['iv'] == load(lr)['box'][0]['iv'] and len(load(lr)['box'][0]['iv']) == 6
    # 2026-11-06 옛 [공, 방, 체] → [HP, 공, 방] + 새 특공·특방·스피드(우두머리 바닥값, 불러올 때마다 같은 값)
    m6 = load(lr)['box'][2]['iv']
    assert m6[:3] == [7, 15, 3] and min(m6[3:]) >= ALPHA_IV and m6 == load(lr)['box'][2]['iv']
    assert min(load(lr)['box'][1]['iv']) >= IV_FLOOR  # 옛 전설도 바닥값부터
    if FORMS:  # 긴 이름도 개체값(%)은 늘 보인다 — 이름 끝을 줄인다
        bt = bag_text({'id': 10251, 'xp': 0, 'iv': [14, 15, 13, 14, 14, 14]}, 40)
        assert bt.endswith('93%') and '…' in bt and sum(map(memo.cw, bt)) <= 40
    # 야생 배틀·친밀도(2026-12-14 사용자) — 가짜 배틀 자료로 승패를 정한다(동료 6 은 아주 세고 19 는 아주 약하다)
    fd = {'stats': {6: [250] * 6, 19: [5] * 6, 25: [5] * 6, 150: [250] * 6}, 'types': {6: [10], 19: [1], 25: [13], 150: [14]}, 'eff': {}, 'tnames': {}}
    saved_bd = BATTLE_DATA[:]
    BATTLE_DATA[:] = [fd]
    fw = {**new_state(), 'box': [{'id': 6, 'iv': [15] * 6}, {'id': 19, 'iv': [0] * 6}], 'partner': 0, 'wild': {'id': 19, 'balls': 3}, 'seen': [19]}
    c0 = catch_chance(fw, 'ball')
    wf = wild_fight(fw, random.Random(1))
    assert wf[:2] == (True, FRIEND_WIN) and fw['wild'] and fw['box'][0]['friend'] == FRIEND_WIN
    assert {e[:3] for e in wf[2] if e[0] == 'send'} == {('send', 'me', 6), ('send', 'foe', 19)}  # 배틀 화면이 한 줄씩 보여 줄 기록
    assert catch_chance(fw, 'ball') == c0 == min(1.0, catch_rate(19)) and throw(fw, 0, type('R', (), {'random': lambda s: 0.0})()) == 'caught'
    # 야생 레벨 하한(2026-12-14 사용자): 일반 종은 36 + 2×(열린 세대 − 1)까지, 올린 몫은 동료 레벨까지 · 전설 그대로 · 종족값 570 이상 −10
    wl = {'stats': {19: [5] * 6, 10: [100] * 6, 150: [5] * 6, 2: [5] * 6}}
    g1 = new_state()
    assert [wild_level(g1, 19, wl, 85), wild_level(g1, 19, wl, 15), wild_level(g1, 150, wl, 85), wild_level(g1, 10, wl, 85)] == [36, 15, 39, 26]
    assert wild_level(g1, 2, wl, 20) == box_level({'id': 2}) == 27 and wild_level(unlock(new_state(), 3), 19, wl, 85) == 40  # 진화형은 원래 레벨이 높으면 그대로 · 3세대 40
    fl = {**new_state(), 'box': [{'id': 19, 'iv': [0] * 6}], 'partner': 0, 'wild': {'id': 150, 'balls': 3}, 'seen': [150]}  # 지면 도망 — 본 것은 남는다
    assert wild_fight(fl, random.Random(1))[:2] == (False, FRIEND_LOSE) and fl['wild'] is None and throw(fl, 0) is None and 150 in fl['seen'] and fl['box'][0]['friend'] == 1
    # 야생 배틀 결과 — 62칸 패널 메인 💬 줄(tw 47칸)에 ♥+N 까지 한 줄 · 긴 이름 쌍(12자 닉네임 + ✨지방 폼)은 이름이 잘린다 · 보통 이름은 그대로
    for won in (True, False):
        wr = wild_result('가나다라마바사아자차카타', '✨알로라 나인테일', won, FRIEND_WIN, 62)
        assert memo_w('💬 ' + wr) <= 62 - SIDE_W - 1 and wr.startswith(f'♥+{FRIEND_WIN} '), wr
    wr = wild_result('피카츄', '✨이상해씨', False, FRIEND_LOSE, 62)
    assert memo_w('💬 ' + wr) <= 62 - SIDE_W - 1 and '피카츄' in wr and '✨이상해씨' in wr, wr
    dz = {**new_state(), 'box': [{'id': 6, 'iv': [15] * 6}], 'partner': 0, 'wild': {'id': 19, 'balls': 3, 'disguise': 25}, 'seen': [25]}
    assert all(19 not in e[2:4] for e in wild_fight(dz, random.Random(1))[2] if e[0] in ('send', 'faint', 'hit'))  # 변신한 야생은 배틀 화면에서도 변신한 모습
    nx = {**new_state(), 'wild': {'id': 19, 'balls': 3}}  # 동료 없음 · 레이드 보스 · 자료에 없는 종 → 배틀 없이 예전처럼
    assert wild_fight(nx) is None and throw(nx, 0, type('R', (), {'random': lambda s: 0.0})()) == 'caught'
    rd = {**fw, 'box': [{'id': 6}], 'partner': 0, 'wild': {'id': 150, 'balls': 3, 'raid': True}}
    assert wild_fight(rd) is None and rd['wild'] and 'friend' not in rd['box'][0]
    BATTLE_DATA[:] = []
    real_load, _battle.load = _battle.load, lambda: None  # 배틀 자료를 아직 안 받았다
    nd = {**new_state(), 'box': [{'id': 19}], 'partner': 0, 'wild': {'id': 25, 'balls': 3}}
    assert wild_fight(nd) is None and nd['wild'] and throw(nd, 0, type('R', (), {'random': lambda s: 0.0})()) == 'caught'
    _battle.load = real_load
    BATTLE_DATA[:] = saved_bd
    # 친밀도 단계 10·25·45·70·100 — 5단계면 단짝 리본 한 번(소식), 동료를 바꿔도 점수는 그 포켓몬에
    assert [friend_lv({'friend': k}) for k in (0, 9, 10, 24, 25, 45, 69, 70, 99, 100, 500)] == [0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5] and hearts({'friend': 45}) == '♥♥♥··'
    fr = {**new_state(), 'box': [{'id': 6, 'friend': 98}, {'id': 19}], 'partner': 0}
    assert befriend(fr, 1) == 1 and 'partner' not in fr['box'][0].get('ribbons', []) and befriend(fr, 1) and fr['box'][0]['ribbons'] == ['partner']
    assert [x['kind'] for x in fr['news']] == ['ribbon'] and befriend(fr, 5) and fr['box'][0]['ribbons'] == ['partner'] and len(fr['news']) == 1
    fr['partner'] = 1
    assert befriend(fr, FRIEND_HATCH) and fr['box'][1]['friend'] == 2 and fr['box'][0]['friend'] == 105 and befriend({**new_state()}, 3) == 0
    assert memo_w(hearts({})) == len(FRIEND_LV)  # 하트는 cw 1칸씩 — 이름 줄 폭 계산과 같게
    # 동료 둘째 줄은 친밀도(다음 단계까지), 물약 병은 [가방] 버튼에 비율로(2026-12-14 사용자)
    assert with_hearts('가' * 26, {'friend': 12}, 60) == '가' * 26 + ' ♥····' and with_hearts('가' * 28, {'friend': 12}, 60) == '가' * 28
    assert friend_text({'friend': 12}).endswith('♥···· ' + L('다음', 'next') + ' 12/25') and friend_text({'friend': 100}).endswith(L('단짝', 'best friends'))
    pb = {**new_state(), 'potion': POTION_MAX // 4, 'potion_base': 0}
    assert '🧪25%\n' in bag_label(pb, 0) and str(POTION_MAX // 4 // STAGE_XP[0]) in bag_label(pb, 0).split('\n')[1] and L('🧪가득', '🧪full') in bag_label({**pb, 'potion': POTION_MAX}, 0)
    class DittoRng:  # 메타몽을 뽑고, 피카츄로 변신, 이로치·우두머리는 아님

        def random(self): return 0.5
        def choices(self, seq, weights=None): return [DITTO]
        def choice(self, seq): return 25
    dt = new_state()
    assert explore(dt, ENCOUNTER_EVERY, DittoRng()) == (25, 0) and dt['wild']['id'] == DITTO and shown(dt['wild']) == 25
    assert 25 in dt['seen'] and DITTO not in dt['seen'] and 25 in disguises(dt) and DITTO not in disguises(dt)
    assert throw(dt, ENCOUNTER_EVERY, type('R', (), {'random': lambda s: 0.0})()) == 'caught'
    assert dt['box'][-1]['id'] == DITTO and DITTO in dt['caught'] and DITTO in dt['seen'] and 25 not in dt['caught']
    lf = {**new_state(), 'wild': {'id': 150, 'balls': 3}, 'balls': 10, 'hyper': 1}  # 전설: 하이퍼볼이 떨어지면 몬스터볼이 남아도 도망
    assert throw(lf, 0, type('R', (), {'random': lambda s: 0.99})(), 'hyper') == 'fled' and lf['wild'] is None
    if FORMS:  # 리전폼을 잡아도 원래 종 연구에
        rf = {**new_state(), 'wild': {'id': 19, 'form': 10091, 'balls': 3}}
        assert throw(rf, 0, type('R', (), {'random': lambda s: 0.0})()) == 'caught' and rf['research']['19']['c'] == 1
    class ZoroRng:  # 조로아크를 뽑는다
        def random(self): return 0.5
        def choices(self, seq, weights=None): return [571]
        def choice(self, seq): return seq[0]
    zr = {**new_state(), 'box': [{'id': 1, 'xp': 0, 'iv': [1] * 6}, {'id': 25, 'xp': 0, 'iv': [1] * 6}], 'partner': 0, 'team': [0, 1]}
    unlock(zr, 5)  # 5세대 열림
    assert explore(zr, ENCOUNTER_EVERY, ZoroRng()) == (25, 0) and zr['wild']['id'] == 571 and 571 not in zr['seen']  # 팀 마지막(피카츄)의 환영
    assert throw(zr, ENCOUNTER_EVERY, type('R', (), {'random': lambda s: 0.0})()) == 'caught' and zr['box'][-1]['id'] == 571 and 571 in zr['seen']
    zn = {**new_state(), 'league': zr['league']}
    assert explore(zn, ENCOUNTER_EVERY, ZoroRng()) == (571, 0) and 'disguise' not in zn['wild']  # 팀·동료가 없으면 환영 없이
    # 배틀 타워: 챔피언 뒤 열림 · 팀 앞 3마리 · 시작할 때만 탐색 2번 · 7연승마다 상 · 지면 끝(최고 기록은 남는다)
    tw_ = unlock(new_state(), 2)
    assert (0, 'T') in gym_rows(tw_)[:2] and not any(r[1] == 'T' for r in gym_rows(new_state()))
    o0, o6, o48 = tower_opp(tw_, 0), tower_opp(tw_, 6), tower_opp(tw_, 48)
    assert len(o0) == TOWER_SIZE and o0 == tower_opp(tw_, 0) and o0[0][1] == TOWER_LV0 and o0[0][2] == (6,) * 6
    assert o6[0][1] == TOWER_LV0 + 3 and o48[0][1] == TOWER_LV0 + 6 * TOWER_LV_STEP + 3 and o48[0][2] == (12,) * 6 and DEX[o48[-1][0]][5] == 1
    assert all(n not in CHILDREN and gen(n) <= opened_gen(tw_) for n, *_ in o0)
    class Stats(dict):  # 타워 상대는 아무 종이나 — 없는 종은 약하게
        def __init__(self, base, weak): super().__init__(base); self.weak = weak
        def __missing__(self, k): return self.weak
    tw_['box'] = [{'id': 6, 'xp': 0, 'bxp': 2000, 'iv': [15] * 6} for _ in range(4)]
    tw_['team'] = [0, 1, 2, 3]
    gdt = {'stats': Stats({6: [250] * 6}, [5] * 6), 'types': Stats({6: [10]}, [1]), 'eff': {}, 'tnames': {}}
    used0 = tw_['used']
    tw_['daily'] = {**daily(tw_), 'done': True}  # 오늘 일일 과제가 '체육관 이기기'면 슈퍼볼을 받아 날짜에 따라 실패했다(2026-12-15)
    for k in range(7):
        won, _, _ = fight(tw_, 40 * ENCOUNTER_EVERY, gdt, 0, 'T', random.Random(k))
        assert won
    assert tw_['used'] == used0 + TOWER_COST and tower_state(tw_)['streak'] == 7 and tw_['super'] == 0  # 7연승 상 — 볼 대신 알 하나 + 은색 병뚜껑 2(2026-12-07)
    assert sum(tw_['egg_bag'].values()) == 1 and tw_['items'].get('cap') == 2
    assert 'tower7' in check_badges(tw_)
    gdt['stats'], gdt['types'] = Stats({6: [5] * 6}, [250] * 6), Stats({6: [1]}, [10])  # 이제 상대가 훨씬 세다
    assert not fight(tw_, 40 * ENCOUNTER_EVERY, gdt, 0, 'T', random.Random(9))[0]
    assert tower_state(tw_)['run'] is False and tower_state(tw_)['streak'] == 0 and tower_state(tw_)['best'] == 7
    tw_next = tower_opp(tw_)  # 준비 화면에 보이는 다음 도전의 첫 상대 = 실제로 싸우는 상대
    _, tev, _ = fight(json.loads(json.dumps(tw_)), 40 * ENCOUNTER_EVERY, gdt, 0, 'T', random.Random(11))
    assert [e[2] for e in tev if e[0] == 'send' and e[1] == 'foe'][0] == tw_next[0][0]
    used1 = tw_['used']
    fight(tw_, 40 * ENCOUNTER_EVERY, gdt, 0, 'T', random.Random(10))
    assert tw_['used'] == used1 + TOWER_COST  # 다시 시작하면 또 탐색 2번
    # 병뚜껑 특훈(여섯 칸): 은색은 고른 하나 +1, 금색은 고른 하나를 15로 — 이미 15인 칸은 안 나온다
    cp = {**new_state(), 'box': [{'id': 19, 'xp': 0, 'iv': [15, 3, 14, 15, 15, 15]}], 'items': {'cap': 2, 'gcap': 1}}
    assert [f for f, *_ in change_options(cp, 0)] == [('iv', 1), ('iv', 2), ('ivmax', 1), ('ivmax', 2)]
    assert change(cp, 0, 1) == ('iv', 2) and cp['box'][0]['iv'] == [15, 3, 15, 15, 15, 15] and cp['items']['cap'] == 1
    # 여러 개 한꺼번에 — 15까지 남은 칸과 가진 개수 중 작은 쪽까지만(2026-11-10 사용자)
    cq = {**new_state(), 'box': [{'id': 19, 'xp': 0, 'iv': [10, 3, 14, 15, 15, 15]}], 'items': {'cap': 7}}
    k_atk = next(k for k, o in enumerate(change_options(cq, 0)) if o[0] == ('iv', 1))
    assert cap_max(cq, 0, ('iv', 1)) == 7 and cap_max(cq, 0, ('iv', 0)) == 5 and cap_max(cq, 0, ('iv', 2)) == 1
    assert change(cq, 0, k_atk, 4) == ('iv', 1) and cq['box'][0]['iv'][1] == 7 and cq['items']['cap'] == 3
    assert change(cq, 0, next(k for k, o in enumerate(change_options(cq, 0)) if o[0] == ('iv', 0)), 99) == ('iv', 0)
    assert cq['box'][0]['iv'][0] == 13 and cq['items']['cap'] == 0  # 99개라 해도 가진 3개까지
    assert [f for f, *_ in change_options(cp, 0)] == [('iv', 1), ('ivmax', 1)] and opt_name(('iv', 1)) == L('공격 +1', 'Attack +1')
    assert change(cp, 0, 0) == ('iv', 1) and cp['box'][0]['iv'] == [15, 4, 15, 15, 15, 15]
    assert change(cp, 0, 0) == ('ivmax', 1) and cp['box'][0]['iv'] == [15] * 6 and change_options(cp, 0) == []
    eg2 = {**new_state(), 'eggs': [{'id': 1, 'base': 0, 'need': 125_000}, {'id': 4, 'base': 50_000, 'need': 75_000}]}
    assert [(round(f, 2), km) for _, f, km, _ in egg_lines(eg2, 100_000)] == [(0.8, 7), (0.67, 5)] and len(egg_lines(eg2, 0)) == 2  # 알마다 따로, 빠른 순
    assert [egg_km({'need': k * EGG_STEP}) for k in (10, 15, 20, 25, 40, 120)] == [2, 5, 5, 7, 10, 12]
    ek = {**new_state(), 'eggs': [{'id': 798, 'base': 0, 'need': 250_000}, {'id': 123, 'base': 0, 'need': 125_000}]}  # 옛 알(km 없음)도 부화한다
    weekly(ek)['done'] = True  # 이번 주 과제가 마침 '알 부화'면 그 보상까지 섞여 날짜 따라 깨졌다(2026-11-09)
    assert len(hatch(ek, 300_000, type('R', (), {'random': lambda s: 0.99})())) == 2 and (ek['balls'], ek['super'], ek['hyper']) == (0, 0, 0)  # 덤 볼 없음
    assert ek['news'][0]['arg'] == '798' and ek['news'][-1]['arg'] == '123'
    ek['news'][-1]['arg'] = '123|balls:1,super:1'  # 2026-12-07 전 소식(덤 볼)도 읽는다
    said = speech(ek, 300_000, now=ek['news'][-1]['at'] + 1, folder=tempfile.mkdtemp())
    assert name(123) in said[0] and L('볼', 'Ball') not in said[0]
    assert all(len(_pokedata.egg_px(km)) == 16 for km in _pokedata.EGG_KM) and set(_pokedata.EGG_KM) == {2, 5, 7, 10, 12}
    # 팀 칸: 빈칸이면 채우고, 이미 팀이면 자리 맞바꾸기, None 이면 비우기 · 후보는 이름으로 찾는다
    ts = {**new_state(), 'box': [{'id': n, 'xp': 0, 'iv': [5] * 6} for n in (1, 4, 7, 25)], 'team': [0, 1]}
    set_slot(ts, 2, 3)
    assert ts['team'] == [0, 1, 3]
    set_slot(ts, 0, 3)
    assert ts['team'] == [3, 1, 0]  # 이미 팀에 있던 피카츄는 자리만 맞바꾼다
    set_slot(ts, 1, None)
    assert ts['team'] == [3, 0] and pick_list(ts, L('피카', 'Pika')) == [3] and len(pick_list(ts)) == 4
    assert slot_rows(ts, 0)[-1] is None and slot_rows(ts, 0, L('피카', 'Pika')) == [3] and None not in slot_rows(ts, 5)  # 비우기는 맨 끝, 찾는 중·빈칸엔 없다
    nb = [(8, 1, 10, ('slot', 0), ''), (8, 16, 25, ('slot', 1), ''), (13, 1, 10, ('slot', 3), ''), (3, 48, 61, 'explore', ''), (6, 48, 61, 'dex', '')]
    assert move_geo(nb, ('slot', 1), curses.KEY_RIGHT) == 'dex' and move_geo(nb, 'dex', curses.KEY_LEFT) == ('slot', 1)  # 팀 ↔ 버튼 열
    nr = nb + [(20, 48, 61, 'gyms', ''), (23, 52, 60, 'close', '')]  # 버튼 열은 닫기를 건너뛰고 한 바퀴
    assert move_geo(nr, 'explore', curses.KEY_UP) == 'gyms' and move_geo(nr, 'gyms', curses.KEY_DOWN) == 'explore' and move_geo(nr, 'gyms', curses.KEY_UP) == 'dex'
    assert move_geo(nb, 'explore', curses.KEY_UP) == 'explore'
    assert move_geo(nb, 'dex', curses.KEY_UP) == 'explore' and move_geo(nb, ('slot', 0), curses.KEY_DOWN) == ('slot', 3)  # ↑↓ 는 같은 열
    assert fit('팔데아 켄타로스', 8) == '팔데아…' and fit('피카츄', 8) == '피카츄'
    # 만남 화면 볼 고르기: 처음은 던질 수 있는 가장 싼 볼, 마스터볼은 저절로 안 고른다 · 전설은 하이퍼볼부터 · 레이드는 레이드볼
    bc = {**new_state(), 'wild': {'id': 16, 'balls': 0}, 'balls': 0, 'super': 0, 'hyper': 0, 'master': 1}
    assert default_ball(bc) is None and default_ball(bc, 'master') == 'master'  # 마스터볼뿐이면 직접 골라야
    bc['super'] = 2
    assert default_ball(bc) == 'super' and default_ball(bc, 'ball') == 'super'
    bc['wild'] = {'id': 150, 'balls': 3}
    assert [c for _, _, c in ball_choices(bc)] == [False, False, False, True] and default_ball(bc) is None
    bc['wild'] = {'id': 150, 'balls': 3, 'raid': True}
    assert ball_choices(bc) == [('ball', 3, True)] and default_ball(bc) == 'ball'
    import ast  # main() 안에서 모듈 함수 이름을 변수로 쓰면 main 전체에서 그 함수가 가려져 누르는 순간 꺼졌다(explore · made, 2026-11-05)
    tree = ast.parse(open(__file__, encoding='utf-8').read())
    funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    mainf = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
    bound = {x.id for node in ast.walk(mainf) if isinstance(node, (ast.Assign, ast.For, ast.AugAssign))
             for t in (node.targets if isinstance(node, ast.Assign) else [node.target]) for x in ast.walk(t) if isinstance(x, ast.Name)}
    assert not bound & funcs, bound & funcs
    cc = {**new_state(), 'wild': {'id': 19, 'balls': 3}}  # 화면에 보이는 포획 확률 = 던질 때 쓰는 확률
    assert catch_chance(cc, 'super') == min(1.0, catch_rate(19) * 1.5) and catch_chance(cc, 'master') == 1.0
    cc['wild'] = {'id': 150, 'balls': 3}
    assert catch_chance(cc, 'ball') == 0 and catch_chance(cc, 'hyper') == 0.4
    cc['wild'] = {'id': 19, 'balls': 3, 'alpha': True}
    assert catch_chance(cc, 'ball') == catch_rate(19) * 0.5
    # 가방 = 아이템: 물약 병(늘)과 가진 것만 한 줄씩 · 아이템마다 쓸 수 있는 포켓몬 · 사탕은 아무 포켓몬에게(물약 병은 그대로)
    bg = {**new_state(), 'box': [{'id': 25, 'xp': 0, 'iv': [1] * 6}, {'id': 10, 'xp': 0, 'iv': [15, 2, 3, 15, 15, 15]}, {'id': 646, 'xp': 0, 'iv': [5] * 6},
                                 {'id': 644, 'xp': 0, 'iv': [1] * 6}], 'partner': 0, 'candy': 1, 'items': {'cap': 1, 'soup': 0, 'stone:10022': 1}, 'potion_base': 77}
    assert [k for k, _ in bag_items(bg)] == ['potion', 'candy', 'cap', 'stone:10022']  # 합체 도구도 모습마다 개수로(2026-11-12)
    assert {i for i, *_ in item_targets(bg, 'candy')} == {0, 1} == {i for i, *_ in item_targets(bg, 'potion')}  # 진화할 수 있는 피카츄·캐터피 — 큐레무·제크로무는 아니다
    assert [(i, len(ks)) for i, ks, ok, _ in item_targets(bg, 'cap') if i == 1] == [(1, 2)]  # 캐터피는 공·방 두 칸 — 바꾸기 화면에서 고른다
    assert [i for i, *_ in item_targets(bg, 'candy', name(10)[:2])] == [1] and item_targets(bg, 'cap', '없는이름') == []  # 이름 찾기
    nw = {**new_state(), 'caught': [25, 26, 10, 4], 'box': [{'id': 25, 'xp': 0, 'bxp': 5000}, {'id': 10, 'xp': 0}, {'id': 4, 'xp': 0}]}
    assert [i for i, *_ in item_targets(nw, 'potion')] == [2, 1, 0]  # 진화형을 못 잡은 파이리·캐터피가 도감 순으로 먼저, 라이츄를 잡은 피카츄는 레벨이 높아도 뒤(2026-12-14 사용자)
    assert [i for i, *_ in item_targets(bg, 'potion', g=1)] == [i for i, *_ in item_targets(bg, 'potion') if gen(bg['box'][i]['id']) == 1]  # 세대 쪽
    iv2 = {**bg, 'box': bg['box'] + [{'id': 10, 'xp': 0, 'iv': [15] * 6}, {'id': 10, 'xp': 0, 'iv': [0] * 6}]}
    assert [sum(iv_of(iv2['box'][i])) for i, *_ in item_targets(iv2, 'potion', name(10)[:2], g=2)][:3:2] == [90, 0]  # 찾으면 세대 무시·개체값 높은 것부터
    assert [i for i, *_ in item_targets(bg, 'stone:10022')] == [2]
    assert use_candy(bg, 999, i=1) == 11 and bg['box'][1]['id'] == 11 and bg['candy'] == 0 and (bg['potion'], bg['potion_base']) == (0, 77)
    assert iv_text({'iv': [15] * 6}).endswith('(100%) ★') and iv_text({'iv': [0] * 6}).endswith('(0%)')
    # 박사에게: 동료·팀·이로치는 남고, 번호가 당겨져도 동료·팀이 같은 포켓몬을 가리킨다, 볼은 dupe_balls 만큼
    ps = new_state()
    ps['box'] = [{'id': 10, 'xp': 0, 'iv': [1] * 6}, {'id': 10, 'xp': 0, 'iv': [9] * 6}, {'id': 10, 'xp': 0, 'iv': [5] * 6, 'shiny': True},
                 {'id': 25, 'xp': 0, 'iv': [2] * 6, 'bxp': 900}, {'id': 25, 'xp': 0, 'iv': [15] * 6}, {'id': 25, 'xp': 0, 'iv': [3] * 6},
                 {'id': 1, 'xp': 0, 'iv': [0] * 6}]
    ps['partner'], ps['team'] = 6, [5]
    assert sorted(tidy_targets(ps)) == [0]  # 캐터피 하나 · 피카츄: 최고 개체·경험치는 남고 남은 하나는 팀
    assert send_away(ps, [6, 5, 2]) == (0, 0)  # 동료·팀·이로치는 못 보낸다
    for dup in (False, True):  # 화면에 적힌 수 = 실제로 줄어드는 수 — 종으로 묶어도 다른 포켓몬이 가지 않게(2026-12-22)
        tc = json.loads(json.dumps(ps))
        go = [i for _, _, ids in trade_rows(tc, dup) for i in ids]
        stay = [m for i, m in enumerate(tc['box']) if i not in go]
        assert sorted(go) == (sorted(tidy_targets(ps)) if dup else [i for i in range(len(ps['box'])) if not unsendable(ps, i)])
        assert send_away(tc, go)[0] == len(go) and tc['box'] == stay
    sk = json.loads(json.dumps(ps)); sk['box'] += [{'id': 10, 'iv': [k] * 6} for k in (1, 2, 9)]
    held = {tidy_key(sk, len(sk['box']) - 2)}
    send_away(sk, [i for i in tidy_targets(sk) if tidy_key(sk, i) not in held])
    assert tidy_targets(sk) and all(tidy_key(sk, i) in skip_after(sk, held) for i in tidy_targets(sk))  # 보낸 뒤에도 뺀 것은 뺀 채
    assert grid_step(1, 8, 3, curses.KEY_UP) is None and grid_step(1, 8, 3, curses.KEY_DOWN) == 4 and grid_step(5, 8, 3, curses.KEY_DOWN) == 7
    assert grid_step(7, 8, 3, curses.KEY_DOWN) == 7 and grid_step(0, 8, 3, curses.KEY_LEFT) == 0 and grid_step(4, 8, 3, curses.KEY_UP, 3) == 1
    assert send_away(ps, [0, 3]) == (2, dupe_balls(10) + dupe_balls(25)) and ps['balls'] == dupe_balls(10) + dupe_balls(25)
    assert [m['id'] for m in ps['box']] == [10, 10, 25, 25, 1] and ps['box'][ps['partner']]['id'] == 1
    assert ps['team'] == [3] and ps['box'][3]['iv'] == [3] * 6 and ps['sent'] == 2
    # 가방 정렬·세대: 도감번호(기본) · 레벨 높은 순 · 개체값 높은 순 · 이름(한글 ㄱㄴㄷ) — 같으면 도감번호
    bo = new_state()
    bo['box'] = [{'id': 152, 'xp': 0, 'iv': [1] * 6}, {'id': 25, 'xp': 0, 'iv': [15] * 6}, {'id': 3, 'xp': 0, 'iv': [5] * 6, 'bxp': 500},
                 {'id': 1, 'xp': 0, 'iv': [9] * 6}]
    ids = lambda srt, g=None: [bo['box'][i]['id'] for i in bag_order(bo, g, srt)]  # noqa: E731
    assert ids(0) == [1, 3, 25, 152] and ids(1)[0] == 3 and ids(2) == [25, 1, 3, 152] and ids(0, 2) == [152]
    if L('ko', 'en') == 'ko':
        assert ids(3) == [3, 1, 152, 25]  # 이상해꽃 · 이상해씨 · 치코리타 · 피카츄
    # 물약 병(2026-12-14 사용자): 토큰이 POTION_MAX 까지 차고(넘친 토큰은 안 쌓임), 진화에 쓰면 그 몫(이상해씨 → 이상해풀 15만, 다음은 40만)만 덜고 정산
    st['potion'], st['potion_base'], T = 0, t, t + 10**8
    assert potion(st, t + 149_999) == 149_999 and use_potion(st, t + 149_999, 0, rng) is None and st['box'][0]['id'] == 1  # 모자라면 그대로
    assert potion(st, T) == POTION_MAX and potion_full(st, T) and not potion_full(st, T + 1) and st['news'][-1]['kind'] == 'potion'  # 가득 차면 한 번 알린다
    assert use_potion(st, T, 0, rng) == 2 and 2 in st['caught'] and 'partner' not in st['box'][0].get('ribbons', [])  # 단짝 리본은 물약 진화가 아니라 친밀도 5단계(2026-12-14 사용자)
    assert (st['potion'], st['potion_base'], potion(st, T + 7)) == (POTION_MAX - 150_000, T, POTION_MAX - 149_993) and 'potion_full' not in st  # 다시 차면 또 알린다
    # 이상해풀이 가방에 있어도 이상해씨는 진화한다(같은 모습 둘 — 중복 포획부터) · 동료가 아닌 포켓몬에 써도 동료는 그대로, 리본도 없다
    bar_st = new_state()
    bar_st['box'], bar_st['caught'], bar_st['partner'] = [{'id': 1}, {'id': 2}], [1, 2], 1
    assert use_potion(bar_st, 10**9, 0) == 2 and bar_st['partner'] == 1 and bar_st['box'] == [{'id': 2}, {'id': 2}] and potion(bar_st, 10**9) == POTION_MAX - 150_000
    # 이브이: 샤미드가 가방에 있으면 남은 둘 중에서만
    bar_st['box'] = [{'id': 133, 'xp': 10**9}, {'id': 134, 'xp': 0}]
    bar_st['partner'] = 0
    assert sorted(evolutions(bar_st, 133)) == [135, 136]
    bar_st['box'] += [{'id': 135, 'xp': 0}, {'id': 136, 'xp': 0}]
    assert sorted(evolutions(bar_st, 133)) == [134, 135, 136]  # 다 있으면 아무 모습으로나
    ev3 = {**new_state(), 'caught': [133, 134, 135], 'box': [{'id': 133}, {'id': 134}]}  # 쥬피썬더는 도감에 있지만 가방엔 없다 — 도감에 없는 부스터 먼저
    assert evolutions(ev3, 133) == [136] and new_evos(ev3, 133, 1, set(ev3['caught'])) == [136]
    assert need_xp(2) == 400_000 and need_xp(3) is None and need_xp(108) is not None and need_xp(83) is None  # 내루미 → 내룸벨트(4세대) · 파오리는 가라르 모습만 대파무사로
    # 나중 세대 베이비는 단계에 안 친다: 피카츄 1단계(15만), 라이츄 2단계, 에레키블(4세대)은 에레키드부터 3단계
    assert (depth(25), depth(26), depth(172), depth(466)) == (0, 1, 0, 2) and need_xp(25) == 150_000
    # 더 진화하지 않는 전설·환상은 3단계 최종형 레벨: 뮤츠 · 뮤 · 실버디(1단계 최종) · 가라르 프리져 — 진화하는 코스모그, 보통 켄타로스는 그대로
    assert [box_level({'id': n}) for n in (150, 151, 773, 10169, 789, 128)] == [_battle.level(2, 0)] * 4 + [_battle.level(0, 0)] * 2
    # 동료를 바꿔도 병은 그대로, 이브이는 1세대에선 1세대 진화형만
    st['box'].append({'id': 133})
    set_partner(st, T, 1)
    assert potion(st, T) == POTION_MAX - 150_000 and use_potion(st, T, 1, rng) in (134, 135, 136)
    # 잠긴 진화: 1세대에서 에레브(125)는 진화형(4세대 에레키블)이 잠겨 있다 — 물약 목록에 없고 써도 그대로
    st['box'].append({'id': 125})
    set_partner(st, T, 2)
    assert 2 not in [i for i, *_ in item_targets(st, 'potion')] and use_potion(st, T, 2) is None and st['box'][2]['id'] == 125
    # 1세대를 다 채우면 2세대가 열리고, 에레브는 아직(4세대) 잠김, 2세대 야생엔 2세대만
    st['caught'] = [n for n in DEX if gen(n) == 1]
    assert current_gen(st) == 2 and all(gen(n) == 2 for n in wild_pool(st))
    assert 172 in wild_pool(st)[:5]  # 피츄가 앞쪽
    assert not opened_evolutions(st, 125)
    st['caught'] = list(DEX)
    assert current_gen(st) is None and wild_pool(st) == [] and dex_text(st).startswith(L('도감 완성', 'Pokédex complete'))
    # 모든 세대가 끝까지 채워질 수 있나: 같은 세대 진화형은 그 세대에서 야생으로 나오는 조상이 있어야 한다
    for n in DEX:
        a = n
        while not wild_ok(a):
            a = DEX[a][3]
        assert gen(a) == gen(n), n
    # 저장·불러오기
    save(st, root)
    assert load(root)['caught'] == st['caught']
    assert summary(root)[0][0].startswith(L('동료 ', 'Partner ')) and L('물약', 'potion') in summary(root)[0][0]
    # 도감을 아직 안 받았으면 허브엔 안내 한 줄만(죽지 않는다)
    real, DEX = DEX, {}
    try:
        assert len(summary(root)) == 1 and '[ pokemon ]' in summary(root)[0][0]
    finally:
        DEX = real
    # 그림: 팔레트 4비트 + 투명색 PNG 를 직접 만들어 해독 → 여백을 잘라 낸다
    raw = b''.join(b'\x00' + bytes(r) for r in ([0x01, 0x10], [0x00, 0x22]))  # 4×2, 칸마다 팔레트 0/1/2
    chunk = lambda k, b: struct.pack('>I', len(b)) + k + b + struct.pack('>I', zlib.crc32(k + b))  # noqa: E731
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 4, 2, 4, 3, 0, 0, 0))
           + chunk(b'PLTE', bytes([0, 0, 0, 255, 0, 0, 0, 0, 255])) + chunk(b'tRNS', b'\x00')
           + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    px = _pokedata.decode_png(png)
    assert [[c[3] for c in r] for r in px] == [[0, 255, 255, 0], [0, 0, 255, 255]]
    assert px[0][1][:3] == (255, 0, 0) and px[1][3][:3] == (0, 0, 255)
    red, blue = (255, 0, 0), (0, 0, 255)
    assert _pokedata.shrink(px, 12, 16) == [[red, red, None], [None, blue, blue]]  # 왼쪽 빈 열을 잘라 냄
    assert (_pokedata.xterm256(*red), _pokedata.xterm256(*blue)) == (196, 21)
    assert _pokedata.crop([[(0, 0, 0, 0), (200, 10, 10, 255)]], 2) == [[_pokedata.SILHOUETTE + (255,)]]  # 실루엣
    assert (_pokedata.gray256(0, 0, 0), _pokedata.gray256(255, 255, 255), _pokedata.gray256(128, 128, 128)) == (16, 231, 244)
    assert _pokedata.shrink([[(0, 0, 0, 0)]], 12, 16) == []
    # Kitty 그래픽용: 여백을 잘라 PNG 로 다시 쓰면 그대로 읽힌다 · 회색은 밝기만
    cut = _pokedata.crop(px)
    assert len(cut) == 2 and len(cut[0]) == 3 and _pokedata.decode_png(_pokedata.encode_png(cut)) == cut
    # 인터레이스(Adam7) PNG · IEND 뒤 찌꺼기도 읽는다 — 이로치 메가리자몽 Y·거다이맥스 일부 그림이 그렇다(2026-12-09)
    im = [[(x * 40, y * 50, 7, 255 - x) for x in range(5)] for y in range(3)]
    il = b''.join(b'\x00' + bytes(v for c in im[y][x0::dx] for v in c)
                  for x0, y0, dx, dy in ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
                  for y in range(y0, 3, dy))
    png_i = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 5, 3, 8, 6, 0, 0, 1))
             + chunk(b'IDAT', zlib.compress(il)) + chunk(b'IEND', b'') + b'\x00\x00')
    assert _pokedata.decode_png(png_i) == im
    assert _pokedata.crop(px, gray=True)[0][1] == (76, 76, 76, 255)  # 빨강의 밝기 0.299 × 255
    # 이로치: 기본 피카츄가 가방에 있어도 이로치 피카츄를 잡고, 이로치가 있어도 또 만난다
    sh = new_state()
    sh['box'], sh['caught'] = [{'id': 25, 'xp': 0}], [25]
    lucky = type('R', (), {'choices': lambda s, xs, weights: [25], 'random': lambda s: 0.0})()
    # (난수 0 이면 우두머리도 함께 — 개체값은 우두머리 바닥 ALPHA_IV 부터)
    assert explore(sh, ENCOUNTER_EVERY, lucky) == (25, 0) and sh['wild'] == {'id': 25, 'balls': BALLS, 'shiny': True, 'alpha': True, 'tries': 0, 'mark': 'alpha'}
    assert throw(sh, 0, lucky) == 'caught' and sh['box'][-1] == {'id': 25, 'iv': [ALPHA_IV] * 6, 'shiny': True, 'alpha': True, 'mark': 'alpha'}
    assert sh['shiny'] == [25]
    assert explore(sh, 2 * ENCOUNTER_EVERY, lucky) == (25, 0) and sh['wild']
    sh['wild'] = None
    # 이로치 동료는 기본 라이츄가 가방에 있어도 진화하고, 진화해도 이로치
    sh['box'].append({'id': 26})
    set_partner(sh, 0, 1)
    assert use_potion(sh, 10**9, 1) == 26 and sh['box'][1]['shiny'] and 26 in sh['shiny']
    assert partner_id_of(sh) == 26 + _pokedata.SHINY
    # 볼: 전설은 하이퍼볼만(다른 볼은 쓰지 않음) · 슈퍼볼 1.5배 · 볼이 없으면 None
    lg = new_state()
    lg['wild'], lg['balls'], lg['super'] = {'id': 150, 'balls': 3}, 0, 1
    assert throw(lg, 0, never, 'super') == 'needhyper' and lg['super'] == 1 and lg['wild']['balls'] == 3
    assert throw(lg, 0, never, 'hyper') is None
    lg['hyper'] = 1
    assert throw(lg, 0, type('R', (), {'random': lambda s: 0.29})(), 'hyper') == 'caught' and lg['hyper'] == 0  # 0.2×2
    # 마스터볼: 전설도 난수와 상관없이 잡힌다
    lg['wild'], lg['master'] = {'id': 151, 'balls': 3}, 1
    assert throw(lg, 0, never, 'master') == 'caught' and lg['master'] == 0 and 151 in lg['caught']
    lg['wild'] = {'id': 144, 'balls': 3}
    assert throw(lg, 0, never, 'master') is None  # 마스터볼이 없다
    # 프레셔스볼(2026-12-15 사용자): 전설·환상 만남에만 3개 · 고정 확률 전설 10% · 환상 5% · 그 만남에서만 · 던진 볼 기록엔 안 센다
    def meet(n, **kw):
        s = {**new_state(), 'balls': 5, **kw}
        assert explore(s, ENCOUNTER_EVERY, type('R', (), {'choices': lambda _, xs, weights: [n], 'random': lambda _: 0.99})()) == (n, 0)
        return s
    pc, mc, nc = meet(150, hyper=2, master=1), meet(151), meet(19)
    assert pc['wild']['cherish'] == mc['wild']['cherish'] == 3 and 'cherish' not in nc['wild'] and 'cherish' not in new_state()
    assert (catch_chance(pc, 'cherish'), catch_chance(mc, 'cherish')) == (0.10, 0.05) and catch_chance(pc, 'hyper') == 0.4
    assert ball_choices(pc)[0] == ('cherish', 3, True) and default_ball(pc) == default_ball(pc, 'cherish') == 'cherish' and default_ball(mc) == 'cherish'
    assert 'cherish' not in [k for k, *_ in ball_choices(nc)] and default_ball(nc) == 'ball'
    assert throw(nc, 0, never, 'cherish') is None and nc['wild']['balls'] == 3 and nc['thrown'] == {}  # 일반 종엔 못 던진다
    nc['wild']['cherish'] = 3
    assert throw(nc, 0, never, 'cherish') is None and nc['wild']['cherish'] == 3
    r_ = {x: type('R', (), {'random': lambda s, x=x: x})() for x in (0.1, 0.0999, 0.05, 0.0499)}  # 확률 경계 바로 위·아래
    assert throw(pc, 0, r_[0.1], 'cherish') == 'missed' and pc['wild']['cherish'] == 2 and (pc['balls'], pc['hyper'], pc['master']) == (5, 2, 1)
    assert throw(pc, 0, r_[0.0999], 'cherish') == 'caught' and pc['thrown'] == {} and 'cherish' not in pc and pc['box'][-1]['id'] == 150
    assert throw(mc, 0, r_[0.05], 'cherish') == 'missed' and throw(mc, 0, r_[0.0499], 'cherish') == 'caught' and mc['thrown'] == {}
    pf = meet(150, hyper=1, master=1)  # 도망은 프레셔스볼·하이퍼볼·마스터볼이 다 떨어진 뒤
    assert [throw(pf, 0, never, 'cherish') for _ in range(3)] == ['missed'] * 3 and pf['wild']['cherish'] == 0 and pf['thrown'] == {}
    assert throw(pf, 0, never, 'cherish') is None and default_ball(pf) == 'hyper' and throw(pf, 0, never, 'hyper') == 'missed' and pf['wild']
    assert pf['thrown'] == {'hyper': 1} and default_ball(pf) is None and throw(pf, 0, never, 'master') == 'caught' and pf['thrown'] == {'hyper': 1, 'master': 1}
    pf = meet(151)
    assert [throw(pf, 0, never, 'cherish') for _ in range(3)] == ['missed', 'missed', 'fled'] and pf['wild'] is None and 'cherish' not in pf
    r95 = type('R', (), {'random': lambda s: 0.95})()  # 꼬렛 포획률 0.7: 몬스터볼은 빗나가고 슈퍼볼(1.05→1.0)은 잡힌다
    lg['wild'], lg['balls'], lg['super'] = {'id': 19, 'balls': 3}, 0, 1
    assert abs(catch_rate(19) - 0.7) < 1e-9 and throw(lg, 0, r95) == 'missed' and throw(lg, 0, r95, 'super') == 'caught'
    assert abs(catch_rate(143) - (0.35 + 0.35 * 25 / 255)) < 1e-9  # 잠만보 약 38%
    # 교환: 몬스터볼 5 → 슈퍼볼 · 슈퍼볼 10 → 하이퍼볼(훈장이 센다) · 하이퍼볼 5 → 마스터볼, 모자라면 그대로 — 마스터볼까지 몬스터볼 250개
    assert math.prod(c for _, _, c in TRADES[:3]) == 250
    ex = {**new_state(), 'thrown': dict(TRADE_UNLOCK.values())}  # 칸이 다 열린 저장
    ex['balls'], ex['super'], ex['hyper'] = 12, 9, 4
    assert exchange(ex, 0) and (ex['balls'], ex['super']) == (7, 10) and exchange(ex, 1) and (ex['super'], ex['hyper']) == (0, 5)
    assert ex['swaps'] == {'balls': 1, 'super': 1} and exchange(ex, 2) and (ex['hyper'], ex['master']) == (0, 1) and not exchange(ex, 2) and not exchange(ex, 1)
    # BP 상점: BP 2 → 슈퍼볼 · BP 20 → 하이퍼볼, BP 가 없던 저장 파일도 그대로 '모자람'
    assert not exchange(ex, 3) and not exchange(ex, 4)
    ex['bp'] = 21
    assert exchange(ex, 4) and (ex['bp'], ex['hyper']) == (1, 1) and not exchange(ex, 4) and not exchange(ex, 3)
    # 칸 잠금(2026-12-14 사용자): 이번 회차에 던진 몬스터볼 200 → 슈퍼볼 칸(BP 슈퍼볼도) · 슈퍼볼 100 → 하이퍼볼 칸(BP 하이퍼볼도) · 하이퍼볼 20 → 마스터볼 칸
    lk = {**new_state(), 'balls': 12, 'super': 20, 'hyper': 9, 'bp': 99}
    assert [trade_lock(lk, k) for k in range(5)] == [('balls', 200, 0), ('super', 100, 0), ('hyper', 20, 0), ('balls', 200, 0), ('super', 100, 0)]
    assert not any(exchange(lk, k) for k in range(5)) and (lk['balls'], lk['super'], lk['hyper'], lk['bp']) == (12, 20, 9, 99)
    lk['thrown'] = {'balls': 200, 'super': 99, 'hyper': 20}
    assert exchange(lk, 0) and exchange(lk, 3) and not exchange(lk, 1) and not exchange(lk, 4) and exchange(lk, 2) and lk['master'] == 1
    lk['thrown']['super'] = 100
    assert exchange(lk, 1) and exchange(lk, 4)
    tc = {**new_state(), 'wild': {'id': 19, 'balls': 1}, 'balls': 1, 'super': 1}  # 던진 볼 세기 — 만날 때 받은 볼도 몬스터볼
    assert [throw(tc, 0, r95), throw(tc, 0, r95), throw(tc, 0, r95, 'super')] == ['missed', 'missed', 'caught'] and tc['thrown'] == {'balls': 2, 'super': 1}
    ex['bp'] = 2
    assert exchange(ex, 3) and (ex['bp'], ex['super']) == (0, 1) and ball_name('bp', 20) == ('20 BP', '20 BP')
    assert ex['swaps'] == {'balls': 1, 'super': 1, 'hyper': 1, 'bp': 22}  # 교환 훈장: 낸 볼마다 1 · BP 는 쓴 만큼(20 + 2)
    # 슈퍼볼 보상: 내보낸 일(push·PR·배포)이 있는 날마다 1개(하루 1개), 켠 날 전은 주지 않는다
    jd = tempfile.mkdtemp()
    def job(j, rows):
        os.makedirs(f'{jd}/{j}')
        with open(f'{jd}/{j}/state.json', 'w') as f:
            json.dump({'name': j, 'state': 'done'}, f)
        with open(f'{jd}/{j}/timeline.jsonl', 'w') as f:
            f.write(''.join(json.dumps({'at': at, 'state': 'done', 'detail': d, 'text': '…'}) + '\n' for at, d in rows))
    day1, day2 = '2026-10-21T03:00:00Z', '2026-10-22T03:00:00Z'
    job('a', [(day1, 'main 에 push 완료'), ('2026-10-21T05:00:00Z', 'PR #2 merged')])  # 같은 날 두 번이어도 하나
    job('c', [(day2, '문서 정리')])  # 내보낸 일이 아니다
    assert all(SHIP.search(x) for x in ('PR을 올렸다', 'PR #3 merged', 'pushed to main', 'git push 완료', '배포함', 'GitHub main에 올렸습니다', 'dev에 올렸습니다', 'v2 릴리스'))
    assert not any(SHIP.search(x) for x in ('[Test] prefix', 'e-approval todo', 'keep it private', 'improvement_roadmap'))
    ja, jb = ('six', 2, 1, 'b', 'B', 3, 1), ('six', 4, 1, 'p', 'P', 2, 2)  # 장식 배지 + 동료 그림을 한 번에
    assert join_art(ja, jb) == ('six', 2, 1, ('b', 'p'), 'B', 3, 1, [(4, 1, 'P')]) and join_art(None, jb) == jb
    assert join_art(join_art(ja, jb), ('six', 7, 1, 'w', 'W', 2, 2))[7] == [(4, 1, 'P'), (7, 1, 'W')]  # 배지·동료·야생 셋도
    assert join_art(('kitty', 2, 1, 7, b'B', 3, 1), ('kitty', 4, 1, 9, b'P', 2, 2))[7] == [(4, 1, 9, b'P', 2, 2)]
    rw = {**new_state(), 'box': [{'id': 1}], 'partner': 0}
    rw['reward_since'] = '2026-10-01'
    assert reward(rw, jd) == 1 and rw['extra'] == WORK_EXPLORES and rw['super'] == 0 and reward(rw, jd) == 0  # 21일만, 하루 한 번
    assert rw['box'][0]['friend'] == FRIEND_WORK  # 일한 보상 → 동료 친밀도(2026-12-14 사용자)
    job('b', [(day2, '배포 완료')])
    feed._cache.clear()
    assert reward(rw, jd) == 1 and rw['extra'] == 2 * WORK_EXPLORES and not rw['eggs']  # 22일 — 연속 2일, 알은 아직
    rw2 = new_state()
    assert reward(rw2, jd, today='2026-10-22') == 1 and rw2['reward_since'] == '2026-10-22'  # 켠 날(22일) 전 보상은 없다
    global shipped
    real_ship, days70 = shipped, {f'2026-{m:02d}-{d:02d}': ['a'] for m in (7, 8, 9) for d in range(1, 29)}
    shipped = lambda folder=None: days70  # 기록이 60일을 넘어도 한 번 준 날은 다시 주지 않는다
    try:
        rw3 = {**new_state(), 'reward_since': '2026-07-01'}
        assert reward(rw3) == 84 and reward(rw3) == 0 and len(rw3['rewarded']) == 84
    finally:
        shipped = real_ship
    shd = tempfile.mkdtemp()  # 모드가 남긴 실제 push 기록 — 요약 낱말이 없어도 그날을 센다
    open(f'{shd}/{int(datetime(2026, 11, 26, 15).timestamp() * 1000)}_S9.json', 'w').write('{"kind": "push"}')
    open(f'{shd}/junk.json', 'w').write('{}')
    assert shipped(tempfile.mkdtemp(), shd) == {'2026-11-26': {'S9'}} and shipped(tempfile.mkdtemp()) == {}
    bad = tempfile.mkdtemp()  # 깨진 저장 파일은 덮어쓰지 않고 사본을 남긴다
    open(f'{bad}/pokemon.json', 'w').write('{"box": [{"id": 25')
    bs = load(bad)
    save(bs, bad)
    assert bs['_broken'] and open(f'{bad}/pokemon.json').read() == '{"box": [{"id": 25' and os.path.exists(f'{bad}/pokemon.json.bad')
    assert summary(bad)[0][1] == 'warn' and open(f'{bad}/pokemon.json').read() == '{"box": [{"id": 25'
    assert load(tempfile.mkdtemp()).get('_broken') is None  # 파일이 없으면 새 게임
    LEVEL_CAP[0] = _battle.XP_LEVEL_CAP  # 위 시험들이 읽은 저장이 상한을 바꿔 놓았다 — 아래 레벨 시험은 1세대 기준
    # 레벨 상한: 2세대부터 세대마다 LV_PER_GEN — 1세대 40 · 5세대 52, 쌓인 경험치는 남아 있어 바로 오른다
    lc = new_state()
    assert level_cap(lc) == _battle.XP_LEVEL_CAP and level_cap(unlock(new_state(), 5)) == _battle.XP_LEVEL_CAP + 4 * LV_PER_GEN
    # 도감 상세: 한국어가 없으면 영어, 설명은 최근 판, 줄바꿈은 빈칸, 다른 모습은 그 번호로, 타입은 slot 순
    det = _pokedata.build_detail(
        [{'pokemon_species_id': '1', 'local_language_id': '3', 'name': '이상해씨', 'genus': '씨앗포켓몬'},
         {'pokemon_species_id': '1', 'local_language_id': '9', 'name': 'Bulbasaur', 'genus': 'Seed Pokémon'}],
        [{'species_id': '1', 'version_id': '1', 'language_id': '3', 'flavor_text': '옛\n설명'},
         {'species_id': '1', 'version_id': '9', 'language_id': '3', 'flavor_text': '새\n설명'},
         {'species_id': '1', 'version_id': '9', 'language_id': '9', 'flavor_text': 'A seed'}],
        [{'id': '1', 'species_id': '1', 'height': '7', 'weight': '69', 'is_default': '1'},
         {'id': '10001', 'species_id': '1', 'height': '9', 'weight': '1', 'is_default': '0'}],
        [{'pokemon_id': '1', 'type_id': '4', 'slot': '2'}, {'pokemon_id': '1', 'type_id': '12', 'slot': '1'}],
        [{'type_id': '12', 'local_language_id': '3', 'name': '풀'}, {'type_id': '12', 'local_language_id': '9', 'name': 'Grass'},
         {'type_id': '4', 'local_language_id': '9', 'name': 'Poison'}])
    assert det == {1: ['씨앗포켓몬', 'Seed Pokémon', ['풀', 'Poison'], ['Grass', 'Poison'], 7, 69, '새 설명', 'A seed'],
                   10001: ['', '', [], [], 9, 1, '', '']}, det  # 다른 모습: 제 키·몸무게, 분류·설명 없음
    # 도감 상세 파일: DETAIL_DAYS 일 지나면 다시 받고, 받기 실패면 옛 파일 그대로(2026-12-11 — 9세대 설명이 옛 파일에서 영어였다)
    dd, det0, fetch0 = tempfile.mkdtemp(), _pokedata.DETAIL, _pokedata._fetch_detail
    try:
        _pokedata.DETAIL = f'{dd}/d.json'
        with open(_pokedata.DETAIL, 'w') as f:
            json.dump({'10001': []}, f)
        old = os.path.getmtime(_pokedata.DETAIL)
        calls = []
        _pokedata._fetch_detail = lambda: calls.append(1) or {'10001': ['new']}
        _pokedata.ensure_detail(now=old + 86400)
        assert calls == []  # 하루 — 그대로
        _pokedata.ensure_detail(now=old + _pokedata.DETAIL_DAYS * 86400)
        assert calls == [1] and json.load(open(_pokedata.DETAIL)) == {'10001': ['new']}
        def boom():
            raise OSError('offline')
        _pokedata._fetch_detail = boom
        assert _pokedata.ensure_detail(force=True) == _pokedata.DETAIL and json.load(open(_pokedata.DETAIL)) == {'10001': ['new']}
        os.remove(_pokedata.DETAIL)
        try:
            _pokedata.ensure_detail()
            raise AssertionError('파일이 없으면 오류를 올려야 한다')
        except OSError:
            pass
    finally:
        _pokedata.DETAIL, _pokedata._fetch_detail = det0, fetch0
    # 동료 반응: needs 방치 > needs > 진화 가능 > 슈퍼볼 소식 > 최근 completed > 풀숲, 잠든 세션의 needs 는 무시
    sd = tempfile.mkdtemp()
    now = 2_000_000_000.0
    iso = lambda sec: datetime.fromtimestamp(now - sec).astimezone().isoformat()  # noqa: E731
    def sjob(j, rows, state='done'):
        os.makedirs(f'{sd}/{j}', exist_ok=True)
        with open(f'{sd}/{j}/state.json', 'w') as f:
            json.dump({'name': j, 'state': state, 'tempo': 'blocked' if state == 'blocked' else 'idle'}, f)
        with open(f'{sd}/{j}/timeline.jsonl', 'w') as f:
            f.write(''.join(json.dumps({'at': iso(sec), 'state': stt, 'detail': d, 'text': '…'}) + '\n' for sec, stt, d in rows))
        feed._cache.clear()
    spk = new_state()
    spk['box'], spk['partner'] = [{'id': 25}], 0
    sjob('A', [(300, 'blocked', '물어봄')], 'blocked')
    said = speech(spk, 0, now, sd)
    assert said[1] is False and 'A' in said[0], said
    sjob('A', [(700, 'blocked', '물어봄')], 'blocked')
    assert speech(spk, 0, now, sd)[1] is True  # 10분 넘게 방치 → 경고
    assert speech(spk, 0, now, sd, awake=set()) is None  # 잠든 세션의 needs 는 무시
    sjob('A', [(30, 'done', 'PR #9 병합')])
    assert 'A' in speech(spk, 0, now, sd)[0] and speech(spk, 0, now, sd)[0] == L('피카츄(이)가 박수를 친다! (A 내보냄)', 'Pikachu claps! (A shipped)')
    tell(spk, 'super', now=now - 10)
    assert L('슈퍼볼', 'Great Ball') in speech(spk, 0, now, sd)[0]  # 보상 소식이 완료 반응보다 먼저
    assert potion_full(spk, POTION_MAX)
    spk['news'][-1]['at'] = now - 5
    assert L('물약 병', 'potion bottle') in speech(spk, 0, now, sd)[0]  # 병이 가득 찬 소식 — 나중 소식이 먼저
    spk['news'] = []
    sjob('A', [(500, 'done', '끝')])
    assert speech(spk, 0, now, sd) is None and speech(spk, ENCOUNTER_EVERY, now, sd)[0] == L('풀숲이 흔들린다…', 'The tall grass rustles…')
    # 배지: 이룬 것을 날짜와 함께, 두 번 주지 않는다 · 세대를 완성하면 그 세대 부적 → 그 세대만 이로치 2배
    bd = new_state()
    bd['caught'], bd['shiny'] = [n for n in DEX if gen(n) == 1], [1]
    got = check_badges(bd, today='2026-10-21')
    assert {'gen1', 'shiny1', 'legend', 'myth'} <= set(got) and not [b for b in got if b in BALL_GOALS]  # 잡기만 해선 볼 훈장이 없다
    assert bd['charms'] == [1] and bd['badges']['gen1'] == '2026-10-21' and check_badges(bd) == []
    assert shiny_rate(bd, 25) == SHINY_RATE * 2 and shiny_rate(bd, 152) == SHINY_RATE
    assert any(n['kind'] == 'charm' and n['arg'] == '1' for n in bd['news'])
    # 볼 훈장(2026-12-14 사용자): 던진 볼 · 바꾼 볼(BP 는 쓴 BP) · 박사에게 보낸 마릿수 — 목표 하나 앞은 아직
    assert {b: g[2] for b, g in BALL_GOALS.items()} == {'catch_ball': 200, 'catch_super': 100, 'catch_hyper': 20, 'catch_master': 10,
                                                      'trade_poke': 200, 'trade_super': 100, 'trade_hyper': 50, 'trade_master': 10, 'trade_bp': 500}
    for b, (rec, k, n) in BALL_GOALS.items():
        bb = {**new_state(), rec: n - 1 if k is None else {k: n - 1}}
        assert check_badges(bb) == [] and badge_goal(bb, b) == (n - 1, n), b
        bb[rec] = n if k is None else {k: n}
        assert check_badges(bb) == [b] and badge_goal(bb, b) == (n, n), b
    # 알(2026-12-07 사용자): 가방에 제한 없이 쌓이고(종류는 EGG_TIER_W), 본 종 중 그 종류의 1단계만 골라 동시에 EGG_MAX 개 품는다
    eg = new_state()
    weekly(eg)['done'] = True  # 이번 주 과제가 '알 부화'여도 그 소식·보상이 안 섞이게(날짜 따라 깨졌다)
    eg['caught'] = [n for n in DEX if gen(n) == 1]  # 1세대 완성 → 2세대까지 열림
    eg['box'] = [{'id': 1, 'xp': 0}]
    assert all(give_egg(eg) in _pokedata.EGG_KM for _ in range(50)) and sum(eg['egg_bag'].values()) == 50 and not eg['eggs']  # 제한 없음
    assert eg['news'][-1]['kind'] == 'egg' and eg['news'][-1]['arg'] in eg['egg_bag']
    EGG_TIER_W['one'] = (0, 0, 0, 0, 1)  # 한 종류만 무게가 있으면 늘 그것
    assert {give_egg({}, 'one', random.Random(s)) for s in range(20)} == {12}
    del EGG_TIER_W['one']
    assert 2 not in {give_egg({}, 49, random.Random(s)) for s in range(300)} and 12 not in {give_egg({}, 7, random.Random(s)) for s in range(300)}
    assert all(len(w) == len(_pokedata.EGG_KM) and sum(w) == 100 for w in EGG_TIER_W.values())
    eg['seen'] = [1, 4, 25, 172, 144, 2, 152, 387]  # 이상해씨·파이리 · 피카츄(진화형) · 피츄 · 프리저(전설) · 이상해풀 · 치코리타 · 모부기(4세대, 닫힘)
    ch5 = egg_choices(eg, 5)
    assert ch5[0] == 152 and {1, 4} <= set(ch5) and not {25, 2, 144, 387, 172} & set(ch5)  # 안 잡은 종 먼저 · 1단계·열린 세대·전설 빼고
    assert 144 not in egg_choices(eg, km_of(egg_steps(144)))  # 전설은 제 종류 알로도 안 된다
    assert egg_choices(eg, 2) == [172] and egg_choices(eg, 5, name(4)) == [4] and egg_choices(eg, 5, '152') == [152]  # 종류마다 그 종만 · 이름·번호 찾기
    eg['egg_bag'] = {'5': 4}
    assert incubate(eg, 2, 172, 1000) == L('2km 알이 없다', 'No 2 km egg in the bag')  # 빈 가방
    assert incubate(eg, 5, 387, 1000) and incubate(eg, 5, 25, 1000) and incubate(eg, 5, 172, 1000) and incubate(eg, 5, 144, 1000)  # 닫힌 세대 · 진화형 · 다른 종류 · 전설
    eg['seen'].remove(152)
    assert incubate(eg, 5, 152, 1000) and not eg['eggs'] and eg['egg_bag']['5'] == 4  # 못 본 종
    eg['seen'].append(152)
    assert incubate(eg, 5, 152, 1000) is None and eg['egg_bag']['5'] == 3
    assert eg['eggs'][0] == {'id': 152, 'base': 1000, 'need': egg_steps(152) * EGG_STEP, 'km': 5} and name(152) in egg_lines(eg, 1000)[0][0]
    assert incubate(eg, 5, 1, 1000) is None and incubate(eg, 5, 4, 1000) is None
    assert incubate(eg, 5, 1, 1000) == L(f'부화 칸이 다 찼다 ({EGG_MAX}/{EGG_MAX})', f'All {EGG_MAX} incubators are busy') and eg['egg_bag']['5'] == 1
    assert bag_items({**new_state(), 'candy': 1, 'egg_bag': {'12': 1, '5': 2, '2': 0}})[1:4] == [('candy', 1), ('egg:5', 2), ('egg:12', 1)]
    assert item_name('egg:5') == L('알(5km)', '5 km egg')
    need = egg_steps(152) * EGG_STEP
    assert hatch(eg, 1000 + need - 1) == []  # 덜 자랐다
    eg['eggs'], balls0 = eg['eggs'][:1], (eg['balls'], eg['super'], eg['hyper'], eg['master'])
    assert hatch(eg, 1000 + need, type('R', (), {'random': lambda s: 0.0})()) == [(152, True)]  # 고른 종 그대로 · 이로치 · 개체값 바닥값
    assert eg['box'][-1] == {'id': 152, 'iv': [IV_FLOOR] * 6, 'shiny': True}
    pre, real_run = {}, rec_run  # [추천] 미리 계산 — 따로 뜬 프로세스(2026-12-18 레이드·타워 렉)
    job = rec_start(pre, 'k', None, [(0, 1, 5)], [(1, 5)], (1, 1))
    assert rec_take(pre, job, wait=True) is None and pre == {'k': False}  # 실패는 False — 다시 돌지 않고 [추천]이 그 자리에서
    globals()['rec_run'] = lambda *a: [3, 1]
    job = rec_start(pre, 'j', None, [], [], (1, 1))
    assert rec_take(pre, job, wait=True) is None and pre['j'] == [3, 1]  # 결과가 파이프로 돌아온다
    globals()['rec_run'] = lambda *a: time.sleep(30)
    job = rec_start(pre, 's', None, [], [], (1, 1))
    rec_stop(pre, job)  # 다른 상대로 넘어가면 끊고 자리를 비운다
    assert job[1].exitcode == -signal.SIGKILL  # SIGTERM 이면 curses 처리기가 부모 화면을 닫는다
    assert 's' not in pre and not job[1].is_alive()
    globals()['rec_run'] = real_run
    assert EGG_SHINY == SHINY_RATE * 2 and RAID_SHINY == 1 / 64  # 알은 모두 야생의 2배 · 레이드는 그대로(2026-12-17 사용자)
    m12 = {**new_state(), 'seen': [1], 'egg_bag': {'12': 1}}  # 12km — 고르지 않고 품어, 부화하면 전설·환상(이미 품은 종 있는 알은 그대로)
    assert egg_choices(m12, 12) == [None] and incubate(m12, 12, None, 0) is None and m12['eggs'][0]['need'] == MYSTERY_STEPS * EGG_STEP
    assert DEX[hatch(m12, MYSTERY_STEPS * EGG_STEP)[0][0]][5] and m12['box'][-1]['id'] in m12['caught'] and egg_lines(m12, 0) == []
    hb = {**new_state(), 'box': [{'id': 1}], 'partner': 0, 'eggs': [{'id': 152, 'base': 0, 'need': 1, 'km': 5}]}  # 부화 → 동료 +2, 새로 난 것은 0
    assert hatch(hb, 5) and hb['box'][0]['friend'] == FRIEND_HATCH and 'friend' not in hb['box'][1]
    hn = {**new_state(), 'eggs': [{'id': 152, 'base': 0, 'need': 1, 'km': 5}]}  # 동료가 없으면 — 태어나 동료가 되지만 점수는 없다
    assert hatch(hn, 5) and hn['partner'] == 0 and 'friend' not in hn['box'][0]
    assert 152 in eg['caught'] and 152 in eg['shiny'] and not eg['eggs'] and eg['news'][-1]['kind'] == 'hatch' and eg['news'][-1]['arg'] == '152*'
    assert (eg['balls'], eg['super'], eg['hyper'], eg['master']) == balls0 and ball_name('balls', '2') == ('몬스터볼 2개', '2 Poké Balls')  # 덤 볼 없음
    # 일한 보상: 평일 +1 · 일한 토요일(11/7) +2 에 연속 하루 · 쉰 일요일(11/8)은 건너뜀 → 5일째(11/6)·10일째(11/12)에 +5
    sd = tempfile.mkdtemp()
    for j, d in enumerate(('2026-11-02', '2026-11-03', '2026-11-04', '2026-11-05', '2026-11-06', '2026-11-07',
                           '2026-11-09', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13')):
        os.makedirs(f'{sd}/s{j}')
        with open(f'{sd}/s{j}/state.json', 'w') as f:
            json.dump({'name': f's{j}', 'state': 'done'}, f)
        with open(f'{sd}/s{j}/timeline.jsonl', 'w') as f:
            f.write(json.dumps({'at': f'{d}T03:00:00Z', 'state': 'done', 'detail': 'pushed', 'text': '…'}) + '\n')
    feed._cache.clear()
    ew = new_state()
    ew['reward_since'] = '2026-10-01'
    ew['weekly'] = {'key': week_key(), 'kind': 'hatch', 'n': 0, 'done': False}  # 실제 이번 주 과제가 'ship' 이면 상이 섞인다
    assert reward(ew, sd) == 11 and ew['extra'] == 10 * WORK_EXPLORES + WEEKEND_EXPLORES + 2 * STREAK_BONUS and ew['hyper'] == 0 and not ew['eggs']
    assert sum(1 for n in ew['news'] if n['kind'] == 'streak') == 2 and tickets(ew, 0) == ew['extra']
    assert streak(ew, '2026-11-08') == 6 and streak(ew, '2026-11-13') == 11 and streak(ew, '2026-11-16') == 11  # 쉰 일요일·다음 월요일(아직)
    assert [n['arg'] for n in ew['news'] if n['kind'] == 'work'].count(str(WEEKEND_EXPLORES)) == 1  # 소식은 최근 10개만 남는다
    assert [n['arg'] for n in ew['news'] if n['kind'] == 'streak'] == ['5', '10']
    assert streak({'rewarded': ['2026-11-02', '2026-11-03', '2026-11-05']}, '2026-11-05') == 1  # 수요일을 빠지면 처음부터
    # 알: 잡을 때 EGG_CATCH 확률로(가방엔 제한 없이)
    ca = new_state()
    ca['caught'] = [1]
    ca['wild'] = {'id': 25, 'balls': 3}
    assert throw(ca, 0, type('R', (), {'random': lambda s: 0.05})()) == 'caught' and sum(ca['egg_bag'].values()) == 1  # 0.05 < 0.1 → 알
    ca['wild'] = {'id': 26 if 26 in DEX else 27, 'balls': 3}
    assert throw(ca, 0, type('R', (), {'random': lambda s: 0.0})()) == 'caught' and sum(ca['egg_bag'].values()) == 2  # 또 알
    ca['egg_bag'] = {'5': 1}
    ca['wild'] = {'id': 19, 'balls': 3}
    assert throw(ca, 0, type('R', (), {'random': lambda s: 0.5})()) == 'caught' and sum(ca['egg_bag'].values()) == 1  # 0.5 ≥ 0.1 → 알 없음
    # 주간 과제: 주 번호로 정해지고, 그 종류만 세며, 목표를 채우면 한 번만 상
    wk = new_state()
    wk['weekly'] = {'key': '2026-W43', 'kind': 'catch', 'n': 0, 'done': False}  # 세는 종류로 고정(ship 은 날짜로 센다)
    w = weekly(wk, '2026-W43')
    kind, goal = w['kind'], next(g for k, g, _, _ in WEEKLY if k == w['kind'])
    other = next(k for k, *_ in WEEKLY if k != kind)
    bump(wk, other, key='2026-W43')
    assert wk['weekly']['n'] == 0
    for _ in range(goal):
        bump(wk, kind, key='2026-W43')
    assert wk['weekly']['done'] and wk['candy'] == 1 and wk['extra'] == 5 + (DAILY_PRIZE if wk['daily']['done'] else 0) and wk['hyper'] == 0 and wk['news'][-1]['kind'] == 'weekly'
    assert wk['candy'] == 1  # 이상한사탕은 매주 1개
    bump(wk, kind, key='2026-W43')
    assert wk['candy'] == 1 and wk['extra'] <= 5 + DAILY_PRIZE  # 두 번 주지 않는다
    assert weekly(wk, '2026-W44')['n'] == 0 and not wk['weekly']['done']  # 다음 주는 새 과제
    # 일일 과제: 날짜로 정해지고, 그 종류만 세며, 채우면 탐색 +DAILY_PRIZE 한 번 · 다음 날은 새 과제(2026-11-19 사용자)
    dq = new_state()
    dy = daily(dq, '2026-11-19')
    kind, goal = dy['kind'], next(g for k, g, _, _ in DAILY if k == dy['kind'])
    other = next(k for k, *_ in DAILY if k != kind)
    wq = next(w for w in (f'2026-W{k:02d}' for k in range(1, 53)) if weekly(new_state(), w)['kind'] not in (kind, other))  # 실제 이번 주 과제가 같은 종류면 그 상이 섞였다
    t0, s0 = tickets(dq, 0), dq['super']
    bump(dq, other, key=wq, day='2026-11-19')
    assert dq['daily']['n'] == 0
    for _ in range(goal):
        bump(dq, kind, key=wq, day='2026-11-19')
    assert dq['daily']['done'] and dq['extra'] == DAILY_PRIZE and tickets(dq, 0) == t0 + DAILY_PRIZE and dq['super'] == s0 + DAILY_SUPER
    assert any(n['kind'] == 'daily' for n in dq['news'])
    bump(dq, kind, key=wq, day='2026-11-19')
    assert dq['extra'] == DAILY_PRIZE and dq['super'] == s0 + DAILY_SUPER  # 두 번 주지 않는다
    assert daily(dq, '2026-11-20')['n'] == 0 and not dq['daily']['done']  # 다음 날은 새 과제
    assert len({daily(new_state(), f'2026-12-{d:02d}')['kind'] for d in range(1, 29)}) > 1  # 날마다 바뀐다
    tq = new_state()  # 이룬 과제·받은 오늘 보상 줄은 메인에서 숨는다(2026-12-14 사용자)
    assert daily_row(tq)[0] == L('일일', 'Day') and weekly_row(tq)[0] == L('주간', 'Week')
    daily(tq)['done'] = weekly(tq)['done'] = True
    assert daily_row(tq) is weekly_row(tq) is None
    assert today_row(tq, '2026-12-14', 1)[0] == L('오늘', 'Now')
    tq['rewarded'] = ['2026-12-14']
    assert today_row(tq, '2026-12-14', 3) is None
    sw = new_state()
    sw['rewarded'], sw['weekly'] = ['2026-10-19', '2026-10-20', '2026-10-25', '2026-10-26'], {'key': '2026-W43', 'kind': 'ship', 'n': 0, 'done': False}
    assert weekly(sw, '2026-W43')['n'] == 3  # ship 은 보상받은 날 중 이번 주(월~일) 날짜 수
    assert week_key(datetime(2026, 10, 26)) == '2026-W44' and week_key(datetime(2026, 10, 25)) == '2026-W43'  # 월요일에 바뀐다
    # 다음 세대: 도감 완성 또는 사천왕 클리어 — 야생은 열린 세대 중 최신부터, 다 잡았으면 이전 세대
    og = new_state()
    og['caught'] = [n for n in DEX if gen(n) == 1 and wild_ok(n)]  # 1세대 야생만 다 잡고 진화형은 남음
    assert opened_gen(og) == 1 and current_gen(og) == 1
    unlock(og, 2, '2026-10-26')
    assert opened_gen(og) == 2 and current_gen(og) == 1 and all(gen(n) == 2 for n in wild_pool(og))
    assert gym_gens(og) == range(1, 3) and any(gen(n) == 2 for n in egg_choices({**og, 'seen': list(DEX)}, 5))
    og['caught'] += [n for n in DEX if gen(n) == 2 and wild_ok(n)]  # 2세대 야생을 다 잡아도 진화형이 남은 계열은 계속 2세대에서
    assert wild_pool(og) and all(gen(n) == 2 for n in wild_pool(og))
    # 이상한사탕: 진화할 모습이 있으면 경험치와 상관없이 바로 진화, 없으면 쓰지 않는다
    cd = new_state()
    cd['box'], cd['partner'], cd['candy'], cd['caught'] = [{'id': 10, 'xp': 0}], 0, 1, [10]
    assert use_candy(cd, 0) == 11 and cd['candy'] == 0 and cd['box'][0]['id'] == 11 and 11 in cd['caught']
    assert use_candy(cd, 0) is None  # 사탕이 없다
    cd['candy'], cd['box'] = 1, [{'id': 12, 'xp': 0}]
    assert use_candy(cd, 0) is None and cd['candy'] == 1  # 버터플은 더 진화하지 않는다 → 사탕은 그대로
    assert ball_name('candy', 1) == ('이상한사탕 1개', '1 Rare Candy') and ball_name('candy', 2)[1] == '2 Rare Candies'
    # 도감 힌트: 잡은 건 빈칸, 전설·진화·야생 · 요약은 남은 것을 셋으로 나눈다
    dh = new_state()
    dh['caught'], dh['seen'] = [1], [1, 2]
    assert dex_hint(dh, 1) == '' and L('진화', 'evolve') in dex_hint(dh, 2) and L('이상해씨', 'Bulbasaur') in dex_hint(dh, 2)
    assert L('전설', 'legendary') in dex_hint(dh, 150) and dex_hint(dh, 19) == L('야생', 'wild')
    left1 = [n for n in DEX if gen(n) == 1 and n != 1]
    sm = dex_summary(dh, 1)
    nums = [int(x) for x in re.findall(r'\d+', sm)]
    assert sum(nums) == len(left1), (sm, len(left1))
    # 진화로만 얻는 전설(솔가레오·우라오스)은 '진화로만'에 — 야생의 전설(네크로즈마)과 나눠 센다
    el = dict(dh, seen=[790], caught=[n for n in DEX if n not in (791, 792, 800)])
    assert [int(x) for x in re.findall(r'\d+', dex_summary(el, 7))] == [0, 2, 1]
    assert dex_hint(el, 791) == L(f'진화 — {name(790)}에서', f'evolve from {name(790)}') and L('전설', 'legendary') in dex_hint(el, 800)
    assert L('진화', 'evolve') in dex_hint(dict(dh, caught=[]), 892)
    # 전체 도감(2026-11-26): 0 쪽은 열린 세대 전부 · 찾기는 번호나 본 종의 이름 — 못 본 종(뮤츠)은 이름으로 안 나온다
    dh['seen'] += [200]  # 2세대 무우마 — 1세대만 열렸으면 전체 쪽에도 없다(잠긴 세대는 안 보인다)
    assert opened_gen(dh) == 1 and dex_ids(dh, 0) == dex_ids(dh, 1) == [n for n in DEX if gen(n) == 1] and dex_ids(dh, 0, name(200)) == []
    assert dex_ids(dh, 0, '0002') == [2] and dex_ids(dh, 0, f' {name(2).upper()} ') == [2] and dex_ids(dh, 0, name(150)) == []
    assert dex_summary(dh, 0) == dex_summary(dh, 1) and len(dex_ids(dh, 2)) == GEN_SIZE[2]
    # 장식 배지: 받은 것만, 최대 SHOWCASE_MAX 개, 다시 고르면 뺀다 · 진행도
    sc = new_state()
    filler = ['shiny1', 'shiny5', 'legend', 'final10', 'conquer1', 'champ1', 'form1']  # 앞의 다섯과 합쳐 12개를 채울 것(도감 훈장은 못 고른다)
    sc['badges'] = {b: '2026-10-21' for b in ['catch_ball', 'catch_super', 'catch_hyper', 'evo1', 'trade_poke', 'trade_bp'] + filler}
    for b in ['catch_ball', 'catch_super', 'catch_hyper', 'evo1', 'trade_poke'] + filler:
        toggle_showcase(sc, b)
    assert sc['showcase'][:5] == ['catch_ball', 'catch_super', 'catch_hyper', 'evo1', 'trade_poke'] and len(sc['showcase']) == SHOWCASE_MAX
    toggle_showcase(sc, 'trade_bp')
    assert 'trade_bp' not in sc['showcase']  # 13개째는 안 된다
    toggle_showcase(sc, 'catch_super')
    toggle_showcase(sc, 'myth')
    assert sc['showcase'] == ['catch_ball', 'catch_hyper', 'evo1', 'trade_poke'] + filler  # 빼기 · 안 받은 건 못 고름
    # 도감 훈장은 고르지 않아도 첫 줄에 세대 순으로 · 장식으로는 못 고른다(2026-12-14 사용자)
    sc['badges'].update(gen3='d', gen1='d')
    assert dex_medals(sc) == ['gen1', 'gen3'] and dex_medals(new_state()) == []
    assert len(sc['showcase']) < SHOWCASE_MAX and toggle_showcase(sc, 'gen1').startswith(L('도감 훈장', 'Pokédex medals')) and 'gen1' not in sc['showcase']
    sc['caught'] = list(range(1, 86))
    assert badge_goal(sc, 'gen1') == (85, 151) and badge_goal(sc, 'legend') is None
    assert set(MEDAL_ART) == {b for b, _, _, _ in BADGES}  # 모든 훈장에 그림이 있다
    # 세대 훈장 — 빛나는 부적을 CHARM_UP 배로 늘리고 별 가운데에 큰 금색 로마 숫자(2026-12-14 사용자 — 작아서 안 보였다)
    star = [[(0, 0, 0, 0)] * 24 for _ in range(24)]
    for y_ in range(2, 22):
        for x_ in range(4, 23):  # 별이 오른쪽에 치우친 부적처럼
            star[y_][x_] = (250, 250, 200, 255)
    for g in (1, 8, 9):
        cn = _pokedata.charm_numeral(star, g)
        gold_ = [(x_, y_) for y_, r in enumerate(cn) for x_, c in enumerate(r) if c == (255, 196, 32, 255)]
        assert (len(cn), len(cn[0])) == (20 * _pokedata.CHARM_UP, 19 * _pokedata.CHARM_UP) and gold_, g
        assert max(y for _, y in gold_) - min(y for _, y in gold_) + 1 == 7 * _pokedata.CHARM_DOT  # 숫자 높이 = 그림의 반쯤
        ln = _pokedata.GLYPH  # VIII 도 그림 안에 다 든다(오른쪽 끝이 잘리지 않게 당긴다)
        assert sum(c == (255, 196, 32, 255) for r in cn for c in r) == sum(ch == '#' for k in _pokedata.ROMAN[g - 1] for row in ln[k] for ch in row) * _pokedata.CHARM_DOT ** 2
    assert MEDAL_ART['gen3'] == 'shiny-charm-3' and _pokedata._src('item:shiny-charm-3') == 'items/gen5/shiny-charm-3'
    # 훈장·배지 한 장은 뒤에서 만들고 디스크에 남긴다 — 다음 실행(메모리 비움)은 기다리지 않고 바로
    real_sp, real_strip, real_local = _pokedata.SPRITES, _pokedata.strip, _pokedata._local
    try:
        _pokedata.SPRITES, _pokedata.strip = tempfile.mkdtemp(), lambda ids, h, gap=4: [[(9, 9, 9, 255)] * 2] * h
        _pokedata._local = lambda n: '/원본'  # 원본 그림은 받아 둔 것으로
        made_ = _pokedata.strip_image(['x'], 2, 'png', wait=True)
        assert made_ and made_[1:] == (2, 2)
        _pokedata._sprites.clear()
        assert _pokedata.strip_image(['x'], 2, 'png') == made_  # 디스크에서
        _pokedata._sprites.clear()
        assert _pokedata.strip_image(['y'], 2, 'png') is None  # 처음 보는 조합은 따로 뜬 프로세스에서 — 그 자리에선 None
        _pokedata._building[('strip', ('y',), 2, 'png', 0)].join()
        assert _pokedata.strip_image(['y'], 2, 'png')[1:] == (2, 2)  # 자식이 디스크에 남긴 것을 읽는다
    finally:
        _pokedata.SPRITES, _pokedata.strip, _pokedata._local = real_sp, real_strip, real_local
    # 훈장 도구 그림: gen9 → gen8 → gen5 순서로 찾은 폴더에서(없으면 바로 아래), 흰 테두리가 없으면 두른다(2026-11-10 사용자)
    assert _pokedata._src('item:poke-ball') == 'items/gen5/poke-ball' and _pokedata._src('item:rusted-sword') == 'items/gen8/rusted-sword'
    assert _pokedata._src('item:galarica-twig') == 'items/galarica-twig' and all(a in _pokedata.ITEM_DIR or a.startswith('shiny-charm-') or
                                                                               _pokedata._item_dir(a) == '' for a in MEDAL_ART.values())
    ol = _pokedata.outline([[(0, 0, 0, 255)]])
    assert len(ol) == 3 and ol[0][0] == (255, 255, 255, 255) and ol[1][1] == (0, 0, 0, 255) and _pokedata.edge_white(ol) == 1.0
    import tempfile  # 옆으로 긴 그림(120×30)은 높이 칸 안에 — 폭이 높이를 넘지 않고 위아래가 빈다
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as _f:
        _f.write(_pokedata.encode_png([[(9, 9, 9, 255)] * 120 for _ in range(30)]))
    _l = _pokedata._local
    _pokedata._local = lambda n: _f.name
    _sp = _pokedata.strip([1], 44)
    _pokedata._local = _l
    os.unlink(_f.name)
    assert len(_sp) == 44 and len(_sp[0]) == 44 and _sp[0][0][3] == 0 and _sp[22][0][3] == 255
    _pokedata._local = lambda n: _f2.name  # 배지: 작은 그림도 키워서 흰 테두리 — 높이 그대로, 둘레가 흰색
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as _f2:
        _f2.write(_pokedata.encode_png([[(9, 9, 9, 255)] * 20 for _ in range(20)]))
    _sb = _pokedata.strip([_pokedata.BADGE + 1], 44)
    _pokedata._local = _l
    os.unlink(_f2.name)
    assert len(_sb) == 44 and len(_sb[0]) == 44 and _sb[0][22] == (255, 255, 255, 255) and _sb[22][22] == (9, 9, 9, 255)
    assert _pokedata.scale2x([[(1, 1, 1, 1), (2, 2, 2, 2)]]) == [[(1, 1, 1, 1)] * 2 + [(2, 2, 2, 2)] * 2] * 2
    _s = _pokedata.strip  # grid: 4개씩 끊어 쌓고, 짧은 줄은 투명으로 채운다
    _pokedata.strip = lambda ids, hh, gap=4: [[(1, 1, 1, 255)] * (len(ids) * 3)] * hh
    _gg = _pokedata.grid(['a'] * 6, 10, 4, gap=2)
    _pokedata.strip = _s
    assert len(_gg) == 10 and len(_gg[0]) == 12 and _gg[6][5][3] == 255 and _gg[6][6][3] == 0 and _gg[4][0][3] == 0
    assert art_id('catch_ball') == 'item:poke-ball' and art_id('trade_poke') == 'item:lapoke-ball' and _pokedata._src('item:lapoke-ball') == 'items/lapoke-ball'
    assert _pokedata._src('item:premier-ball') == 'items/gen5/premier-ball'  # 교환 훈장 그림 — gen5 에만 있는 것만 폴더로(나머지는 바로 아래)
    assert art_id('gym:1-0') == _pokedata.BADGE + 1 and art_id('conquer1') == 'item:poke-flute'
    assert not {art_id(b) for b, _, _, _ in BADGES} & {art_id(f'gym:{g}-{i}') for g in range(1, 10) for i in range(8)}  # 훈장과 배지는 다른 그림
    # 체육관: 팀 최대 6 · 탐색 2회 · 처음 이기면 배지+하이퍼볼, 다시 이기면 경험치만 · 8관 모두면 지방 정복 훈장과 알
    gd = {'stats': {74: [40, 80, 100, 30, 30, 20], 7: [44, 48, 65, 50, 64, 43]}, 'types': {74: [6, 5], 7: [11]},
          'eff': {'11,6': 2.0, '11,5': 2.0, '6,11': 1.0, '5,11': 1.0}, 'tnames': {6: ['바위', 'Rock']}}
    gs = new_state()
    gs['box'] = [{'id': 7, 'xp': 0, 'bxp': 3000}] + [{'id': 7, 'xp': 0} for _ in range(6)]
    assert toggle_team(gs, 0) and gs['team'] == [0] and team_of(gs)[0] == (0, 7, 15 + min(_battle.XP_LEVEL_CAP, 3000 // _battle.XP_PER_LEVEL))
    for k in range(1, 7):
        toggle_team(gs, k)
    assert len(gs['team']) == 6 and 6 not in gs['team']  # 7번째는 못 넣는다
    toggle_team(gs, 3)
    assert gs['team'] == [0, 1, 2, 4, 5]
    gs['team'] = [0]
    assert fight(gs, ENCOUNTER_EVERY, gd, 1, 0)[0] is None and gs['used'] == 0  # 탐색 기회 1번뿐
    assert fight(gs, 4 * ENCOUNTER_EVERY, gd, 2, 0)[0] is None and gs['used'] == 0  # 꼬부기(1세대)만 있는 팀은 2세대 체육관에 못 나간다
    assert team_of(gs, 2) == [] and team_of(gs, 1)[0][1] == 7 and fighters(gs, team_of(gs, 1))[0][2] == (0,) * 6
    p0, gs['partner'] = gs['partner'], 0
    won, ev, first = fight(gs, 4 * ENCOUNTER_EVERY, gd, 1, 0, random.Random(1), today='2026-10-21')
    assert gs['box'][0]['friend'] == FRIEND_TEAM  # 동료가 이긴 팀에 있다 → +3(2026-12-14 사용자)
    assert won and first and gs['gym'] == {'gym:1-0': '2026-10-21'} and (gs['hyper'], gs['candy']) == (0, 1) and gs['used'] == GYM_COST  # 첫 승 → 이상한사탕(2026-12-07)
    assert gs['box'][0]['bxp'] == 3000 + GYM_WIN_XP and ev[0][0] == 'send' and fight_line(ev[-1])
    gs['partner'] = 1  # 팀 밖의 동료는 이겨도 점수 없음
    won, ev, first = fight(gs, 4 * ENCOUNTER_EVERY, gd, 1, 0, random.Random(1))
    assert won and not first and gs['candy'] == 1  # 다시 이기면 이상한사탕은 없다(처음 한 번만)
    assert gs['box'][0]['friend'] == FRIEND_TEAM and 'friend' not in gs['box'][1]
    gs['partner'] = p0
    assert fight_state(ev, len(ev))['foe'][1] == 0
    gs['gym'].update({f'gym:1-{i}': '2026-10-21' for i in range(8)})
    gs['eggs'], eggs = [{'id': 1, 'base': 0, 'need': 1 << 40}] * EGG_MAX, sum(gs.get('egg_bag', {}).values())  # 부화 칸이 다 차 있어도
    assert 'conquer1' in check_badges(gs) and sum(gs['egg_bag'].values()) == eggs + 1 and gs['master'] == 1 and gs['balls'] == 0  # 지방 정복 → 마스터볼과 알(늘)
    unlock(gs, 2, '2026-10-21')
    assert 'champ1' in check_badges(gs) and gs['master'] == 2 and gs['hyper'] == 0  # 챔피언 → 마스터볼(세대당 2개)
    # 도감 상세 배틀 정보: 꼬마돌(바위/땅) — 물·풀 ×4, 전기 무효
    BATTLE_DATA[:] = [{'stats': {74: [40, 80, 100, 30, 30, 20]}, 'types': {74: [6, 5]},
                       'eff': {'11,6': 2.0, '11,5': 2.0, '12,6': 2.0, '12,5': 2.0, '13,5': 0.0, '10,6': 0.5, '1,6': 0.5},
                       'tnames': {1: ['노말', 'Normal'], 10: ['불꽃', 'Fire'], 11: ['물', 'Water'], 12: ['풀', 'Grass'], 13: ['전기', 'Electric']}}]
    bi = new_state()
    bi['box'] = [{'id': 74, 'xp': 0, 'bxp': 500}]
    lines = battle_info(bi, 74)
    assert lines[0].endswith(f'(300){L(" · 가방 Lv", " · bag Lv")}{15 + 500 // _battle.XP_PER_LEVEL}') and L('물(×4)', 'Water(×4)') in lines[1]
    assert L('무효\xa0전기', 'Immune\xa0Electric') in lines[2] and L('불꽃', 'Fire') in lines[2]  # 이름과 목록은 붙는 빈칸
    BATTLE_DATA.clear()
    # 추천 줄의 공격: 물(1)은 꼬마돌에 ×4 · 물(1)에 ×0.5 — 타입마다 최소~최대, 노말(4)은 고스트(5)에 무효라 발버둥
    ad = {'types': {1: [11], 4: [1], 5: [8], 74: [6, 5]}, 'eff': {'11,6': 2.0, '11,5': 2.0, '11,11': 0.5, '1,8': 0.0},
          'tnames': {1: ['노말', 'Normal'], 11: ['물', 'Water']}}
    assert attack_note(ad, 1, [74]) == L('물×4', 'Water×4') and attack_note(ad, 1, [74, 1, 74]) == L('물×0.5~4', 'Water×0.5~4')
    assert attack_note(ad, 4, [5, 74]) == L('발버둥×1·노말×1', 'Struggle×1·Normal×1')
    # 방향키로 버튼 고르기: ←→ 앞뒤(끝에서 돌아옴), ↑↓ 다른 줄에서 가로로 가장 가까운 것
    nb = [(5, 1, 10, 'throw', ''), (5, 12, 20, 'super', ''), (5, 22, 30, 'run', ''),
           (9, 1, 8, 'dex', ''), (9, 10, 17, 'box', ''), (9, 19, 28, 'close', '')]
    K = curses
    assert move_focus(nb, 'throw', K.KEY_RIGHT) == 'super' and move_focus(nb, 'throw', K.KEY_LEFT) == 'close'
    assert move_focus(nb, 'super', K.KEY_DOWN) == 'box' and move_focus(nb, 'close', K.KEY_UP) == 'run'
    assert move_focus(nb, 'run', K.KEY_UP) == 'run' and move_focus(nb, 'gone', K.KEY_RIGHT) == 'super'
    assert move_focus([], None, K.KEY_RIGHT) is None
    # 배틀 경험치 진행도: 50 마다 1레벨, 상한이면 (최대)
    assert box_level({'id': 1, 'bxp': 60}) == 16  # 이상해씨 15 + 60 // 50
    # 이전 세대 섞기: 1세대만 열렸으면 없음, 2세대가 열리면 탐색의 약 20%가 1세대(잡은 종·전설 포함)
    real_forms = dict(FORMS)  # 리전폼은 받아 둔 파일과 상관없이 정해 둔 셋으로 시험
    FORMS.clear()
    FORMS.update({10091: (19, 'alola'), 10092: (20, 'alola'), 10107: (52, 'alola'), 10108: (53, 'alola'), 10161: (52, 'galar'),
                  10169: (144, 'galar'), 10252: (128, 'paldea-aqua-breed'), 10233: (157, 'hisui')})
    try:
        assert old_pool(new_state()) == []
        o2 = unlock(new_state(), 2)
        op = old_pool(o2)
        assert op and all(gen(n) == 1 for n in op) and 1 in op and 150 in op
        assert {10091, 10169, 10252} <= set(op) and 10233 not in op  # 2세대 종(블레이범)의 폼은 2세대가 지나야
        assert is_legend(10169) and is_legend(150) and not is_legend(10091) and not is_legend(19)  # 가라르 프리져도 전설
        # 전설 한 종의 몫 — 8세대 규모(전설 68 · 일반 461)는 약 0.88%, 전설이 적은 초반(전설 1 · 일반 40)은 최소치 5%(2026-12-21 사용자)
        r = random.Random(7)
        small = [146] + [n for n in DEX if gen(n) == 1 and not DEX[n][5]][:40]
        big = [n for n in DEX if gen(n) < 8 and DEX[n][5]][:68] + [n for n in DEX if gen(n) < 8 and not DEX[n][5]][:461]
        hit_small = sum(old_pick(small, r) == 146 for _ in range(40000)) / 40000
        hit_big = sum(old_pick(big, r) == big[0] for _ in range(40000)) / 40000
        assert 0.045 < hit_small < 0.055 and 0.006 < hit_big < 0.012, (hit_small, hit_big)
        g1 = [n for n in DEX if gen(n) == 1 and (DEX[n][5] or n < 40)]  # 1세대 전설 5종 — 가방에 있든 없든 합쳐 25%
        for bag_ in (set(), set(g1), {n for n in g1 if DEX[n][5]}):
            assert 0.24 < sum(is_legend(old_pick(g1, r, bag_)) for _ in range(20000)) / 20000 < 0.26, bag_
        assert old_pick([150, 151], r) in (150, 151)  # 전설만 남아도 고른다
        # 가방에 없는 종이 10배 — 블랙큐레무에 큐레무를 써 버린 뒤 화이트큐레무용 한 마리(2026-11-25 사용자)
        pool = [646] + [n for n in DEX if gen(n) < 5 and DEX[n][5]][:8] + [n for n in DEX if gen(n) < 5 and not DEX[n][5]][:65]
        inbag = set(pool) - {646}
        base = sum(old_pick(pool, r, set(pool)) == 646 for _ in range(40000)) / 40000
        up = sum(old_pick(pool, r, inbag) == 646 for _ in range(40000)) / 40000
        assert 0.024 < base < 0.032 and 0.12 < up < 0.16, (base, up)  # 전설 9종이 25% 를 나눠 갖고(2.8%), 가방에 없는 큐레무가 그중 10배 몫
        assert sum(old_pick([4, 5, 6], r, {5, 6}) == 4 for _ in range(12000)) / 12000 > 0.75  # 진화시켜 가방에 없는 파이리 10 : 1 : 1
        o2['caught'] += [152, 153, 154]  # 지금 세대(2)에서 계열을 다 잡은 치코리타는 지금 세대 후보에서 빠져도 이쪽으로 만난다
        assert 152 not in wild_pool(o2) and 152 in old_pool(o2) and 155 not in old_pool(o2)  # 진화형은 원래 야생에 없다(wild_ok)
        r, hits = random.Random(3), 0
        for _ in range(2000):
            o2['wild'], o2['used'] = None, 0
            hits += gen(sp(explore(o2, 10**12, r)[0])) == 1
        assert 300 < hits < 500, hits
        # 폼 이름 · 데이터 거르기 · 그림 경로
        assert name(10091) == L(f'알로라 {DEX[19][1]}', f'Alolan {DEX[19][6]}')
        assert name(10252) == L(f'팔데아 {DEX[128][1]}(워터종)', f'Paldean {DEX[128][6]} (Aqua Breed)')
        rows = [{'pokemon_id': p, 'form_identifier': f, 'is_battle_only': b} for p, f, b in
                [('10091', 'alola', '0'), ('10093', 'totem-alola', '0'), ('10099', 'alola-cap', '0'), ('10178', 'galar-zen', '1'),
                 ('10177', 'galar-standard', '0'), ('10252', 'paldea-aqua-breed', '0'), ('10033', 'mega', '0')]]
        mons = [{'id': p, 'species_id': s} for p, s in [('10091', 19), ('10093', 20), ('10099', 25), ('10178', 555),
                                                        ('10177', 555), ('10252', 128), ('10033', 3)]]
        assert _pokedata.build_forms(rows, mons) == [[10091, 19, 'alola'], [10177, 555, 'galar-standard'],
                                                     [10252, 128, 'paldea-aqua-breed']]
        assert _pokedata._src('form:10091') == '10091' and _pokedata._url('form:10091').endswith('/pokemon/10091.png')
        # 만나기 → 잡기(폼 번호로 가방에, 도감 숫자는 그대로) → 다시 나와도 만나서 잡는다
        class Pick:  # 이전 세대 쪽을 고르고, 그 안에서 정한 폼을 · 잡기·진화 갈래는 첫 번째
            def __init__(self, n): self.n = n
            def random(self): return 0.0
            def choice(self, seq): return self.n if self.n in seq else seq[0]
            def choices(self, seq, weights=None): return [self.choice(seq)]
        fm = unlock(new_state(), 2); fm['balls'] = 0; c0 = list(fm['caught'])
        assert explore(fm, ENCOUNTER_EVERY, Pick(10091)) == (10091, 0)
        # (난수 0 이라 이로치·우두머리도 — 리전폼도 같은 판정, 2026-11-06)
        assert fm['wild'] == {'id': 19, 'form': 10091, 'balls': BALLS, 'shiny': True, 'alpha': True, 'tries': 0, 'mark': 'alpha'} and fm['forms_seen'] == [10091]
        assert throw(fm, ENCOUNTER_EVERY, Pick(10091)) == 'caught'
        assert fm['box'][0]['shiny'] and fm['box'][0]['alpha'] and art_of(fm['box'][0]) == 'form:shiny/10091'
        assert [m['id'] for m in fm['box']] == [10091] and fm['forms'] == [10091] and fm['caught'] == c0 and fm['partner'] == 0
        assert 'form1' in check_badges(fm) and 'form_all' not in fm['badges']
        assert explore(fm, 2 * ENCOUNTER_EVERY, Pick(10091)) == (10091, 0) and fm['wild']['form'] == 10091
        fm['wild'] = None
        assert explore(fm, 3 * ENCOUNTER_EVERY, Pick(10169)) == (10169, 0)  # 가라르 프리져 — 전설이라 하이퍼볼부터
        assert throw(fm, 3 * ENCOUNTER_EVERY, Pick(10169)) == 'needhyper'
        # 종이 정하는 값은 원래 종으로 · 진화는 같은 지방 모습으로(보통 모습과 섞이지 않게) · 지방 전용 진화형
        assert gen(10091) == 1 and depth(10091) == 0 and depth(10092) == 1 and dupe_balls(10091) == dupe_balls(19)
        assert evo_next(10091) == [10092] and evo_next(10092) == [] and 10092 not in evo_next(19)
        assert evo_next(10107) == [10108] and 863 in evo_next(10161) and not {53, 10108} & set(evo_next(10161))
        assert evo_next(83) == [] and evo_next(52) == [53] and evo_next(194) == [195] and research_goals(83)['e'] == 0  # 보통 모습은 지방 전용 진화형으로 안 간다
        assert need_xp(10091) == STAGE_XP[0] and need_xp(10092) is None
        fm['wild'] = None
        assert use_potion(fm, 10**9, 0) == 10092 and fm['box'][0]['id'] == 10092 and 10092 in fm['forms'] and fm['caught'] == c0
        assert use_potion(fm, 10**9, 0) is None and box_level(fm['box'][0]) == _battle.level(1, 0)
        fm['team'] = [0]
        assert team_of(fm, 1) == [(0, 10092, box_level(fm['box'][0]))]  # 배틀엔 폼 번호 — 종족값·타입은 그 모습 것
        # 그림 번호: 리전폼은 'form:번호', Kitty 이미지 번호는 정수
        assert art_of(fm['box'][0]) == 'form:shiny/10092' and art_of({'id': 25, 'shiny': True}) == 25 + _pokedata.SHINY
        assert partner_id_of(fm) == 'form:shiny/10092' and _pokedata.img_id('form:10092') >= 300000 and _pokedata.img_id(25) == 25
        # 가방에 들어가기 전에 잡은 폼은 한 번만 가방으로(박사에게 보낸 뒤 되살아나지 않게)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            old = new_state(); old['forms'] = [10091]
            save(old, tmp)
            mig = load(tmp)
            assert [m['id'] for m in mig['box']] == [10091] and 'iv' in mig['box'][0] and mig['forms_boxed']
            mig['box'] = []
            save(mig, tmp)
            assert load(tmp)['box'] == []
    finally:
        FORMS.clear()
        FORMS.update(real_forms)
    # 합체: 큐레무(가방 1) + 제크로무·레시라무 — 동료인 상대는 못 쓰고, 개체값 좋은 상대를, 아직 없는 모습을 먼저
    fu = new_state()
    fu['box'] = [{'id': 25, 'xp': 0, 'iv': [1] * 6}, {'id': 646, 'xp': 5, 'bxp': 120, 'iv': [9] * 6},
                 {'id': 644, 'xp': 0, 'iv': [1] * 6}, {'id': 644, 'xp': 0, 'iv': [15] * 6}, {'id': 643, 'xp': 0, 'iv': [2] * 6}]
    fu['partner'], fu['team'] = 4, [1, 3]
    assert change_options(fu, 1)[0][2] is False and L('연구', 'research') in change_options(fu, 1)[0][3]  # 큐레무 연구를 마쳐야(2026-11-12)
    for key in 'c' * research_goals(646)['c'] + 'w' * research_goals(646)['w']:  # 큐레무 연구를 끝내면 유전자쐐기 — 합체 모습마다 하나(2026-11-12)
        research_bump(fu, 646, key)
    assert fu['items'] == {'stone:10022': 1, 'stone:10023': 1} and [k for k, _ in bag_items(fu)] == ['potion', 'stone:10022', 'stone:10023']
    assert fuse_options(fu, 0) == [] and fuse_options(fu, 1) == [(10022, 2)]  # 레시라무(4)는 동료라 못 쓰고, 재료는 팀 밖·개체값 낮은 것
    fk = {**fu, 'box': [dict(m) for m in fu['box']]}
    fk['box'][2]['shiny'] = True
    assert fuse_options(fk, 1) == [(10022, 3)]  # 이로치는 팀에 든 일반 개체보다도 뒤(2026-12-17 사용자)
    fk['box'][3]['alpha'] = True
    assert fuse_options(fk, 1) == [(10022, 2)]  # 둘 다 이로치·우두머리면 원래 순서(팀 밖·개체값 낮은 것)
    assert change_options(fu, 1) == [(10022, ('mon', 2), True, '')] and change(fu, 1, 0) == 10022
    assert fu['items']['stone:10022'] == 0 and 10022 in fu['specials']  # 도구도 사라진다 · 합체 모습도 도감 항목(2026-11-12)
    assert fight_line(('hit', 'me', 6, 9, 30, 1, 70, 100, 10)).startswith(L(f'{name(6)}의 ', f'{name(6)} used '))  # 기술 이름
    assert move_name(6, 10) in [L(*x) for x in MOVE_NAMES[10]] and move_name(6, 10) == move_name(6, 10) and move_name(6, 99) == ''
    assert fight_line(('hit', 'me', 6, 9, 30, 1, 70, 100)).startswith(L(f'{name(6)}의 공격', f'{name(6)} attacks'))  # 옛 기록
    assert fight_line(('send', 'me', 6, 50, 150, 1.12)).endswith(L('컨디션 좋음!', 'in great shape!'))
    assert fight_line(('send', 'foe', 6, 50, 150, 0.88)).endswith(L('컨디션 나쁨…', 'off its game…')) and fight_line(('send', 'me', 6, 50, 150, 1.0)) == L(f'가라, {name(6)}!', f'Go, {name(6)}!')
    assert marked_cols('리자몽의 화염방사! 효과', '화염방사') == 9 and marked_cols('abc', 'x') is None and marked_cols('abc', '') is None
    assert [FX_CYCLE[v] for v in ('auto', 'full', 'off')] == ['full', 'off', 'auto'] and set(FX_LABEL) == set(FX_CYCLE)  # x 세 단계
    real_get, real_six = _lang.get, SIXEL  # 연출 설정: auto 면 Sixel 에선 색만(lite) · 아니면 full · off 는 끔
    try:
        for six, v, want in ((False, 'auto', 'full'), (True, 'auto', 'lite'), (True, 'full', 'full'), (False, 'off', 'off')):
            globals()['SIXEL'] = six
            _lang.get = lambda k, d=None, v=v: v if k == 'battle_fx' else real_get(k, d)
            assert fx_mode() == want, (six, v)
    finally:
        _lang.get, globals()['SIXEL'] = real_get, real_six
    assert dex_total(fu) == (len(set(fu['caught']) & set(DEX)) + 1, len(DEX) + len(FORMS) + len(SPECIALS))  # 도감 전체 칸에 특수 모습도
    hs = {'shiny': [6], 'box': [{'id': 10034, 'shiny': True}, {'id': 10035}]}
    assert has_shiny(hs, 6) and has_shiny(hs, 10034) and not has_shiny(hs, 10035) and not has_shiny(hs, 25)  # 특수 모습 이로치는 가방에서
    assert art_of(10008) == 'form:10008' and art_of({'id': 10008, 'shiny': True}) == 'form:shiny/10008'  # 상세 그림 — 이로치 어니부기가 나왔다
    assert [m['id'] for m in fu['box']] == [25, 10022, 644, 643] and 'fused' not in fu['box'][1] and fu['box'][1]['iv'] == [9] * 6
    assert fu['box'][2]['iv'] == [15] * 6  # 좋은 제크로무는 남는다 · 개체값은 기본(큐레무) 것
    assert fu['partner'] == 3 and fu['team'] == [1, 2] and fu['box'][1]['bxp'] == 120  # 번호 당김 · 본체 경험치 유지
    assert name(10022) == L('블랙큐레무', 'Black Kyurem') and gen(10022) == 5 and evo_next(10022) == [] and art_of(fu['box'][1]) == 'form:10022'
    assert 'fuse1' in check_badges(fu) and send_away(fu, [1]) == (0, 0)  # 합체한 것은 박사에게 안 간다
    fu2 = {**new_state(), 'box': [{'id': 10022, 'xp': 0, 'iv': [1] * 6}, {'id': 10022, 'xp': 0, 'iv': [9] * 6}]}
    assert send_away(fu2, [0]) == (0, 0) and tidy_targets(fu2) == []  # 팀 밖이어도, 둘이어도 — 재료까지 잃는다
    assert change_options(fu, 1) == [] and fuse_options(fu, 2) == []  # 합체한 것은 다시 못 바꾼다
    # 특수 모습: 연구 완료 → 모습마다 아이템 하나(메가스톤 X·Y·다이수프) — 더 잡아도 또 주지 않는다(2026-11-12 사용자 — 더 모으려면 레이드)
    # · 쓰는 건 그 세대가 열린 뒤 · 되돌릴 수 없다
    real_sp = dict(SPECIALS)
    SPECIALS.clear()
    SPECIALS.update({10034: (6, 'mega', 6, 'x', ''), 10035: (6, 'mega', 6, 'y', ''), 10196: (6, 'gmax', 8, '', ''),
                     10078: (383, 'primal', 6, '', ''), 10157: (800, 'ultra', 7, '', '')})
    try:
        mg = new_state()
        mg['box'], mg['partner'] = [{'id': 6, 'xp': 0, 'iv': [5] * 6, 'bxp': 300}], 0
        lv0 = box_level(mg['box'][0])
        assert [(f, ok) for f, _, ok, _ in change_options(mg, 0)] == [(10034, False), (10035, False), (10196, False)]
        for key in 'ccccc' + 'www':
            research_bump(mg, 6, key)
        assert mg['items'] == {'stone:10034': 1, 'stone:10035': 1, 'stone:10196': 1} and mg['news'][-1]['kind'] == 'item'
        for _ in range(RESEARCH_CATCH):
            research_bump(mg, 6, 'c')
        assert mg['items'] == {'stone:10034': 1, 'stone:10035': 1, 'stone:10196': 1}  # 더 잡아도 또 주지 않는다
        r1 = {**new_state(), 'rebirth': 1}  # 환생 1회차부터는 연구 완료로 아이템을 주지 않는다(★·슈퍼볼은 그대로)
        for key in 'ccccc' + 'www':
            research_bump(r1, 6, key)
        assert 6 in r1['researched'] and r1['items'] == {} and r1[RESEARCH_PRIZE[0]] == new_state()[RESEARCH_PRIZE[0]] + RESEARCH_PRIZE[1]
        assert item_name('stone:10196') == L(f'다이수프({name(10196)})', f'Max Soup ({name(10196)})')
        mw = new_state()
        for key in 'c' * research_goals(800)['c'] + 'w' * research_goals(800)['w']:
            research_bump(mw, 800, key)
        assert mw['items'] == {'stone:10157': 1}  # 네크로즈마 — 울트라네크로Z 하나
        assert change(mg, 0, 0) is None  # 6세대가 아직 안 열렸다
        unlock(mg, 6, '2026-10-30')  # 5세대까지 사천왕 → 6세대 열림
        assert change(mg, 0, 0) == 10034 and mg['box'][0]['id'] == 10034 and mg['items']['stone:10034'] == 0
        assert mg['specials'] == [10034] and box_level(mg['box'][0]) == lv0 and name(10034) == L('메가리자몽 X', 'Mega Charizard X')
        assert change_options(mg, 0) == [] and item_name('stone:10035') == L('리자몽나이트Y', 'Charizardite Y')
        assert [ok for _, _, ok, _ in change_options({**mg, 'box': [{'id': 6, 'xp': 0}]}, 0)][2] is False  # 거다이맥스는 8세대
        ul = new_state()
        ul['box'], ul['items'] = [{'id': 10155, 'xp': 0}], {'stone:10157': 1}
        unlock(ul, 7)
        assert change(ul, 0, 0) is None  # 네크로즈마 연구 전 — 아이템이 있어도 못 바꾼다
        ul['researched'].append(800)
        assert change(ul, 0, 0) == 10157 and name(10157) == L('울트라네크로즈마', 'Ultra Necrozma')
        pr = new_state()  # 구슬도 연구 완료로(레이드 포획 때 주던 것은 뺐다 — 2026-11-12)
        raid_state(pr)
        pr['wild'] = {'id': 383, 'balls': RAID_BALLS, 'raid': True}
        assert throw(pr, 0, type('R', (), {'random': lambda s: 0.0})()) == 'caught' and pr['items'] == {}
        for key in 'c' * (research_goals(383)['c'] - 1) + 'w' * research_goals(383)['w']:  # 레이드에서 한 번 잡았다
            research_bump(pr, 383, key)
        assert pr['items'] == {'stone:10078': 1}
        assert item_name('stone:10078') == L('주홍구슬', 'Red Orb') and item_name('soup') == L('다이수프', 'Max Soup')
        # 특수 모습 연구는 그 모습 도감에 따로(만들기 1 · 배틀 승리 3) · 이로치 특수 모습은 이로치 그림
        assert research_goals(10034) == {'m': 1, 'w': RESEARCH_WIN} and mg['research']['10034'] == {'m': 1}
        for _ in range(RESEARCH_WIN):
            research_bump(mg, 10034, 'w')
        assert research_done(mg, 10034) and 10034 in mg['researched'] and mg['research']['6'].get('w') == 3  # 리자몽 기록은 그대로
        assert art_of({'id': 10034, 'shiny': True}) == 'form:shiny/10034' and art_of({'id': 10034}) == 'form:10034'
        # 모습 바꾸기: 연구 완료 → 도구(하나씩) · 세대가 열려야 · 도구는 쓰면 사라진다(2026-11-12) · 가전끼리 바로 · 같은 도구로 되돌린다
        SPECIALS.update({10008: (479, 'alt', 4, '', ''), 10009: (479, 'alt', 4, '', '')})
        ro = new_state()
        ro['box'], ro['partner'] = [{'id': 479, 'xp': 0}], 0
        assert [(f, ok) for f, _, ok, _ in change_options(ro, 0)] == [(10008, False), (10009, False)]
        for key in 'c' * research_goals(479)['c'] + 'w' * RESEARCH_WIN:
            research_bump(ro, 479, key)
        assert ro['items'] == {'stone:10008': 1, 'stone:10009': 1} and item_name('stone:10008') == L('전자레인지', 'Microwave')
        assert change(ro, 0, 0) is None  # 4세대가 아직
        unlock(ro, 4)
        assert change(ro, 0, 0) == 10008 and ro['items']['stone:10008'] == 0 and name(10008) == L('히트로토무', 'Heat Rotom')
        assert [(f, ok) for f, _, ok, _ in change_options(ro, 0)] == [(10009, True), (479, False)]  # 되돌리려면 전자레인지가 하나 더
        assert change(ro, 0, 0) == 10009 and ro['items'] == {'stone:10008': 0, 'stone:10009': 0} and ro['specials'] == [10008, 10009]
        give_item(ro, 'stone:10009')
        assert change(ro, 0, 1) == 479 and ro['items']['stone:10009'] == 0 and ro['specials'] == [10008, 10009] and not made(ro['box'][0])
    finally:
        SPECIALS.clear()
        SPECIALS.update(real_sp)
    # 연구: 잡기 5 · 진화 1 · 배틀 승리 3 을 다 채우면 ★ 와 슈퍼볼 2 — 한 번만
    rs = new_state()
    assert research_goals(1) == {'c': 5, 'e': 1, 'w': 3} and research_goals(150) == {'c': 3, 'e': 0, 'w': 5}
    for key in 'ccccce' + 'ww':
        research_bump(rs, 1, key)
    assert not research_done(rs, 1) and rs['super'] == 0 and '2/3' in research_text(rs, 1)
    research_bump(rs, 1, 'w')
    assert research_done(rs, 1) and rs['researched'] == [1] and rs['super'] == 2 and rs['news'][-1]['kind'] == 'research'
    research_bump(rs, 1, 'w')
    research_bump(rs, 10091, 'c')  # 리전폼 번호는 세지 않는다
    assert rs['super'] == 2 and '10091' not in rs['research'] and research_text(rs, 1).startswith(L('★', '★'))
    lr2 = tempfile.mkdtemp()
    save({**new_state(), 'research': {}, 'box': [{'id': 1, 'xp': 0}, {'id': 1, 'xp': 0}]}, lr2)
    assert load(lr2)['research'] == {'1': {'c': 2}}  # 옛 가방은 마릿수를 잡은 횟수로(상 없이)
    # 진화형(리자몽)의 연구 — 잡기 목표 2, 진화해서 얻으면 잡기로 센다, 옛 저장은 불러올 때 잡기 최소 1·다 채웠으면 바로 완료
    assert research_goals(6)['c'] == 2 and research_goals(4)['c'] == RESEARCH_CATCH and research_goals(150)['c'] == 3
    rz = unlock({**new_state(), 'box': [{'id': 5, 'xp': 0, 'iv': [0] * 6}], 'partner': 0, 'candy': 1}, 2)
    assert use_candy(rz, 0, i=0) == 6 and rz['research']['6']['c'] == 1
    rl = tempfile.mkdtemp()
    save({**new_state(), 'caught': [4, 5, 6], 'research': {'4': {'c': 1}, '6': {'c': 2, 'w': 3}}, 'box': [{'id': 6, 'xp': 0}]}, rl)
    lz = load(rl)
    assert lz['research']['5']['c'] == 1 and 6 in lz['researched'] and 5 not in lz['researched']
    assert any(k.startswith('stone:') for k in lz.get('items', {})) or not SPECIALS  # 메가리자몽나이트
    # 우두머리: 볼 3번 안에 못 잡으면 보유 볼이 남아도 도망
    al = new_state()
    al['wild'], al['balls'] = {'id': 19, 'balls': BALLS, 'alpha': True, 'tries': 0}, 10
    never2 = type('R', (), {'random': lambda s: 0.99})()
    assert [throw(al, 0, never2) for _ in range(3)] == ['missed', 'missed', 'fled'] and al['wild'] is None
    # 잡은 우두머리는 박사에게·정리로 안 보내고, 배틀에는 능력치 ×ALPHA_BOOST 로
    al['box'] = [{'id': 1, 'xp': 0, 'iv': [15] * 6}, {'id': 19, 'xp': 0, 'iv': [12] * 6, 'alpha': True},
                 {'id': 19, 'xp': 0, 'iv': [15] * 6, 'bxp': 9999}]
    assert tidy_targets(al) == [] and send_away(al, [1]) == (0, 0) and len(al['box']) == 3
    assert alpha_x(al['box'][1]) == (1, ALPHA_BOOST) and alpha_x(al['box'][2]) == ()
    # 레이드: 이번 주 보스(열린 세대의 전설) · 목록 맨 위 · 이기면 레이드볼 3개로만 · 놓치면 이번 주 끝
    rd = new_state()
    g_r, boss = raid_boss(rd)
    assert g_r == 1 and DEX[boss][5] == 1 and raid_boss(new_state()) == (g_r, boss) and gym_rows(rd)[0] == (1, 'R')
    rd['box'], rd['team'] = [{'id': 7, 'xp': 0, 'bxp': 3000, 'iv': [15] * 6}, {'id': 152, 'xp': 0, 'iv': [0] * 6}], [1, 0]
    assert [n for _, n, _ in team_of(rd)] == [152, 7]  # 레이드엔 다른 세대(치코리타)도 나간다
    gd2 = {'stats': {boss: [1] * 6, 7: [200] * 6, 152: [200] * 6}, 'types': {boss: [11], 7: [11], 152: [12]}, 'eff': {}, 'tnames': {}}
    used0 = rd['used']
    assert raid_cost(rd, 'R') == 0 and raid_cost(rd, 'M') == RAID_COST  # 전설 레이드는 하루 첫 도전 무료 · 모습 레이드는 그대로
    won, ev, first = fight(rd, 4 * ENCOUNTER_EVERY, gd2, 1, 'R', random.Random(1))
    assert rd['used'] == used0 and raid_cost(rd, 'R') == RAID_COST  # 첫 도전은 탐색을 안 쓴다 — 다음부터 RAID_COST
    assert won and not first and rd['wild'] == {**rd['wild'], 'id': boss, 'balls': RAID_BALLS, 'raid': True} and rd['raid']['won']
    assert rd['research']['7']['w'] == 1 and fight(rd, 4 * ENCOUNTER_EVERY, gd2, 1, 'R')[0] is None  # 이번 주는 한 번만
    assert rd['items'] == {}  # 다이수프는 이제 거다이맥스 레이드 → [교환]에서(2026-11-12)
    rd['hyper'] = 5
    assert throw(rd, 0, never2, 'hyper') == 'raidonly' and rd['hyper'] == 5  # 가진 볼은 못 쓴다
    assert [throw(rd, 0, never2) for _ in range(RAID_BALLS)] == ['missed', 'missed', 'fled'] and rd['wild'] is None
    assert rd['raid']['done'] and gym_rows(rd)[0] != (1, 'R')
    rc = new_state()
    rc['box'], rc['team'], rc['wild'] = [{'id': 7, 'xp': 0, 'bxp': 3000, 'iv': [15] * 6}], [0], {'id': 19, 'balls': BALLS}
    assert fight(rc, 4 * ENCOUNTER_EVERY, gd2, 1, 'R', random.Random(1))[0] and rc['raid']['pending'] and rc['wild']['id'] == 19
    rc['wild'] = None  # 하던 야생이 끝나면 레이드 보스가 나온다
    raid_release(rc)
    lucky2 = type('R', (), {'random': lambda s: 0.0})()
    assert 'cherish' not in rc['wild'] and throw(rc, 0, never2, 'cherish') == 'raidonly'  # 레이드엔 프레셔스볼이 없다(2026-12-15 사용자)
    assert rc['wild']['raid'] and throw(rc, 0, lucky2) == 'caught' and rc['raids'] == 1 and rc['box'][-1]['id'] == boss
    assert min(rc['box'][-1]['iv']) >= IV_FLOOR and 'raid1' in check_badges(rc)
    # 주가 바뀌어도: 지난주 보스를 놓쳐도 이번 주 레이드는 남고, 지난주에 이기고 못 만난 보스는 한 번 나온다
    rw = {**new_state(), 'raid': {'week': '2026-W40', 'won': True, 'done': False, 'pending': False},
          'wild': {'id': boss, 'balls': 1, 'raid': True, 'week': '2026-W40'}}
    raid_state(rw)
    assert throw(rw, 0, never2) == 'fled' and not rw['raid']['done'] and gym_rows(rw)[0][1] == 'R'
    rp = {**new_state(), 'raid': {'week': '2026-W40', 'won': True, 'done': False, 'pending': True}, 'wild': {'id': 19, 'balls': BALLS}}
    raid_state(rp)
    rp['wild'] = None
    assert raid_release(rp) and not raid_release(rp)  # 내줬으면 True(저장해야) — 한 번만
    assert rp['wild']['raid'] and rp['wild']['id'] == raid_boss(rp, '2026-W40')[1] and 'late' not in rp['raid'] and not rp['raid']['done']
    # 전설 레이드는 매일 바뀐다(2026-11-12) — 같은 날은 같은 보스, 날이 바뀌면 새 기록
    dl = unlock(new_state(), 9)
    days = [f'2026-11-{d:02d}' for d in range(1, 15)]
    assert raid_boss(dl, days[0]) == raid_boss(dl, days[0]) and len({raid_boss(dl, d) for d in days}) > 1
    assert raid_key(datetime(2026, 11, 12, 9)) == '2026-11-12' and raid_state(dl, days[0])['week'] == days[0]
    assert raid_state(dl, days[1])['week'] == days[1] and not dl['raid']['won']
    # 모습 레이드: 기본 종을 잡았고 세대가 열린 모습만 · 상대는 그 모습(HP ×RAID_HP, 거다이맥스는 능력치 ×GMAX_BOOST) ·
    # 이기면 20~30 · 지면 1~10 · 탐색 2회 · [교환] 100점(모자라면 BP) · 타워 10연승마다 BP 5
    real_sp = dict(SPECIALS)
    SPECIALS.clear()
    SPECIALS.update({10034: (6, 'mega', 6, 'x', ''), 10196: (6, 'gmax', 8, '', ''), 10008: (479, 'alt', 4, '', '')})
    try:
        fr = unlock(new_state(), 6)
        assert raid_forms(fr, 'M') == [] and raid_lock(fr, 'M') == L('기본 포켓몬을 잡으면', 'catch the base Pokémon')  # 리자몽을 아직 안 잡았다
        assert [k for k, _ in gym_left(fr)].count('R') == 1 and [k for _, k in gym_right(fr, 1, 'R')] == ['R', 'M', 'X', 'A']  # [레이드] 한 줄, 안에 네 칸
        fr['caught'] += [6, 7]
        assert raid_forms(fr, 'M') == [10034] and raid_forms(fr, 'X') == [] and raid_lock(fr, 'X') == L('8세대가 열리면', 'opens with Gen 8')
        assert gym_right(fr, 0, 'M') == [(10034, 'M')]
        assert gym_opp(None, 10034, 'M', fr) == [(10034, raid_level(6), (15,) * 6, RAID_HP, 1)]
        assert gym_opp(None, 10196, 'X', fr)[0][4] == GMAX_BOOST and RAID_HP == 24  # 모든 레이드 같은 배수(2026-12-22 사용자)
        cap_, LEVEL_CAP[0] = LEVEL_CAP[0], 64  # 9세대까지 연 저장: 최고 103 → 보스는 90 까지, 낮은 세대는 그대로
        assert (raid_level(9), raid_level(1)) == (90, 70)
        LEVEL_CAP[0] = cap_
        fr['box'], fr['team'] = [{'id': 7, 'xp': 0, 'bxp': 3000, 'iv': [15] * 6}], [0]
        gf = {'stats': {10034: [1] * 6, 7: [200] * 6}, 'types': {10034: [16], 7: [11]}, 'eff': {}, 'tnames': {}}
        used0 = fr['used']
        wins = [fight(fr, 99 * ENCOUNTER_EVERY, gf, 10034, 'M', random.Random(k))[0] for k in range(3)]
        assert wins == [True] * 3 and fr['used'] == used0 + 3 * RAID_COST and 60 <= fr['rpts']['10034'] <= 90
        gl = {'stats': {10034: [999] * 6, 7: [1] * 6}, 'types': {10034: [16], 7: [11]}, 'eff': {}, 'tnames': {}}
        p0 = fr['rpts']['10034']
        assert fight(fr, 99 * ENCOUNTER_EVERY, gl, 10034, 'M', random.Random(5))[0] is False and 1 <= fr['rpts']['10034'] - p0 <= 10
        fr['rpts']['10034'], fr['bp'] = 90, 5
        assert not form_exchange(fr, 10034) and fr['rpts']['10034'] == 90  # 90 + 5 < 100
        fr['bp'] = 25
        assert form_exchange(fr, 10034) and fr['rpts']['10034'] == 0 and fr['bp'] == 15 and fr['items']['stone:10034'] == 1
        assert form_rows(fr) == [] and item_targets(fr, 'stone:10034') == []  # 리자몽이 가방에 없다
        tb = unlock(new_state(), 6)
        tb['league']['1'] = '2026-11-01'
        tb['box'], tb['team'] = [{'id': 7, 'xp': 0, 'bxp': 3000, 'iv': [15] * 6}], [0]
        tower_state(tb).update(run=True, streak=9)
        gt = {'stats': {n: [1] * 6 for n in DEX}, 'types': {n: [1] for n in DEX}, 'eff': {}, 'tnames': {}}
        gt['stats'][7] = [999] * 6
        assert fight(tb, 99 * ENCOUNTER_EVERY, gt, 0, 'T', random.Random(1))[0] and tb['bp'] == TOWER_BP[1]  # 10연승
        tower_state(tb)['streak'] = 19
        fight(tb, 99 * ENCOUNTER_EVERY, gt, 0, 'T', random.Random(1))
        assert tb['bp'] == 2 * TOWER_BP[1]  # 20연승
        tp = new_state()  # 타워 상 — 21 금색 1 · 49 이상한사탕 1(금색 없음) · 147 은 둘 다
        tower_prize(tp, 21); tower_prize(tp, 49)
        assert tp['items'].get('gcap') == 1 and tp['candy'] == 1 and 'candy' not in tp['items'] and tp['items'].get('cap', 0) == 2 * 2
        tower_prize(tp, 147)
        assert tp['items']['gcap'] == 2 and tp['candy'] == 2
        # 환생 — 도감은 세대마다 · 특수 모습은 전체 REBIRTH_PCT %, 진화와 무관한 조건 다섯도(2026-12-14)
        need = {g: math.ceil(GEN_SIZE[g] * REBIRTH_PCT / 100) for g in range(1, GENS + 1)}
        part = [n for g in need for n in sorted((m for m in DEX if gen(m) == g), key=lambda m: not DEX[m][5])[:need[g]]]  # 전설·환상 먼저(훈장)
        fneed, allf = math.ceil((len(FORMS) + len(SPECIALS)) * REBIRTH_PCT / 100), list(FORMS) + list(SPECIALS)
        fill = lambda k: {'forms': [f for f in allf[:k] if f in FORMS], 'specials': [f for f in allf[:k] if f in SPECIALS]}  # 리전폼 파일이 없어도
        elig = [b[0] for b in BADGES if rebirth_medal(b[0])]  # 환생 훈장 = 100% 훈장(세대 완성 9 · 리전폼 완성) 빼고 전부
        assert len(elig) == REBIRTH_BADGES == len(BADGES) - 10
        rb = {**new_state(), 'caught': part[1:], 'league': {str(g): 'x' for g in range(1, GENS + 1)}, 'tower': {'best': REBIRTH_TOWER, 'streak': 0, 'run': False},
              **fill(fneed), 'researched': list(DEX)[:REBIRTH_RESEARCH], 'badges': dict.fromkeys(elig[:REBIRTH_BADGES], 'd'), 'raids': REBIRTH_RAIDS,
              'box': [{'id': 3, 'xp': 0, 'iv': [15] * 6, 'ribbons': list(RIBBONS)[:REBIRTH_RIBBONS]} for _ in range(REBIRTH_PERFECT)]}
        assert not can_rebirth(rb) and rebirth_goals(rb)[0][1:] == (sum(need.values()) - 1, sum(need.values()))  # 1세대 하나 모자람
        assert rebirth_gens(rb) == [(g, k - (g == 1), k) for g, k in need.items()]  # 트레이너 화면의 세대별 줄
        rb['caught'] = part[1:] + [n for n in DEX if gen(n) == GENS and n not in part]  # 다른 세대를 넘치게 채워도 1세대 몫은 못 메운다
        assert not can_rebirth(rb) and rebirth_goals(rb)[0][1] == sum(need.values()) - 1
        rb['caught'] = part
        assert can_rebirth(rb) and sum(need.values()) < len(DEX)
        rb.update(fill(fneed - 1))
        assert not can_rebirth(rb) and rebirth_goals(rb)[1][1:] == (fneed - 1, fneed) and fneed < len(allf)
        rb.update(fill(len(allf)))
        assert can_rebirth(rb) and rebirth_goals(rb)[1][1] == fneed  # 넘쳐도 목표까지만
        for k, v in (('raids', REBIRTH_RAIDS - 1), ('researched', list(DEX)[:REBIRTH_RESEARCH - 1]), ('badges', {**dict.fromkeys(elig[:REBIRTH_BADGES - 1], 'd'), 'gen1': 'd', 'form_all': 'd'}),  # 100% 훈장은 세지 않는다
                     ('box', rb['box'][1:]), ('box', [{**m, 'ribbons': list(RIBBONS)[:REBIRTH_RIBBONS - 1]} for m in rb['box']]),
                     ('box', [{**rb['box'][0], 'companion': True}] + [{**m, 'ribbons': []} for m in rb['box'][1:]])):  # 동행이 가져온 리본은 세지 않는다
            assert not can_rebirth({**rb, k: v}), k
        # 모든 세대를 정확히 90%, 리전폼 하나 빠진 채로도 훈장 목표에 닿는다 — 100% 훈장 없이(그러지 않으면 100% 부담이 뒤로 돌아온다)
        md = {**rb, 'caught': part, 'shiny': part[:5], 'evolved': 1, 'fusions': 1, 'forms': list(FORMS)[1:], 'sent': 200,
              'thrown': {'balls': 200, 'super': 100, 'hyper': 20, 'master': 10}, 'swaps': {'balls': 100, 'super': 50, 'hyper': 10, 'bp': 500},
              'specials': list(SPECIALS), 'gym': {f'gym:{g}-{i}': 'd' for g in range(1, GENS + 1) for i in range(8)}, 'box': [{**m, 'alpha': True} for m in rb['box']]}
        got = [b[0] for b in BADGES if b[3](md)]
        assert len(got) >= REBIRTH_BADGES and not any(re.fullmatch(r'gen\d', b) for b in got) and 'form_all' not in got, got
        assert can_rebirth({**md, 'badges': dict.fromkeys(got, 'd')})
    finally:
        SPECIALS.clear()
        SPECIALS.update(real_sp)
    # 줄 접기: 폭 안에서 빈칸·쉼표 뒤에서 접고, '·' 는 앞 낱말에 붙인다(한글은 2칸)
    assert fold('약점 불꽃·비행·얼음·바위', 12) == ['약점 불꽃·', '비행·얼음·', '바위']  # 빈칸 없는 긴 목록도 '·' 뒤에서
    assert all(sum(map(memo.cw, x)) <= 30 for x in fold('반감 물·풀·전기·얼음·격투·독·땅·비행·에스퍼·벌레·바위·고스트 · 무효 노말', 30))
    w_ = memo_w('ab · cd')  # 조각 잇기(트레이너 화면 환생 조건): 폭에 맞춰 줄을 바꾸고 조각은 가르지 않는다
    assert pack([('ab', 1), ('cd', 2), ('e', 3)], w_) == [[('ab', 1), (' · ', curses.A_DIM), ('cd', 2)], [('e', 3)]]
    assert pack([('ab', 1), ('cd', 2)], w_ - 1) == [[('ab', 1)], [('cd', 2)]] and pack([('abcdefgh', 0)], 3) == [[('abcdefgh', 0)]] and pack([], 9) == []
    assert fold('가나다 · 라마 · 바사', 12) == ['가나다 ·', '라마 · 바사'] and fold('a, b, c', 3) == ['a,', 'b,', 'c'] and fold('a, b, c', 4) == ['a,', 'b, c']
    assert all(sum(map(memo.cw, x)) <= 20 for x in fold('내 팀 메가니움 Lv39, 블레이범 Lv39, 장크로다일 Lv39, 토게틱 Lv27', 20))
    # 팀 칸은 남은 줄에 맞춘다 — 22줄 패널(아래 글 5줄)이면 칸 5줄·그림 3줄, 크면 그림 10줄까지(폭이 먼저 막는다), 좁으면 글만
    assert team_layout(22 - 6 - 5) == (5, 3) and team_layout(40) == (13, 10) and team_layout(5) == (2, 0)
    assert team_layout(30, graphics=False) == (2, 0) and team_layout(6) == (3, 1) and team_layout(40, cap=5) == (8, 5)
    assert wrap_widths([5, 5, 5], 12) == [[0, 1], [2]] and wrap_widths([3, 3, 3], 12) == [[0, 1, 2]] and wrap_widths([4, 4, 4], 9) == [[0, 1], [2]] and wrap_widths([], 9) == []
    for free in range(0, 40):  # 어떤 크기든 팀 2줄이 남은 줄을 넘지 않는다(글만 2줄이 최소)
        c, a = team_layout(free)
        assert (2 * c <= free or c == 2) and a + 2 <= c
    # 검색어 글자 판정 — 방향키·Enter·Tab·Esc 는 글자가 아니고, 영문·한글·숫자는 글자
    assert not any(typed_char(k) for k in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_LEFT, curses.KEY_RIGHT, curses.KEY_ENTER, 9, 10, 13, 27, -1))
    assert all(typed_char(ord(c)) for c in 'aZ9가ㄱ.')
    # 서식지 — 고른 곳의 타입만(타입 모르면 거르지 않음), 나올 게 없으면 탐색이 None
    TYPES.clear(); TYPES.update({1: [12, 4], 4: [10], 7: [11], 25: [13], 133: [1]})
    hb = new_state()
    assert in_habitat(hb, 4) and wild_odds(hb)
    hb['habitat'] = 'water'
    assert habitat(hb)[1] == '물가' and in_habitat(hb, 7) and not in_habitat(hb, 4) and in_habitat(hb, 999999)
    assert {n for n, _ in wild_odds(hb)} <= {n for n in DEX if TYPES.get(n) in (None, [11])} and 7 in {n for n, _ in wild_odds(hb)}
    TYPES.clear()
    # 세대 골라 탐색(2026-12-21 사용자) — 야생을 다 잡은 세대만 고를 수 있고, 고르면 그 세대만 · 서식지와 함께 · 못 고르게 되면 저절로 풀린다
    hu = unlock(new_state(), 2)
    assert hunt_gens(new_state()) == [] and hunt_gens(hu) == [1] and hunt_gen({**hu, 'hunt': 2}) == 0 and hunt_gen({**new_state(), 'hunt': 1}) == 0
    hu.update(hunt=1, extra=400, box=[{'id': n} for n in hu['caught']])
    got_, r_ = [], random.Random(3)
    for _ in range(300):
        explore(hu, 0, r_)
        got_.append(hu['wild'].get('form') or hu['wild']['id'])
        hu['wild'] = None
    assert len(got_) == 300 and {gen(sp(n)) for n in got_} == {1} and 0.17 < sum(map(is_legend, got_)) / 300 < 0.34  # 전설·환상 합쳐 25%
    hu['used'] = 0
    assert '1' in explore_label(hu, 0)[1] and max(map(memo_w, explore_label(hu, 0))) <= 11 and '25%' in hunt_text(hu) and '%' not in hunt_text({**hu, 'hunt': 0})
    sm = {**hu, 'box': [{'id': n, **({'shiny': True} if n == 151 else {})} for n in hu['caught']]}  # 이로치 뮤만 있어도 뮤를 가진 것 — 전설 다섯 종이 같은 몫
    ws_ = dict(zip(hunt_pool(sm, 1), old_weights(hunt_pool(sm, 1), boxed(sm))))
    assert abs(ws_[151] - ws_[150]) < 1e-9 and boxed(sm, True) == {151} and 151 not in boxed(sm, False)
    only1 = {**hu, 'league': {}, 'caught': [n for n in DEX if gen(n) == 1 and wild_ok(n)]}  # 1세대에 머물러도 야생을 다 잡았으면 1세대를 고른다 — 리전폼은 아직
    assert opened_gen(only1) == 1 and hunt_gen(only1) == 1 and not any(n in FORMS for n in hunt_pool(only1, 1))
    TYPES.update({n: [11] for n in DEX}); TYPES[144] = [15]
    TYPES[145] = [13]
    sky_, water_ = hunt_pool({**hu, 'habitat': 'sky'}, 1), hunt_pool({**hu, 'habitat': 'water'}, 1)
    assert [n for n in sky_ if n in DEX] == [145] and 144 in water_ and 145 not in water_
    TYPES.clear()
    # 시안 A 부품(2026-12-21) — 조사 · 발견에서 멈출 야생 · 태그(변신은 겉모습으로) · 과제 줄 폭
    assert [jo(x, '이', '가') for x in ('뮤츠', '이상해꽃', '메가뮤츠 X')] == ['가', '이', '가']
    wt = {**new_state(), 'caught': [19, 150], 'box': [{'id': 19}]}
    assert not wild_special(wt, {'id': 19}) and all(wild_special(wt, x) for x in ({'id': 19, 'shiny': True}, {'id': 19, 'alpha': True}, {'id': 150}, {'id': 1}))
    assert not wild_special(wt, {'id': DITTO, 'disguise': 19, 'shiny': True}) and met_text({'id': DITTO, 'disguise': 19, 'shiny': True}).count(name(19)) == 1
    assert L('처음 보는 색', 'new colour') in wild_tags(wt, {'id': 19, 'shiny': True})[0][0] and wild_tags(wt, {'id': 1})[0][0] == L('새 종', 'NEW')
    for tr in [weekly_row({**new_state(), 'weekly': {'key': week_key(), 'kind': kd, 'n': 0, 'done': False}}) for kd, *_ in WEEKLY] + [today_row(wt, '2026-12-14', 0)]:
        assert memo_w(task_line(tr, 46)) <= 46 and f'{tr[2]}/{tr[3]}' in task_line(tr, 42) and memo_w(task_line(tr, 42)) <= 42, task_line(tr, 46)
    # 증표 — MARK_RATE 밖이면 없음, 안이면 하나(우두머리 증표는 뽑히지 않음) · 칭호
    assert roll_mark(type('R', (), {'random': lambda s: 0.5})()) is None
    assert roll_mark(type('R', (), {'random': lambda s: 0.0, 'choices': lambda s, k, weights: [k[weights.index(0) - 1]]})()) in MARKS
    assert MARK_WEIGHT['alpha'] == 0 and titled('ferocious', '피카츄').endswith('피카츄') and titled(None, 'x') == 'x'
    mw = {**new_state(), 'wild': {'id': 25, 'balls': 3, 'mark': 'rare'}}
    assert throw(mw, 0, type('R', (), {'random': lambda s: 0.0})()) == 'caught' and mw['box'][-1]['mark'] == 'rare'
    # 리본 — 한 번만, 동료가 알림 · 닉네임
    rb = {**new_state(), 'box': [{'id': 25, 'xp': 0, 'iv': [15] * 5 + [14]}, {'id': 1, 'xp': 0, 'nick': '뽀삐'}], 'partner': 0}
    assert give_ribbon(rb, [0, 1, 1], 'champ3') == 2 and give_ribbon(rb, [0], 'champ3') == 0
    assert rb['box'][1]['ribbons'] == ['champ3'] and rb['news'][-1]['kind'] == 'ribbon' and speech(rb, 0, awake=set())[0].startswith('팀 2마리')
    assert mon_name(rb['box'][1]) == '뽀삐' and bag_text(rb['box'][1], 40).startswith('뽀삐') and 1 in [i for i in pick_list(rb, '뽀')]
    rb['items'] = {'gcap': 1}  # 금색 병뚜껑으로 여섯이 모두 15 — 노력 리본
    k_ = next(k for k, o in enumerate(change_options(rb, 0)) if o[0] == ('ivmax', 5))
    assert change(rb, 0, k_) == ('ivmax', 5) and 'effort' in rb['box'][0]['ribbons']
    assert all(RIBBONS[r][0].endswith('-ribbon') for r in RIBBONS) and art_id('ribbon:effort-ribbon') == 'ribbon:effort-ribbon'
    # 환생 — 조건(rebirth_goals)을 다 채워야 · 동행만 데리고 · 남는 것(탐색·일한 보상·누적·회차)과 혜택
    rb2 = {**new_state(), 'box': [{'id': 25, 'xp': 5, 'iv': [15] * 6, 'nick': '번개', 'ribbons': ['champ1']}, {'id': 1, 'xp': 0}],
           'partner': 1, 'potion': 300_000, 'potion_base': 100, 'team': [0, 1], 'used': 40, 'extra': 7, 'rewarded': ['2026-11-10'], 'badges': {'catch_ball': 'd'},
           'gym': {'gym:1-0': 'd'}, 'tower': {'streak': 3, 'best': 99, 'run': False, 'seed': 0}, 'charms': [1], 'master': 3, 'thrown': {'balls': 500},
           'swaps': {'balls': 3, 'bp': 40}, 'sent': 9}
    rb2['caught'], rb2['shiny'] = list(DEX), [25]
    rb2['forms'], rb2['specials'], rb2['rpts'], rb2['bp'] = list(FORMS), list(SPECIALS), {'10034': 40}, 15
    rb2['league'] = {str(g): 'd' for g in range(1, GENS + 1)}
    rb2['box'] += [{'id': 1, 'xp': 0, 'iv': [15] * 6, 'ribbons': list(RIBBONS)[:REBIRTH_RIBBONS]} for _ in range(REBIRTH_PERFECT)]
    rb2.update(researched=list(DEX)[:REBIRTH_RESEARCH], badges={b[0]: 'd' for b in BADGES if rebirth_medal(b[0])}, raids=REBIRTH_RAIDS)
    assert not can_rebirth(rb2) and rebirth_goals(rb2)[3][1:] == (99, REBIRTH_TOWER) and not rebirth(rb2, 0, 500)
    pb = {**json.loads(json.dumps(rb2)), 'rebirth_pass': True}  # 1회용 표시 — 조건이 모자라도 한 번, 환생하면 사라진다(2026-12-14 사용자)
    assert can_rebirth(pb) and rebirth(pb, 0, 500) and 'rebirth_pass' not in pb and not can_rebirth(pb)
    rb2['tower']['best'] = REBIRTH_TOWER
    run_stat(rb2, '2026-10-19')
    assert can_rebirth(rb2) and rebirth(rb2, 0, 500, today='2026-12-24')
    assert rb2['specials'] == [] and not rb2.get('rpts') and not rb2.get('bp')  # 모습 포인트·BP 도 새 회차에서 0부터
    assert rb2['rebirth'] == 1 and len(rb2['box']) == 1 and rb2['box'][0]['nick'] == '번개' and rb2['box'][0]['companion']
    assert set(rb2['box'][0]['ribbons']) == {'champ1', 'rebirth'} and rb2['partner'] == 0 and rb2['team'] == [0]
    assert (rb2['potion'], rb2['potion_base'], potion(rb2, 500)) == (300_000, 100, 300_400)  # 물약 병은 탐색 기회처럼 이어진다(2026-12-14 사용자)
    assert rb2['caught'] == [25] and rb2['badges'] == {} and rb2['gym'] == {} and rb2['league'] == {} and tower_state(rb2)['best'] == 0
    assert rb2['swaps'] == {} and 'sent' not in rb2  # 교환 훈장 기록도 회차마다(2026-12-14 사용자)
    assert rb2['charms'] == [] and rb2['thrown'] == {} and (rb2['master'], rb2['hyper']) == (1, 5) and rb2['used'] == 40 and rb2['extra'] == 7 and rb2['rewarded'] == ['2026-11-10']
    assert rb2['runs'] == [{'start': '2026-10-19', 'end': '2026-12-24'}] and rb2['run']['start'] == '2026-12-24'
    assert rb2['life']['shiny'] == 1 and rb2['life']['legend'] == legends_caught({'caught': list(DEX)}) and rb2['news'][-1]['kind'] == 'rebirth'
    assert shiny_rate(rb2, 25) == SHINY_RATE * 2 and shiny_rate({**rb2, 'rebirth': 9}, 25) == SHINY_RATE * 2 ** REBIRTH_SHINY_CAP
    rb2['box'].append({'id': 152, 'xp': 0}); rb2['team'] = [0, 1]
    assert [i for i, _, _ in team_of(rb2, 2)] == [0, 1] and [i for i, _, _ in team_of(rb2, 1)] == [0]  # 동행(피카츄)은 2세대에도
    # 동행은 환생마다 쌓인다(2026-12-15 사용자) — 고르기 목록엔 새 동행 후보만, 지난 동행은 박사·정리·합체 재료로도 안 빠진다
    rb2['box'] += [{'id': 643, 'xp': 0}, {'id': 643, 'xp': 0, 'iv': [15] * 6}]  # 레시라무 — 큐레무 합체 재료
    assert 0 not in slot_rows(rb2, -2) and 0 in slot_rows(rb2, -1) and rebirth_goals(rb2)[-1][1] == 1  # 동행의 개체값 만점은 안 센다
    rb2['rebirth_pass'] = True
    assert rebirth(rb2, 2, 600, today='2026-12-30') and rb2['rebirth'] == 2
    assert [m['id'] for m in rb2['box']] == [643, 25] and all(m['companion'] for m in rb2['box']) and rb2['box'][1]['nick'] == '번개'
    assert rb2['partner'] == 0 and rb2['team'] == [0, 1] and sorted(rb2['caught']) == [25, 643] and 'rebirth' in rb2['box'][0]['ribbons']
    rb2['box'][1]['iv'], rb2['team'] = [0] * 6, [0]  # 팀에서 뺀 동행 피카츄보다 나은 피카츄가 와도
    rb2['box'] += [{'id': 25, 'xp': 0, 'iv': [15] * 6, 'bxp': 99}, {'id': 646, 'xp': 0}]
    assert send_away(rb2, {1}) == (0, 0) and 1 not in tidy_targets(rb2) and len(rb2['box']) == 4
    rb2['partner'] = 2
    assert fuse_options(rb2, 3) == []  # 레시라무는 동행뿐 — 합체 재료로 쓰지 않는다
    U, D = curses.KEY_UP, curses.KEY_DOWN  # 목록 커서: ↑↓ 는 끝에서 반대쪽으로, 휠(3칸)·PgDn 은 끝에서 멈춤
    assert (list_step(0, 5, U), list_step(4, 5, D), list_step(2, 5, D)) == (4, 0, 3)
    assert (list_step(3, 5, D, 3), list_step(1, 5, U, 3), list_step(0, 5, curses.KEY_NPAGE, 1, 10)) == (4, 0, 4)
    assert list_step(0, 0, U) == -1 and list_step(0, 1, D) == 0
    rp, b4 = curses.REPORT_MOUSE_POSITION, curses.BUTTON4_PRESSED  # 휠: 마우스 움직임은 휠이 아니다(2026-12-11)
    assert wheel_dir(b4, (3, 4), None, 0x200000) == -1 and wheel_dir(0x200000, (3, 4), None, 0x200000) == 1
    assert wheel_dir(rp, (3, 4), (3, 4), 0x200000) == 0 and wheel_dir(curses.BUTTON1_CLICKED, (3, 4), (3, 4), 0) == 0  # v2: 위치 알림은 무시
    assert (wheel_dir(rp, (3, 4), (3, 4), 0), wheel_dir(rp, (3, 5), (3, 4), 0), wheel_dir(rp, (3, 4), None, 0)) == (1, 0, 0)  # v1: 제자리만 휠
    # 만남 화면 ↑↓ — 던질 수 있는 볼 사이를 바로 오가고 끝에서 멈춘다(전설엔 몬스터볼·슈퍼볼을 건너뜀)
    wb = new_state(); wb['wild'] = {'id': 25, 'balls': 0}; wb['balls'], wb['super'], wb['hyper'], wb['master'] = 3, 0, 2, 1
    U, D = curses.KEY_UP, curses.KEY_DOWN
    assert wild_ball_step(wb, 'ball', D) == 'hyper' and wild_ball_step(wb, 'hyper', D) == 'master' and wild_ball_step(wb, 'master', D) == 'master'
    assert wild_ball_step(wb, 'hyper', U) == 'ball' and wild_ball_step(wb, 'ball', U) == 'ball'
    wb['wild'] = {'id': 150, 'balls': 0}
    assert wild_ball_step(wb, 'hyper', U) == 'hyper'
    # 체육관 두 열 — 왼쪽 레이드·타워·세대, 오른쪽 고른 세대의 8관(+ 정복하면 사천왕), 시작은 못 이긴 관이 남은 앞 세대
    gy = new_state(); gy['league'] = {}
    assert [k for k, _ in gym_left(gy) if k != 'R'] == ['G'] * opened_gen(gy) and gym_right(gy, 1) == [(1, i) for i in range(8)]
    assert gym_left(gy)[gym_start(gy)] == ('G', 1)
    gy['gym'] = {f'gym:1-{i}': 'd' for i in range(8)}; gy['badges']['conquer1'] = 'd'
    assert gym_right(gy, 1)[-1] == (1, 'L') and gym_left(gy)[gym_start(gy)] == ('G', 1)  # 1세대 사천왕이 남았다
    gy['league'] = {'1': 'd'}  # 챔피언은 이겼지만 1세대 야생 종이 남았으면 2세대는 아직 닫혀 있다(2026-11-09)
    assert opened_gen(gy) == 1 and len(wild_left(gy, 1)) > 0
    unlock(gy, 2, 'd')
    assert ('T', 0) in gym_left(gy)
    lw = unlock(new_state(), 2); lw['caught'].remove(151); lw['master'] = 1  # 뮤만 남았다 — 잡는 순간 2세대가 열린다
    assert opened_gen(lw) == 1 and wild_left(lw, 1) == [151]
    lw['wild'] = {'id': 151, 'balls': BALLS}
    assert throw(lw, 0, random.Random(1), 'master') == 'caught' and opened_gen(lw) == 2 and lw['news'][-1]['kind'] == 'opengen' and gym_left(gy)[gym_start(gy)] == ('G', 2)  # 1세대를 다 이겼으면 2세대부터
    # 챔피언 + 야생 전부여도 도감이 목표(90%)에 하나 모자라면 닫힌 채 — 소식(genwait)은 모자란 것을 한 번, 진화로 채우면 열린다(2026-12-14 사용자)
    gt = unlock(new_state(), 2)
    ev = max(n for n in gt['caught'] if gen(n) == 1 and not wild_ok(n))  # 진화로만 얻는 종 하나(망나뇽)를 빼면
    assert opened_gen(gt) == 2 and sum(1 for n in gt['caught'] if gen(n) == 1) == gen_target(1) == 136 and ev == 149
    gt['caught'].remove(ev)
    gt['box'], gt['partner'] = [{'id': DEX[ev][3]}], 0
    assert not wild_left(gt, 1) and gen_short(gt, 1) == 1 and opened_gen(gt) == 1
    assert opened_gen({**new_state(), 'caught': [n for n in DEX if gen(n) == 1]}) == 2  # 100% 는 챔피언 없이도
    check_badges(gt, today='2026-12-14')
    gt.update(news=[], reward_since='9999-12-31', super_earned=0)  # 허브 요약이 저장할 까닭을 genwait 하나로 — 실제 ships/ 기록(그날 push)이 일한 보상으로 끼지 않게
    gr = tempfile.mkdtemp()
    save(gt, gr)
    summary(gr)  # 허브가 알리고 저장한다 — 저장 안 하면 불러올 때마다 또 알렸다
    gt = load(gr)
    assert gt['genwait'] == [1] and [n['kind'] for n in gt['news']] == ['genwait'] and gt['news'][-1]['arg'] == '1|0|1' and not genwait_news(gt)
    assert speech(gt, 0, awake=set())[0] == L('1세대 도감을 1종 더 채우면 2세대가 열린다!', 'Gen 1: catch 1 more species (90%) to open Gen 2!')
    tell(gt, 'genwait', '1|2|5')
    assert speech(gt, 0, awake=set())[0] == L('1세대 야생 포켓몬 2종(전설·환상 포함)을 마저 잡고 도감을 5종 더 채우면 2세대가 열린다!',
                                               'Gen 1: catch the last 2 wild species (legendaries included) and catch 5 more species (90%) to open Gen 2!')
    tell(gt, 'genwait', '1|3')  # 2026-12-14 전 소식 — '세대|야생 종'
    assert speech(gt, 0, awake=set())[0] == L('1세대 야생 포켓몬 3종(전설·환상 포함)을 마저 잡으면 2세대가 열린다!',
                                               'Gen 1: catch the last 3 wild species (legendaries included) to open Gen 2!')
    assert use_potion(gt, 10**9, 0) == ev and opened_gen(gt) == 2 and 'opengen' in [n['kind'] for n in gt['news']]
    # 훈장 분류 — 맨 위 '장식 중', 모든 훈장이 한 분류에 한 번씩, 장식한 체육관 배지도 '장식 중'에
    mg = new_state(); mg['badges'] = {'catch_ball': 'd'}; mg['gym'] = {'gym:1-0': 'd'}; mg['showcase'] = ['catch_ball', 'gym:1-0']
    grps = medal_groups(mg)
    assert dict(grps)[L('볼 던지기', 'Throws')] == ['catch_ball', 'catch_super', 'catch_hyper', 'catch_master']
    assert dict(grps)[L('볼 교환', 'Ball swaps')] == ['trade_poke', 'trade_super', 'trade_hyper', 'trade_master', 'trade_bp']
    assert grps[0] == (L('곧 받을 것', 'Next up'), ['conquer1']) and grps[1][1] == ['catch_ball', 'gym:1-0'] and grps[2][1] == ['catch_ball']
    assert sorted(b for _, ids in grps[3:] for b in ids) == sorted(b for b, _, _, _ in BADGES) and medal_groups(new_state())[0][1] == []
    # 도감 쪽 — 못 가진 것만(Tab) · 잠긴 세대는 다음 하나만 · 다음 할 일(2026-12-22)
    dp = new_state(); dp['seen'], dp['caught'] = [1, 16, 43], [1, 43]; dp['box'] = [{'id': 43}, {'id': 43}]
    assert dex_pages(dp)[:4] == [0, 1, 2, GENS + 1] and dex_page(dp, 2) == [] and 16 in dex_page(dp, 1, '', True) and 1 not in dex_page(dp, 1, '', True)
    assert dex_todo(dp, 44, {43: 2}) == L(f'{name(43)}를 진화 · 2마리 있음', f'evolve {name(43)} · 2 in bag') and '???' in dex_todo(dp, 17 + 1, {})
    assert len(dex_ways(dp, 44, {43: 2})) == 3 and dex_ways(dp, 19, {}) == [(L('얻는 법', 'How'), L('야생', 'wild'))]
    # 가방 — 못 쓰는 모습 도구는 맨 뒤, 줄 번호는 bag_items 그대로
    bs_ = {**new_state(), 'items': {'stone:10034': 1, 'cap': 1}, 'egg_bag': {'2': 1}}
    ls_ = bag_sections(bs_, 0, bag_items(bs_))
    assert [x[1] for x in ls_ if x[0] == 'row'] == list(range(len(bag_items(bs_)))) and ls_[-2] == ('head', L('지금은 못 쓴다', 'Not usable yet'))
    # 추천 팀은 그 배틀에만 — 메인 팀은 그대로이고 경험치는 나간 포켓몬이 받는다 · 이기면 커서는 다음 관(2026-12-22)
    gp = new_state(); gp['box'] = [{'id': 6, 'bxp': 90000, 'iv': [15] * 6}, {'id': 9, 'bxp': 90000, 'iv': [15] * 6}]; gp['team'], gp['extra'] = [0], 99
    if (gd := _battle.load()):
        assert gym_next(gp, 1) == 0 and fight(gp, 0, gd, 1, 0, random.Random(1), pick=[1])[0] is True
        assert gp['team'] == [0] and gp['box'][0]['bxp'] == 90000 < gp['box'][1]['bxp'] and gym_next(gp, 1) == 1 and gym_won(gp, 1, 0)
    lg_, _lang.get = _lang.get, lambda k, d=None: {'team_tower': 'mine'}.get(k, d)  # 고른 팀 그대로 — 타워와 체육관 따로, 내 팀이 비면 추천(2026-12-22)
    try:
        assert win_pct(0.999) == '99%' and win_pct(1.0) == '100%' and win_pct(0.29) == '29%'
        _lang.get = lambda k, d=None: {'team_tower': 'safe'}.get(k, d)
        assert use_mine('T', [1], 1.0) and not use_mine('T', [1], 0.99) and not use_mine(3, [1], 1.0)  # 위험하면 추천 — 타워만
        _lang.get = lambda k, d=None: {'team_tower': 'mine'}.get(k, d)
        assert use_mine('T', [1]) and not use_mine('T', []) and not use_mine(3, [1]) and not use_mine('L', [1])
    finally:
        _lang.get = lg_
    # 잡기 연구가 남은 전설은 다 잡은 세대에서도 계속 나온다(2026-12-23) — 한 종 5%, 채우면 빠진다
    lr = new_state(); lr['seen'] = lr['caught'] = [n for n in DEX if gen(n) == 1 and n != 2]
    lr['box'] = [{'id': n} for n in lr['caught']]
    lr['researched'] = [n for n in lr['caught'] if is_legend(n) and n != 150]; lr['research'] = {'150': {'c': 2}}
    lo = dict(wild_odds(lr))
    assert [n for n in lo if is_legend(n)] == [150] and abs(lo[150] / sum(lo.values()) - 0.05) < 1e-9
    lp = [16, 144, 145, 150]; a_, b_ = old_weights(lp, set(lp)), old_weights(lp, set(lp), {150})
    assert abs(sum(a_[1:]) - sum(b_[1:])) < 1e-9 and a_[0] == b_[0] and abs(b_[3] / b_[1] - 10) < 1e-9
    lr['research'] = {'150': {'c': 3}}
    assert not any(is_legend(n) for n, _ in wild_odds(lr))
    cb_ = [(1, 48, 61, 'explore', ''), (20, 48, 61, 'gyms', ''), (23, 52, 61, 'close', '')]
    assert all(move_geo(cb_, f_, k_) != 'close' for f_ in ('explore', 'gyms') for k_ in (curses.KEY_LEFT, curses.KEY_RIGHT, curses.KEY_UP, curses.KEY_DOWN))
    # 배틀 타워 — 앞 상대 표와 상(2026-12-23)
    assert tower_loot(49, 49) == {'egg': 2, 'cap': 2, 'candy': 1} and tower_loot(21, 21) == {'egg': 2, 'cap': 2, 'gcap': 1}
    assert tower_loot(1, 80) == {'egg': 15, 'cap': 22, 'gcap': 3, 'candy': 1, 'bp': 40} and loot_text(tower_loot(21, 21), True) == L('알2·은2·금1', 'egg2·cap2·gold1')
    assert tower_rows(23, 7) == [(k, k) for k in range(24, 29)] + [(29, 35), (36, 42)] and tower_rows(48, 2, 1) == [(50, 56), (57, 63)] and tower_rows(28, 1) == [(29, 29)]
    assert [tower_lv(n) for n in (1, 7, 8, 49, 81)] == [45, 48, 51, 84, 111]
    assert tower_eff('safe', 0.99, 1.0) == 1.0 and tower_eff('mine', 0.09, 1.0) == 0.09 and tower_eff(None, 1.0, 0.9) == 0.9 and tower_eff('mine', 0.0, 0.8, False) == 0.8
    sl_ = [('send', 'me', 6, 50, 100, 1.0, 100), ('send', 'foe', 9, 50, 80, 1.0, 80), ('hit', 'foe', 9, 6, 50, 1, 50, 100, 1), ('hit', 'me', 6, 9, 80, 1, 0, 80, 1)]
    assert side_left(sl_, 'me', 2) == 0.75 and side_left(sl_, 'foe', 2) == 0.5
    with open(os.path.abspath(__file__), encoding='utf-8') as f:  # 갈라 띄운 자식을 SIGTERM 으로 끝내면 물려받은 curses 처리기가 게임 화면을 닫는다 — 두 번 들어왔던 실수
        assert '.termi' + 'nate()' not in f.read()
    print('pokemon selftest ok')


if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']:
        selftest()
    else:
        signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C 에 게임이 튕기지 않게(2026-12-22 사용자) — 닫기는 q
        locale.setlocale(locale.LC_ALL, '')
        os.environ.setdefault('ESCDELAY', '25')
        focus_reporting(True)  # 허브가 바꿔 둔 영문 자판을 이 패널에서 나가고 들어올 때 맞춘다
        KITTY = _gfx.kitty_ok()
        SIXEL = not KITTY and _gfx.sixel_ok()
        if SIXEL:
            _gfx.tmux_passthrough()
        try:
            curses.wrapper(main)
        finally:
            if _gfx._six['key'] is not None:
                _gfx.redraw()
            _gfx.kitty_hide(free=True)
            focus_reporting(False)
