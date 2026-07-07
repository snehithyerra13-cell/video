import redis
from app.core.config import settings
from app.core.logger import logger

class MockRedis:
    def __init__(self):
        self.store = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value, *args, **kwargs):
        self.store[key] = str(value)
        return True

    def delete(self, key):
        self.store.pop(key, None)
        return True

    def incr(self, key):
        val = int(self.store.get(key, 0)) + 1
        self.store[key] = str(val)
        return val

    def zincrby(self, name, amount, value):
        # We can just ignore score tracking in mock
        pass

    def zrevrange(self, name, start, end):
        return []

    def zrem(self, name, value):
        pass

    def keys(self, pattern):
        import fnmatch
        return [k for k in self.store.keys() if fnmatch.fnmatch(k, pattern)]

# Shared mock instance in case Redis is not running
_mock_redis = MockRedis()

def get_redis_client():
    try:
        client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        # Verify connection
        client.ping()
        logger.info("Connected to Redis successfully.")
        return client
    except Exception as e:
        logger.warning(
            f"Could not connect to Redis at {settings.REDIS_URL}: {e}. "
            "Falling back to an in-memory mock Redis client."
        )
        return _mock_redis

redis_client = get_redis_client()
