FROM node:20-alpine

WORKDIR /app

COPY --chown=node:node package.json package-lock.json ./
RUN chown node:node /app
USER node
RUN npm ci && mkdir .next

COPY --chown=node:node . .

EXPOSE 3000
CMD ["npm", "run", "dev"]
