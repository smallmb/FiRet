# syntax=docker/dockerfile:1
# Build from repository root:
#   docker build -f back/Dockerfile -t firet-backend .

# ---------------------------------------------------------------------------
# Stage 1: Compile TA-Lib C library (v0.6.4, compatible with TA-Lib==0.6.8)
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS talib-builder

ARG TALIB_VERSION=0.6.4
ARG TALIB_SRC_URL="https://github.com/TA-Lib/ta-lib/releases/download/v${TALIB_VERSION}/ta-lib-${TALIB_VERSION}-src.tar.gz"

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      ca-certificates \
      curl \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "${TALIB_SRC_URL}" -o /tmp/ta-lib.tar.gz \
    && tar -xzf /tmp/ta-lib.tar.gz -C /tmp \
    && cd "/tmp/ta-lib-${TALIB_VERSION}" \
    && ./configure --prefix=/usr/local \
    && make -j"$(nproc)" \
    && make install DESTDIR=/opt/talib \
    && rm -rf /tmp/ta-lib*

# ---------------------------------------------------------------------------
# Stage 2: Build Python virtualenv from back/requirements.txt
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS python-builder

ARG PIP_INDEX_URL=""

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    TA_INCLUDE_PATH=/usr/local/include \
    TA_LIBRARY_PATH=/usr/local/lib

COPY --from=talib-builder /opt/talib/usr/local/ /usr/local/

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      libffi-dev \
      libssl-dev \
      pkg-config \
    && rm -rf /var/lib/apt/lists/* \
    && ldconfig \
    && python -m venv /opt/venv

ENV PATH="/opt/venv/bin:${PATH}"
WORKDIR /build

COPY back/requirements.txt ./requirements.txt
RUN if [ -n "${PIP_INDEX_URL}" ]; then \
      pip install --upgrade pip -i "${PIP_INDEX_URL}" && \
      pip install -r requirements.txt -i "${PIP_INDEX_URL}"; \
    else \
      pip install --upgrade pip && \
      pip install -r requirements.txt; \
    fi

# ---------------------------------------------------------------------------
# Stage 3: Install Node.js 22 production dependencies for news_ai bridge
# ---------------------------------------------------------------------------
FROM node:22-bookworm-slim AS news-ai-builder

ARG NPM_REGISTRY=""

WORKDIR /news_ai
COPY back/app/adapters/news_ai/package.json back/app/adapters/news_ai/package-lock.json ./
RUN if [ -n "${NPM_REGISTRY}" ]; then \
      npm ci --omit=dev --registry="${NPM_REGISTRY}"; \
    else \
      npm ci --omit=dev; \
    fi

# ---------------------------------------------------------------------------
# Stage 4: Slim non-root runtime image (Python 3.12 + Node.js 22 + TA-Lib)
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS runtime

ENV FIRET_DOCKER=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Shanghai \
    PATH="/opt/venv/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates \
      libatomic1 \
      libgomp1 \
      libstdc++6 \
      tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && ln -snf "/usr/share/zoneinfo/${TZ}" /etc/localtime \
    && echo "${TZ}" > /etc/timezone \
    && groupadd --system --gid 10001 firet \
    && useradd --system --uid 10001 --gid firet --home-dir /app --shell /bin/sh firet

COPY --from=talib-builder /opt/talib/usr/local/ /usr/local/
RUN ldconfig

COPY --from=news-ai-builder /usr/local/bin/node /usr/local/bin/node
COPY --from=python-builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=firet:firet back/ ./
COPY --from=news-ai-builder --chown=firet:firet /news_ai/node_modules ./app/adapters/news_ai/node_modules
COPY infra/docker/run-collectors.sh /app/run-collectors.sh

RUN sed -i 's/\r$//' /app/run-collectors.sh \
    && chmod 755 /app/run-collectors.sh \
    && mkdir -p /app/var/secrets /app/var/logs \
    && chown -R firet:firet /app/var /app/run-collectors.sh

VOLUME ["/app/var"]
USER firet
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
