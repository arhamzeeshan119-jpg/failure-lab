# ---------- Node part ----------
FROM node:20-alpine AS node-deps
WORKDIR /app
COPY package*.json ./
RUN npm install

FROM node-deps AS node-test
COPY . .
# RUN_ID changes every build, so Docker never reuses an old test result (needed for flaky tests)
ARG RUN_ID=0
RUN echo "run $RUN_ID" > /dev/null && npm test

FROM node-deps AS node-build
COPY . .
RUN npm run build

# ---------- Python part ----------
FROM python:3.11-slim AS py-deps
WORKDIR /app
COPY py/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM py-deps AS py-test
COPY py/ .
# RUN_ID changes every build, so Docker never reuses an old test result (needed for flaky tests)
ARG RUN_ID=0
RUN echo "run $RUN_ID" > /dev/null && python -m pytest -q

# ---------- Final image ----------
FROM nginx:alpine AS runtime
COPY --from=node-build /app/dist /usr/share/nginx/html
EXPOSE 80
