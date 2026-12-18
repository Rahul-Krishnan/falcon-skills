// Runs the detector's cases without Claude Code: node --test hooks/test_detect.mjs
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { ALLOWED, BLOCKED } from './cases.ts'
import { runsRm } from './detect.ts'

for (const command of BLOCKED) test(`blocks: ${command}`, () => assert.equal(runsRm(command), true))
for (const command of ALLOWED) test(`allows: ${command}`, () => assert.equal(runsRm(command), false))
