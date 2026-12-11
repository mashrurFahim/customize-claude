import { atom, read, update } from 'claude-code'
import type { EngineInterface } from 'claude-code'

import type { SlotUi } from '../band/slots'
import { log } from '../core/log'
import { ACCENT, GOOD, wrapLines } from './common'

// This chat's to-do list in the Task tab, under this chat's row in the job (jobs.tsx draws it).
// It mirrors the main chat's own to-do tools (TodoWrite, TaskCreate, TaskUpdate) into $.state, so
// a reload of the pane keeps it. One fold (open by default); done steps struck through, the
// current one bold. Nothing is saved to disk and no tool of its own is registered.

type Status = 'pending' | 'in_progress' | 'completed'
type Step = { text: string; status: Status; id?: string }

const STATUSES: readonly Status[] = ['pending', 'in_progress', 'completed']
// The desktop app's own plan tool (update_plan: items, advance, done, start) feeds the list too.
const PLAN_TOOL = /(^|__)update_plan$/
const MIRRORED = new Set(['TodoWrite', 'TaskCreate', 'TaskUpdate'])
const isMirrored = (tool: string) => MIRRORED.has(tool) || PLAN_TOOL.test(tool)
const NO_PLAN = 'No to-do list yet.'

const todoAtom = atom({ plugin: 'session-flow', key: 'todo' } as const, [] as Step[])
const foldAtom = atom({ plugin: 'session-flow', key: 'todoFolded' } as const, false)

const oneLine = (t: string) => t.replace(/\s+/g, ' ').trim()
const isStatus = (v: unknown): v is Status => typeof v === 'string' && (STATUSES as readonly string[]).includes(v)

/** The new list after one to-do tool call; null when the call changes nothing. Pure, for tests. */
export function nextTodo(cur: Step[], tool: string, args: Record<string, unknown>, result: unknown): Step[] | null {
  if (tool === 'TodoWrite') {
    const todos = Array.isArray(args.todos) ? (args.todos as unknown[]) : []
    const steps: Step[] = []
    for (const t of todos) {
      const o = (t && typeof t === 'object' ? t : {}) as Record<string, unknown>
      const text = typeof o.content === 'string' ? oneLine(o.content) : ''
      if (text) steps.push({ text, status: isStatus(o.status) ? o.status : 'pending' })
    }
    return steps
  }
  if (PLAN_TOOL.test(tool)) {
    let steps = cur
    if (Array.isArray(args.items)) {
      steps = []
      for (const t of args.items as unknown[]) {
        const o = (t && typeof t === 'object' ? t : {}) as Record<string, unknown>
        const text = typeof o.content === 'string' ? oneLine(o.content) : ''
        if (text) steps.push({ text, status: isStatus(o.status) ? o.status : 'pending' })
      }
    } else {
      steps = cur.map(st => ({ ...st }))
      const set = (n: unknown, status: Status) => {
        const k = typeof n === 'number' ? n - 1 : -1
        if (steps[k]) steps[k]!.status = status
      }
      if (args.advance === true) {
        const k = steps.findIndex(st => st.status === 'in_progress')
        if (k >= 0) steps[k]!.status = 'completed'
        const next = steps.findIndex((st, j) => j > k && st.status === 'pending')
        if (next >= 0) steps[next]!.status = 'in_progress'
      }
      if (Array.isArray(args.done)) for (const n of args.done) set(n, 'completed')
      if (args.start !== undefined) set(args.start, 'in_progress')
    }
    return steps
  }
  // A list whose every step is done gives way to the next one.
  const open = cur.length && cur.every(st => st.status === 'completed') ? [] : cur
  if (tool === 'TaskCreate') {
    const text = typeof args.subject === 'string' ? oneLine(args.subject) : ''
    if (!text) return null
    const out = ((result ?? {}) as { task?: { id?: unknown } }).task
    const id = typeof out?.id === 'string' ? out.id : undefined
    return [...open, { text, status: 'pending', ...(id ? { id } : {}) }]
  }
  if (tool !== 'TaskUpdate') return null
  const id = typeof args.taskId === 'string' ? args.taskId : ''
  const i = cur.findIndex(st => st.id === id)
  const subject = typeof args.subject === 'string' ? oneLine(args.subject) : ''
  if (args.status === 'deleted') return i >= 0 ? cur.filter((_, k) => k !== i) : null
  const status = isStatus(args.status) ? args.status : undefined
  if (i < 0) return subject ? [...open, { text: subject, status: status ?? 'pending', id }] : null
  const all = [...cur]
  all[i] = { ...all[i]!, ...(subject ? { text: subject } : {}), ...(status ? { status } : {}) }
  return all
}

