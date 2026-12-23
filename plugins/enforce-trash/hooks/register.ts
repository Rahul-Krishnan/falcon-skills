import type { Register } from 'claude-code'
import { blockedCommand, mentionsRm } from './detect'

const denial = (blocked: string) => ({
  deny: [
    'BLOCKED: rm deletes permanently. Use trash <path> instead.',
    `Blocked command: ${blocked.length > 200 ? `${blocked.slice(0, 200)}...` : blocked}`,
    'trash takes the paths only, with no -r or -f.',
    'A trashed file can be moved back out of the Trash. Do not empty the Trash.',
  ].join('\n'),
})

const guard = (command: string | undefined, toast: (text: string) => void) => {
  const blocked = blockedCommand(command)
  if (blocked === undefined) return undefined
  toast('enforce-trash: blocked rm')
  return denial(blocked)
}

const onFailure = (command: string | undefined) =>
  command && mentionsRm(command) ? denial(command) : undefined

export const register: Register = on => {
  on('tool.call', { tool: 'Bash' }, ($, e, next) => guard(e.command, text => $.ui.toast(text)) ?? next(e))
    .catch(($, e, next) => onFailure(e.command) ?? next(e))
  on('tool.call', { tool: 'Monitor' }, ($, e, next) => guard(e.command, text => $.ui.toast(text)) ?? next(e))
    .catch(($, e, next) => onFailure(e.command) ?? next(e))
}
