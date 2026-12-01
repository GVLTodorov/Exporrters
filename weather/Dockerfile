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
RUN go build -o weather-exporter .

# === Run Stage ===
FROM alpine:latest
# Icon Dozzle shows next to the container (https://dozzle.dev/guide/app-icons).
LABEL dev.dozzle.icon="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA1MTIgNTEyIiByb2xlPSJpbWciIGFyaWEtbGFiZWw9IldlYXRoZXIgZXhwb3J0ZXIgaWNvbiI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJiZyIgeDE9IjAiIHkxPSIwIiB4Mj0iMSIgeTI9IjEiPjxzdG9wIG9mZnNldD0iMCIgc3RvcC1jb2xvcj0iI2ZmYzQ4YSIvPjxzdG9wIG9mZnNldD0iLjQ1IiBzdG9wLWNvbG9yPSIjZTY1MjJjIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjNmUxZDBiIi8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+PHJlY3Qgd2lkdGg9IjUxMiIgaGVpZ2h0PSI1MTIiIHJ4PSIxMDQiIGZpbGw9InVybCgjYmcpIi8+PGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjZmZmIiBzdHJva2Utd2lkdGg9IjM0IiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjIxMCIgY3k9IjIwMCIgcj0iNTgiLz48cGF0aCBkPSJNMjEwIDkydi04TTExOCAyMDBoLThNMTQ1IDEzNWwtNi02TTI3NSAxMzVsNi02TTE0NSAyNjVsLTYgNiIvPjwvZz48cGF0aCBkPSJNMTk2IDM5NmgxNzBhNjIgNjIgMCAwIDAgNC0xMjQgOTIgOTIgMCAwIDAtMTc2IDIyIDUyIDUyIDAgMCAwIDIgMTAyWiIgZmlsbD0iI2ZmZiIgc3Ryb2tlPSIjYjgzYTFiIiBzdHJva2Utd2lkdGg9IjE0IiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+PC9zdmc+Cg=="

# Set up necessary CA certificates for HTTP requests
RUN apk --no-cache add ca-certificates

# Set working directory
WORKDIR /app

# Copy the compiled binary from the builder stage
COPY --from=builder /app/weather-exporter .

# Ensure the binary has execution permissions
RUN chmod +x weather-exporter

# Expose the metrics port
EXPOSE 8080

# Command to run the exporter
CMD  ["./weather-exporter"]
