# === Build Stage ===
FROM golang:1.27 AS builder

ENV CGO_ENABLED=0

ARG VERSION=dev

# Set the working directory
WORKDIR /app

# Copy Go module files and download dependencies
COPY go.mod go.sum ./
RUN go mod download && go mod verify

# Copy the source code
COPY . .

# Run tests before building the release binary
RUN go test ./...

# Build the Go application for Linux
RUN go build -ldflags "-X main.version=${VERSION}" -o ping-exporter .

# === Run Stage ===
FROM alpine:latest
# Icon Dozzle shows next to the container (https://dozzle.dev/guide/app-icons).
LABEL dev.dozzle.icon="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA1MTIgNTEyIiByb2xlPSJpbWciIGFyaWEtbGFiZWw9IlBpbmcgZXhwb3J0ZXIgaWNvbiI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJiZyIgeDE9IjAiIHkxPSIwIiB4Mj0iMSIgeTI9IjEiPjxzdG9wIG9mZnNldD0iMCIgc3RvcC1jb2xvcj0iI2ZmYzQ4YSIvPjxzdG9wIG9mZnNldD0iLjQ1IiBzdG9wLWNvbG9yPSIjZTY1MjJjIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjNmUxZDBiIi8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+PHJlY3Qgd2lkdGg9IjUxMiIgaGVpZ2h0PSI1MTIiIHJ4PSIxMDQiIGZpbGw9InVybCgjYmcpIi8+PGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjZmZmIiBzdHJva2Utd2lkdGg9IjM0IiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0xOTkgMjk5YTgwIDgwIDAgMCAxIDExNCAwTTE1MCAyNTBhMTUwIDE1MCAwIDAgMSAyMTIgME0xMDEgMjAxYTIyMCAyMjAgMCAwIDEgMzEwIDAiLz48L2c+PGNpcmNsZSBjeD0iMjU2IiBjeT0iMzY2IiByPSIzNCIgZmlsbD0iI2ZmZiIvPjwvc3ZnPgo="

# setcap grants the compiled binary CAP_NET_RAW so it can send/receive raw
# ICMP echo as a non-root user, without the compose file needing
# privileged/cap_add/NET_RAW/user: overrides — see
# PING_EXPORTER_REQUIREMENTS.md section 6.
RUN apk --no-cache add libcap && \
    adduser -D -H -u 10001 exporter

WORKDIR /app

COPY --from=builder /app/ping-exporter .

RUN setcap cap_net_raw+ep ./ping-exporter

USER exporter

# Expose the metrics port
EXPOSE 9427

# Command to run the exporter
CMD ["./ping-exporter"]
