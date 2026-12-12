import hashlib
import ipaddress

from django.core.cache import cache


MAX_FAILED_ATTEMPTS = 5
FAILURE_WINDOW = 15 * 60
BLOCK_DURATION = 15 * 60


def get_client_ip(request):
    raw_ip = request.META.get("REMOTE_ADDR")

    if not raw_ip:
        return None

    try:
        return ipaddress.ip_address(
            raw_ip.strip()
        ).compressed.lower()

    except ValueError:
        return None


def get_cache_key(prefix, ip_address):
    normalized_ip = ipaddress.ip_address(
        ip_address
    ).compressed.lower()

    ip_hash = hashlib.sha256(
        normalized_ip.encode("utf-8")
    ).hexdigest()

    return f"login:{prefix}:{ip_hash}"


def is_ip_blocked(ip_address):
    key = get_cache_key("blocked", ip_address)
    return cache.get(key, False)


def record_failed_attempt(ip_address):
    if ip_address is None:
        return None

    key = get_cache_key("failures", ip_address)

    cache.add(key, 0, timeout=FAILURE_WINDOW)
    failed_attempts = cache.incr(key)

    if failed_attempts >= MAX_FAILED_ATTEMPTS:
        blocked_key = get_cache_key("blocked", ip_address)
        cache.set(blocked_key, True, timeout=BLOCK_DURATION)

    return failed_attempts


def clear_failed_attempts(ip_address):
    if ip_address is None:
        return None

    key = get_cache_key("failures", ip_address)
    cache.delete(key)