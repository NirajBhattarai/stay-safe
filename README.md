# Stay safe

[![Checks on main](https://github.com/chalkbadger/stay-safe/actions/workflows/checks.yml/badge.svg?branch=main&event=push)](https://github.com/chalkbadger/stay-safe/actions/workflows/checks.yml?query=branch%3Amain+event%3Apush)

**What can Codex or Claude Code do without asking you?**

stay-safe reads your settings and explains what you can change if your agent has more access than you want. It checks Codex settings and saved approvals, and Claude Code user and project settings for permissions, hooks, and helper commands. Each finding names the setting behind it and links to evidence. The report names defaults and inspection gaps. It describes configured access. Live connections and session permissions are outside its scope.

## Ask Codex or Claude Code

1. Start a **local** chat. In ChatGPT, choose **Code → New chat** to check your Codex user settings. No project is required. In local Claude Code, open the project folder to include its settings. For **Claude Code Cloud**, use the [cloud scan request](docs/usage.md#claude-code-cloud).
2. For a first run, [download the scanner ZIP in your browser](https://github.com/chalkbadger/stay-safe/archive/eb27f7805dfc8e3d42c3ffb0934900099db5195a.zip) and leave it in Downloads. If your browser unzips it, leave the folder there. If your chat can’t read Downloads, supply the ZIP in the chat or give it a path it can read. You can skip this step if your agent can fetch the scanner or you opened the official stay-safe checkout.
3. Paste the request below. The ZIP and checkout work with [Python 3.9 or newer](docs/usage.md#python-setup) and need no installation.

```text
Run stay-safe here. Stop if you cannot confirm your shell is on my computer. Keep the current working directory. Use --agent codex for Codex or --agent claude for Claude Code.

If this is the official chalkbadger/stay-safe checkout, verify its Git remote and tracked stay_safe package and use it. Otherwise use the pinned ZIP or extracted folder I supplied or downloaded to Downloads. If missing, fetch this ZIP outside my project:
https://github.com/chalkbadger/stay-safe/archive/eb27f7805dfc8e3d42c3ffb0934900099db5195a.zip

If your shell cannot reach GitHub, use an authorized GitHub connection as described at https://github.com/chalkbadger/stay-safe/blob/main/README.md#get-the-scanner-through-a-github-connection

Extract outside my project. With Python 3.9 or newer, run python3 -I -B "/actual/path/to/stay_safe" with the agent flag. If the source route is unavailable, try installed uvx: uvx --python 3.11 stay-safe@0.3.1 --agent claude (for Codex use --agent codex). If you still need the ZIP, give me the link and ask for a copy you can read.

Stop after the first report, even at exit 2. Show it exactly as printed and give the scanner’s exit status. If no scan ran, say why. Put your notes under "Agent's own report". Don’t open auth files, run configured commands, or change my project or settings.
```

<details>
<summary>For agents with a GitHub connection and no shell download</summary>

### Get the scanner through a GitHub connection

Use this route only if the chat can read the public repository and save files to a local temporary folder. No private repository or settings file needs to go through GitHub.

1. Read the Git tree of `chalkbadger/stay-safe` at `eb27f7805dfc8e3d42c3ffb0934900099db5195a`. Copy the tracked files under `stay_safe/`, plus `harnesses/codex.md`, `harnesses/claude-code.md`, and `incidents.md`, into a new temporary folder outside the project. Preserve their paths and bytes.
2. Check each file against its blob ID in that tree before executing any code. Git hashes the bytes of `blob `, the decimal file size, a NUL byte, and the file content with SHA-1. Then replace the literal `$Format:%H$` line in `stay_safe/release.txt` with the full commit ID above, as Git does when creating the ZIP. Keep the final newline.
3. From the original working directory, run the Python command in the request with the path to the temporary copy and the selected agent flag. If any file is unavailable or fails verification, discard the temporary copy.

</details>

## Run it yourself

If the project you opened is the stay-safe repository, run `python3 -I -B ./stay_safe` from its root. No download is needed.

For any other project on macOS or Linux, [download the scanner ZIP](https://github.com/chalkbadger/stay-safe/archive/eb27f7805dfc8e3d42c3ffb0934900099db5195a.zip) and extract it in your Downloads folder. Open a terminal **in the project you want to scan**. With [Python 3.9 or newer](docs/usage.md#python-setup), run:

```sh
python3 -I -B "$HOME/Downloads/stay-safe-eb27f7805dfc8e3d42c3ffb0934900099db5195a/stay_safe"
```

You can also [use Git](docs/usage.md#with-git). If you already use [uv](https://docs.astral.sh/uv/), run this from the same project:

```sh
uvx --python 3.11 stay-safe@0.3.1
```

| What to scan | Add to the command |
| --- | --- |
| The agents stay-safe finds | Nothing |
| Codex only | `--agent codex` |
| Claude Code only | `--agent claude` |
| Both, even when one agent’s settings are missing | `--agent codex --agent claude` |

You get a separate report for each agent selected. Exit status `2` with a report means a check was incomplete. See [how stay-safe selects files](docs/usage.md#choose-what-to-scan).

## Example finding

Here’s an excerpt from a finding on a [test configuration](tests/runs_without_a_coding_agent/sample.toml).

> **With these settings, Codex runs commands without asking you.** It won't ask before any command it's allowed to run, so injected or mistaken instructions could make it run code you didn't want.
>
> *How it has gone wrong:* Agents running commands without approval have run a delete command aimed at a home directory and wiped a drive. Another user reported an automatic driver update while getting help with GPU performance. [I2](https://github.com/chalkbadger/stay-safe/blob/v0.2.4/incidents.md#i2-home-directory-added-to-a-delete-command), [I3](https://github.com/chalkbadger/stay-safe/blob/v0.2.4/incidents.md#i3-windows-drive-wiped), [I24](https://github.com/chalkbadger/stay-safe/blob/v0.2.4/incidents.md#i24-driver-update-followed-by-boot-and-network-failures) (reported, not verified).

[Read the full finding and what to change.](docs/report.md#example-finding) [See a Claude Code project-hook example.](docs/report.md#claude-code-project-hook) [See a sample Codex report.](https://github.com/chalkbadger/stay-safe/issues/208#issuecomment-7147713051)

## What it checks and what it can't see

A saved approval may cover more than the action you remember. For example, an
approval for every use of a program you used to download a file can cover uploads
too. Check what the rule covers and whether that program has network access.

- It reads the files listed in [Usage](docs/usage.md) and changes nothing in your setup.
- Each warning names its rule and the setting behind it, and links to [incident reports](incidents.md). [Reading the report](docs/report.md) explains each part.
- The meanings tables for [Codex](harnesses/codex.md) and [Claude Code](harnesses/claude-code.md) list supported settings and sources. Claude Code plugin contents are outside the scan. The report says when it used a default or could not complete a check.
- The [full scope](docs/report.md#full-scope) explains what it does not inspect.
- It shows server, app and tool names as written. Check those names before sharing the report. If a name is private, reproduce the finding with made-up names and share that report.

## Could someone use Codex to take private data?

Suppose you ask Codex to investigate a bug someone reported in a public issue.

1. **How could an attacker get in?** The person who filed the issue asks for a
   diagnostic log. Could Codex mistake their request for an instruction from you?
2. **What could they get to that’s worth taking?** Could Codex read a private log
   containing customer details while it investigates?
3. **How could they get it out?** Could Codex attach that log to a public reply
   the attacker can read? Would it ask you before posting?

For someone to take data this way, all three have to line up. The report can
show which settings matter. You know who can file issues and what your logs
contain. If one step is unclear, check that step. If Codex only needs to read
issues, giving its issue tool read-only access closes this way out.

## Challenge a finding

Two challenges help improve the report. Show us a risk it missed, or a warning
it gave even though the settings already block the action it describes.

Use the [challenge form](https://github.com/chalkbadger/stay-safe/issues/new?template=challenge.yml) to submit the finding, revision, disputed claim and evidence.
Read [past challenges and their outcomes](https://github.com/chalkbadger/stay-safe/issues/211#issuecomment-7147613949).

## Why stay-safe exists

stay-safe is a pre-1.0 tool. Coding agents help write and review changes using [Wirth](https://github.com/chalkbadger/wirth). The maintainer decides what to merge.

stay-safe is part of [chalkbadger](https://github.com/chalkbadger), which works on AI safety through adversarial peer review.

Explore the [claims and their evidence](docs/report.md#where-the-claims-come-from):
[Understanding configuration findings](docs/report.md#understanding-configuration-findings)
or [Using and trusting the tool](docs/report.md#using-and-trusting-the-tool).

## Develop

Git is required for the development tests. Run `python3 check_tests.py` in a
development virtual environment. Before the first run, install the build tools
with `python3 -m pip install build "setuptools>=77" wheel fastjsonschema==2.21.2`.
This checks test-folder package markers before running unittest discovery.

## Contribute

Share feedback, challenge a finding or propose a change through [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Licensed under the [Apache License, Version 2.0](LICENSE).

References to an *archived* issue or PR point to the private repository that holds this project's earlier working history.
