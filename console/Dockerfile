# The approvals console: Next.js, built once, served by its standalone server.
FROM node:24-slim AS build
WORKDIR /console
RUN corepack enable
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

FROM node:24-slim
WORKDIR /console
ENV NODE_ENV=production PORT=8100 HOSTNAME=0.0.0.0
COPY --from=build /console/.next/standalone ./
COPY --from=build /console/.next/static ./.next/static
EXPOSE 8100
CMD ["node", "server.js"]
