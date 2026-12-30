#!/bin/sh
set -eu
cd "$(dirname "$0")"
for py in python3 /Library/Frameworks/Python.framework/Versions/3.*/bin/python3; do
    if "$py" -I -B -c 'import sys, tkinter; sys.exit(sys.version_info < (3,12))' 2>/dev/null; then
        exec "$py" -I -B lab.py gui "$@"
    fi
done
echo 'Se necesita Python 3.12 o superior con Tk. Consulta README.md.' >&2
exit 1
