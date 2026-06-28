# Сборка Go-шлюза
FROM golang:1.23 AS build

WORKDIR /src
COPY go.mod ./
COPY main.go ./
# tidy подтянет go.sum и indirect-зависимости при наличии сети на этапе сборки
RUN go mod tidy && CGO_ENABLED=0 go build -trimpath -o /ingestion .

# Минимальный рантайм-образ
FROM gcr.io/distroless/static-debian12
COPY --from=build /ingestion /ingestion
EXPOSE 8080
ENTRYPOINT ["/ingestion"]
