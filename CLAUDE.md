<!-- 지도: 완료 = 머지하고 반영까지, 다시 켤 필요가 있는지 말한다 | 작업은 워크트리에서 PR, 살아 있는 트리는 `git switch -C main origin/main`(pull 금지) | 로컬 수치 필터가 있는 PC는 그 수치를 커밋하지 않고, 시험은 저장소 수치 사본으로 | 화면은 가상 터미널(24×62)로 직접 확인한다 -->
# working_place — 작업 방식

Claude Code mods 저장소(`pane-tools`: `/mods` 허브·피드·메모·테트리스·포켓몬, `long-run-watch`). 기능·조작·규칙 설명은 `README.md`, 남은 확인 거리는 `docs/todo.md`.

## 항상 지킬 것

- 답은 한국어로. 작은 결정은 추천안으로 바로 진행하고 불필요한 질문은 하지 않는다.
- **완료 = 머지하고 반영까지.** 브랜치 커밋에서 멈추지 않는다. 끝나면 사용자가 허브·화면을 다시 켤 필요가 있는지 없는지 말한다.
- 포켓몬 기능을 제안하기 전에 사용자 메모리의 '거절된 아이디어' 목록(있으면)을 먼저 읽고, 거기 있는 건 다시 제안하지 않는다.
- 작업이 끝나면 워크트리·백그라운드 셸을 정리한다.

## PR 흐름

저장소의 작업 트리 = 지금 실행 중인 mods다(세션이 이 폴더에서 플러그인을 불러온다). 그래서 **작업 트리에서 직접 고치지 않는다.**

1. 워크트리를 만든다: `git fetch -q && git worktree add -q ../working_place-<이름> -b <브랜치> origin/main`
   (Claude Code `EnterWorktree` 로 `.claude/worktrees/` 아래에 만들어도 된다 — gitignore 돼 있어 autopull 을 막지 않는다.)
2. 고친다. `pane-tools/.claude-plugin/plugin.json` 의 patch 버전을 +1 하고, 필요하면 `README.md`(Controls·규칙)와 `docs/todo.md` 를 갱신한다.
3. 시험(아래) → 커밋 전 점검 → commit → push → `gh pr create` → `gh pr merge <브랜치> --merge` → `gh api -X DELETE repos/Shin-junyeob/working_place/git/refs/heads/<브랜치>`
4. `git worktree remove …`, `git branch -D <브랜치>`, 그다음 작업 트리를 **반드시** `git fetch -q && git switch -q -C main origin/main` 으로 맞춘다.
   `git pull` 은 쓰지 않는다 — 옛 커밋을 거치는 몇 초 사이에 허브가 옛 `hub.py` 로 재시작해 갇힌 적이 있다.
5. 허브·포켓몬 화면은 `bin/*.py` 가 바뀌면 5초 뒤 스스로 재시작한다 → 보통 사용자는 다시 열 필요 없다.

자동 업데이트: `install.sh --auto-pull` 을 한 PC 는 cron 이 10분마다 `extras/autopull.sh` 를 돌린다(로그 `~/.claude/pane-tools/autopull.log`). 커밋 안 한 수정·안 올린 커밋이 있으면 받지 않는다.

## 시험

```sh
cd pane-tools/bin && python3 pokemon.py --selftest && python3 hub.py --selftest   # _battle.py·_place.py 에도 selftest 가 있다
claude plugin test pane-tools                                                      # 저장소 루트에서
```

**로컬 수치 필터가 있는 PC**(`.git/info/attributes` 에 `pane-tools/bin/pokemon.py filter=…`)에서는 작업 트리의 `pokemon.py` 수치가 저장소와 달라 selftest 가 실패한다. 이때는 clean 필터를 거친 사본에서 시험한다:

```sh
T=<임시 폴더>/t30; mkdir -p $T; cp -R pane-tools/bin $T/
python3 <필터의 clean 명령> < pane-tools/bin/pokemon.py > $T/bin/pokemon.py
(cd $T/bin && python3 pokemon.py --selftest && python3 hub.py --selftest)
```

### 커밋 전 점검

- `git diff | grep -E "^[+-](ENCOUNTER_EVERY|STAGE_XP|EGG_)"` 가 **비어 있어야** 한다 — 로컬 수치가 커밋에 섞이면 안 된다.
- 로컬 필터가 있는 PC 는 머지 뒤 작업 트리의 `pokemon.py` 가 여전히 로컬 수치인지(필터가 살아 있는지) 확인한다.
- 공개 저장소다: 비밀값·개인 경로·토큰이 diff 에 없는지 grep 한다.

## 화면 확인 = 가상 터미널

실제 ③ 패널 크기(24줄×62칸)의 가상 터미널로 띄워 본다. `uv run --with pyte` 로 `pty.fork` → 자식에서 아래 `kitty_run.py` 실행 → `pyte.Screen(62, 24)` 에 출력을 먹이고 키를 써 넣은 뒤 `scr.display` 를 찍는다.

```python
# kitty_run.py <bin 폴더> — 그래픽 감지를 Kitty 로 고정하고 pokemon.py 를 띄운다
import os, sys, runpy
binp = sys.argv[1]; sys.path.insert(0, binp)
import _gfx
_gfx.kitty_ok = lambda: True; _gfx.sixel_ok = lambda: False; _gfx.cell_px = lambda: (10, 22)
sys.argv = ['pokemon.py']; runpy.run_path(os.path.join(binp, 'pokemon.py'), run_name='__main__')
```

- `HOME` 은 실제 저장 파일(`~/.claude/pane-tools/pokemon.json`·`settings.json`)을 **복사한** 임시 폴더로 — 실제 저장 파일은 건드리지 않는다. `TERM=xterm-256color`.
- pyte 에 넣기 전 Kitty 그래픽 조각(`\x1b_ … \x1b\\`)은 지운다.
- 키는 application 모드: ↑ `\x1bOA` ↓ `\x1bOB` → `\x1bOC` ← `\x1bOD`. 휠: `b'\x1b[M' + bytes([32+64(위) 또는 32+65(아래), 32+x, 32+y])`.
- macOS ncurses 6.0: 휠 아래는 `REPORT_MOUSE_POSITION` 으로 온다(mousemask 에 그 비트가 있어야 함).
- cmux terminfo 의 `rep` 때문에 여러 바이트 글자가 깨진다 — `memo.py` 는 `TERMINFO` 를 빼고 실행한다.
- pyte 는 `CSI n S`(위로 스크롤)를 모른다 — 목록이 크게 바뀌면 curses 가 스크롤 영역을 밀어 올려 갱신해서 옛 줄이 남아 보인다. 먹이기 전에 `\x1b[nS` 를 '스크롤 영역 맨 아래로 가서 `\x1bD` n 번'으로 바꿔 넣는다(실제 터미널은 문제없음).
- 그림 자체(Kitty·Sixel)는 가상 터미널로 못 본다 — 배치만 확인하고, 그림은 `docs/todo.md` 에 '실제 화면 확인' 으로 남긴다.

## 기타

- 위험 명령 차단 훅이 있는 환경에선 `$(…)` 나 `rm -rf` 경로가 섞인 한 줄 명령이 오탐으로 막힐 수 있다 → 스크립트 파일이나 python `shutil` 로 한다.
