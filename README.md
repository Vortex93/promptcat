# promptcat

<p align="center">
    <img src="./assets/promptcat-logo.png" alt="promptcat logo" width="180">
</p>

[![CI](https://github.com/Vortex93/promptcat/actions/workflows/ci.yml/badge.svg)](https://github.com/Vortex93/promptcat/actions/workflows/ci.yml)

`promptcat` turns a set of source or text files into one prompt-friendly document.

It is designed for the common workflow of collecting a focused slice of a repository and pasting it into ChatGPT, Claude, Copilot Chat, or another LLM without manually opening and copying files one by one.

```text
<<<FILE: "src/main.blood">>>
namespace promptcat
...
<<<END FILE>>>
```

## Why promptcat

- Concatenate multiple files into one stable text stream
- Expand glob patterns inside the tool for predictable cross-shell behavior
- Filter inputs with `--include`, `--exclude`, `--ignore-dir`, and positional `!pattern` exclusions
- Skip binary files automatically by extension and content detection
- Output relative paths by default or absolute paths with `--fullpath`
- Create deterministic TAR + Zstandard archives with `promptcat archive`
- Export original files plus indexed navigation in a ZIP with `promptcat archive --chatgpt`
- Copy normal Promptcat output to the system clipboard with `promptcat clipboard`

## Installation

Promptcat is written in [Blood](https://github.com/anomalyco/blood). Install the
[0.0.23 toolchain](https://github.com/anomalyco/blood/releases/tag/v0.0.23) pinned in
`package.blood` and put `blood` on your `PATH`. Linux needs Clang 16 or newer;
on macOS use Xcode Command Line Tools. If Clang isn't on `PATH`, set `BLOOD_CC`
to its absolute path. Windows builds use Blood's experimental
[Windows toolchain](https://github.com/anomalyco/blood/blob/v0.0.23/docs/windows-bootstrap.md).

`archive` in TAR mode uses `tar` with `--zstd` support and `zstd`. `pack` writes
ZIP files directly. Install Git for repository exports and `curl` for `update`.

### Build From a Clone

```bash
git clone https://github.com/Vortex93/promptcat.git
cd promptcat
blood build --release -o promptcat
./promptcat --version
```

On macOS and Linux, install from a checkout using Bash:

```bash
./install.sh
```

This installs to `~/.local/bin` by default. To choose another prefix, run
`PREFIX=/some/path ./install.sh` and add `/some/path/bin` to your `PATH`.
The installer works from any directory. Go, Bun and mise are not required.

Windows:

```powershell
blood build --release -o promptcat.exe
.\promptcat.exe --version
```

## Quick Start

Collect all Blood files under `src/`:

```bash
promptcat "src/**/*.blood"
```

Collect only Go and Markdown files while ignoring noisy directories:

```bash
promptcat --include=go,md --ignore-dir=.git,node_modules "**/*"
```

Include absolute paths in the output:

```bash
promptcat --fullpath README.md "cmd/**/*.go"
```

Write the result to a file you can paste elsewhere:

```bash
promptcat --include=go,md README.md "cmd/**/*.go" > prompt.txt
```

Skip files larger than 1 MB:

```bash
promptcat --max-size=1MB "**/*.json"
```

Auto-detect project files:

```bash
promptcat auto > prompt.txt
```

Archive source files in the current folder:

```bash
promptcat archive
```

All archive formats select readable UTF-8 text regardless of filename or extension. They skip common dependency, generated, cache, temporary, and VCS directories, including `.git`, `node_modules`, `vendor`, `dist`, `build`, `target`, and `coverage`; they also skip symlinks, Git-ignored files, sensitive filenames and private-key content, media (including SVG), archives, binary content, and files over 1 MiB by default. Inside Git repositories, Git's normal rules apply: tracked files are not ignored, nested repositories use their own rules, and Git must be installed. Outside repositories, nested `.gitignore` files are matched without Git, including directory rules and negation; matching starts at the selected archive folder.

These checks are best-effort, not secret detection or redaction: review source files **and Git patches** before sharing. Some text is not UTF-8 and will be skipped. Use `--explain` to see the first reason each path was skipped; ignored directories are reported once without listing their contents.

By default, files are formatted as `export.txt` inside `archive.tar.zst`; use `--files` to store them separately. The archive uses Zstandard level 3 and is replaced when rerunning the command. `--pattern` restricts the selection; `--include` adds patterns to that restriction (without `--pattern`, all names are already candidates). Neither option bypasses safety filters. Use `--max-size` to change the per-file limit:

```bash
promptcat archive --include=**.json,**.yaml
promptcat archive --pattern=**.js,**.ts --output=source.tar.zst
promptcat archive --max-size=10MB
promptcat pack . --explain
promptcat archive --ai --output=source.tar.zst
promptcat archive --exclude-repo=apps/legacy --exclude-repo=vendor/tool
```

Use `--exclude-repo=PATH` to omit a repository folder and everything beneath it from the archive. Paths are relative to the archive folder; repeat the option to exclude more than one folder. This also removes those files from `--ai` repository metadata and patches.

`--ai` adds a lightweight `.promptcat/` navigator and project metadata. The metadata lists each Git repository found under the selected folder (including linked worktrees) with its archive-relative path, branch/commit, changes to included files, and patch paths. Under `.promptcat/patches/`, root-repository patches go in `root/` and nested repositories go under `repo/<repo-path>/`. Each contains one `<commit-hash>.patch` per commit ahead of `origin/HEAD` (falling back to the configured upstream when the remote default branch is unavailable), plus `worktree.patch` for staged and unstaged tracked-file edits. Patch contents are restricted to files included in the archive; untracked files are included as source files but not repeated in the patch. Multiple repositories stay together in one archive. The included Python tool builds symbol and relationship indexes when used, so creating the archive does not need to analyze every source file up front. It works with both formatted (`export.txt`) and `--files` archive layouts.

### ChatGPT source-review preset

For a ChatGPT conversation with Python/file-extraction tools, use:

```bash
promptcat pack .
# Optional: choose the ZIP name.
promptcat pack . --output=project.zip
# Or put <project-name>.zip in an existing directory.
promptcat pack . --output=~/Downloads/
# Equivalent existing command:
promptcat archive --chatgpt --output=project.zip
# Optional: also copy the ZIP as a file object to your clipboard.
promptcat archive --chatgpt --clipboard
```

`pack [folder]` is a shortcut for `archive --chatgpt`. The folder defaults to the
current directory. It supports the same archive options, including `--include`,
`--pattern`, `--max-size`, `--ignore-dir`, `--exclude-repo`, and `--clipboard`.

After scanning and filtering, pack shows one progress bar while processing source
files, then reports the file count, skipped paths, archive size, duration, and
destination on stderr. The bar appears only when both stdout and stderr are
interactive terminals; redirected output contains only the plain summary unless
details are requested. `NO_COLOR` disables colors. `--verbose` lists included and
skipped paths; `--explain` lists skip reasons only. Pruned directories count as
one skipped path, not all their files.

`--chatgpt` implies `--ai` and `--files`, defaults to `archive.zip`, and requires a
`.zip` output path or an existing output directory. A directory uses the selected
folder's name for the ZIP; relative outputs are resolved inside that folder. A
successful export replaces an existing output file; a failed ZIP export leaves it
unchanged. The ZIP writer is built into Promptcat; `pack` needs neither an
external archiver nor Python. Python 3 is only needed to run the extracted navigator.

The default archive selection includes Caddyfiles and environment templates such as
`public.env.example` and `vpn.env.sample`, but not live `.env` or `public.env`
files. Review all selected files for secrets before sharing an archive.

The ZIP contains the selected source files at their original relative paths,
without concatenation, added line numbers, or rewritten line endings. It also has:

- `START_HERE.md`: a selective-reading workflow and snapshot limitations.
- `.promptcat/files.json`: paths, language/role hints, line counts, sizes, SHA-256
  hashes of archived bytes, selection rules, and reasons for skipped candidates.
- The existing `.promptcat/project.json`, Python navigator, and scoped Git patches.

After attaching the ZIP, a useful request is:

> Extract the archive and read `START_HERE.md`. Investigate [your task].
> Read relevant source, imports, and tests; do not dump the whole repository.
> Return a unified patch against the included source files.

With an indexed ZIP, the navigator lists paths without loading source contents;
`read` loads only the requested file, and prefix-filtered `search` reads only
matching paths. Plain-text search releases each file after scanning it to limit
memory usage; semantic relationship searches may still scan many files. The
inventory takes precedence even when a real source file is named `export.txt`.

```bash
python .promptcat/tools.py files --limit 50 --offset 0
python .promptcat/tools.py files auth --json
python .promptcat/tools.py search "createUser" src/ --limit 20
python .promptcat/tools.py read src/auth.ts 1 120
```

`files` and `map` support `--offset` pagination. A default `read` shows at most 80
lines and 16,000 output characters. Explicit line ranges, `--source-lines N`, and
`--max-chars N` can expand those bounds; long search lines are marked previews.
Continuation/truncation notices go to stderr, leaving JSON stdout parseable.

Like all archive modes, ZIP exports skip symbolic links, including links to
directories. Linked targets outside the selected folder are not included.

The preset keeps existing patterns, directory exclusions, `--exclude-repo`, and the
1 MiB default per-file limit. It records oversized, binary, and non-UTF-8 matching
files as skipped rather than silently decoding or altering them. Pruned directories
are recorded once, without enumerating their contents.
Unreadable selected sources fail the export. Each validated source is written
directly to the temporary ZIP without a staged disk copy; only generated
metadata is staged. A failed ZIP write leaves an existing destination intact.
Source reading is per-file, not an atomic repository snapshot. Git metadata and
patches cover only included source paths. Git repos without commits still export
source files, but cannot provide commit history or HEAD-based patches.

A ZIP upload does **not** guarantee automatic indexing, full-context loading, or
better model accuracy. Available file tools vary by ChatGPT setup. Without archive
extraction tools, use a focused text export or upload the relevant files directly.
Review source **and Git patches** before sharing: this is not a secret-redaction
tool, and patches can contain historical data. Do not apply included historical
patches over the already-current source snapshot.

Create the archive and copy the generated `.tar.zst` file to the system clipboard as a file:

```bash
promptcat archive --clipboard
```

Copy Promptcat output directly to the system clipboard. Folder inputs are scanned
recursively using the same source-file defaults, directory exclusions, and 1 MiB
size limit as `archive`. With no inputs, the folder is the current directory:

```bash
promptcat clipboard
promptcat clipboard .
promptcat clipboard src
promptcat clipboard README.md "cmd/**/*.go"
```

Files, globs, and folders can be combined. `--include` and `--exclude` filter
extensions; `--ignore-dir` adds directory exclusions and `--max-size` changes the
size limit. Clipboard exports keep the existing policy of skipping symbolic links.

On Linux, Promptcat uses `wl-copy`, `xclip`, or `xsel`; macOS uses `pbcopy`, and Windows uses `clip`.

Generate or install shell completion for Bash, Fish, Zsh, or PowerShell:

```bash
promptcat autocomplete bash
promptcat autocomplete install fish
promptcat autocomplete install
```

The install form detects the current shell when no shell is specified. Bash, Fish, and Zsh completion files are installed in their standard user completion directories; PowerShell completion is added to the user profile without removing existing profile content.

Update an installed copy from the latest GitHub release. Promptcat downloads the matching platform build and verifies its checksum before replacing the current executable:

```bash
promptcat update
```

The legacy `--upgrade` option remains available.

## Usage

```text
promptcat [options] <files...>
```

Inputs can be a mix of direct file paths and glob patterns.
Directories passed directly are skipped.

### Options

| Option | Description |
| --- | --- |
| `-h`, `--help` | Show help output |
| `-v`, `--version` | Show version and build metadata |
| `update` | Download and install the latest GitHub release for this platform |
| `--upgrade` | Legacy alias for `update` |
| `--max-size=1MB` | Skip files larger than the specified size |
| `--fullpath` | Output absolute paths instead of the provided relative paths |
| `--include=go,md` | Include only these extensions |
| `archive` | Archive matching source files as `archive.tar.zst` with Zstandard level 3 |
| `--include=**.json,**.yaml` | Add archive glob patterns to the defaults |
| `--pattern=**.js,**.ts` | Replace archive glob patterns entirely |
| `--output=source.tar.zst` | Set the archive output path |
| `--max-size=1MB` | Set the maximum archive file size; defaults to 1 MiB for archives |
| `--files` | Store matching files separately instead of generating `export.txt` |
| `--ai` | Add the lightweight AI navigation tool and project metadata |
| `--chatgpt` | ZIP preset: original files, AI navigator, file inventory, and reading guide |
| `--exclude-repo=PATH` | Exclude a repository folder and its contents (repeatable; relative to the archive folder) |
| `--clipboard` | Also copy the generated archive file to the clipboard; `--files` requires `--chatgpt` when copying |
| `autocomplete [shell]` | Print completion for Bash, Fish, Zsh, or PowerShell |
| `autocomplete install [shell]` | Install completion, detecting the current shell when omitted |
| `--exclude=json,lock` | Exclude these extensions |
| `--ignore-dir=.git,node_modules` | Skip files whose path contains any of these directory names |
| `!pattern` | Exclude files matching this glob pattern |
| `auto` | Detect project stacks and select relevant files from current directory |

Notes:
- Extensions can be written with or without a leading dot
- `--include`, `--exclude`, and `--ignore-dir` accept comma-separated values
- `--exclude-repo` accepts one folder path per option; paths are relative to the archive folder
- `--max-size` accepts bytes or suffixes such as `KB`, `MB`, `GB`, `KiB`, and `MiB`
- Binary files are skipped automatically
- Symbolic links are skipped automatically
- Glob results are sorted for deterministic output
- Files stream serially to preserve deterministic output and immediate error handling
- `auto` cannot be combined with explicit file paths or glob patterns
- `update` downloads the matching release archive, verifies its checksum, and replaces the current executable
- `!pattern` exclusions apply after all positive paths and glob patterns expand

### Auto Mode

`promptcat auto` detects mixed projects and selects source files, relevant manifests/configuration, root documentation, and GitHub Actions workflows. It supports Blood; Go; JavaScript, TypeScript, React, Vue, Svelte, Angular, Astro, and Nuxt; Python; Rust; Java and Kotlin; C#; Ruby; PHP; Swift; Dart/Flutter; Elixir; shell; Docker/Compose; and Terraform/HCL.

Auto mode skips lockfiles and common generated or dependency folders including `.git`, `node_modules`, `vendor`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.nox`, `.pixi`, `dist`, `build`, `coverage`, `target`, `.next`, `.nuxt`, `.svelte-kit`, and `.cache`. Use `--include`, `--exclude`, `--ignore-dir`, or `--max-size` to narrow its selection further.

## Globs and Shells

Quote glob patterns so `promptcat` expands them itself instead of letting your shell do it first.
That keeps behavior more consistent across Bash, Zsh, Fish, PowerShell, and `cmd.exe`.
Supported syntax includes `*`, `**`, `?`, and character classes such as `[ab]`, `[a-z]`, and `[!a]`.
Absolute glob paths are supported.

Recommended forms:

- macOS and Linux shells: `promptcat "cmd/**/*.go"`
- PowerShell: `promptcat 'cmd/**/*.go'`
- Windows Command Prompt: `promptcat "cmd/**/*.go"`

Prefer forward slashes in patterns even on Windows.
Examples such as `cmd/**/*.go` work across platforms.

Use a quoted `!pattern` to remove matching files. `--exclude` filters file extensions; `!pattern` filters paths:

```bash
promptcat "**/*.md" "!**/excluded/*.md"
promptcat "**/*" "!**/generated/**" "!**/vendor/**"
```

Supported pattern features:

- `*` matches within a single path segment
- `?` matches a single character within a path segment
- `**` matches across directories

## Output Format

Each file is wrapped in markers:

```text
<<<FILE: "path/to/file">>>
<file contents>
<<<END FILE>>>
```

This makes the output easy to paste into prompts and easy for downstream tooling to split or parse again later.

## Benchmarks

On Linux x86-64 (AMD Ryzen 9 5900X), the Blood 0.0.23 release build ran
`auto` 2.69× faster than the previous Go 1.27.0 build and used 81% less peak
memory. Both executables reported `promptcat 0.1.8 (dev)`.

| Workload | Go time | Blood time | Speedup | Go peak RSS | Blood peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Startup (`--version`) | 1.86 ms | 0.63 ms | 2.98× | 11.27 MiB | 2.52 MiB |
| Promptcat's 34 source files (`*.blood`) | 3.15 ms | 1.18 ms | 2.68× | 11.85 MiB | 3.25 MiB |
| Single 8 MiB text file | 17.42 ms | 2.20 ms | 7.91× | 11.47 MiB | 3.18 MiB |
| Recursive glob (`**/*.go`) | 19.49 ms | 7.12 ms | 2.74× | 18.08 MiB | 3.00 MiB |
| `auto` | 16.34 ms | 6.07 ms | 2.69× | 16.06 MiB | 3.08 MiB |
| `pack` (ZIP) | 60.23 ms | 42.02 ms | 1.43× | 18.75 MiB | 5.35 MiB |
| `archive` (TAR.ZST) | 41.30 ms | 25.98 ms | 1.59× | 16.82 MiB | 10.39 MiB |

The last four workloads used a Git repository with 500 generated Go files
(2.09 MB across 25 directories) and a `go.mod`. Each build ran four warmups
per workload, then 30 timed runs with alternating execution order, a warm
filesystem cache and stdout redirected to `/dev/null`. Times are medians;
speedups use unrounded values. Peak RSS is the median of 10 separate runs
measured with `/usr/bin/time`.

| Output size | Go | Blood |
| --- | ---: | ---: |
| Installed executable | 11.52 MB | 1.49 MB |
| Executable after stripping both builds | 7.80 MB | 1.49 MB |
| Generated ZIP | 513 KB | 489 KB |

Formatted text, the TAR's `export.txt` and all 501 original files in the ZIP
matched byte for byte. The ZIPs differed in JSON formatting and the embedded
navigator, which now recognizes Blood source and tests.

## Development

Run the native tests and the Python integration checks (including the embedded
navigator) from the checkout. The latter build a temporary executable unless
`PROMPTCAT_BIN` points to a binary you want to test. Install Git, tar and zstd
for all archive checks.

```bash
blood check
blood test
python3 -m unittest discover -s tests -p '*_test.py'
```

Optional mise tasks use Bun and ZX for build and release automation:

```bash
mise run setup
mise run build
mise run test
mise run install
```

`mise run build` writes a native release executable to `bin/`. CI tests Linux,
macOS and Windows. The release workflow builds each platform on its own runner,
cross-compiling the Intel Mac binary on Apple Silicon.

To publish a new GitHub release, push a semantic version tag:

```bash
mise run release VERSION=0.1.8
```

That task runs tests, creates the `v0.1.8` tag, and pushes it to GitHub.
The GitHub Actions release workflow then builds the binaries and publishes the release assets from GitHub-hosted runners.

## Contributing

Guidelines live in [`CONTRIBUTING.md`](./CONTRIBUTING.md).

## License

This project is licensed under the [MIT License](./LICENSE).
