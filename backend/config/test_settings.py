"""Settings for the test run: supplies a throwaway secret key so tests need no .env."""
import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key")

from .settings import *  # noqa: E402,F401,F403
