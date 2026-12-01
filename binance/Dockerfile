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

# Build the Go application for Linux
RUN go build -o exporter .

# === Run Stage ===
FROM alpine:latest
# Icon Dozzle shows next to the container (https://dozzle.dev/guide/app-icons).
LABEL dev.dozzle.icon="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA1MTIgNTEyIiByb2xlPSJpbWciIGFyaWEtbGFiZWw9IkJpbmFuY2UgZXhwb3J0ZXIgaWNvbiI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJiZyIgeDE9IjAiIHkxPSIwIiB4Mj0iMSIgeTI9IjEiPjxzdG9wIG9mZnNldD0iMCIgc3RvcC1jb2xvcj0iI2ZmYzQ4YSIvPjxzdG9wIG9mZnNldD0iLjQ1IiBzdG9wLWNvbG9yPSIjZTY1MjJjIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjNmUxZDBiIi8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+PHJlY3Qgd2lkdGg9IjUxMiIgaGVpZ2h0PSI1MTIiIHJ4PSIxMDQiIGZpbGw9InVybCgjYmcpIi8+PGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjZmZmIiBzdHJva2Utd2lkdGg9IjM0IiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjI1NiIgY3k9IjI1NiIgcj0iMTQwIi8+PC9nPjxwYXRoIGQ9Ik0yNTYgMTc2IDMzNiAyNTYgMjU2IDMzNiAxNzYgMjU2WiIgZmlsbD0iI2ZmZiIvPjwvc3ZnPgo="

# Set up necessary CA certificates for HTTP requests
RUN apk --no-cache add ca-certificates

# Set working directory
WORKDIR /app

# Copy the compiled binary from the builder stage
COPY --from=builder /app/exporter .

# Ensure the binary has execution permissions
RUN chmod +x exporter

# Expose the metrics port
EXPOSE 8080

# Command to run the exporter
CMD  ["./exporter"]
