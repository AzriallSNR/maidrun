# Build from the repo root:  docker build -f docker/Dockerfile -t maidrun .
FROM nginx:alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY game/index.html /usr/share/nginx/html/index.html
COPY game/index.html /usr/share/nginx/html/game.html
COPY game/assets /usr/share/nginx/html/assets
EXPOSE 80
