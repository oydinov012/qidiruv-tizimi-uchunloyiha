#!/bin/sh
# Konteyner ishga tushganda bajariladigan buyruqlar.
set -e

# Baza jadvallarini yaratish/yangilash (allaqachon bor bo'lsa — hech narsa qilmaydi).
python manage.py migrate --noinput

# Gunicorn: 1 ta jarayon (process) va 4 ta oqim (thread).
#  * 1 jarayon — chunki modellar har jarayonda alohida xotira egallaydi (~4 GB),
#    fon ishchisi ham bitta bo'lishi kerak;
#  * 4 oqim — bir vaqtda bir nechta so'rovga xizmat qilish uchun;
#  * timeout 300 — birinchi qidiruvda model yuklanishi uzoq davom etishi mumkin.
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 1 \
    --threads 4 \
    --timeout 300 \
    --access-logfile -
