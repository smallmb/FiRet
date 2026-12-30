# syntax=docker/dockerfile:1
# Build from repository root:
#   docker build -f stock-analysis-web/Dockerfile -t firet-frontend .

# ---------------------------------------------------------------------------
# Stage 1: Build Vue 3 + TypeScript + Vite SPA
# ---------------------------------------------------------------------------
FROM node:22-alpine AS builder

ARG NPM_REGISTRY=""

WORKDIR /app

COPY stock-analysis-web/package.json stock-analysis-web/package-lock.json ./
RUN if [ -n "${NPM_REGISTRY}" ]; then \
      npm ci --registry="${NPM_REGISTRY}"; \
    else \
      npm ci; \
    fi

COPY stock-analysis-web/ ./
RUN npm run build

# ---------------------------------------------------------------------------
# Stage 2: Serve static bundle and reverse-proxy /api/ via Nginx 1.27
# ---------------------------------------------------------------------------
FROM nginx:1.27-alpine AS runtime

RUN rm -rf /usr/share/nginx/html/*
COPY --from=builder /app/dist /usr/share/nginx/html
COPY infra/docker/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1/nginx-health"]
