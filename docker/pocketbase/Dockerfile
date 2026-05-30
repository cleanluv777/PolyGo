FROM alpine:latest

ARG POCKETBASE_VERSION=0.38.0

RUN apk add --no-cache unzip wget \
    && wget -q https://github.com/pocketbase/pocketbase/releases/download/v${POCKETBASE_VERSION}/pocketbase_${POCKETBASE_VERSION}_linux_amd64.zip \
    && unzip pocketbase_${POCKETBASE_VERSION}_linux_amd64.zip -d /pb/ \
    && rm pocketbase_${POCKETBASE_VERSION}_linux_amd64.zip \
    && chmod +x /pb/pocketbase

COPY pb_migrations/ /pb/pb_migrations/

WORKDIR /pb
EXPOSE 8090
CMD ["./pocketbase", "serve", "--http=0.0.0.0:8090"]
