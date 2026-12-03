# Stay safe

[![Checks on main](https://github.com/chalkbadger/stay-safe/actions/workflows/checks.yml/badge.svg?branch=main&event=push)](https://github.com/chalkbadger/stay-safe/actions/workflows/checks.yml?query=branch%3Amain+event%3Apush)

**What can Codex or Claude Code do without asking you?**

stay-safe reads your settings and explains what you can change if your agent has more access than you want. It checks Codex settings and saved approvals, and Claude Code user and project settings for permissions, hooks, and helper commands. Each finding names the setting behind it and links to evidence. The report names defaults and inspection gaps. It describes configured access. Live connections and session permissions are outside its scope.

## Ask Codex or Claude Code

On your computer, open the project you want to check in Codex or Claude Code and paste the request below. The agent downloads the scanner for you. The ZIP runs with Python 3.9 or newer, without installing uv or stay-safe. If you use **Claude Code Cloud**, [copy the cloud scan request](docs/usage.md#claude-code-cloud) to scan the connected repository.

```text
Run stay-safe for the agent I'm using. First confirm your tools are running on my computer in the project I opened. If they aren’t, stop and tell me.
With Python 3.9 or newer, download this ZIP into a temporary folder outside my project and extract it there:
https://github.com/chalkbadger/stay-safe/archive/eb27f7805dfc8e3d42c3ffb0934900099db5195a.zip
Keep my project as the working directory. Run python3 -I -B "/absolute/path/to/extracted/stay_safe" using the actual path. Add --agent codex for Codex or --agent claude for Claude Code.
If that Python is unavailable and uvx is installed, run `uvx --python 3.11 stay-safe@0.3.1 --agent claude` from my project. For Codex, replace --agent claude with --agent codex.
If neither route is available, tell me what stopped the scan.
Show the report exactly as printed and its exit status. Put your notes under "Agent's own report".
Don't open auth files, run configured commands, or change my project or settings.
```

If the agent asks for download permission, approve it for this run. If it cannot download the scanner, [give it a ZIP you downloaded](docs/usage.md#if-the-agent-cannot-download).

## Run it yourself

On macOS or Linux, [download the scanner ZIP](https://github.com/chalkbadger/stay-safe/archive/eb27f7805dfc8e3d42c3ffb0934900099db5195a.zip) and extract it in your Downloads folder. Open a terminal **in the project you want to scan**. With [Python 3.9 or newer](docs/usage.md#python-setup), run:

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
