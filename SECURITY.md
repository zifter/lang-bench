# Security policy

## What this repository is

Benchmark code: small programs that read a file, run an algorithm and print the answer, plus scripts that
install toolchains and run them. Nothing here is a library or a service, and nothing here should be used in
production. In particular, **the ChaCha20 implementations are benchmarks, not cryptography**: they are not
constant-time and have not been reviewed. Use a vetted library.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Report it privately through GitHub:
**Security → Report a vulnerability** on this repository. Include what you found, how to reproduce it and the
impact you expect. You can expect a first reply within 7 days.

In scope:

- The scripts that run with elevated rights: `tools/install-toolchains.sh`, `tools/install-rattle.sh` (run with
  `sudo`) and `run-agent.sh` (runs `tcpdump` and the agent as another user through `sudo`).
- Download pinning: every toolchain download in `tools/install-toolchains.sh` is checked against a SHA-256, and
  Rattle is built from a pinned commit. A way around either is in scope.
- The agent sandbox in `run-agent.sh`: the agent may read and edit files only in its task folder and run only
  `./check.sh`. A way for the agent to reach outside it, or to change what the judge sees, is in scope.
- Anything in the repository or its history that should not be public (a token, a credential, a private host).

## Rattle

[Rattle](https://github.com/anthropics/rattle) is a research preview from Anthropic. Its authors publish it as
unmaintained and not security audited, and it builds only for x86-64 Linux. It is not part of this repository:
`tools/install-rattle.sh` fetches and builds it from a pinned commit. Report problems in Rattle itself to its
repository, not here. Its own threat model is `docs/THREAT_MODEL.md` in the Rattle repository.

What a Rattle proof covers in this benchmark is described in the README ("What Rattle proves here"). A proof
is only as good as its trusted base (the front end, the proof checker, the model of x86 and Linux, the
toolchain binary), so a proved program here is a research result, not a security guarantee.
