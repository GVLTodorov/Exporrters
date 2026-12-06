FROM python:3.15.2-alpine AS build
RUN apk add --update --no-cache gcc musl-dev libffi-dev openssl-dev
COPY . /app/
WORKDIR /app
# --prefix keeps the copy below independent of the Python version.
# netifaces (via python-miio) is unmaintained and fails on GCC 14+ where
# -Wint-conversion is an error by default; keep it a warning as before.
RUN CFLAGS="-Wno-error=int-conversion" pip install --no-cache-dir --prefix=/install .

FROM python:3.15.2-alpine
# Icon Dozzle shows next to the container (https://dozzle.dev/guide/app-icons).
LABEL dev.dozzle.icon="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA1MTIgNTEyIiByb2xlPSJpbWciIGFyaWEtbGFiZWw9IlhpYW9taSBleHBvcnRlciBpY29uIj48ZGVmcz48bGluZWFyR3JhZGllbnQgaWQ9ImJnIiB4MT0iMCIgeTE9IjAiIHgyPSIxIiB5Mj0iMSI+PHN0b3Agb2Zmc2V0PSIwIiBzdG9wLWNvbG9yPSIjZmZjNDhhIi8+PHN0b3Agb2Zmc2V0PSIuNDUiIHN0b3AtY29sb3I9IiNlNjUyMmMiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiM2ZTFkMGIiLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48cmVjdCB3aWR0aD0iNTEyIiBoZWlnaHQ9IjUxMiIgcng9IjEwNCIgZmlsbD0idXJsKCNiZykiLz48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmYiIHN0cm9rZS13aWR0aD0iMzQiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCI+PHBhdGggZD0iTTIyMiAzMDBWMTUyYTM0IDM0IDAgMCAxIDY4IDB2MTQ4Ii8+PGNpcmNsZSBjeD0iMjU2IiBjeT0iMzUyIiByPSI2MiIvPjwvZz48Y2lyY2xlIGN4PSIyNTYiIGN5PSIzNTIiIHI9IjM2IiBmaWxsPSIjZmZmIi8+PHBhdGggZD0iTTI1NiAzNDBWMjAwIiBzdHJva2U9IiNmZmYiIHN0cm9rZS13aWR0aD0iMjYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIvPjxwYXRoIGQ9Ik0zNzIgMTgyYy0yMiAzMC0zNCA0OC0zNCA2NGEzNCAzNCAwIDAgMCA2OCAwYzAtMTYtMTItMzQtMzQtNjRaIiBmaWxsPSIjZmZmIi8+PC9zdmc+Cg=="
# Python buffers stdout when it is a pipe, which held log lines back from
# `docker logs` for minutes at a time.
ENV PYTHONUNBUFFERED=1
COPY --from=build /install /usr/local
CMD app --ip $IP --port 8000 --token $TOKEN
