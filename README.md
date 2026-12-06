<div align="center">

<img src="./assets/banner.svg" width="100%" alt="SentinelFIM - File Integrity Monitor" />

<br/>

<a href="https://github.com/ix-mhzx/SentinelFIM/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/ix-mhzx/SentinelFIM/ci.yml?branch=main&style=for-the-badge&labelColor=0E0C08&color=FFD700&label=CI" alt="CI" /></a>
<img src="https://img.shields.io/badge/PYTHON-3.9%2B-0E0C08?style=for-the-badge&labelColor=D4AF37&logo=python&logoColor=0E0C08" alt="Python 3.9+" />
<img src="https://img.shields.io/badge/DEPENDENCIES-ZERO-0E0C08?style=for-the-badge&labelColor=FFD700" alt="Zero dependencies" />
<img src="https://img.shields.io/badge/TESTS-14%20PASSING-0E0C08?style=for-the-badge&labelColor=FF9F1C" alt="14 tests" />
<a href="./LICENSE"><img src="https://img.shields.io/badge/LICENSE-MIT-0E0C08?style=for-the-badge&labelColor=D4AF37" alt="MIT License" /></a>

<br/><br/>

<a href="#overview"><img src="https://img.shields.io/badge/01-OVERVIEW-0E0C08?style=flat-square&labelColor=FFD700" /></a>
<a href="#features"><img src="https://img.shields.io/badge/02-FEATURES-0E0C08?style=flat-square&labelColor=D4AF37" /></a>
<a href="#how-it-works"><img src="https://img.shields.io/badge/03-HOW%20IT%20WORKS-0E0C08?style=flat-square&labelColor=FF9F1C" /></a>
<a href="#quick-start"><img src="https://img.shields.io/badge/04-QUICK%20START-0E0C08?style=flat-square&labelColor=FFD700" /></a>
<a href="#usage"><img src="https://img.shields.io/badge/05-USAGE-0E0C08?style=flat-square&labelColor=D4AF37" /></a>
<a href="#limitations"><img src="https://img.shields.io/badge/06-LIMITATIONS-0E0C08?style=flat-square&labelColor=FF9F1C" /></a>
<a href="#team"><img src="https://img.shields.io/badge/07-TEAM-0E0C08?style=flat-square&labelColor=FFD700" /></a>

<br/><br/>

<img src="./assets/demo.svg" width="100%" alt="Animated terminal demo: init a baseline, simulate tampering, then detect the changes" />

<img src="./assets/divider.svg" width="100%" alt="" />

</div>

## Overview

**SentinelFIM** is a small, dependency-free **file integrity monitor** (FIM) written in pure Python.

You point it at a directory and it takes a cryptographic **baseline** (a hash of every file). Later, you ask it to **verify**, and it tells you exactly which files were **modified**, **added** or **removed**. That is the core idea behind tools like Tripwire, AIDE and OSSEC, and a classic **blue-team** control for spotting tampering, backdoors and unauthorized configuration changes.

> Built as a first open-source security project to learn hashing, secure design and clean CLI engineering.

<div align="center"><img src="./assets/divider.svg" width="100%" alt="" /></div>

## Features

<div align="center">
<img src="./assets/features.svg" width="100%" alt="Features: SHA-256 hashing, change detection, tamper-evident baseline, HTML and JSON reports, CI-friendly exit codes, zero dependencies" />
</div>

<div align="center"><img src="./assets/divider.svg" width="100%" alt="" /></div>

## How it works

<div align="center">
<img src="./assets/flow.svg" width="100%" alt="Pipeline: target, hash, baseline, compare, report" />
</div>

1. **`init`** walks the target, streams every file through the hash and stores a JSON snapshot.
2. The baseline also stores a **digest of itself**, so accidental or careless edits are refused on load.
3. **`check`** re-scans the target and compares it to the baseline.
4. Results are printed in the terminal and can be exported as **HTML** or **JSON**.

<div align="center"><img src="./assets/divider.svg" width="100%" alt="" /></div>

## Quick start

```bash
git clone https://github.com/ix-mhzx/SentinelFIM.git
cd SentinelFIM

# 1) take a baseline of a directory
python -m sentinelfim init ./examples/sample_target

# 2) ...time passes, something changes...

# 3) verify and write a report
python -m sentinelfim check ./examples/sample_target -r report.html
```

Or run the full scripted demo (it copies the sample data to a temp folder, tampers with it, then detects it):

