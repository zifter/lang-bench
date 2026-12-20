# The pinned toolchains of the benchmark (C++, Rust, Go, Python). Rattle is built separately: tools/install-rattle.sh.
#   docker build -t lang-bench .
#   docker run --rm -v "$PWD:/bench" lang-bench ./run-bench.sh --label my-machine
FROM ubuntu:24.04
COPY tools/install-toolchains.sh /tmp/install-toolchains.sh
RUN bash /tmp/install-toolchains.sh /opt/lang-bench && rm -f /opt/lang-bench/*.tar.* && \
    apt-get install -y -qq --no-install-recommends binutils >/dev/null && rm -rf /var/lib/apt/lists/*
ENV LANG_BENCH_ENV=/opt/lang-bench/env.sh
WORKDIR /bench
