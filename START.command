#!/bin/bash
cd "$(dirname "$0")" || exit 1
set -e
trap 'echo "Ошибка запуска. Проверьте Python 3 с Tkinter."; read -r -p "Нажмите Enter..."' ERR
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -c "import tkinter"
.venv/bin/python -m pip install --no-index --find-links=wheels -r requirements.txt
.venv/bin/python pc/app.py
