import { expect, mock, test } from 'claude-code/testing'

// The one band: the flow step first, the context meter under it; a survey hides both.

const SID = 'sess-band-1'
const PENDING = `/home/u/.claude/session-flow/pending/${SID}.json`
const STEP = {
  steps: [{ kind: 'start', title: 'A1.1 Toggle', name: 'feat[A1.1]: Toggle', folder: '/home/u/proj', prompt: 'Run the session-flow skill.', id: 'start-1', at: 'x' }],
}
const ok = { value: { exitCode: 0, stdout: 'Python 3.12.0', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }

const BAND = (hasSurvey = false) =>
  ({
    plugin: 'session-flow',
    component: 'AbovePrompt',
    surface: 'desktop',
    props: { hasSurvey, isCollapsed: false, isWorking: false, maxRows: 20, bodyColumns: 100, scroll: { offset: 0, bodyRows: 20 }, view: {} },
  }) as never

function engine(on: Parameters<Parameters<typeof test>[2] & ((...a: never[]) => unknown)>[1] | any) {
  const files: Record<string, string> = { [PENDING]: JSON.stringify(STEP) }
  on('session.id', () => ({ value: SID }))
  on('env.get', (_: unknown, e: { name: string }) => ({ value: e.name === 'HOME' ? '/home/u' : undefined }))
  on('fs.exists', (_: unknown, e: { path: string }) => ({ value: e.path in files }))
  on('fs.read', (_: unknown, e: { path: string }) => ({ value: files[e.path] ?? '' }))
  on('fs.write', (_: unknown, e: { path: string; text: string }) => {
    files[e.path] = e.text
    return { value: undefined }
  })
  on('process.hookEnv', () => ({ value: {} }))
  on('process.run', (_: unknown, e: { argv: string[] }) =>
    e.argv.includes('meter')
      ? { value: { ...ok.value, stdout: JSON.stringify({ tokens: 42_000, when: 0, ttl: 300, limit: 150_000, cold: 100_000, note: true, closed: false }) } }
      : ok,
  )
  mock.clock(on, { now: 1_000_000 })
  on('ui.log', () => ({ value: undefined }))
  on('ui.toast', () => ({ value: undefined }))
  on('tool.register', () => ({ value: { tool: 'x' } }))
  on('command.register', () => ({ value: { command: 'x' } }))
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('tool.call', () => ({ result: 'ok' }))
}

test('the flow step is drawn above the context meter, in one band', async ($, on) => {
  engine(on)
  await $.session.start({ cwd: '/home/u/proj', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount(BAND())
  expect(await ui.find({ type: 'Text', text: /Next step ready: A1.1 Toggle/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /42K \/ 150K/ })).toBeDefined()
  const keys = (await ui.findAll({ type: 'Box' })).map(n => String(n.key)).filter(k => ['flow', 'meter', 'progress', 'shape', 'reflect', 'replay'].includes(k))
  expect(keys).toEqual(['flow', 'meter'])
  await ui.unmount()
})

test('a survey hides the whole band', async ($, on) => {
  engine(on)
  await $.session.start({ cwd: '/home/u/proj', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount(BAND(true))
  expect(await ui.find({ type: 'Text', text: /Sidebar:/ })).toBeUndefined()
  await ui.unmount()
})