/** tool.call on the main chat (register.tsx): run the call, then mirror a to-do tool. */
export async function todoTool($: EngineInterface, e: any, next: (e: any) => unknown): Promise<unknown> {
  const tool = String(e.tool ?? '')
  if (e.agentId || !isMirrored(tool)) return next(e)
  const r = await next(e)
  const res = (r as { result?: unknown; isError?: boolean; deny?: string } | undefined) ?? {}
  if (!res.deny && !res.isError) {
    try {
      const steps = nextTodo(await read($, todoAtom), tool, e as Record<string, unknown>, res.result)
      if (steps) await update($, todoAtom, () => steps)
    } catch (err) {
      log($, `to-do ${tool}: ${String(err)}`)
    }
  }
  return r
}

/** The fold's press (todo-fold). True when it was one. */
export async function pressTodo($: EngineInterface, element: string) {
  if (element !== 'todo-fold') return false
  await update($, foldAtom, cur => !cur)
  return true
}

/** This chat's to-do list as rows for the Task tab: `guide` is the tree guide to its left. */
export async function todoDrawer($: EngineInterface, ui: SlotUi, width: number) {
  const { Box, Text, Button } = ui
  const steps = await read($, todoAtom)
  const open = !(await read($, foldAtom))
  const doneCount = steps.filter(st => st.status === 'completed').length
  return (guide: string): unknown[] => {
    const cols = Math.max(8, width - guide.length - 4)
    const lead = (key: string, text: string) => <Box key={key} width={guide.length} flexShrink={0}><Text dimColor>{text}</Text></Box>
    const head = (
      <Box key="todo-h" flexDirection="row" width={width} height={1}>
        {guide ? lead('g', guide) : null}
        <Button key="todo-fold" plain onPress={() => undefined}>
          <Text wrap="truncate-end">
            <Text color={ACCENT}>{open ? '▾ ' : '▸ '}</Text>
            <Text bold>To-do</Text>
            {steps.length ? <Text dimColor>{`  ${doneCount} of ${steps.length}`}</Text> : null}
          </Text>
        </Button>
      </Box>
    )
    if (!open) return [head]
    if (!steps.length)
      return [
        head,
        <Box key="todo-none" flexDirection="row" width={width}>
          {guide ? lead('g', guide) : null}
          <Text dimColor wrap="truncate-end">{`  ${NO_PLAN}`}</Text>
        </Box>,
      ]
    return [
      head,
      ...steps.map((st, i) => {
        const done = st.status === 'completed'
        const cur = st.status === 'in_progress'
        return (
          <Box key={`todo:${i}`} flexDirection="row" width={width} flexShrink={0}>
            {guide ? lead('g', guide) : null}
            <Box width={4} flexShrink={0}>
              {done ? <Text color={GOOD}>{'  ✓'}</Text> : cur ? <Text color={ACCENT}>{'  ●'}</Text> : <Text dimColor>{'  ○'}</Text>}
            </Box>
            <Box flexDirection="column" width={cols} flexShrink={0}>
              {wrapLines(st.text, cols).map((line, j) => (
                <Text key={`l${j}`} wrap="truncate-end" dimColor={done} strikethrough={done} bold={cur} color={cur ? ACCENT : undefined}>
                  {line}
                </Text>
              ))}
            </Box>
          </Box>
        )
      }),
    ]
  }
}
