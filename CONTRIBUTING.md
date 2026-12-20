# Contributing

Thanks for taking the time. The most useful contributions here are the ones that make a comparison fairer:
a faster idiomatic solution, a bug in a reference, a measurement that does not reproduce, a missing caveat.

Before a large change (a new language, a new algorithm, a change to how things are measured), please open an
issue first so we can agree on the shape of it. Small fixes can go straight to a pull request.

## Ground rules

- **Idiomatic, not golfed.** Each solution is written the way an experienced developer in that language would
  write it for production, with the standard library only: no third-party packages, no hand-written SIMD or
  assembly, single-threaded. A faster solution that reads like a contest entry is a variant, not the solution.
- **Only the algorithm region is the benchmark.** Code between `BEGIN ALGORITHM` and `END ALGORITHM` is the
  algorithm; the rest (reading the input, timing, printing) is the shared harness and stays the same in spirit
  in every language.
- **Generated files are generated.** `<algo>/README.md`, `<algo>/<lang>/PROMPT.md` and `<algo>/<lang>/check.sh`
  come from `tools/gen_tasks.py`; edit the template there, not the output.
- **Results are data.** Do not edit anything under `results/` or `*/agent-runs/` by hand. New results come from a
  full run of `run-bench.sh` or `run-agent.sh` (see the README).

## Set up

The checks need the pinned toolchains (x86-64 Linux; about 3 minutes):

```sh
sudo tools/install-toolchains.sh /opt/lang-bench
. /opt/lang-bench/env.sh
```

Or use the Docker image, which has the same toolchains:

```sh
docker build -t lang-bench .
docker run --rm -it -v "$PWD:/bench" lang-bench bash
```

On macOS or another OS the checks still run with whatever `clang++`, `rustc`, `go` and `python3` you have, but
the versions will differ from the pinned ones, so use that only for quick iteration.

## Run the checks

These are the same checks CI runs (`.github/workflows/check.yml`):

```sh
python3 tools/gen_tasks.py --check                      # generated files are up to date
python3 tools/harness.py fixtures && git diff --exit-code -- '*/tests'   # fixtures match tests/SHA256SUMS
python3 tools/harness.py check sieve cpp --hidden 7     # one implementation: public and hidden tests
01-sieve/rust/check.sh                                  # the same through the task folder's script
```

`IMPL` is a language id from `langs.json` (`cpp`, `rust`, `go`, `python`, `rattle`) or `<lang>-<variant>` for a
folder in `<algo>/<lang>/variants/`, for example `rust-unchecked`.

## Improve a solution

1. Change `<algo>/<lang>/solution/` (or add `<algo>/<lang>/variants/<name>/` if the point is to show a different
   approach next to the idiomatic one, and add a row to the variants table in the README).
2. Run its check with hidden tests: `python3 tools/harness.py check <algo> <impl> --hidden 1`.
3. In the pull request, say why the new code is what a developer in that language would write, and include a
   before/after timing from `python3 tools/harness.py bench --algo <algo> --impl <impl>` on the same machine.

## Add a language

A language is an entry in `langs.json` plus a folder in each algorithm.

1. Add the entry to `langs.json`: `name`, `source` (the main file), `build` and `run` commands, `version`.
   The `_comment` at the top lists the placeholders (`{src}`, `{out}`, `{isa_c}`, ...).
2. Pin the toolchain in `tools/install-toolchains.sh`, checked by SHA-256 like the others.
3. Add an idiom line and a build line for it to `IDIOM` and `BUILD` in `tools/gen_tasks.py`.
4. For every algorithm, write `<algo>/<lang>/solution/` and `<algo>/<lang>/stub/`. The stub is the solution with
   the algorithm region replaced by a `TODO` that compiles; copy the harness part from another language and keep
   it equivalent: read the file, time only the algorithm call, print the answer to stdout and `time_ns=<n>` to
   stderr.
5. `python3 tools/gen_tasks.py` writes `PROMPT.md` and `check.sh`; then run every check.
6. Add the language to the `for lang in ...` list of the stub step in `.github/workflows/check.yml`.

## Add an algorithm

1. Create `NN-name/tests/spec.py` with a module docstring (the task statement), `SIZES` (`S`, `M`, `L`),
   `bench_input(size)`, `public_cases()`, `hidden_cases(seed)` and `reference(inp)`. The reference must be
   independent of the solutions: a different method, or known answers. Use `tools/fixtures.py` for random bytes.
2. Add a title to `TITLES` and a level to `LEVELS` in `tools/gen_tasks.py`, and the level to `LEVELS` in
   `tools/harness.py`.
3. `python3 tools/harness.py fixtures NN-name` writes `tests/public/` and `tests/SHA256SUMS`.
4. Write a solution and a stub in every language, then `python3 tools/gen_tasks.py` and run every check.
5. Regenerate the cover (`uv run assets/build.py`): it draws one row per algorithm folder.

## Report a result that does not reproduce

Open a [result discrepancy](https://github.com/zifter/lang-bench/issues/new?template=result-discrepancy.yml)
issue with your `results/<run-id>/results.json` attached (it records the machine, toolchains, commands and
fixture hashes). Differences between machine types are expected; differences between runs of the same
binary on the same machine type beyond a few percent are interesting.

## Pull requests

- One topic per pull request. Keep generated files in sync (`tools/gen_tasks.py --check` passes).
- CI must be green: every implementation passes the public and hidden tests, and every stub fails them.
- Commit messages: a short summary line in the imperative, then whatever a reviewer needs to know.

By contributing you agree that your contribution is licensed under the [Apache License 2.0](LICENSE), and to
follow the [Code of Conduct](CODE_OF_CONDUCT.md).
