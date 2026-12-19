#!/usr/bin/env bash
here="$(cd "$(dirname "$0")" && pwd)"
PYTHONPATH="$(cygpath -w "$here")" exec "$here/.runtime/venv/Scripts/python.exe" -m kairon.cli "$@"
