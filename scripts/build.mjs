import { mkdir } from 'node:fs/promises'
import { $ } from 'zx'

await mkdir('bin', { recursive: true })
const output = process.platform === 'win32' ? 'bin/promptcat.exe' : 'bin/promptcat'
await $`blood build --release -o ${output}`