```bash
bash examples/demo.sh
```

Optional: install the `sentinelfim` command with `pip install .`

## Usage

| Command | What it does |
| :-- | :-- |
| `sentinelfim init <dir>` | Create a baseline (`--algo`, `--ignore PATTERN`, `--force`) |
| `sentinelfim check <dir>` | Compare against the baseline (`-r report.html` or `report.json`) |
| `sentinelfim show` | Print baseline metadata (`--files` lists every tracked file) |

Common flags: `-b/--baseline FILE` (default `.sentinel-baseline.json`) and `--no-color`.

**Exit codes**: built for scripts, cron jobs and CI:

| Code | Meaning |
| :---: | :-- |
| `0` | Clean, no changes |
| `1` | Integrity violation, changes detected |
| `2` | Error (bad path, missing or tampered baseline, ...) |

```bash
# example: alert from cron
sentinelfim check /etc/myapp -b /root/myapp.baseline.json || mail -s "FIM alert" admin@example.com < /dev/null
```

### Sample report

<div align="center">
<img src="./assets/report-preview.png" width="85%" alt="HTML report showing one modified, one added and one removed file" />
</div>

<div align="center"><img src="./assets/divider.svg" width="100%" alt="" /></div>

## Project structure

```text
SentinelFIM/
├── sentinelfim/
│   ├── core.py        # hashing, scanning, baseline, compare
│   ├── cli.py         # init / check / show commands
│   ├── report.py      # HTML + JSON reports
│   └── __main__.py    # python -m sentinelfim
├── tests/             # 14 unit tests (unittest)
├── examples/          # sample data + demo.sh
├── assets/            # README visuals
└── .github/workflows/ # CI on Python 3.9 - 3.13
```

## Limitations

Being honest about what a tool does *not* do is part of good security engineering:

- **Not real-time.** It checks on demand (use cron / a scheduler); it does not watch the filesystem live.
- **The baseline digest detects corruption and careless edits, not a determined attacker.** Someone with write access can edit the files *and* recompute the digest. For real tamper-resistance, store the baseline **offline or read-only** and/or sign it.
- **Contents only.** Permissions, ownership and timestamps are not tracked yet.
- **Symlinks are skipped**, never followed.
- It is a learning-grade project, **not a replacement** for hardened tools like AIDE or Tripwire.

## Roadmap

- [x] SHA-256 / SHA-512 / SHA3 / BLAKE2b hashing
- [x] Added / modified / removed detection
- [x] Self-checking baseline
- [x] HTML + JSON reports
- [x] Unit tests and CI
- [ ] Track permissions and ownership
- [ ] Signed baselines (HMAC / public-key)
- [ ] Watch mode (`--watch`)
- [ ] Email / webhook alerts

## Team

<div align="center">

<table>
<tr>
<td align="center" width="200">
<a href="https://github.com/ix-mhzx"><img src="https://github.com/ix-mhzx.png?size=120" width="100" alt="ix-mhzx" /></a><br/>
<b><a href="https://github.com/ix-mhzx">ix-mhzx</a></b><br/>
<sub>Creator & maintainer</sub>
</td>
<td align="center" width="200">
<a href="https://github.com/Adam-ZS"><img src="https://github.com/Adam-ZS.png?size=120" width="100" alt="Adam-ZS" /></a><br/>
<b><a href="https://github.com/Adam-ZS">Adam-ZS</a></b><br/>
<sub>Collaborator</sub>
</td>
<td align="center" width="200">
<a href="https://github.com/mandoof1"><img src="https://github.com/mandoof1.png?size=120" width="100" alt="mandoof1" /></a><br/>
<b><a href="https://github.com/mandoof1">mandoof1</a></b><br/>
<sub>Collaborator</sub>
</td>
</tr>
</table>

Built together by **[ix-mhzx](https://github.com/ix-mhzx)**, **[Adam-ZS](https://github.com/Adam-ZS)** and **[mandoof1](https://github.com/mandoof1)**.

</div>

Contributions are welcome. See [CONTRIBUTING.md](./CONTRIBUTING.md).

## Responsible use

SentinelFIM is a **defensive** tool. Only monitor systems and data that you own or are explicitly authorized to administer.

## License

Released under the [MIT License](./LICENSE).

<div align="center">

<br/>

<img src="./assets/footer.svg" width="100%" alt="Detect. Verify. Defend." />

</div>
