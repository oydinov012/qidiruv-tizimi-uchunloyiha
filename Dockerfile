# Bitta image: Python + kutubxonalar + ilova kodi. Modellar image ichida EMAS:
# ular birinchi ishga tushishda "models" volume'ga bir marta yuklab olinadi.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # HuggingFace modellari keshi (volume'ga ulanadi)
    HF_HOME=/models \
    # Baza, PDF'lar va vektorlar (volume'ga ulanadi)
    DATA_DIR=/app/data

WORKDIR /app

# 1) torch'ning faqat CPU versiyasi (~200 MB). Oddiy "pip install torch"
#    Linux'da CUDA bilan ~3 GB yuklaydi, bizga esa GPU majburiy emas.
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch

# 2) Qolgan kutubxonalar. requirements.txt alohida nusxalanadi: kod o'zgarganda
#    Docker bu qatlamni keshdan oladi va kutubxonalarni qayta o'rnatmaydi.
COPY requirements.txt .
RUN pip install -r requirements.txt

# 3) Ilova kodi
COPY . .
RUN python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "docker/entrypoint.sh"]
