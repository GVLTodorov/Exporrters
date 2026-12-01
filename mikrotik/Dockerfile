# === Build Stage ===
FROM golang:1.27 AS builder

ENV CGO_ENABLED=0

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
RUN go build -o mikrotik-exporter .

# === Run Stage ===
FROM alpine:latest
# Icon Dozzle shows next to the container (https://dozzle.dev/guide/app-icons).
LABEL dev.dozzle.icon="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA1MTIgNTEyIiByb2xlPSJpbWciIGFyaWEtbGFiZWw9Ik1pa3JvVGlrIGV4cG9ydGVyIGljb24iPjxkZWZzPjxsaW5lYXJHcmFkaWVudCBpZD0iYmciIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiNmZmM0OGEiLz48c3RvcCBvZmZzZXQ9Ii40NSIgc3RvcC1jb2xvcj0iI2U2NTIyYyIvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iIzZlMWQwYiIvPjwvbGluZWFyR3JhZGllbnQ+PC9kZWZzPjxyZWN0IHdpZHRoPSI1MTIiIGhlaWdodD0iNTEyIiByeD0iMTA0IiBmaWxsPSJ1cmwoI2JnKSIvPjxnIGZpbGw9Im5vbmUiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLXdpZHRoPSIzNCIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIj48cmVjdCB4PSIxMjYiIHk9IjI2MiIgd2lkdGg9IjI2MCIgaGVpZ2h0PSIxMTAiIHJ4PSIyNCIvPjxwYXRoIGQ9Ik0xOTAgMjYyIDE2MiAxNDBNMzIyIDI2MmwyOC0xMjIiLz48L2c+PGcgZmlsbD0iI2ZmZiI+PGNpcmNsZSBjeD0iMTg2IiBjeT0iMzE3IiByPSIxOCIvPjxjaXJjbGUgY3g9IjI0NiIgY3k9IjMxNyIgcj0iMTgiLz48Y2lyY2xlIGN4PSIzMDYiIGN5PSIzMTciIHI9IjE4Ii8+PC9nPjwvc3ZnPgo="

# Set up necessary CA certificates for HTTPS requests
RUN apk --no-cache add ca-certificates

# Set working directory
WORKDIR /app

# Copy the compiled binary from the builder stage
COPY --from=builder /app/mikrotik-exporter .

# Ensure the binary has execution permissions
RUN chmod +x mikrotik-exporter

# Expose the metrics port
EXPOSE 8080

# Command to run the exporter
CMD ["./mikrotik-exporter"]
