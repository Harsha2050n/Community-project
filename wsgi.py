"""Entry point for web hosts (PythonAnywhere, gunicorn wsgi:application)."""
import os
os.environ.setdefault("HTTPS", "1")  # send the login cookie over HTTPS only
from app import create_app

application = create_app()
