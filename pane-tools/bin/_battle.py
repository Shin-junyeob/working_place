"""포켓몬 모드의 체육관 배틀 — 데이터 받기 · 체육관 표 · 자동 배틀 · 승률 · 추천 팀. 화면은 pokemon.py 가 그린다.

데이터(종족값·타입·상성)는 체육관 화면을 처음 열 때 PokeAPI CSV 에서 받아 ~/.claude/pane-tools/battle.json 으로 만든다
(저장소에는 넣지 않는다 — README 의 팬메이드 고지). 여기 있는 건 체육관 타입 표와 배지 그림 번호뿐이다.
허브가 매초 pokemon 을 다시 읽으므로, 이 파일은 불러올 때 네트워크를 쓰지 않는다.
배틀 규칙: 판마다 컨디션(COND) · 빠른 쪽부터 · 자기 타입 중 가장 센 공격 하나(위력 POWER, 자기 타입 1.5배) — 모두 무효면
발버둥(STRUGGLE, 무속성 1배). 내 쪽은 공격이 무효인데 대기 중에 칠 수 있는 팀원이 있으면 그 차례를 써서 교체('recall'), 쓰러지면
상대와 상성이 가장 좋은 팀원부터. 연전(gauntlet)은 판마다 회복, 한 판이라도 지면 끝.
`python3 _battle.py` 로 규칙을 점검한다.
"""
import json
import os
import random

import _pokedata

DATA = f'{_pokedata.ROOT}/battle.json'
POWER = 70  # 모든 공격의 위력 — 기술 이름 없이 자기 타입 공격 한 가지
STRUGGLE = 50  # 자기 타입이 모두 무효(0배)일 때의 '발버둥' — 무속성 · 자기 타입 보정 없이 상성 1배(2026-11-25 사용자). 전엔 0 데미지라
# 레이드 보스의 공격이 무효인 포켓몬(에스퍼 보스 앞의 악 타입 Lv15)만 넣어도 이겼고, 서로 무효면 500턴 뒤 내 패배였다
NORMAL, FIGHTING, FLYING, POISON, GROUND, ROCK, BUG, GHOST, STEEL, FIRE, WATER, GRASS, ELECTRIC, PSYCHIC, ICE, DRAGON, DARK, \
    FAIRY = range(1, 19)  # PokeAPI 타입 번호
# 세대마다 체육관 8곳 (타입, 배지 그림 번호 — PokeAPI sprites/badges). 원작 순서.
# 1~4·6·8·9세대는 그림과 타입을 대조해 맞춤(2026-10-21). 5세대는 블랙·화이트 8관, 8세대는 소드 8관.
# 7세대(알로라)는 체육관이 없어 시련 타입에 61~69번 그림(지방 미확인)을 대신 붙였다 — 바꾸려면 이 표만 고친다.
GYMS = {
    1: [(ROCK, 1), (WATER, 2), (ELECTRIC, 3), (GRASS, 4), (POISON, 5), (PSYCHIC, 6), (FIRE, 7), (GROUND, 8)],
    2: [(FLYING, 9), (BUG, 10), (NORMAL, 11), (GHOST, 12), (FIGHTING, 13), (STEEL, 14), (ICE, 15), (DRAGON, 16)],
    3: [(ROCK, 17), (FIGHTING, 18), (ELECTRIC, 19), (FIRE, 20), (NORMAL, 21), (FLYING, 22), (PSYCHIC, 23), (WATER, 24)],
    4: [(ROCK, 25), (GRASS, 26), (FIGHTING, 27), (WATER, 28), (GHOST, 29), (STEEL, 30), (ICE, 31), (ELECTRIC, 32)],
    5: [(GRASS, 33), (NORMAL, 34), (BUG, 36), (ELECTRIC, 37), (GROUND, 38), (FLYING, 39), (ICE, 40), (DRAGON, 41)],
    6: [(BUG, 43), (ROCK, 44), (FIGHTING, 45), (GRASS, 46), (ELECTRIC, 47), (FAIRY, 48), (PSYCHIC, 49), (ICE, 50)],
    7: [(NORMAL, 63), (WATER, 67), (FIRE, 65), (GRASS, 61), (ELECTRIC, 68), (GHOST, 69), (FAIRY, 66), (DRAGON, 62)],
    8: [(GRASS, 51), (WATER, 52), (FIRE, 53), (FIGHTING, 54), (FAIRY, 56), (ROCK, 57), (DARK, 59), (DRAGON, 60)],
    9: [(BUG, 70), (GRASS, 71), (ELECTRIC, 72), (WATER, 73), (NORMAL, 74), (GHOST, 75), (PSYCHIC, 76), (ICE, 77)],
}
OPP_COUNT = [2, 2, 3, 3, 3, 4, 4, 5]  # 체육관 순서별 상대 마릿수
# 세대마다 사천왕 4명의 타입(원작). 가라르(8)는 사천왕이 없어 골랐다. 챔피언은 타입 없이 그 세대의 강한 최종 진화형.
LEAGUE = {1: [ICE, FIGHTING, GHOST, DRAGON], 2: [PSYCHIC, POISON, FIGHTING, DARK], 3: [DARK, GHOST, ICE, DRAGON],
          4: [BUG, GROUND, FIRE, PSYCHIC], 5: [GHOST, DARK, PSYCHIC, FIGHTING], 6: [FIRE, WATER, STEEL, DRAGON],
          7: [FIGHTING, ROCK, GHOST, FLYING], 8: [DARK, STEEL, FAIRY, DRAGON], 9: [GROUND, STEEL, FLYING, DRAGON]}
