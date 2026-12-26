import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from zipfile import ZipFile

from support import promptcat


class PromptcatTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "example project"
        self.root.mkdir()

    def write(self, name, contents):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(contents)
        return path

    def git(self, *args):
        return subprocess.check_output([
            "git", "-c", "user.name=Promptcat", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", *args,
        ], cwd=self.root).strip().decode()

    def test_stream_preserves_markers_at_read_boundary_and_internal_newlines(self):
        block = b"x" * 65531 + b"\r<<<END FILE>>>" + b"\n" * 350000
        self.write("text", block + b"<<<FILE: x>>>\n\n" + b"\n" * 350000)
        self.write("raw", b"\x00data")
        self.write("--literal", b"last")
        result = promptcat(self.root, "text", "raw", "--", "--literal")
        self.assertIn(b"Skipping (binary content): raw", result.stderr)
        expected = b'<<<FILE: "text">>>\n' + block.replace(b"<<<", b"\\<<<")
        expected += b'\\<<<FILE: x>>>\n<<<END FILE>>>\n\n<<<FILE: "--literal">>>\nlast\n<<<END FILE>>>\n\n'
        self.assertEqual(result.stdout, expected)

    def test_globs_auto_filters_and_absolute_paths(self):
        self.write("package.blood", b'Package { name: "app" }')
        main = self.write("src/main.blood", b"namespace app")
        self.write("src/helper.blood", b"namespace util")
        self.write("src/gen/noise.blood", b"noise")
        self.write("src/extra.json", b"{}")
        opts = ["--ignore-dir=gen", "--include=Blood", "--fullpath"]
        result = promptcat(self.root, "src/**/*", "!**/helper.*", *opts)
        self.assertEqual(result.stdout.decode(), f'<<<FILE: "{main.as_posix()}">>>\nnamespace app\n<<<END FILE>>>\n\n')
        auto = promptcat(self.root, "auto", *opts)
        self.assertIn(b"namespace app", auto.stdout)
        self.assertNotIn(b"noise", auto.stdout)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux descriptor limit and FIFO")
    def test_links_fifos_and_deep_directories(self):
        import resource
        def limit_descriptors():
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        self.write("deep/" * 100 + "leaf.txt", b"kept")
        self.write("other/data.txt", b"outside")
        (self.root / "link").symlink_to("other")
        os.mkfifo(self.root / "input.fifo")
        result = promptcat(self.root, "link/data.txt", "link/*.txt", "input.fifo", "deep/**/*.txt", preexec_fn=limit_descriptors)
        self.assertIn(b"symlink path", result.stderr)
        self.assertIn(b"not regular", result.stderr)
        self.assertNotIn(b"outside", result.stdout)
        self.assertIn(b"kept", result.stdout)

    @unittest.skipIf(os.name == "nt", "POSIX clipboard capture backend")
    def test_clipboard_folder_mixed_with_explicit_input(self):
        self.write("src/main.go", b"package main")
        self.write("src/app.ts", b"excluded")
        self.write("src/drop.go", b"excluded")
        self.write("src/.env", b"private")
        self.write("src/node_modules/dep", b"ignored")
        self.write("src/big", b"x" * 1048577)
        self.write("notes.txt", b"notes")
        for name in ("pbcopy", "wl-copy"):
            backend = self.base / name
            backend.write_text('#!/bin/sh\n/bin/cat > "$CAPTURE"\n')
            backend.chmod(0o755)
        capture = self.base / "copied"
        env = dict(os.environ, PATH=str(self.base), CAPTURE=str(capture))
        for inputs in ([], ["."], [str(self.root)], ["src", "notes.txt", "src/main.go"]):
            with self.subTest(inputs=inputs):
                result = promptcat(self.root, "clipboard", *inputs, "--exclude=ts", "!**/drop.go", env=env)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"Copied Promptcat output", result.stderr)
                text = capture.read_bytes()
                self.assertEqual(text.count(b"<<<FILE:"), 2)
                self.assertEqual(text.count(b"package main"), 1)
                self.assertIn(b"notes.txt", text)

    def test_pack_without_external_tools_and_inventory(self):
        sources = {"src/hello λ.ts": "const café = 1;\r\n".encode(), "src/a.blood": b"namespace app", "empty": b"", "export.txt": b"literal"}
        for path, data in sources.items():
            self.write(path, data)
        self.write(".env", b"private")
        self.write("node_modules/a", b"ignored")
        self.write("bad", b"caf\xe9")
        self.write("big", b"x" * 1025)
        self.write("bin.dat", b"a\0b")
        self.write("nested/omit", b"excluded")
        env = dict(os.environ, PATH=str(self.base))
        dest = self.base / "example project.zip"
        for cmd in (["pack"], ["archive", "--chatgpt"]):
            result = promptcat(self.root, *cmd, "--exclude-repo=nested", "--max-size=1KiB", "--verbose", f"--output={self.base}", env=env)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(b"\x1b", result.stderr)
            self.assertIn(b"Included: empty", result.stderr)
            self.assertIn(b"Skipping (sensitive path): .env", result.stderr)
            self.assertIn(b"Archive created successfully", result.stderr)
            with ZipFile(dest) as archive:
                self.assertIsNone(archive.testzip())
                self.assertIn("START_HERE.md", archive.namelist())
                index = json.loads(archive.read(".promptcat/files.json"))
                self.assertEqual(index["selection"]["maxFileBytes"], 1024)
                self.assertEqual(index["selection"]["excludedRepositories"], ["nested"])
                self.assertEqual([row["path"] for row in index["files"]], sorted(sources))
                for record in index["files"]:
                    data = sources[record["path"]]
                    self.assertEqual(archive.read(record["path"]), data)
                    self.assertEqual(record["size"], len(data))
                    self.assertEqual(record["sha256"], hashlib.sha256(data).hexdigest())
                    self.assertEqual(record["lines"], len(data.splitlines()))
                self.assertEqual({row["path"]: row["reason"] for row in index["skipped"]}, {
                    ".env": "sensitive path", "node_modules": "ignored directory", "bad": "non-UTF-8 text",
                    "big": "too large", "bin.dat": "binary content", "nested": "excluded repository",
                })

    def test_output_validation_and_atomic_replacement(self):
        self.write("main", b"source")
        path = self.write("review.ZIP", b"old")
        promptcat(self.root, "pack", "--output=review.ZIP")
        before = path.read_bytes()
        with ZipFile(path) as archive:
            self.assertNotIn(path.name, archive.namelist())
            self.assertEqual(archive.read("main"), b"source")
        for output in ("missing", "missing/a.zip", "wrong.tar"):
            promptcat(self.root, "pack", f"--output={output}", success=False)
        self.write("START_HERE.md", b"must not overwrite the guide")
        promptcat(self.root, "pack", "--output=review.ZIP", success=False)
        self.assertEqual(path.read_bytes(), before)

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_scoped_history_and_worktree_patches_ignore_external_diff(self):
        self.git("init", "-q")
        self.write("included.go", b"first\n")
        self.write("excluded.json", b"private\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.git("update-ref", "refs/remotes/origin/base", "HEAD")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/base")
        self.write("included.go", b"second\n")
        self.git("commit", "-qam", "feature")
        commit = self.git("rev-parse", "HEAD")
        self.write("included.go", b"staged\n")
        self.git("add", "included.go")
        self.write("included.go", b"unstaged\n")
        self.write("excluded.json", b"must-not-be-in-patch\n")
        self.git("config", "diff.external", "promptcat-test-missing-diff")
        promptcat(self.root, "pack", "--pattern=**.go")
        with ZipFile(self.root / "archive.zip") as archive:
            project = json.loads(archive.read(".promptcat/project.json"))
            self.assertEqual(project["fileCount"], 1)
            self.assertEqual(project["repositories"][0]["path"], ".")
            paths = {row["path"] for row in project["patches"]}
            self.assertEqual(paths, {f".promptcat/patches/root/{name}.patch" for name in (commit, "worktree")})
            for path in paths:
                patch = archive.read(path)
                self.assertIn(b"included.go", patch)
                self.assertNotIn(b"excluded.json", patch)
                self.assertNotIn(b"must-not-be-in-patch", patch)
            self.assertIn(b"+unstaged", archive.read(".promptcat/patches/root/worktree.patch"))
        promptcat(self.root, "pack", env=dict(os.environ, PATH=str(self.base)), success=False)

    @unittest.skipUnless(shutil.which("tar") and shutil.which("zstd"), "requires tar and zstd")
    def test_archive_filters_across_layouts(self):
        self.write(".gitignore", b"*.tmp\n!keep.tmp\n")
        self.write("drop.tmp", b"ignored")
        self.write("keep.tmp", b"keep\r\n")
        self.write(".env", b"hidden")
        self.write("renamed", b"-----BEGIN RSA PRIVATE KEY-----\n")
        self.write("logo", b"<?xml version='1.0'?><svg></svg>")
        self.write("Caddyfile", b"site\n")
        for flags in ([], ["--ai"], ["--files"], ["--files", "--ai"]):
            with self.subTest(flags=flags):
                result = promptcat(self.root, "archive", *flags, "--explain")
                self.assertIn(b"Skipping (private key content): renamed", result.stderr)
                self.assertIn(b"Skipping (gitignore): drop.tmp", result.stderr)
                raw = subprocess.check_output(["zstd", "-dcq", self.root / "archive.tar.zst"])
                with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
                    names = set(archive.getnames())
                    self.assertEqual(".promptcat/tools.py" in names, "--ai" in flags)
                    sources = {n for n in names if not n.startswith(".promptcat/")}
                    if "--files" in flags:
                        self.assertEqual(sources, {"Caddyfile", ".gitignore", "keep.tmp"})
                        self.assertEqual(archive.extractfile("keep.tmp").read(), b"keep\r\n")
                    else:
                        self.assertEqual(sources, {"export.txt"})
                        self.assertEqual(archive.extractfile("export.txt").read(), promptcat(self.root, ".gitignore", "Caddyfile", "keep.tmp").stdout)
