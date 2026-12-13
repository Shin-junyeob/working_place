import type { EngineInterface, Register } from 'claude-code'

// /mods 하나로 들어가는 모드 허브 — bin/hub.py 가 세션의 컨텍스트·비용 게이지와 bin/ 의 도구 버튼(memo, tetris, pokemon …)을 띄운다.
// 어디에 띄울지는 사용자가 /config 에서 고른다(userConfig): tmux 패널 · 새 터미널 창 · 사용자 명령(cmux·wezterm·zellij …).
// 메모는 bin/memo.py 가 받는 세션의 수신함 pane-tools/inbox/<sessionId>.json 에 [{id, text}] 로 쌓고,
// 받는 세션의 이 mod 가 읽어 $.prompt.submit 으로 넣는다 — 작업 중이면 엔진이 한가해질 때까지 기다렸다 넣는다.
// 게이지는 각 세션의 이 mod 가 pane-tools/usage/<sessionId>.json 에 적어 둔 값을 허브가 읽는다.
// 글자는 pane-tools/settings.json 의 lang(허브의 [ 한/EN ] 버튼)을 따른다.
const SHELLS = new Set(['bash', 'sh', 'zsh'])
// 게임이 키우기 전 높이를 적어 두는 tmux 패널 옵션 — 게임이 도중에 갈아 끼워져도 다음 도구가 되돌린다
const HEIGHT_OPT = '@pt_h'
const TICK_MS = 2000

export type Msg = { id: number; text: string }

// 아직 안 넣은 메시지만, 오래된 순으로 — 기준은 마지막으로 넣은 id ($.fs 에 삭제가 없어 파일을 비우지 못한다)
export function pending(msgs: Msg[], last: number): Msg[] {
  return msgs.filter(m => m.id > last).sort((a, b) => a.id - b.id)
}

export function compose(msgs: Msg[]): string {
  return msgs.map(m => m.text.trim()).filter(Boolean).join('\n\n')
}

// 갈아 끼워도 되는 패널인가 — 빈 셸이거나, 이 mod 가 띄운 도구(mark = <플러그인>/bin/)일 때만. 사용자가 돌리는 python 작업은 죽이지 않는다
export function canReplace(current: string, startCommand: string, mark: string): boolean {
  return SHELLS.has(current) || startCommand.includes(mark)
}

export type Opts = { launcher: string; tmuxTarget: string; followPane: string; command: string; feedTarget?: string }
export type Where = { tmux: boolean; wsl?: string; mac: boolean }