ELITE_COUNT, CHAMP_COUNT = 4, 6
TEAM_MAX = 6
# 체육관·사천왕 상대 레벨 보정(2026-10-28, 개체값과 '그 세대 포켓몬만 출전'을 넣으며). 그 세대 최종 진화형 중 고른 팀을
# 상대 레벨에 맞춰 잰 2세대 사천왕 승률: +6 은 개체값 7 팀 73%·15 팀 99%, +7 은 20%·84% — 목표 40% 에 가장 가까운 +7.
# 승률이 한 단계에 절벽처럼 바뀌어(무작위는 데미지 85~100% 뿐) 40% 를 딱 맞출 값은 없다. 한 타입 체육관은 상성으로 메워져
# 8관도 +20 에서 79% — 체육관은 같은 세대 제한이 난이도를 맡는다.
OPP_LV_BONUS = 7
XP_PER_LEVEL, XP_LEVEL_CAP = 50, 40  # 50 마다 1레벨 — 100 이면 져서는(+30) 4번에 1레벨이라 못 넘는 관을 키워서 넘을 수 없었다(2026-10-21)


def build(stats, mons, ptypes, eff, tnames):
    """CSV 다섯 개(행 목록) → {'stats': {종: [hp, 공, 방, 특공, 특방, 스피드]}, 'types': {종: [타입…]},
    'eff': {'공격타입,방어타입': 배율(1 이 아닌 것만)}, 'tnames': {타입: [한, 영]}}. 기본 모습은 종 번호, 아닌 것(리전폼 등)은
    그 모습 번호(10000 넘음) — 상세 화면의 리전폼 종족값·약점용, 체육관은 종 번호만 쓴다."""
    sid = {int(r['id']): int(r['species_id']) if r['is_default'] == '1' else int(r['id']) for r in mons}
    out = {'stats': {}, 'types': {}, 'eff': {}, 'tnames': {}}
    for r in stats:
        n = sid.get(int(r['pokemon_id']))
        if n and int(r['stat_id']) <= 6:
            out['stats'].setdefault(n, [0] * 6)[int(r['stat_id']) - 1] = int(r['base_stat'])
    for r in sorted(ptypes, key=lambda r: int(r['slot'])):
        n = sid.get(int(r['pokemon_id']))
        if n and int(r['type_id']) <= 18:
            out['types'].setdefault(n, []).append(int(r['type_id']))
    for r in eff:
        if int(r['damage_factor']) != 100:
            out['eff'][f"{r['damage_type_id']},{r['target_type_id']}"] = int(r['damage_factor']) / 100
    for r in tnames:
        t = int(r['type_id'])
        if t <= 18 and r['local_language_id'] in (_pokedata.KO, _pokedata.EN):
            out['tnames'].setdefault(t, ['', ''])[0 if r['local_language_id'] == _pokedata.KO else 1] = r['name']
    return out


