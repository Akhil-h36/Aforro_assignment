from django.core.cache import cache


SEARCH_CACHE_VERSION_KEY = "search:cache_version"


def get_search_cache_version():
    version = cache.get(SEARCH_CACHE_VERSION_KEY)
    if version is None:
        cache.set(SEARCH_CACHE_VERSION_KEY, 1, timeout=None)
        return 1
    return version

def bump_search_cache_version():
    try:
        cache.incr(SEARCH_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(SEARCH_CACHE_VERSION_KEY, 1, timeout=None)

