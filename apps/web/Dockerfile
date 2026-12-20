# syntax=docker/dockerfile:1
#
# DPDP Lens web app: Vite build served by nginx (unprivileged, port 8080).
# nginx proxies /api and the JSON/POST side of /p/... to the API (see nginx.conf).
#
# Build context is the REPOSITORY ROOT:
#   docker build -f apps/web/Dockerfile -t dpdp-lens-web .
# Behind a TLS-intercepting proxy, pass its CA bundle as an OPTIONAL BuildKit secret
# (a no-op when absent):  --secret id=extra_ca,src=/path/to/ca-bundle.crt

FROM node:22-alpine AS build
WORKDIR /src/apps/web
ENV npm_config_update_notifier=false npm_config_fund=false npm_config_audit=false
COPY apps/web/package.json apps/web/package-lock.json ./
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/extra_ca; fi \
 && npm ci
COPY apps/web/ ./
RUN npm run build

FROM nginx:alpine
# Our own main config (pid and temp paths in /tmp so nginx runs as the unprivileged "nginx" user).
RUN rm -f /etc/nginx/conf.d/default.conf
COPY apps/web/nginx.conf /etc/nginx/nginx.conf
COPY --from=build /src/apps/web/dist /usr/share/nginx/html
USER nginx
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
CMD ["nginx", "-g", "daemon off;"]
