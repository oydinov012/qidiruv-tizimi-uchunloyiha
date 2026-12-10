"""Gunicorn shu fayldagi `application` obyekti orqali ilovani ishga tushiradi."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()
