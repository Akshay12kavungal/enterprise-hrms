from .base import *  # noqa: F401, F403

DEBUG = True

# Fallback to local memory cache when Redis isn't running locally
if not os.getenv("REDIS_URL"):  # noqa: F405
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
