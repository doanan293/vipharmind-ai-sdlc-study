# B3 agent sandbox: one coding-agent session per `docker run --rm` (sdlc_harness.b3.sandbox).
# Built by build.sh, which stages the host's pinned CLI binaries into the context (bin/, codex/).
# Ubuntu 24.04 like the host: /usr/bin/python3.12 is the same path on both sides, so a .venv
# built in here also runs on the host (grading), and node_modules match the host's Node 24.
FROM ubuntu:24.04

ARG NODE_VERSION=24.15.0
ARG PLAYWRIGHT_VERSION=1.63.0
ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl gnupg git jq less procps ripgrep unzip xz-utils file \
        python3.12 libatomic1 tini \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" \
        > /etc/apt/sources.list.d/docker.list \
    && apt-get update && apt-get install -y --no-install-recommends \
        docker-ce-cli docker-compose-plugin docker-buildx-plugin \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
        | tar -xJ -C /usr/local --strip-components=1 \
        --exclude CHANGELOG.md --exclude LICENSE --exclude README.md \
    && node --version

# Chromium + its system libraries at the frontend's Playwright version, readable by any uid.
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN npx -y "playwright@${PLAYWRIGHT_VERSION}" install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/* /root/.npm \
    && chmod -R a+rX /ms-playwright

# Host binaries, copied as-is (exact versions the study pins; build.sh checks them).
COPY bin/ /usr/local/bin/
COPY codex/ /opt/codex/
RUN ln -s /opt/codex/bin/codex /usr/local/bin/codex \
    && claude --version && agy --version && codex --version && uv --version

# uv: the system Python only (same interpreter path as the host), never downloads.
ENV UV_PYTHON_PREFERENCE=only-system \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    DISABLE_AUTOUPDATER=1 \
    PATH=/usr/local/bin:/usr/bin:/bin

ARG B3_IMAGE_VERSIONS=""
LABEL b3.role="agent-image" b3.versions="${B3_IMAGE_VERSIONS}"
ENTRYPOINT ["/usr/bin/tini", "--"]
