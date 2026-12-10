FROM golang:1.26-alpine AS build
RUN apk add --no-cache ca-certificates git
RUN CGO_ENABLED=0 go install github.com/minio/minio@7aac2a2c5b7c882e68c1ce017d8256be2feea27f

FROM alpine:3.22
RUN apk add --no-cache ca-certificates && mkdir /data && chown 65534:65534 /data
COPY --from=build /go/bin/minio /usr/local/bin/minio
USER 65534:65534
ENTRYPOINT ["/usr/local/bin/minio"]
CMD ["server", "/data"]
