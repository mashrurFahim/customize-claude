import type { EngineInterface } from 'claude-code'

import type { SlotEvent, SlotUi } from '../band/slots'
import { moduleOn } from '../core/config'
import { BAD, INFO } from '../core/palette'
import { log } from '../core/log'
import { runFlow } from '../core/platform'
import { flow, shared } from '../core/state'

// The 'context meter' slot of the band (module: meter). Replaces the cache-clock and handoff mods.
//   142K / 150K · cache warm 38m            (the cache timer, 5 min or 1 h, comes from the log)
// flow.py does the reading (`flow meter`: tokens, last reply time, cache TTL, limits), so this
// module has no transcript parser. A Hand off button shows at the soft limit, or when a chat over
// cold_handoff (100K) has gone cold; it runs `flow handoff`, the same path as the Stop hook's relay
// (a Handoff into the note, then relay; a chat with no note gets one first). It is the one cold-chat
// offer (the prompt hook makes none). The Stop hook stays the automatic model-written handoff at the
// soft and hard limits.

type Info = { tokens: number; when: number; ttl: number; limit: number; cold: number; note: boolean; closed: boolean }

const REDRAW_MS = 15_000

let info: Info | null = null
let cwdNow = ''

const K = (n: number) => `${Math.round(n / 1000)}K`
const mins = (ms: number) => {
  const m = Math.max(1, Math.round(Math.abs(ms) / 60_000))
  return m >= 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${m}m`
}

const cwdArgs = () => (cwdNow ? ['--cwd', cwdNow] : [])

/** Reads the chat's numbers from flow.py. A failure keeps the last ones. */
async function refresh($: EngineInterface) {
  cwdNow = await $.session.cwd().catch(() => cwdNow)
  const r = await flow($, ['meter', ...cwdArgs()])
  if (r.exitCode !== 0) return
  try {
    const d = JSON.parse(r.stdout.trim()) as Info
    if (typeof d.tokens === 'number') info = d
  } catch {
    // Keep what was there.
  }
}

function redraw($: EngineInterface) {
  try {
    $.ui.invalidate('ui.render')
  } catch {
    // The next tick redraws.
  }
}

/** The band slot: the meter line, with Hand off at the limit or for a big cold chat. */
export async function slot($: EngineInterface, e: SlotEvent, ui: SlotUi) {
  if (!moduleOn('meter') || !info || !info.tokens || e.props.isWorking) return null
  const { Box, Text, Button } = ui
  const now = await $.clock.now()
  const left = info.when ? info.when + info.ttl * 1000 - now : 0
  const isCold = !!info.when && left <= 0
  const atLimit = info.limit > 0 && info.tokens >= info.limit
  const bigCold = isCold && info.cold > 0 && info.tokens >= info.cold
  const offer = !info.closed && (atLimit || bigCold)
  const cache = !info.when ? '' : isCold ? ` · cache cold ${mins(left)}` : ` · cache warm ${mins(left)}`
  const size = info.limit > 0 ? `${K(info.tokens)} / ${K(info.limit)}` : K(info.tokens)
  const color = atLimit ? BAD : isCold ? INFO : undefined
  return (
    <Box flexDirection="row" alignItems="center" justifyContent="space-between" gap={1}>
      <Text color={color} dimColor={!color}>
        {size}
        {cache}
        {atLimit ? ' · at the limit' : bigCold ? ` · a message now re-writes ${K(info.tokens)}` : ''}
      </Text>
      {offer ? <Button key="meter-handoff" label="Hand off" variant="primary" onPress={() => undefined} /> : null}
    </Box>
  )
}

export async function start($: EngineInterface) {
  // /handoff may belong to another plugin (mattpocock-skills has one): the engine refuses it, and
  // that must not stop the meter. /flow-handoff is always ours.
  const desc = 'Hand this chat off to a fresh one now (no model call): the same path as the token-limit relay'
  for (const name of ['flow-handoff', 'handoff'])
    await $.command.register({ name, description: desc, immediate: true }).catch(() => undefined)
  await refresh($)
  $.clock.every(REDRAW_MS, () => redraw($))
}

/** After every turn: new numbers. */
export async function turn($: EngineInterface) {
  await refresh($)
}

/** Hand off now. Returns the line to show the user. */
export async function handoffNow($: EngineInterface) {
  const r = await runFlow($, shared.ctx, ['handoff', ...cwdArgs()], 60_000)
  const out = `${r.stdout}\n${r.stderr}`.trim().split('\n').slice(-3).join(' ')
  if (r.exitCode !== 0) {
    log($, `handoff failed: ${out}`)
    return `Hand off failed: ${out || 'see flow.log'}`
  }
  return out || 'Handed off: a fresh chat takes over this note.'
}
