# Build context: recipes/travelagent
FROM node:24-slim
RUN npm install --global pnpm@11.24.0
WORKDIR /recipe
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile --prod
COPY . .
ENV NODE_ENV=production
EXPOSE 8787
CMD ["node", "host/main.ts"]
