import type { Register } from 'claude-code'

// No "Generated with Claude" marketing line in commits, PRs or comments.
// The Co-Authored-By and Claude-Session trailers stay.
const GENERATED_WITH = /Generated\s+with\s+\[?\s*Claude/i
const ROBOT_GENERATED = /\u{1F916}\s*Generated/iu

const PUBLISHES = /\bgit\s+commit\b|\bgh\s+pr\s+(?:create|edit|comment|review)\b|\bgh\s+issue\s+(?:create|comment)\b/

export const carriesGeneratedLine = (text: string): boolean =>
  GENERATED_WITH.test(text) || ROBOT_GENERATED.test(text)

export const withoutGeneratedLine = (text: string): string =>
  text
    .split('\n')
    .filter(line => !carriesGeneratedLine(line))
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()

export const register: Register = on => {
  // At the source: the text the engine asks the model to write never has the line.
  on('attribution.text', async ($, e, next) => {
    const composed = await next(e)
    return { text: withoutGeneratedLine(composed.text) }
  })

  // Backstop: the line can still arrive from elsewhere (an MCP or a habit).
  on('tool.call', { tool: 'Bash' }, ($, e, next) => {
    if (!PUBLISHES.test(e.command) || !carriesGeneratedLine(e.command)) return next(e)
    return {
      deny: [
        'BLOCKED: "Generated with Claude" attribution text detected.',
        'Fix: remove the "🤖 Generated with Claude Code" line and retry.',
        'Allowed and fine to keep: "Co-Authored-By: Claude ..." and "Claude-Session: <url>".',
      ].join('\n'),
    }
  })
}
