# Contributing to SentinelFIM

Thanks for helping out! This project is intentionally small and dependency-free.

1. Fork the repo and create a branch: `git checkout -b feature/my-change`
2. Make your change and add a test in `tests/`
3. Run the suite: `python -m unittest discover -s tests -v`
4. Open a pull request describing **what** changed and **why**

**Ground rules**
- Standard library only (no third-party runtime dependencies)
- Keep it defensive: this is a monitoring tool, not an offensive one
- Be kind in reviews and issues
