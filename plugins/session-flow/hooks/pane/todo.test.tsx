import { expect, test } from 'claude-code/testing'

import { nextTodo } from './todo'

// The Task tab's to-do list (pane/todo.tsx): the main chat's own to-do tools, mirrored.

test('TodoWrite replaces the list; TaskCreate adds; TaskUpdate changes or deletes by id', () => {
  let list = nextTodo([], 'TodoWrite', { todos: [{ content: 'Read  the code', status: 'completed' }, { content: 'Fix it', status: 'bogus' }] }, null)!
  expect(list).toEqual([
    { text: 'Read the code', status: 'completed' },
    { text: 'Fix it', status: 'pending' },
  ])
  list = nextTodo(list, 'TaskCreate', { subject: 'Test it' }, { task: { id: '7' } })!
  expect(list[2]).toEqual({ text: 'Test it', status: 'pending', id: '7' })
  list = nextTodo(list, 'TaskUpdate', { taskId: '7', status: 'in_progress' }, null)!
  expect(list[2]!.status).toBe('in_progress')
  list = nextTodo(list, 'TaskUpdate', { taskId: '7', status: 'deleted' }, null)!
  expect(list.length).toBe(2)
  expect(nextTodo(list, 'TaskUpdate', { taskId: 'nope' }, null)).toBeNull()
  expect(nextTodo(list, 'Read', {}, null)).toBeNull()
})

test('a finished list gives way to the next task', () => {
  const done = [{ text: 'Old', status: 'completed' as const }]
  expect(nextTodo(done, 'TaskCreate', { subject: 'New' }, {})).toEqual([{ text: 'New', status: 'pending' }])
})
