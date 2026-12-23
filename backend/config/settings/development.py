from .base import *  # noqa: F401, F403

DEBUG = True

for _host in ("localhost", "127.0.0.1", "backend"):
    if _host not in ALLOWED_HOSTS:  # noqa: F405
        ALLOWED_HOSTS.append(_host)  # noqa: F405

# Fallback to local memory cache when Redis isn't running locally
if not os.getenv("REDIS_URL"):  # noqa: F405
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