// 셸에 한 덩어리로 넘길 수 있게 작은따옴표로 감싼다
export const shq = (s: string) => `'${s.replace(/'/g, `'\\''`)}'`

// 허브를 어떻게 띄울지 — 실행할 argv 와, 정해진 tmux 패널을 갈아 끼우는 경우 그 패널(slot)
export function plan(o: Opts, cmd: string, w: Where): { argv: string[]; slot?: string } | { error: 'nocmd' } {
  const mode = o.launcher === 'tmux' || o.launcher === 'window' || o.launcher === 'command' ? o.launcher : w.tmux ? 'tmux' : 'window'
  if (mode === 'command') {
    if (!o.command.includes('{cmd}')) return { error: 'nocmd' }
    return { argv: ['bash', '-lc', o.command.split('{cmd}').join(shq(cmd))] }
  }
  if (mode === 'tmux') {
    if (o.tmuxTarget) return { argv: ['tmux', 'respawn-pane', '-k', '-t', o.tmuxTarget, `${cmd}; exec bash`], slot: o.tmuxTarget }
    return { argv: ['tmux', 'split-window', '-h', '-l', '45%', cmd] } // 허브를 닫으면 패널도 닫힌다
  }
  if (w.wsl) return { argv: ['wt.exe', '-w', 'new', 'wsl.exe', '-d', w.wsl, '-e', 'bash', '-lc', cmd] }
  if (w.mac) return { argv: ['osascript', '-e', `tell application "Terminal" to do script ${JSON.stringify(cmd)}`] }
  return { argv: ['x-terminal-emulator', '-e', 'bash', '-lc', cmd] }
}

const home = async ($: EngineInterface) => (await $.env.get('HOME')) ?? '/tmp'

// 한/영 — 허브의 [ 한/EN ] 버튼이 적는 설정을 읽는다
async function L($: EngineInterface, ko: string, en: string) {
  try {
    return JSON.parse(await $.fs.read(`${await home($)}/.claude/pane-tools/settings.json`)).lang === 'en' ? en : ko
  } catch {
    return ko
  }
}

// 허브의 [ 설정 ] 이 같은 파일에 적은 띄울 곳 — /mods 마다 읽어 /config 값보다 먼저 쓴다(다시 불러올 필요 없게)
const PLACE = ['launcher', 'tmuxTarget', 'followPane', 'command', 'feedTarget'] as const
export async function prefs($: EngineInterface): Promise<Partial<Opts>> {
  try {
    const s = JSON.parse(await $.fs.read(`${await home($)}/.claude/pane-tools/settings.json`))
    return Object.fromEntries(PLACE.filter(k => typeof s[k] === 'string').map(k => [k, s[k]]))
  } catch {
    return {}
  }
}

let busy = false
async function deliver($: EngineInterface) {
  if (busy) return
  busy = true
  try {
    const sid = await $.session.id()
    const base = `${await home($)}/.claude/pane-tools/inbox/${sid}`
    if (!(await $.fs.exists(`${base}.json`))) return
    let msgs: Msg[]
    try {
      msgs = JSON.parse(await $.fs.read(`${base}.json`))
    } catch {
      return // 메모장이 쓰는 도중이면 다음 틱에
    }
    const key = `last:${sid}`
    const todo = pending(msgs, ((await $.store.get(key)) as number | undefined) ?? 0)
    const top = todo.at(-1)?.id
    if (top === undefined) return
    const last = ((await $.store.get(key)) as number | undefined) ?? 0
    // 기준을 먼저 올린다 — 다시 불러온 뒤 타이머가 겹쳐도 두 번 넣지 않게
    await $.store.set(key, top)
    const text = compose(todo)
    // 한가해져 실제로 들어간 뒤에야 확인 파일을 쓴다 — 메모장의 '✓ 전달했습니다' 가 거짓이 되지 않게
    const r = text ? await $.prompt.submit({ text, asUser: true }) : undefined
    if (r?.drop !== undefined) {
      await $.store.set(key, last) // 거절됐으면 되돌려 다음 틱에 다시 넣는다
      $.ui.toast(`${await L($, '메모를 넣지 못해 다시 시도합니다', 'Could not deliver the memo, retrying')}: ${r.drop}`)
      return
    }
    await $.fs.write(`${base}.ack`, String(top))
  } finally {
    busy = false
  }
}

// 설정대로 허브를 띄우고, 사용자에게 보일 한 줄을 돌려준다
async function openHub($: EngineInterface, o: Opts) {
  const root = $.plugin.root
  const mark = `${root}/bin/`
  let cmd = `python3 ${shq(`${root}/bin/hub.py`)} --session ${await $.session.id()}`
  if (o.followPane) cmd += ` --follow-pane ${shq(o.followPane)}`
  const where: Where = {
    tmux: (await $.process.run(['tmux', 'has-session']).catch(() => ({ exitCode: 1 }))).exitCode === 0,
    wsl: await $.env.get('WSL_DISTRO_NAME'),
    mac: (await $.process.run(['uname', '-s']).catch(() => ({ stdout: '' }))).stdout.trim() === 'Darwin',
  }
  const p = plan(o, cmd, where)
  if ('error' in p) return L($, '사용자 명령에 {cmd} 자리가 없습니다 — /config 의 pane-tools command 를 확인해 주세요',
    'The custom command has no {cmd} placeholder — check pane-tools "command" in /config')
  if (p.slot) {
    const info = await $.process.run(['tmux', 'display', '-p', '-t', p.slot, '#{pane_current_command}\t#{pane_start_command}'])
    // 물어보는 것 자체가 실패하면 패널이 바쁜 게 아니라 tmux 에 못 닿은 것 — 소켓 파일이 지워지면 이렇다(2026-10-21 실제로 겪음)
    if (info.exitCode !== 0) return L($, `tmux 패널 ${p.slot} 에 연결할 수 없습니다: ${info.stderr.trim()} — 패널 이름을 확인하거나, 소켓이 사라졌다면 셸에서 pkill -USR1 -o -x tmux 로 되살리세요.`,
      `Cannot reach tmux pane ${p.slot}: ${info.stderr.trim()} — check the pane name, or if the socket vanished run pkill -USR1 -o -x tmux.`)
    const [cur = '', start = ''] = info.stdout.trim().split('\t')
    if (!canReplace(cur, start, mark)) return L($, `패널 ${p.slot} 에서 ${cur || '다른 프로그램'}이 돌고 있어 열지 않았습니다. 끝낸 뒤 다시 입력해 주세요.`,
      `Pane ${p.slot} is running ${cur || 'another program'}, so the hub was not opened. Try again when it finishes.`)
    const h = (await $.process.run(['tmux', 'show', '-pv', '-t', p.slot, HEIGHT_OPT])).stdout.trim()
    if (h) {
      await $.process.run(['tmux', 'resize-pane', '-t', p.slot, '-y', h])
      await $.process.run(['tmux', 'set', '-pu', '-t', p.slot, HEIGHT_OPT])
    }
  }
  const r = await $.process.run(p.argv).catch((e: unknown) => ({ exitCode: 1, stderr: String(e) }))
  if (r.exitCode !== 0) return `${await L($, '모드 허브를 열지 못했습니다', 'Could not open the mods hub')} (${p.argv[0]}): ${r.stderr.trim()}`
  return (await L($, '모드 허브를 띄웠습니다.', 'Opened the mods hub.')) + (await openFeed($, o.feedTarget, root))
}

// 세션 활동 피드를 지정한 tmux 패널에도 — 빈 셸일 때만 띄우고, 이미 피드가 돌면 그대로(스크롤을 잃지 않게), 다른 건 건드리지 않는다
async function openFeed($: EngineInterface, target: string | undefined, root: string) {
  if (!target) return ''
  const info = await $.process.run(['tmux', 'display', '-p', '-t', target, '#{pane_current_command}\t#{pane_tty}'])
  const [cur = '', tty = ''] = info.stdout.trim().split('\t')
  if (info.exitCode !== 0 || !SHELLS.has(cur)) return '' // 패널이 없거나 다른 프로그램
  // respawn 으로 띄운 피드는 겉의 bash -c 가 보여 tmux 가 'bash' 라고 한다 — 그 tty 에 feed.py 가 도는지 직접 본다
  const ps = await $.process.run(['ps', '-t', tty, '-o', 'args='])
  if (ps.stdout.includes('feed.py')) return ''
  const r = await $.process.run(['tmux', 'respawn-pane', '-k', '-t', target, `python3 ${shq(`${root}/bin/feed.py`)}; exec bash`])
  return r.exitCode === 0 ? L($, ` 피드도 ${target} 에 띄웠습니다.`, ` Also opened the feed in ${target}.`) : ''
}

// 허브 게이지용 — 컨텍스트·비용·사용 한도를 2초마다, 바뀌었을 때만 적는다.
// gained: 컨텍스트 토큰이 늘어난 만큼의 누적(압축으로 줄면 무시하고 다시 늘면 또 센다) — pokemon 모드의 경험치.
// 다시 불러와도 이어지게 $.store 에 두고, 불러온 직후 첫 값은 기준으로만 삼는다(두 번 세지 않게).
let lastUsage = ''
let lastTokens: number | undefined
let gained: number | undefined
export function grow(prev: number | undefined, now: number | undefined): number {
  return prev !== undefined && now !== undefined && now > prev ? now - prev : 0
}
// 서브에이전트(Agent 도구·워크플로) 몫 — 메인 컨텍스트에 안 들어와 0으로 세던 것(서브에이전트를 많이 쓰는 세션에서 메인의 2배 넘게 빠졌다,
// 2026-12-13 사용자: 그대로 더한다). 메인과 같은 기준: 그 에이전트의 요청 입력이 직전 요청보다 늘어난 만큼, 첫 요청은 기준으로만.
type StepUsage = { input_tokens: number; cache_read_input_tokens: number; cache_creation_input_tokens: number }
export function agentGrow(last: Map<string, number>, id: string, u: StepUsage): number {
  const now = u.input_tokens + u.cache_read_input_tokens + u.cache_creation_input_tokens
  const add = grow(last.get(id), now)
  last.set(id, now) // ponytail: 끝난 에이전트도 남는다 — 세션 하나에 수백 개라 그대로 둔다
  return add
}
const agentIn = new Map<string, number>()
let agentGain = 0
async function writeUsage($: EngineInterface) {
  const u = await $.session.usage()
  const sid = await $.session.id()
  gained ??= ((await $.store.get(`gain:${sid}`)) as number | undefined) ?? 0
  const add = grow(lastTokens, u.context.tokens) + agentGain
  agentGain = 0
  lastTokens = u.context.tokens ?? lastTokens
  if (add) {
    gained += add
    await $.store.set(`gain:${sid}`, gained)
  }
  const text = JSON.stringify({ context: u.context, cost: u.cost?.usd ?? null, rateLimits: u.rateLimits, gained })
  if (text === lastUsage) return
  lastUsage = text
  await $.fs.write(`${await home($)}/.claude/pane-tools/usage/${sid}.json`, text)
}

// 실제로 내보낸 일 — 성공한 Bash 명령 중 git push · gh pr create/merge · 배포 스크립트를 pane-tools/ships/<ms>_<세션>.json 에
// 하나씩 남기고, pokemon 모드가 날짜별로 센다(일한 보상·주간 과제). 전엔 세션 요약 글의 낱말만 봐서 요약이 "main에 올렸습니다"로
// 바뀌자 하루 내내 push 하고도 0이었다(2026-11-26 사용자). $.fs 에 이어 쓰기가 없고 세션 여럿이 함께 쓰니 한 건 한 파일.
const SEP = /&&|\|\||;|\||\n/
export function shipKind(command: string): 'push' | 'pr' | 'deploy' | undefined {
  for (const seg of command.split(SEP)) {
    const head = /^\s*(?:\w+=\S*\s+)*(?:timeout\s+\S+\s+)?/.source  // 명령 맨 앞에서만 — echo "git push 하세요" 는 아니다
    if (new RegExp(head + 'git(?:\\s+-[Cc]\\s+\\S+)*\\s+push\\b').test(seg) && !/--dry-run|\s-n\b/.test(seg)) return 'push'
    if (new RegExp(head + 'gh\\s+pr\\s+(?:create|merge)\\b').test(seg)) return 'pr'
    const t = seg.trim().replace(/^(?:\w+=\S*\s+)+/, '').split(/\s+/)
    const runner = ['bash', 'sh', 'zsh', 'python3', 'python', 'node'].includes(t[0] ?? '') ? t[1] : t[0]
    const word = ['npm', 'yarn', 'pnpm', 'bun'].includes(t[0] ?? '') ? (t[1] === 'run' ? t[2] : t[1]) : t[1]
    if (/deploy/i.test((runner ?? '').split('/').pop() ?? '') || /^deploy(?::[\w-]+)?$/i.test(word ?? '')) return 'deploy'
  }
  return undefined
}

export const register: Register = (on, options) => {
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const r = await next(e)
    const kind = e.run_in_background ? undefined : shipKind(e.command)  // 백그라운드는 끝났는지 모른다
    if (kind && !r.deny && !r.isError) {
      // 기록이 실패해도 도구 결과는 그대로 — 기다리지도 않는다
      void (async () => $.fs.write(`${await home($)}/.claude/pane-tools/ships/${await $.clock.now()}_${await $.session.id()}.json`,
        JSON.stringify({ kind })))().catch(() => undefined)
    }
    return r
  }).catch(($, e, next) => next(e))  // 이 훅이 실패해도 Bash 는 그대로 돈다(이미 돌았으면 그 결과)

  const o: Opts = {
    launcher: String(options.launcher ?? 'auto'),
    tmuxTarget: String(options.tmuxTarget ?? ''),
    followPane: String(options.followPane ?? ''),
    command: String(options.command ?? ''),
    feedTarget: String(options.feedTarget ?? ''),
  }
  on('session.start', async ($, e, next) => {
    // immediate: 작업 중에도 기다리지 않고 바로 연다 (/reload-plugins 처럼)
    await $.command.register({ name: 'mods', description: '모드 허브 열기 · Open the mods hub (gauges, memo, games)', immediate: true })
    $.clock.every(TICK_MS, () => {
      void deliver($)
      void writeUsage($).catch(() => undefined)
    })
    return next(e)
  })

  on('turn.step', async function* ($, e, next) {
    const r = yield* next(e)
    if (e.agentId && r?.usage) agentGain += agentGrow(agentIn, e.agentId, r.usage) // 메인 루프는 writeUsage 가 컨텍스트로 센다
    return r
  })

  on('command.run', { command: 'mods' }, async $ => ({ text: await openHub($, { ...o, ...(await prefs($)) }) }))
}
