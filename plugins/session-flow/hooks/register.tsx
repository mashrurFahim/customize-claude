import type { Register } from 'claude-code'

import { installBand } from './band/band'
import { loadModules } from './core/config'
import { log } from './core/log'
import { flowContext } from './core/platform'
import { shared } from './core/state'
import { begin as startFlow, afterTurn as turnFlow } from './modules/flow'
import { handoffNow, start as startMeter, turn as turnMeter } from './modules/meter'
import { jobsPrompt } from './pane/jobs'
import { registerPane, startPane } from './pane/pane'
import { todoTool } from './pane/todo'

// Only wiring. The engine allows one handler per event without a matcher, and it follows `$`
// only into functions declared or imported here, so each module exports start/turn/tool
// functions and this file calls them in order. A module switched off in config.json
// (modules.<name>) is still called and does nothing.
export const register: Register = (on, options) => {
  installBand(on)
  registerPane(on)

  on('session.start', async ($, e, next) => {
    shared.ctx = await flowContext($)
    await loadModules($)
    await startFlow($, options).catch(err => log($, `flow: ${String(err)}`))
    await startMeter($).catch(err => log($, `meter: ${String(err)}`))
    await startPane($, options).catch(err => log($, `pane: ${String(err)}`))
    return next(e)
  })

  // flow.py writes the pending file during a turn: look right after it, not only on the timer.
  on('turn.complete', async ($, e, next) => {
    if (!e.agentId) {
      await loadModules($) // a Settings change made in another chat
      await turnFlow($)
      await turnMeter($).catch(() => undefined)
    }
    return next(e)
  })

  // One unfiltered tool.call (Bash has its own, in the pane): the main chat's to-do tools feed
  // the Task tab's to-do list.
  on('tool.call', async ($, e, next) => (await todoTool($, e, next)) as never)

  // Meter: /handoff relays now; the band's Hand off button does the same. It is the one
  // cold-cache handoff path.
  for (const command of ['flow-handoff', 'handoff']) on('command.run', { command }, async $ => ({ text: await handoffNow($) }))
  on('ui.press', { plugin: 'session-flow', element: 'meter-handoff' }, async ($, e) => {
    $.ui.toast(await handoffNow($))
    return { element: e.element }
  })

  // The pane (Task tab) opens on a flow message.
  on('prompt.submit', async ($, e, next) => {
    await jobsPrompt($, String(e.text ?? ''))
    return next(e)
  })
}
