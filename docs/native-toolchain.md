# Verification

Run `python scripts/verify.py` from a clean checkout with CPython 3.14.
It verifies the locked evok environment, checks and tests with peaches,
and builds and independently installs both distributions.

Routine CI runs only on Wispsy's private Ubuntu x64, Apple silicon macOS,
and Windows x64 runners. A maintainer reviews and pins the exact source
commit in the private controller. Pushes, pull requests, and GitLab mirror
updates do not start jobs. The Wispsy App posts **Private runner
qualification** on the checked GitHub commit. Local contributors can run
the same verifier with the command above.

The separate, manual GitHub **Release** workflow still runs release checks,
including Intel macOS, on a tag. Its PyPI upload is off by default. An Apple
silicon result does not qualify Intel macOS.
