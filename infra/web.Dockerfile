FROM node:22-bookworm-slim
WORKDIR /srv
RUN corepack enable
COPY . .
RUN pnpm install --frozen-lockfile
# Headless Chromium for the launch kit (poster PDF, share image)
RUN pnpm --filter web exec playwright install --with-deps chromium
# NEXT_PUBLIC_* is baked into the browser bundle at build time
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_BASE_DOMAIN
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL NEXT_PUBLIC_BASE_DOMAIN=$NEXT_PUBLIC_BASE_DOMAIN
RUN pnpm --filter web build
ENV PORT=3000
CMD ["sh", "-c", "pnpm --filter web exec next start -p ${PORT}"]
