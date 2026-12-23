import { describe, expect, test } from 'claude-code/testing'
import { ALLOWED, BLOCKED } from './cases'
import { blockedCommand, findRm, runsRm } from './detect'

describe('runsRm', () => {
  for (const command of BLOCKED) test(`blocks: ${command}`, () => expect(runsRm(command)).toBe(true))
  for (const command of ALLOWED) test(`allows: ${command}`, () => expect(runsRm(command)).toBe(false))
})

test('findRm returns the simple command that runs rm', () => {
  expect(findRm('cd /tmp && sudo rm -rf build; ls')).toBe('rm -rf build')
})

test('a command too deep to analyze is denied only when it mentions rm', () => {
  const nested = (inner: string) => Array.from({ length: 20 }).reduce<string>(acc => `eval ${JSON.stringify(acc)}`, inner)
  expect(blockedCommand(nested('rm foo'))).toBeDefined()
  expect(blockedCommand(nested('ls foo'))).toBeUndefined()
})

test('denies an rm Bash call before it reaches the engine', async ($, on) => {
  let reachedEngine = false
  on('tool.call', { tool: 'Bash' }, () => {
    reachedEngine = true
    return { result: { stdout: '', stderr: '', interrupted: false } }
  })
  const ran = await $.tool.call({ tool: 'Bash', command: 'rm -rf /tmp/build' })
  expect(reachedEngine).toBe(false)
  const reason = ran.deny ?? ran.text ?? ''
  expect(reason).toContain('trash <path>')
  expect(reason).toContain('Blocked command: rm -rf /tmp/build')
})

test('passes a clean Bash call through', async ($, on) => {
  let reachedEngine = false
  on('tool.call', { tool: 'Bash' }, () => {
    reachedEngine = true
    return { result: { stdout: 'ok', stderr: '', interrupted: false } }
  })
  await $.tool.call({ tool: 'Bash', command: 'ls -la /tmp' })
  expect(reachedEngine).toBe(true)
})

test('denies an rm Monitor command', async ($, on) => {
  let reachedEngine = false
  on('tool.call', { tool: 'Monitor' }, () => {
    reachedEngine = true
    return { result: { taskId: 'x' } }
  })
  const ran = await $.tool.call({ tool: 'Monitor', description: 'watch', timeout_ms: 1000, command: 'sleep 1; rm foo' })
  expect(reachedEngine).toBe(false)
  expect(ran.deny ?? ran.text ?? '').toContain('trash <path>')
})
