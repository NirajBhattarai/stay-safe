# Using stay-safe

Start in the project where you use your agent. The [README](../README.md#run-it-yourself) gives the uv command and a [prompt for either agent](../README.md#ask-codex-or-claude-code).

## Choose what to scan

From the project where you use your agent, run the quickstart with no flags to check the agents stay-safe finds. Codex discovery looks in its user folder. Claude Code discovery looks for `settings.json` under `$CLAUDE_CONFIG_DIR` or `~/.claude`, and for `.claude/settings.json` in the current directory. A project settings file alone is enough for a Claude Code report.

Append `--agent codex` or `--agent claude` to choose one agent. Append `--agent codex --agent claude` to request both. A requested agent with an unavailable settings folder gets an inspection gap alongside the other agent’s report. With neither agent detected and no flags, stay-safe assesses Codex defaults. A nonempty, decodable `CODEX_HOME` or a nonempty `CLAUDE_CONFIG_DIR` selects that folder even when it cannot be inspected.

To scan a particular Claude file, append `--agent claude --config /path/to/settings.json`. Bare `--config` selects Codex. Each selected file is an independent snapshot. Only Codex accepts `--rules`. Both file options skip `.claude.json` and `.credentials.json` and report a gap.

Claude Code command hooks appear as programs and HTTP hooks as network access. Commands and addresses are withheld. Account data, managed settings and plugin contents are outside discovery. The 0.3.1 release skips `.claude/settings.local.json`. Starting with the [project-local discovery change](https://github.com/chalkbadger/stay-safe/commit/a807b2b60223c22d1aae6852f32663b1d0c830bb), a project containing that file gets a Claude Code report naming it as unchecked and exit status 2. See the [Claude Code meanings table](../harnesses/claude-code.md) for supported settings and sources.

With `--format json`, a single report is an object with a `harness` field. For two agents the outer object contains a `reports` array, with Codex first and Claude Code second.

## Claude Code Cloud

Open a standalone session at [Claude Code on the web](https://claude.ai/code), outside any Claude Project. Select an Anthropic-hosted environment, your repository and the branch you want to check. A Project thread skips repository hooks and permission rules even when it shows the same file. A hosted session with multiple repositories skips repository hooks. The remote environment variable alone cannot distinguish these cases.

Paste the whole prompt. It downloads a pinned preview of the scanner inside the hosted workspace. See the [cloud settings evidence](../harnesses/claude-code.md) for the file and permission-mode scope.

```text
Before inspecting the checkout or running shell commands, confirm three facts:
Anthropic hosts this session, exactly one repository is connected, and this
is a standalone session opened outside Claude Projects. Use explicit session
details or my confirmation for this session. A missing or empty Project field
leaves the third fact unknown, even if the other two are confirmed. A desktop
origin, branch name or file in the checkout cannot establish it either.

If any requirement is known to be false, stop. Say "No scan ran" and tell me
to open https://claude.ai/code outside Projects, select an Anthropic-hosted
environment and connect just the intended repository.

Ask me about any missing facts and wait for my reply before proceeding.
If Project status is missing, ask: "Did you open this session from
inside a Claude Project or as a standalone Code session outside Projects?"
If I say it is a Project thread or cannot confirm a required fact, stop with
the same guidance. Continue only once all three facts are confirmed.

Locate that connected checkout and confirm its repository and branch against the
session selection. If it is missing or different, stop and tell me to select
the intended repository and branch in a new session. Do not clone a substitute.
From the connected checkout, run the following as one shell block:

stop_scan() { echo "No scan ran. $1" >&2; exit 1; }
[ "${CLAUDE_CODE_REMOTE:-}" = true ] || stop_scan "Open the selected hosted session."
root=$(git rev-parse --show-toplevel 2>/dev/null) && cd "$root" ||
  stop_scan "Reconnect the intended repository and open its checkout."
python3 -I -B -c 'import sys; sys.exit(sys.version_info < (3, 11))' ||
  stop_scan "Select an environment with Python 3.11 or newer."
scratch=$(cd -P "${TMPDIR:-/tmp}" && pwd -P) ||
  stop_scan "Choose writable temporary storage outside the checkout."
case "$scratch/" in "$root/"*) stop_scan "Choose temporary storage outside the checkout." ;; esac
scanner=$(mktemp -d "$scratch/stay-safe.XXXXXXXX") ||
  stop_scan "Use an environment with writable temporary storage."
revision=9f3f95533772888ec41e95aab16c415af15c694a
git -C "$scanner" init -q &&
  git -C "$scanner" fetch -q --depth=1 https://github.com/chalkbadger/stay-safe.git "$revision" &&
  git -C "$scanner" checkout -q --detach FETCH_HEAD ||
  stop_scan "The pinned scanner is unavailable. Retry in an environment already allowed to read the repository."
python3 -I -B "$scanner/stay_safe" --agent claude --format markdown

Show the scanner's report unchanged, its actual exit status, and any diagnostic
on stderr. If a precondition stopped the block, explain how to proceed and say
no scan ran. Do not give a scanner exit status in that case. Put your own notes
under "Agent's own report". Keep the existing network policy. Do not open auth
files, run configured hooks, or change my checkout.
```

To check an edit, use the report’s event, matcher group and hook number to find the entry in `.claude/settings.json`. Remove that handler if you choose, leave the other settings in place, and repeat the same prompt in the same checkout.

## Python setup

Stay Safe needs Python 3.11 or newer. In a terminal, check the Python you will use:

```sh
python3 --version
```

If it reports 3.11 or newer, continue with the Git or ZIP instructions below. If the command
is missing or the version is older, use a supported Python already installed, or
install one yourself:

- **macOS:** follow [Python's official macOS installation guide](https://docs.python.org/3/using/mac.html).
  Choose a currently supported release from [python.org](https://www.python.org/downloads/macos/).
- **Linux:** follow [Python's official Unix guidance](https://docs.python.org/3/using/unix.html#getting-and-installing-the-latest-version-of-python)
  and your distribution's instructions for installing a supported Python alongside
  its system Python.

Keep the operating system's Python. After installation, open a new terminal and
verify the command for the version you installed. For example, if you installed
Python 3.15:

```sh
python3.15 --version
```

Replace `python3.15` with your installed version's command, or its
quoted absolute executable path. Use that same interpreter wherever these
instructions say `python3`. Installing a newer version does not necessarily change
what `python3` launches. No pip install or uv is needed for the clone/ZIP flow.

The older-Python error may suggest an existing 3.11–3.13 command. If another
supported version is installed, verify and use its command as above. Releases
before this guidance may say to install Python and run `python3.11`; use the version
you actually installed instead.

## Other ways to run

Keep your terminal in the project you want to scan. The last command in each example runs the scanner by its path. You can append the same options as in the README.

### With Git

```sh
scanner_dir=$(mktemp -d) &&
  git clone --quiet --branch v0.3.1 https://github.com/chalkbadger/stay-safe.git "$scanner_dir/stay-safe" &&
  python3 -I -B "$scanner_dir/stay-safe/stay_safe"
```

### Without Git

[Download the v0.3.1 ZIP](https://github.com/chalkbadger/stay-safe/archive/refs/tags/v0.3.1.zip) and extract it in your Downloads folder. From your project, run:

```sh
python3 -I -B "$HOME/Downloads/stay-safe-0.3.1/stay_safe"
```

If you extracted the ZIP elsewhere, use the absolute path to its `stay_safe` folder.

## Options

There are no third-party dependencies. From this checkout:

```sh
python3 -m stay_safe
python3 -m stay_safe --config /path/to/config.toml
python3 -m stay_safe --config /path/to/user.toml --config /path/to/project.toml
python3 -m stay_safe --config /path/to/config.toml --format json
python3 -m stay_safe --rules /path/to/default.rules
python3 -m stay_safe --config /path/to/config.toml --rules /path/to/default.rules
python3 -m stay_safe --save
```

Explicit `--config` and `--rules` options inspect only the selected files as
independent snapshots. Select at most one rules file. The report goes to standard
output and nothing is written. Redirect it to a new file to share it; never redirect onto an input file.

To check whether a Codex settings file explicitly grants sandboxed commands write access to a
project’s `.codex` directory, name the project you use with Codex:

```sh
python3 -m stay_safe --workspace /path/to/project --config /path/to/config.toml
```

You can also use `--workspace DIR` with the usual Codex settings discovery. The option supplies a
directory for comparison. It does not select any additional configuration files. Use a direct
path to the project. stay-safe compares each file's absolute and home-relative roots after applying
Codex's path normalization. A home-relative root needs an absolute `HOME`. If it is missing or
relative, the report names those unchecked entries and still reports any independent direct grant.
Other relative roots, unresolved aliases and the wider effects of the
folders remain under “Not checked.”
See the [Codex meanings](../harnesses/codex.md) for the configured boundary.

## How files are found

For a Codex report with no file arguments, the reader opens `config.toml` and `rules/default.rules`
under `$CODEX_HOME`. If the variable is unset or empty, the reader falls back to `~/.codex`.
It uses the same fallback for invalid UTF-8 on Unix or an unpaired UTF-16 surrogate on Windows, as
Codex does. Other `.rules` files in that `rules/` directory are not read; their
presence, or a `rules/` directory that cannot be listed, is an [inspection gap](../contracts/claims.md#see_every_connection_and_setting-i-see-supported-settings-and-saved-approvals-from-my-files-with-defaults-identified).
So are a `hooks.json` file, plugins in `plugins/cache`, skills in `skills` and an
`environments.toml` file, which are not read, an `environments.toml` that is not a
file, and a failure to check the last three. The default scan looks for visible user
skills under the Codex skills folder. It skips hidden folders, including the bundled
`.system` folder. A
`CODEX_HOME` that is missing or not a directory, or a home directory that cannot
be determined, is an inspection gap and no defaults are assessed.

When automatic discovery finds no default configuration file, the report identifies
its absence and assesses documented defaults (shell environment, the ChatGPT Apps connection). Approval and sandbox
settings remain unknown, so this assessment still exits `2`. See the
[inspection contract](../contracts/claims.md#see_every_connection_and_setting-i-see-supported-settings-and-saved-approvals-from-my-files-with-defaults-identified) for the behavior and checks.

## Export findings as SARIF

```sh
python3 -m stay_safe --format sarif > stay-safe.sarif
```

Open the file in a SARIF 2.1.0 viewer. Each agent has a run containing findings
as results and inspection gaps as warnings in its invocation. A logical location
identifies the setting. Review visible configuration names before sharing.
A complete inspection with no findings produces no results or warnings and exits 0.
An incomplete inspection still writes the document and exits 2. For example, if
your selected rules file is missing, its run contains a warning about the file.

### Show a setting in GitHub Code Scanning

Run from the checkout of the commit you will upload. Select a committed config
and request repository locations. This repository's synthetic sample defines
`approval_policy` on line 2.

```sh
python3 -m stay_safe --config tests/runs_without_a_coding_agent/sample.toml \
  --format sarif --sarif-repo-locations > stay-safe.sarif
```

The exporter checks the selected path in `HEAD` and the Git index, then checks
the bytes it inspected against the Git blob at that path. A newly staged file,
a staged edit, or an unstaged edit keeps its findings and logical IDs. Commit the
file in the checkout to get verified lines. Unrelated staged changes do not
affect an otherwise matching file.

Pass the SARIF to GitHub's [`upload-sarif` action](https://github.com/github/codeql-action/tree/v4/upload-sarif)
using `contents: read` and `security-events: write`. Use the same workflow and
file path on repeat uploads. Review the relative filenames before sharing.

Automatic discovery, `--rules`, untracked files, symlink paths and paths outside
the checkout keep their logical IDs. A relative path can use `..` within the
checkout. Sparse checkouts can supply locations for individual regular files
present in the index. Directories represented only by a tree entry, split
indexes, indexes with an omitted checksum (`index.skipHash`, also enabled by
`feature.manyFiles`), and explicit
`GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` or `GIT_INDEX_FILE` overrides
keep their paths private.

stay-safe reads local Git metadata directly, including loose objects and packs
with version 2 indexes. If it cannot verify the commit or a required tree, the
affected findings keep their logical IDs. This can happen on an unborn branch
or when a required object exists only in a remote or alternate object store.

Each opt-in run with missing locations includes a SARIF invocation warning.
`partial-repository-locations` gives the missing count when some findings have
verified lines. `no-repository-locations` covers a run where all are missing.
Both list the affected rule IDs and logical entry IDs in
`properties.unlocatedFindings`. A fully located run or a run with no findings
has no location warning. The diagnostic exit status still reflects inspection gaps.
The default SARIF export keeps input paths private.

## Save the report as a page: `--save`

`--save` also writes the report as a self-contained page, `stay-safe-report.html`, in
the current directory for an installed package, or the stay-safe folder for a clone
or ZIP, replacing the one from the previous run. It prints the same report,
then one last line with a command that opens the page: `open '<path>'` on macOS,
`xdg-open '<path>'` elsewhere, with the path quoted for the shell. Paste that command to
read the formatted report in your browser; stay-safe doesn't run it. Attach the file to
share it; the last line names the saved location, so leave it out when you share the
printed report. The page has the same content as the Markdown
report, and no scripts or network requests: it uses only document structure, text and link
elements ([HTML element index](https://html.spec.whatwg.org/multipage/indices.html#elements-3)), and its headings
carry the [anchors GitHub gives them](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#section-links), so the report's own links work on the page. It is the only file stay-safe's code writes,
and only with `--save`; Python itself may cache compiled code in `stay_safe/__pycache__`. If the page can't be written, for example in a read-only sandbox,
stay-safe says so in one line and prints the report. `--save` can't be combined
with `--format json` or `--format sarif`.

## Symlinks

A symlinked configuration or rules file is refused and reported as an inspection gap. stay-safe opens each file
with `O_NOFOLLOW`, which [fails when the last part of the path is a link](https://pubs.opengroup.org/onlinepubs/9799919799/functions/open.html).

## Platforms

stay-safe runs only on Unix. CI runs the test suite on Linux and macOS with
Python 3.11 and the latest 3.x; Windows is untested.

## Exit status

Exit status `0` means the supported fields in the selected files were inspected;
it is not a safety score. Status `2` means the report names inspection gaps (listed under Not checked), or the arguments were invalid and no report was produced.
See [the inspection-limits contract](../contracts/claims.md#understand_inspection_limits-i-can-tell-what-the-report-establishes-and-what-needs-further-checking)
for what accompanies a report with gaps.

## If the agent cannot download

[Download the v0.3.1 ZIP](https://github.com/chalkbadger/stay-safe/archive/refs/tags/v0.3.1.zip) on the computer where you use the agent. The ZIP supplies the scanner. The session also needs access to the project and home settings you want to inspect.

In your local project session, replace `ARCHIVE_PATH` with the ZIP’s full path and paste this prompt:

```text
First identify where your tools run and confirm you can see my intended project,
environment, and the ZIP at "ARCHIVE_PATH". If any is unavailable, stop and explain.
Extract the ZIP into a new temporary folder outside my project. From my project's
working directory, run python3 -I -B "/absolute/path/to/extracted/stay_safe",
substituting the actual path to the stay_safe package folder. Use Python 3.11 or
newer. If Python is missing or too old, point me to https://github.com/chalkbadger/stay-safe/blob/main/docs/usage.md#python-setup
and let me install it. Show the report exactly as printed and its exit status,
then your notes under "Agent's own report". Don't open auth files, run configured
commands, or change files outside the temporary folder.
```

The report marks its commit “(release archive)”. See [release provenance](report.md#the-commit-and-release-archives).
