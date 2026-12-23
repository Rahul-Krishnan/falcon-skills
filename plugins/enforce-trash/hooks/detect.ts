// A best-effort guard against accidental rm, not a sandbox. The command text
// is split into simple commands the way a shell would read it (quotes,
// comments, substitutions, heredocs, line continuations), and each command's
// command word is checked after skipping keywords, assignments and wrappers.
// Nothing here imports Claude Code, so Node can run it too.

type Word = { text: string; quoted: boolean }
type Body = { text: string; expands: boolean; terminated: boolean }
type Command = { words: Word[]; bodies: Body[]; pipeline: object }
type Heredoc = { delimiter: string; strip: boolean; quoted: boolean; command: Command }
// What the lexer is inside of. In an array, a case pattern or a [[ ]] test,
// words are data and parentheses don't start a command.
type Context = { kind: 'array' | 'test' | 'subject' | 'in' | 'pattern' | 'body'; depth: number; started: boolean; word?: Word }
type Inspection = { match?: string; readsScript?: boolean }

const MAX_INPUT = 1_000_000
const MAX_DEPTH = 8
const MAX_NEST = 32

// Thrown when a command is too large or too deeply nested to analyze.
class Limit extends Error {}

const KEYWORDS = new Set(['if', 'then', 'elif', 'else', 'do', 'while', 'until', '!', '{', '}'])
const ASSIGNMENT = /^[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]]*\])?\+?=/
// ${name# ${name% ${name/: the operators whose operand is a pattern.
const PATTERN_OPERATOR = /\$\{!?[\w@*]*(?:\[[^\]]{0,200}\])?[#%/]/y
const ANSI_C: Record<string, string> = { n: '\n', t: '\t', r: '\r' }

class Lexer {
  pos = 0
  readonly src: string
  readonly commands: Command[]
  // Positions of `$((` already found not to be arithmetic.
  readonly notArithmetic = new Set<number>()

  constructor(src: string, commands: Command[] = []) {
    this.src = src
    this.commands = commands
  }

  // Reads simple commands up to the end, or up to the `)` that closes this
  // level when inside a substitution.
  parse(inSubstitution: boolean, nest: number): void {
    if (nest > MAX_NEST) throw new Limit()
    const { src } = this
    let pipeline = {}
    let command = this.newCommand(pipeline)
    let atStart = true
    let word: Word | undefined
    let target: 'skip' | 'heredoc' | 'string' | undefined
    let strip = false
    let parens = 0
    const pending: Heredoc[] = []
    const contexts: Context[] = []

    const chars = (): Word => (word ??= { text: '', quoted: false })
    const enter = (kind: Context['kind'], held?: Word) => contexts.push({ kind, depth: 0, started: false, word: held })
    // The innermost context, when it is one whose words are data.
    const dataContext = () => {
      const context = contexts.at(-1)
      return context && ['array', 'test', 'pattern'].includes(context.kind) ? context : undefined
    }
    const addWord = (added: Word) => {
      command.words.push(added)
      atStart &&= !added.quoted && KEYWORDS.has(added.text)
    }
    const finishWord = () => {
      const done = word
      const use = target
      if (done === undefined) return
      word = undefined
      target = undefined
      if (use === 'heredoc') pending.push({ delimiter: done.text, strip, quoted: done.quoted, command })
      else if (use === 'string') command.bodies.push({ text: done.text, expands: false, terminated: true })
      if (use !== undefined) return

      const context = contexts.at(-1)
      const bare = done.quoted ? undefined : done.text
      switch (context?.kind) {
        case 'array':
          return
        case 'test':
          if (bare !== ']]') return
          contexts.pop()
          break
        case 'subject':
          context.kind = 'in'
          return
        case 'in':
          if (bare !== 'in') break
          context.kind = 'pattern'
          return
        case 'pattern':
          context.started = true
          if (bare !== 'esac' || context.depth > 0) return
          contexts.pop()
          break
        default:
          if (!atStart) break
          if (bare === 'esac' && context) contexts.pop()
          else if (bare === 'case') enter('subject')
          else if (bare === '[[') enter('test')
      }
      addWord(done)
    }
    const finishCommand = (piped = false) => {
      finishWord()
      target = undefined
      if (!piped) pipeline = {}
      command = this.newCommand(pipeline)
      atStart = true
    }

    while (this.pos < src.length) {
      const c = src[this.pos]!
      const next = src[this.pos + 1]
      if (c === ' ' || c === '\t') {
        finishWord()
        this.pos++
      } else if (c === '\n') {
        this.pos++
        finishWord()
        if (!dataContext()) finishCommand()
        this.readBodies(pending.splice(0))
      } else if (c === '#' && word === undefined) {
        while (this.pos < src.length && src[this.pos] !== '\n') this.pos++
      } else if (c === '\\') {
        if (next !== '\n') {
          const w = chars()
          w.quoted = true
          w.text += next ?? ''
        }
        this.pos += 2
      } else if (c === "'") {
        const w = chars()
        w.quoted = true
        w.text += this.readSingleQuoted()
      } else if (c === '"' || (c === '$' && next === '"')) {
        this.pos += c === '"' ? 1 : 2
        const w = chars()
        w.quoted = true
        w.text += this.readExpanding(nest, true)
      } else if (c === '$' && next === "'") {
        this.pos += 2
        const w = chars()
        w.quoted = true
        w.text += this.readAnsiC()
      } else if (this.readExpansion(nest, false)) {
        chars().text += '$'
      } else if (c === '<' || c === '>') {
        if (word !== undefined && !word.quoted && /^\d+$/.test(word.text)) word = undefined
        else finishWord()
        if (next === '(') {
          this.pos += 2
          this.parse(true, nest + 1)
          chars().text += '$'
        } else if (src.startsWith('<<<', this.pos)) {
          this.pos += 3
          target = 'string'
        } else if (src.startsWith('<<', this.pos)) {
          this.pos += 2
          strip = src[this.pos] === '-'
          if (strip) this.pos++
          target = 'heredoc'
        } else {
          this.pos++
          while ('<>&|'.includes(src[this.pos] ?? '_')) this.pos++
          target = 'skip'
        }
      } else if (c === '&' && next === '>') {
        finishWord()
        this.pos += src[this.pos + 2] === '>' ? 3 : 2
        target = 'skip'
      } else if (c === '|' || c === '&' || c === ';') {
        const start = this.pos++
        while ('|&;'.includes(src[this.pos] ?? '_')) this.pos++
        finishWord()
        if (dataContext()) continue
        finishCommand(c === '|' && next !== '|')
        const context = contexts.at(-1)
        if (context?.kind === 'body' && /;[;&|]/.test(src.slice(start, this.pos))) {
          context.kind = 'pattern'
          context.started = false
        }
      } else if (c === '(') {
        this.pos++
        const context = dataContext()
        if (context) {
          // A pattern may open with a parenthesis of its own: `(a) ...`.
          if (context.kind !== 'pattern' || context.started || word !== undefined) context.depth++
          finishWord()
          context.started = true
        } else if (word !== undefined && ASSIGNMENT.test(word.text) && word.text.endsWith('=')) {
          enter('array', word)
          word = undefined
        } else {
          parens++
          finishCommand()
        }
      } else if (c === ')') {
        this.pos++
        finishWord()
        const context = dataContext()
        if (context && context.depth > 0) {
          context.depth--
        } else if (context?.kind === 'array') {
          contexts.pop()
          word = context.word
        } else if (context?.kind === 'pattern') {
          context.kind = 'body'
          finishCommand()
        } else {
          finishCommand()
          if (inSubstitution && parens === 0) return
          parens = Math.max(0, parens - 1)
        }
      } else {
        chars().text += c
        this.pos++
      }
    }
    finishCommand()
  }

  // At a `$(...)`, `$((...))`, `${...}` or backtick: reads past it, parsing any
  // commands the shell runs in it. Returns false when there is none here.
  readExpansion(nest: number, inQuotes: boolean): boolean {
    const { src } = this
    if (src[this.pos] === '`') this.readBackticks(nest, inQuotes)
    else if (src.startsWith('$(', this.pos)) this.readSubstitution(nest)
    else if (src.startsWith('${', this.pos)) this.readParameter(nest, inQuotes)
    else return false
    return true
  }

  // Reads the inside of "..." (or, when `quoteEnds` is false, a heredoc body)
  // and returns its text, parsing the expansions in it.
  readExpanding(nest: number, quoteEnds: boolean): string {
    const { src } = this
    let text = ''
    while (this.pos < src.length) {
      const c = src[this.pos]!
      const next = src[this.pos + 1]
      if (c === '"' && quoteEnds) {
        this.pos++
        return text
      }
      if (c === '\\' && next !== undefined && '$`"\\\n'.includes(next)) {
        if (next !== '\n') text += next
        this.pos += 2
      } else if (this.readExpansion(nest, true)) {
        text += '$'
      } else {
        text += c
        this.pos++
      }
    }
    return text
  }

  readSingleQuoted(): string {
    const end = this.src.indexOf("'", this.pos + 1)
    const close = end === -1 ? this.src.length : end
    const text = this.src.slice(this.pos + 1, close)
    this.pos = close + 1
    return text
  }

  // $'...': a backslash escapes any character, including the quote.
  readAnsiC(): string {
    const { src } = this
    let text = ''
    while (this.pos < src.length && src[this.pos] !== "'") {
      const escaped = src[this.pos] === '\\'
      if (escaped) this.pos++
      const c = src[this.pos] ?? ''
      text += escaped ? (ANSI_C[c] ?? c) : c
      this.pos++
    }
    this.pos++
    return text
  }

  // The shell finds the closing backtick and removes one level of escaping
  // before it parses what is inside.
  readBackticks(nest: number, inQuotes: boolean): void {
    const { src } = this
    const escapable = inQuotes ? '$`\\"' : '$`\\'
    let script = ''
    this.pos++
    while (this.pos < src.length && src[this.pos] !== '`') {
      if (src[this.pos] === '\\' && escapable.includes(src[this.pos + 1] ?? '_')) this.pos++
      script += src[this.pos++]
    }
    this.pos++
    new Lexer(script, this.commands).parse(false, nest + 1)
  }

  readSubstitution(nest: number): void {
    if (this.src[this.pos + 2] === '(' && this.readArithmetic(nest)) return
    this.pos += 2
    this.parse(true, nest + 1)
  }

  // At `$((`: reads past the arithmetic. If the group doesn't close with `))`
  // it is a command substitution that starts with a subshell, so this goes
  // back to where it started and returns false.
  readArithmetic(nest: number): boolean {
    if (nest > MAX_NEST) throw new Limit()
    const { src } = this
    const start = this.pos
    if (this.notArithmetic.has(start)) return false
    const commandCount = this.commands.length
    let depth = 0
    this.pos += 3
    while (this.pos < src.length) {
      const c = src[this.pos]!
      if (c === ')' && depth === 0) {
        if (src[this.pos + 1] !== ')') break
        this.pos += 2
        return true
      }
      if (this.skipQuoted(nest, true) || this.readExpansion(nest + 1, false)) continue
      if (c === '(') depth++
      else if (c === ')') depth--
      this.pos++
    }
    this.pos = start
    this.commands.length = commandCount
    this.notArithmetic.add(start)
    return false
  }

  // At `${`: reads past the closing brace.
  readParameter(nest: number, inQuotes: boolean): void {
    if (nest > MAX_NEST) throw new Limit()
    const { src } = this
    // Inside double quotes, a single quote only quotes within a pattern.
    PATTERN_OPERATOR.lastIndex = this.pos
    const singleQuotes = !inQuotes || PATTERN_OPERATOR.test(src)
    this.pos += 2
    while (this.pos < src.length && src[this.pos] !== '}') {
      if (!this.skipQuoted(nest, singleQuotes) && !this.readExpansion(nest + 1, inQuotes)) this.pos++
    }
    this.pos++
  }

  // At an escaped character or a quoted string: reads past it.
  skipQuoted(nest: number, singleQuotes: boolean): boolean {
    const c = this.src[this.pos]
    if (c === '\\') this.pos += 2
    else if (c === "'" && singleQuotes) this.readSingleQuoted()
    else if (c === '"') {
      this.pos++
      this.readExpanding(nest + 1, true)
    } else return false
    return true
  }

  // After a newline: reads the bodies of the heredocs started on that line.
  readBodies(heredocs: Heredoc[]): void {
    for (const heredoc of heredocs) {
      const lines: string[] = []
      let terminated = false
      while (this.pos < this.src.length) {
        const end = this.src.indexOf('\n', this.pos)
        const line = this.src.slice(this.pos, end === -1 ? undefined : end)
        this.pos = end === -1 ? this.src.length : end + 1
        if ((heredoc.strip ? line.replace(/^\t+/, '') : line) === heredoc.delimiter) {
          terminated = true
          break
        }
        lines.push(line)
      }
      heredoc.command.bodies.push({ text: lines.join('\n'), expands: !heredoc.quoted, terminated })
    }
  }

  newCommand(pipeline: object): Command {
    const command: Command = { words: [], bodies: [], pipeline }
    this.commands.push(command)
    return command
  }
}

const SHELLS = new Set(['sh', 'bash', 'zsh', 'dash', 'ksh', 'mksh', 'fish'])
const SHELL_LONG_WITH_ARG = ['--rcfile', '--init-file']

// The options of a command that take an argument: `short` letters and `long`
// names. `last` lists the letters after which the rest is not options.
type Options = { short?: string; long?: string[]; last?: string }
const WATCH: Options = { short: 'nqs', long: ['interval', 'equexit', 'shotsdir'] }

// Commands that run the command after them. `positional` counts the arguments
// before it; `noExec` lists the options that make them not run it.
type Wrapper = Options & { positional?: number; noExec?: string }
const TIMEOUT: Wrapper = { short: 'sk', long: ['signal', 'kill-after'], positional: 1 }
const WRAPPERS: Record<string, Wrapper> = {
  sudo: {
    short: 'ughpCUrtTDR',
    long: ['user', 'group', 'host', 'prompt', 'close-from', 'other-user', 'role', 'type', 'command-timeout', 'chdir', 'chroot'],
  },
  doas: { short: 'uC' },
  env: { short: 'uCSPa', long: ['unset', 'chdir', 'split-string', 'argv0'], last: 'S' },
  command: { noExec: 'vV' },
  builtin: {},
  exec: { short: 'a' },
  coproc: {},
  nohup: {},
  nice: { short: 'n', long: ['adjustment'] },
  ionice: { short: 'cnpPu', long: ['class', 'classdata', 'pid', 'pgid', 'uid'] },
  timeout: TIMEOUT,
  gtimeout: TIMEOUT,
  flock: { short: 'wE', long: ['wait', 'timeout', 'conflict-exit-code'], positional: 1 },
  stdbuf: { short: 'ioe', long: ['input', 'output', 'error'] },
  setsid: {},
  caffeinate: { short: 'tw' },
  time: { short: 'fo', long: ['format', 'output'] },
  unbuffer: {},
  noglob: {},
  nocorrect: {},
  xargs: {
    short: 'aIELnPsdJRS',
    long: ['arg-file', 'delimiter', 'max-args', 'max-procs', 'max-chars', 'process-slot-var'],
  },
}

// Commands with an option that runs the words after it, up to a `;` or `+`.
const FD_EXEC = ['-x', '-X', '--exec', '--exec-batch']
const EXEC_OPTIONS: Record<string, string[]> = {
  find: ['-exec', '-execdir', '-ok', '-okdir'],
  fd: FD_EXEC,
  fdfind: FD_EXEC,
}

const name = (word: Word) => word.text.slice(word.text.lastIndexOf('/') + 1)
const joined = (words: Word[]) => words.map(word => word.text).join(' ')

const quote = (word: Word) => `'${word.text.replaceAll("'", "'\\''")}'`

// Skips the options from `start`. Returns where they end, and the options
// seen with the argument of each one that took one.
const skipOptions = (words: Word[], start: number, { short = '', long = [], last = '' }: Options) => {
  const flags = new Map<string, string>()
  let i = start
  while (i < words.length) {
    const text = words[i]!.text
    if (text === '--') return { index: i + 1, flags }
    if (!text.startsWith('-') || text === '-') break
    i++
    if (text.startsWith('--')) {
      const [option = '', ...value] = text.slice(2).split('=')
      const separate = value.length === 0 && long.includes(option)
      flags.set(option, separate ? (words[i++]?.text ?? '') : value.join('='))
      continue
    }
    for (let k = 1; k < text.length; k++) {
      const flag = text[k]!
      if (!short.includes(flag)) {
        flags.set(flag, '')
        continue
      }
      flags.set(flag, text.slice(k + 1) || (words[i++]?.text ?? ''))
      if (last.includes(flag)) return { index: i, flags }
      break
    }
  }
  return { index: i, flags }
}

const inspectShell = (words: Word[], start: number, depth: number): Inspection => {
  let runsString = false
  let readsInput = false
  let i = start
  while (i < words.length) {
    const text = words[i]!.text
    if (text === '--' || text === '-') {
      i++
      break
    }
    if (/^[-+][A-Za-z]+$/.test(text)) {
      if (text.startsWith('-') && text.includes('c')) runsString = true
      if (text.startsWith('-') && text.includes('s')) readsInput = true
      i += /o/i.test(text) ? 2 : 1
    } else if (text.startsWith('--')) {
      i += SHELL_LONG_WITH_ARG.includes(text) ? 2 : 1
    } else break
  }
  const script = words[i]
  if (runsString) return { match: script && findInScript(script.text, depth + 1) }
  return { readsScript: readsInput || script === undefined }
}

const inspect = (words: Word[], depth: number): Inspection => {
  let i = 0
  for (;;) {
    while (i < words.length && ((KEYWORDS.has(words[i]!.text) && !words[i]!.quoted) || ASSIGNMENT.test(words[i]!.text))) i++
    const word = words[i]
    if (word === undefined || word.text === '') return {}
    const command = name(word)
    if (command === 'rm') return { match: joined(words.slice(i)) }
    if (SHELLS.has(command)) return inspectShell(words, i + 1, depth)
    if (command === 'eval') return { match: findInScript(joined(words.slice(i + 1)), depth + 1) }
    if (command === 'trap') {
      const action = words[skipOptions(words, i + 1, {}).index]
      return { match: action && findInScript(action.text, depth + 1) }
    }
    if (command === 'watch') {
      const { index } = skipOptions(words, i + 1, WATCH)
      return { match: findInScript(joined(words.slice(index)), depth + 1) }
    }
    const execOptions = EXEC_OPTIONS[command]
    if (execOptions) {
      for (let k = i + 1; k < words.length; k++) {
        if (!execOptions.includes(words[k]!.text)) continue
        let end = k + 1
        while (end < words.length && words[end]!.text !== ';' && words[end]!.text !== '+') end++
        const found = inspect(words.slice(k + 1, end), depth)
        if (found.match) return found
        k = end
      }
      return {}
    }
    const wrapper = WRAPPERS[command]
    if (wrapper === undefined) return {}
    const { index, flags } = skipOptions(words, i + 1, wrapper)
    if ([...(wrapper.noExec ?? '')].some(flag => flags.has(flag))) return {}
    const split = command === 'env' ? (flags.get('S') ?? flags.get('split-string')) : undefined
    if (split !== undefined) {
      const script = [split, ...words.slice(index).map(quote)].join(' ')
      return { match: findInScript(script, depth + 1) }
    }
    i = index + (wrapper.positional ?? 0)
    if (command === 'flock' && ['-c', '--command'].includes(words[i]?.text ?? '')) {
      return { match: findInScript(words[i + 1]?.text ?? '', depth + 1) }
    }
  }
}

const check = (commands: Command[], depth: number): string | undefined => {
  const readers = new Set<object>()
  for (const command of commands) {
    const found = inspect(command.words, depth)
    if (found.match) return found.match
    if (found.readsScript) readers.add(command.pipeline)
  }
  for (const command of commands) {
    for (const body of command.bodies) {
      let match: string | undefined
      if (!body.terminated || readers.has(command.pipeline)) {
        match = findInScript(body.text, depth + 1)
      } else if (body.expands) {
        const lexer = new Lexer(body.text)
        lexer.readExpanding(0, false)
        match = check(lexer.commands, depth + 1)
      }
      if (match) return match
    }
  }
  return undefined
}

const findInScript = (script: string, depth: number): string | undefined => {
  if (depth > MAX_DEPTH || script.length > MAX_INPUT) throw new Limit()
  const lexer = new Lexer(script)
  lexer.parse(false, 0)
  return check(lexer.commands, depth)
}

// The simple command that runs rm, as its words joined by spaces.
export const findRm = (command: string): string | undefined => findInScript(command, 0)

export const runsRm = (command: string): boolean => findRm(command) !== undefined

// When the analysis can't finish, deny only text that mentions rm at all, so
// a failure blocks a likely rm without blocking every command.
export const mentionsRm = (command: string): boolean => /\brm\b/.test(command)

export const blockedCommand = (command: string | undefined): string | undefined => {
  if (!command) return undefined
  try {
    return findRm(command)
  } catch {
    return mentionsRm(command) ? command : undefined
  }
}
