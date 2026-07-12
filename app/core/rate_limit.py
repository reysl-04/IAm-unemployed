from slowapi import Limiter
from slowapi.util import get_remote_address

# Rate limiter keyed by client IP. In-memory storage is fine for a single instance;
# point it at Redis (storage_uri=...) if you scale to multiple app workers.
limiter = Limiter(key_func=get_remote_address)