def ensure(force=False):
    """battle.json 이 없으면 받아 만든다(처음 체육관을 열 때). 네트워크 오류는 그대로 올린다."""
    if not os.path.exists(DATA) or force or not _pokedata.has_forms(DATA, 'stats'):
        d = build(_pokedata._csv('pokemon_stats'), _pokedata._csv('pokemon'), _pokedata._csv('pokemon_types'),
                  _pokedata._csv('type_efficacy'), _pokedata._csv('type_names'))
        os.makedirs(_pokedata.ROOT, exist_ok=True)
        with open(DATA + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(DATA + '.tmp', DATA)
    return load()


def load():
    """battle.json → 번호 키를 정수로. 없으면 None."""
    try:
        with open(DATA, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    return {'stats': {int(k): v for k, v in d['stats'].items()}, 'types': {int(k): v for k, v in d['types'].items()},
            'eff': d['eff'], 'tnames': {int(k): v for k, v in d['tnames'].items()}}


def level(stage, bxp, cap=XP_LEVEL_CAP):
    """배틀 레벨 — 진화 단계(0부터)와 배틀 경험치로(경험치로 오르는 건 cap 까지 — 세대가 열릴수록 커진다, pokemon.level_cap).
    동료 진화용 토큰 경험치와는 따로다."""
    return 15 + stage * 12 + min(cap, bxp // XP_PER_LEVEL)


def calc(base, lv, iv=(0,) * 6):
    """원작 공식을 줄인 능력치 — [HP, 공, 방, 특공, 특방, 스피드]. 개체값 iv 도 같은 순서 여섯 개, 0~15
    (원작 0~31 의 절반 — 2026-11-06 공·방·체 셋에서 여섯으로). 15 면 Lv79 에서 능력치 +12, 레벨 몇 단계만큼."""
    plus = list(iv)
    return [(2 * base[0] + plus[0]) * lv // 100 + lv + 10] + [(2 * b + k) * lv // 100 + 5 for b, k in zip(base[1:], plus[1:])]


def factor(d, atk, defs):
    """공격 타입 atk 가 방어 타입들 defs 에 주는 배율(0 · 0.25 ~ 4)."""
    f = 1.0
    for t in defs:
        f *= d['eff'].get(f'{atk},{t}', 1.0)
    return f


def best_attack(d, me, foe):
    """me 의 타입 중 foe 에 가장 아픈 것 (타입, 배율). 종 둘로만 정해지니 d 에 기억해 둔다 — 추천 한 번에 100만 번 불려
    레이드 추천(가방 전체 후보)이 10초 넘게 멈췄다(2026-12-17 사용자). d 는 load() 가 읽은 사본이라 파일로 다시 쓰이지 않는다."""
    memo = d.setdefault('_best', {})
    if (me, foe) not in memo:
        memo[me, foe] = max(((t, factor(d, t, d['types'][foe])) for t in d['types'][me]), key=lambda x: x[1])
    return memo[me, foe]


def matchup(d, me, foe):
    """me 가 foe 를 상대로 얼마나 유리한가 — 내 최고 배율 ÷ 상대 최고 배율."""
    return best_attack(d, me, foe)[1] / max(0.25, best_attack(d, foe, me)[1])


class Mon:
    def __init__(self, d, n, lv, iv=(0,) * 6, hp_x=1, boost=1):
        self.n, self.lv, self.st = n, lv, [int(s * boost) for s in calc(d['stats'][n], lv, iv)]  # boost: 우두머리 능력치 배수
        self.st[0] *= hp_x  # 레이드 보스는 HP 가 몇 배
        self.hp = self.st[0]


def damage(d, a, b, rng):
    """a 가 b 를 한 번 친 (데미지, 배율, 공격 타입). 물리·특수는 공격·특공 중 높은 쪽(방어도 그 짝).
    자기 타입이 모두 무효면 발버둥(타입 0, 위력 STRUGGLE, 자기 타입 보정 없이 1배)."""
    t, f = best_attack(d, a.n, b.n)
    power, stab = (POWER, 1.5) if f else (STRUGGLE, 1.0)
    if not f:
        t, f = 0, 1.0
    atk, df = (a.st[1], b.st[2]) if a.st[1] >= a.st[3] else (a.st[3], b.st[4])
    dmg = ((2 * a.lv / 5 + 2) * power * atk / max(1, df) / 50 + 2) * stab * f * rng.uniform(0.85, 1.0)
    return max(1, int(dmg)), f, t


COND = (0.85, 1.15)  # 컨디션 — 판마다 포켓몬 능력치 배수(2026-11-19 사용자). 한 번 칠 때 난수는 수십 타에 평균으로 지워져
# 레벨 차 2 만으로 승률이 0%·100% 로 갈렸다 — 한 판 내내 걸리는 흔들림이라야 곡선이 된다(시뮬레이션: −4 11% · 0 51% · +4 82%)


def battle(d, team, opp, rng, log=True, out=None):
    """자동 배틀. team·opp: [(종, 레벨[, 개체값])]. (이겼나, 기록) — out(dict)을 주면 out['dealt'] 에 상대 전체 HP 중 깎은 비율.
    기록은 화면이 한 줄씩 보여 준다:
    ('send', 'me'|'foe', 종, 레벨, 최대HP, 컨디션, 지금HP) · ('hit', 공격쪽, 공격종, 맞은종, 데미지, 배율, 남은HP, 최대HP, 공격 타입 — 0 은 발버둥) ·
    ('faint', 쪽, 종) · ('recall', 'me', 종) — 내 포켓몬의 공격이 모두 무효인데 대기 중에 칠 수 있는 팀원이 있으면 그 차례를 써서
    바꾼다(2026-11-25 사용자 — 전엔 쓰러질 때까지 맞기만 했다). 바꿔 들어간 포켓몬은 남은 HP 그대로 다시 나올 수 있다."""
    mine, foes = [Mon(d, *x) for x in team], [Mon(d, *x) for x in opp]
    for m in mine + foes:  # 컨디션 — 이 판 동안만
        m.cond = rng.uniform(*COND)
        m.st = [max(1, int(v * m.cond)) for v in m.st]
        m.hp = m.st[0]
    ev, all_foes = [], list(foes)
    say = ev.append if log else (lambda e: None)

    def done(won):
        if out is not None:
            out['dealt'] = sum(f.st[0] - f.hp for f in all_foes) / max(1, sum(f.st[0] for f in all_foes))
        return won, ev
    foe = foes.pop(0)
    me = max(mine, key=lambda m: matchup(d, m.n, foe.n))  # 상대에게 가장 유리한 것부터
    mine.remove(me)
    say(('send', 'foe', foe.n, foe.lv, foe.st[0], foe.cond, foe.hp))
    say(('send', 'me', me.n, me.lv, me.st[0], me.cond, me.hp))
    for _ in range(500):  # 발버둥이 있어 끝나지 않는 판은 없지만, 혹시 몰라 상한
        sides = ['me', 'foe']
        if foe.st[5] > me.st[5] or (foe.st[5] == me.st[5] and rng.random() < 0.5):
            sides.reverse()
        for side in sides:
            if side == 'me' and not best_attack(d, me.n, foe.n)[1]:
                alt = [m for m in mine if best_attack(d, m.n, foe.n)[1]]
                if alt:  # 교체 — 이번 차례를 쓴다. 들어간 포켓몬이 이번 차례 상대 공격을 받는다
                    nxt = max(alt, key=lambda m: matchup(d, m.n, foe.n))
                    mine.remove(nxt)
                    mine.append(me)
                    say(('recall', 'me', me.n))
                    me = nxt
                    say(('send', 'me', me.n, me.lv, me.st[0], me.cond, me.hp))
                    continue
            a, b = (me, foe) if side == 'me' else (foe, me)
            dmg, f, t = damage(d, a, b, rng)
            b.hp = max(0, b.hp - dmg)
            say(('hit', side, a.n, b.n, dmg, f, b.hp, b.st[0], t))
            if b.hp:
                continue
            say(('faint', 'foe' if side == 'me' else 'me', b.n))
            if side == 'me':
                if not foes:
                    return done(True)
                foe = foes.pop(0)
                say(('send', 'foe', foe.n, foe.lv, foe.st[0], foe.cond, foe.hp))
            else:
                if not mine:
                    return done(False)
                me = max(mine, key=lambda m: matchup(d, m.n, foe.n))
                mine.remove(me)
                say(('send', 'me', me.n, me.lv, me.st[0], me.cond, me.hp))
            break  # 쓰러진 쪽은 이번 차례에 치지 못한다
    return done(False)


def win_rate(d, team, opp, runs=200, seed=7):
    """같은 대결을 runs 번 — 이긴 비율(0~1). 시드를 고정해 같은 팀이면 늘 같은 값."""
    if not team or not opp:
        return 0.0
    rng = random.Random(seed)
    return sum(battle(d, team, opp, rng, log=False)[0] for _ in range(runs)) / runs


def league_teams(d, g, gen_of, final):
    """g 세대 사천왕 4명과 챔피언의 팀 [[(종, 레벨, 개체값)] × 5] (개체값 사천왕 14 · 챔피언 15) — 늘 같은 팀. 레벨은 8관보다 낮지만 22마리 5연전이라 더 어렵다:
    8관 레벨에서 사천왕 -13~-7, 챔피언 -5. 8관을 넘은 팀(경험치 2500)이면 약 80%(2026-10-21 실측 — 8관 +4~+12 였을 땐
    경험치를 다 채워도 0%)."""
    top = 12 + 7 * 7 + (g - 1) * 5 - 13  # 8관 레벨 - 13
    ok = sorted(n for n in gen_of if gen_of[n] <= g and n in d['stats'] and n in d['types'])
    teams = []
    for k, t in enumerate(LEAGUE[g]):
        rng = random.Random(g * 1000 + k)
        pool = [n for n in ok if t in d['types'][n]] or ok
        ends = [n for n in pool if n in final] or pool
        teams.append([(rng.choice(ends if j == ELITE_COUNT - 1 else pool), top + 2 * k + OPP_LV_BONUS, (14,) * 6) for j in range(ELITE_COUNT)])
    strong = sorted((n for n in ok if n in final), key=lambda n: -sum(d['stats'][n]))[:30] or ok
    rng = random.Random(g * 1000 + 9)
    teams.append([(n, top + 8 + OPP_LV_BONUS, (15,) * 6) for n in rng.sample(strong, min(CHAMP_COUNT, len(strong)))])
    return teams


def gauntlet(d, team, teams, rng, log=True, out=None):
    """사천왕·챔피언 연전 — 판마다 체력은 회복, 한 판이라도 지면 끝. (이겼나, 기록) — 판 앞에 ('trainer', 순서).
    out(dict)을 주면 out['dealt'] 에 진행 비율(이긴 판 + 진 판에서 깎은 비율) ÷ 판 수."""
    ev, one = [], {}
    for k, opp in enumerate(teams):
        if log:
            ev.append(('trainer', k))
        won, part = battle(d, team, opp, rng, log, one)
        ev += part
        if not won:
            if out is not None:
                out['dealt'] = (k + one['dealt']) / len(teams)
            return False, ev
    if out is not None:
        out['dealt'] = 1.0
    return True, ev


def league_rate(d, team, teams, runs=100, seed=7):
    """연전을 runs 번 — 끝까지 이긴 비율."""
    if not team or not teams:
        return 0.0
    rng = random.Random(seed)
    return sum(gauntlet(d, team, teams, rng, log=False)[0] for _ in range(runs)) / runs


def evaluate(d, team, opp, runs=40, seed=7, league=False):
    """추천용 (이긴 비율, 상대 HP 를 깎은 평균 비율) — 같은 판들에서 함께 센다. league 면 opp 는 팀들(사천왕 연전).
    이긴 비율만으로는 견줄 수 없는 팀이 많았다 — 한두 마리 팀은 연전을 늘 못 이기고(5세대 사천왕 추천이 Lv55 전설, 0%),
    보스 HP 48배 레이드는 거의 0% 아니면 100% 라(2026-11-25 사용자) 둘 다 0% 인 팀끼리는 얼마나 깎았나로 가른다."""
    if not team or not opp:
        return 0.0, 0.0
    rng, won, dealt, out = random.Random(seed), 0, 0.0, {}
    for _ in range(runs):
        won += (gauntlet if league else battle)(d, team, opp, rng, False, out)[0]
        dealt += out['dealt']
    return won / runs, dealt / runs


def gym_team(d, g, i, gen_of, final):
    """g 세대 i 번째(0부터) 체육관의 상대 [(종, 레벨, 개체값)] — 늘 같은 팀(체육관마다 고정 시드).
    gen_of(종 → 세대)에 든 종 중 그 타입이면서 g 세대까지인 것에서, 마지막은 최종 진화형. 종이 모자라면 겹쳐 쓴다.
    전설·환상처럼 체육관에 안 나올 종은 부르는 쪽이 gen_of 에서 뺀다."""
    t = GYMS[g][i][0]
    pool = sorted(n for n, ts in d['types'].items() if t in ts and n in gen_of and gen_of[n] <= g and n in d['stats'])
    if not pool:
        return []
    rng = random.Random(g * 100 + i)
    # 1세대 1관 Lv12 ~ 8관 Lv61. 지금 가방(2단계 Lv39)으로 1~5관은 쉽고 6~8관은 배틀로 10~25레벨 키워야 이긴다(2026-10-21 실측)
    k, lv = OPP_COUNT[i], 12 + i * 7 + (g - 1) * 5
    ends = [n for n in pool if n in final] or pool
    picks = [rng.choice(pool) for _ in range(k - 1)] + [rng.choice(ends)]
    return [(n, lv + OPP_LV_BONUS + (2 if j == k - 1 else 0), (7 + i,) * 6) for j, n in enumerate(picks)]  # 개체값 1관 7 ~ 8관 14


def duel(d, a, b):
    """a 가 b 를 쓰러뜨리는 데 걸리는 타수 대비 b 가 a 를 쓰러뜨리는 타수 — 1 보다 크면 a 가 유리. 레벨·능력치·개체값·상성을 다 넣은
    한 판 어림(난수·컨디션 없이). 상성 배율만 보던 추림 점수는 Lv55 전설을 Lv79 보다 위에 놓았다(2026-11-25)."""
    ma, mb = Mon(d, *a), Mon(d, *b)

    def hits(x, y):  # x 가 y 를 쓰러뜨리는 타수
        f = best_attack(d, x.n, y.n)[1]
        power, stab = (POWER, 1.5) if f else (STRUGGLE, 1.0)  # 무효면 발버둥
        atk, df = (x.st[1], y.st[2]) if x.st[1] >= x.st[3] else (x.st[3], y.st[4])
        per = ((2 * x.lv / 5 + 2) * power * atk / max(1, df) / 50 + 2) * stab * (f or 1.0) * 0.925
        return y.st[0] / per
    return min(8.0, hits(mb, ma) / hits(ma, mb))


def recommend(d, cands, opp, size=TEAM_MAX, shortlist=12, runs=None, seed=11, league=False):
    """가진 포켓몬 cands [(가방 번호, 종, 레벨[, 개체값…])] 중 opp 에 맞서 가장 나은 팀 [가방 번호]. league 면 opp 는 팀들(연전).
    ① 상대 하나하나와의 일대일(duel) 합으로 shortlist 마리를 추리고(전부 돌리면 느리다) ② 하나씩 더하며 evaluate(이긴 비율,
    깎은 비율)가 가장 오르는 것을 고르고 ③ 한 자리씩 다른 후보로 바꿔 보고 나아지면 바꾼다(두 바퀴) — 한 마리씩 더하면
    앞쪽을 고를 때 뒤에 올 팀원을 모른다."""
    cands = [c for c in cands if c[1] in d['stats'] and c[1] in d['types']]
    flat = sum(opp, []) if league else opp
    if not cands or not flat:
        return []
    pool = sorted(cands, key=lambda c: sum(duel(d, c[1:], x) for x in flat), reverse=True)[:shortlist]
    runs = runs or (100 if league else 60)  # 연전은 40판이면 우연에 맞춰 골라 같은 가방도 20~48%로 흔들렸다 — 100판이면 56%(5세대, 약 5초)
    value = lambda tm: evaluate(d, [x[1:] for x in tm], opp, runs, seed, league)  # noqa: E731
    team = []
    while len(team) < min(size, len(pool)):
        team.append(max((c for c in pool if c not in team), key=lambda c: value(team + [c])))
    best = value(team)
    for _ in range(2):  # 바꾸기 — 다른 후보로, 그리고 순서 맞바꾸기: 상성이 같으면 앞 순서가 먼저 나가 순서만으로도
        changed = False  # 같은 여섯 마리가 25%·55% 로 갈렸다(5세대 사천왕, 2026-11-25). [적용]은 이 순서 그대로 팀에 넣는다.
        tries = [(i, c) for i in range(len(team)) for c in pool if c not in team] + \
                [(i, j) for i in range(len(team)) for j in range(i + 1, len(team))]
        for i, c in tries:
            if isinstance(c, int):
                t2 = list(team)
                t2[i], t2[c] = t2[c], t2[i]
            elif c in team:
                continue
            else:
                t2 = team[:i] + [c] + team[i + 1:]
            v = value(t2)
            if v > best:
                team, best, changed = t2, v, True
        if not changed:
            break
    return [c[0] for c in team]


def selftest():
    # 작은 가짜 데이터: 1 물(11) · 2 불꽃(10) · 3 풀(12) — 물 > 불꽃 > 풀 > 물 · 4 노말(1) · 5 고스트(8) — 서로 무효
    d = build([{'pokemon_id': str(p), 'stat_id': str(s), 'base_stat': '50'} for p in (1, 2, 3, 4, 5) for s in range(1, 7)],
              [{'id': str(p), 'species_id': str(p), 'is_default': '1'} for p in (1, 2, 3, 4, 5)],
              [{'pokemon_id': '1', 'type_id': '11', 'slot': '1'}, {'pokemon_id': '2', 'type_id': '10', 'slot': '1'},
               {'pokemon_id': '3', 'type_id': '12', 'slot': '1'}, {'pokemon_id': '4', 'type_id': '1', 'slot': '1'},
               {'pokemon_id': '5', 'type_id': '8', 'slot': '1'}],
              [{'damage_type_id': a, 'target_type_id': b, 'damage_factor': f} for a, b, f in
               (('11', '10', '200'), ('10', '12', '200'), ('12', '11', '200'), ('10', '11', '50'), ('12', '10', '50'),
                ('11', '12', '50'), ('1', '8', '0'), ('8', '1', '0'))],
              [{'type_id': '11', 'local_language_id': '3', 'name': '물'}, {'type_id': '11', 'local_language_id': '9', 'name': 'Water'}])
    d = json.loads(json.dumps(d))  # 파일로 쓰고 읽은 것과 같게(키가 글자)
    d = {'stats': {int(k): v for k, v in d['stats'].items()}, 'types': {int(k): v for k, v in d['types'].items()},
         'eff': d['eff'], 'tnames': {int(k): v for k, v in d['tnames'].items()}}
    # 우두머리 배수(boost)는 모든 능력치에, HP 배수(hp_x)는 그 위에
    assert Mon(d, 1, 50, (0,) * 6, 1, 1.1).st == [int(x * 1.1) for x in Mon(d, 1, 50).st]
    assert d['types'][1] == [11] and d['stats'][2] == [50] * 6 and d['tnames'][11] == ['물', 'Water']
    f = build([{'pokemon_id': '10091', 'stat_id': '1', 'base_stat': '40'}], [{'id': '10091', 'species_id': '19', 'is_default': '0'}],
              [{'pokemon_id': '10091', 'type_id': '17', 'slot': '1'}], [], [])
    assert f['stats'] == {10091: [40, 0, 0, 0, 0, 0]} and f['types'] == {10091: [17]}  # 리전폼은 그 모습 번호로
    assert factor(d, 11, [10]) == 2.0 and factor(d, 10, [11]) == 0.5 and matchup(d, 1, 2) == 4.0
    assert level(0, 0) == 15 and level(2, 999) == 15 + 24 + 999 // XP_PER_LEVEL and level(1, 10**6) == 27 + XP_LEVEL_CAP
    # 같은 레벨이면 상성이 이긴다 · 시드가 같으면 결과도 같다
    assert win_rate(d, [(1, 30)], [(2, 30)]) > 0.9 and win_rate(d, [(3, 30)], [(2, 30)]) < 0.1
    assert win_rate(d, [(1, 30)], [(2, 30)], seed=3) == win_rate(d, [(1, 30)], [(2, 30)], seed=3)
    won, ev = battle(d, [(3, 30), (1, 30)], [(2, 30)], random.Random(1))
    assert won and ev[0][:4] == ('send', 'foe', 2, 30) and ev[1][:4] == ('send', 'me', 1, 30)  # 불꽃 상대엔 물부터 낸다
    assert ev[-1][0] == 'faint' and ev[-1][1] == 'foe'
    sends = [e for e in ev if e[0] == 'send']  # 컨디션은 판마다 범위 안 · 기록에 실린다 · 공격 기록엔 공격 타입(기술 이름용)
    assert all(len(e) == 7 and COND[0] <= e[5] <= COND[1] and e[6] == e[4] for e in sends) and all(len(e) == 9 for e in ev if e[0] == 'hit')
    assert next(e for e in ev if e[0] == 'hit' and e[1] == 'me')[8] == 11  # 물 포켓몬은 물 기술로
    # 발버둥: 서로 무효(노말·고스트)여도 500턴 교착 없이 끝난다 — 타입 0, 자기 타입 공격보다 약하다
    won, ev = battle(d, [(4, 30)], [(5, 30)], random.Random(2))
    hits = [e for e in ev if e[0] == 'hit']
    assert len(hits) < 200 and all(e[8] == 0 and e[4] > 0 and e[5] == 1.0 for e in hits)
    assert damage(d, Mon(d, 4, 30), Mon(d, 5, 30), random.Random(1))[0] < damage(d, Mon(d, 4, 30), Mon(d, 2, 30), random.Random(1))[0]
    # 교체: 노말이 불꽃을 쓰러뜨린 뒤 고스트가 나오면, 대기 중인 풀로 바꾼다(그 차례를 쓴다) · 다시 나오면 남은 HP 그대로
    won, ev = battle(d, [(4, 30), (3, 30)], [(2, 5), (5, 30)], random.Random(4))
    k = next(j for j, e in enumerate(ev) if e[0] == 'recall')
    assert ev[k][1:] == ('me', 4) and ev[k + 1][:3] == ('send', 'me', 3)
    assert not any(e[0] == 'hit' and e[1] == 'me' and e[2] == 4 and e[3] == 5 for e in ev[:k])  # 물러나기 전엔 고스트를 치지 않았다
    left = [e[6] for e in ev[:k] if e[0] == 'hit' and e[3] == 4]  # 물러날 때 노말의 HP
    back = [e for e in ev[k + 2:] if e[0] == 'send' and e[1] == 'me' and e[2] == 4]  # 풀이 쓰러지면 다시 나와 발버둥
    assert back and back[0][6] == (left[-1] if left else back[0][4])
    # 추천: 불꽃 체육관이면 물을 고른다
    assert recommend(d, [(0, 3, 30), (1, 1, 30), (2, 2, 30)], [(2, 30), (2, 32)], size=1) == [1]
    # 체육관 상대: 늘 같은 팀 · 마지막은 최종 진화형 · 종이 모자라면 겹쳐 쓴다
    gen_of = {1: 1, 2: 1, 3: 1}
    GYMS[99] = [(10, 0)] * 8
    t1 = gym_team(d, 99, 7, gen_of, final={2})
    assert t1 == gym_team(d, 99, 7, gen_of, final={2}) and len(t1) == OPP_COUNT[7] and t1[-1][0] == 2
    assert all(x[0] == 2 for x in t1) and t1[-1][1] == t1[0][1] + 2
    del GYMS[99]
    # 사천왕·챔피언: 늘 같은 팀 · 4명 4마리 + 챔피언 6마리 · 8관보다 강하다 · 연전은 지면 그 판에서 끝
    LEAGUE[99] = [10, 10, 10, 10]
    lt = league_teams(d, 99, gen_of, final={2})
    assert lt == league_teams(d, 99, gen_of, final={2}) and [len(x) for x in lt] == [4, 4, 4, 4, min(CHAMP_COUNT, 1)]
    assert lt[0][0][1] == 12 + 7 * 7 + 98 * 5 - 13 + OPP_LV_BONUS and lt[0][0][2] == (14,) * 6 and lt[4][0][2] == (15,) * 6 and lt[3][0][1] == lt[0][0][1] + 6 and lt[4][0][1] == lt[0][0][1] + 8
    del LEAGUE[99]
    won, ev = gauntlet(d, [(1, 100)], [[(2, 10)], [(2, 10)]], random.Random(2))
    assert won and [e for e in ev if e[0] == 'trainer'] == [('trainer', 0), ('trainer', 1)]
    won, ev = gauntlet(d, [(3, 10)], [[(2, 60)], [(2, 10)]], random.Random(2))
    assert not won and ('trainer', 1) not in ev
    assert league_rate(d, [(1, 100)], [[(2, 10)], [(2, 10)]]) == 1.0
    # 추천용 점수 — 끝까지 못 이겨도(이긴 비율 0) 쓰러뜨린 상대 비율로 팀을 견줄 수 있다
    assert evaluate(d, [(1, 100)], [[(2, 10)], [(2, 10)]], league=True) == (1.0, 1.0)
    w, dealt = evaluate(d, [(1, 40)], [[(2, 30)], [(3, 100)]], league=True)  # 불꽃은 잡고 풀(Lv100)에 진다
    assert w == 0.0 and 0.5 <= dealt < 0.75, (w, dealt)  # 첫 판은 이겼다 — 둘째 판에서 깎은 만큼 더
    w, dealt = evaluate(d, [(3, 20)], [(1, 60, (0,) * 6, 10)])  # HP 10배 보스 — 못 이겨도 깎은 만큼은 센다
    assert w == 0.0 and 0 < dealt < 1, (w, dealt)
    assert duel(d, (1, 50), (2, 50)) > 1 > duel(d, (2, 50), (1, 50)) and duel(d, (1, 80), (1, 50)) > duel(d, (1, 50), (1, 80))
    assert all(len(v) == 4 for v in LEAGUE.values()) and sorted(LEAGUE) == list(range(1, 10))
    assert all(len(v) == 8 for v in GYMS.values()) and sorted(GYMS) == list(range(1, 10))
    print('battle selftest ok')


if __name__ == '__main__':
    selftest()
