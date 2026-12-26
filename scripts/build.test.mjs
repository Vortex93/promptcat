import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { test } from 'node:test'

test('native promptcat reports its version', async () => {
  await import('./build.mjs')
  const binary = process.platform === 'win32' ? 'bin/promptcat.exe' : 'bin/promptcat'
  assert.match(execFileSync(binary, ['--version'], { encoding: 'utf8' }), /^promptcat \d+\.\d+\.\d+ /)
})
