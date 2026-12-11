
import time

from django.core.cache import cache
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


def get_access_blacklist_key(jti):
    return f"jwt:blacklisted_access:{jti}"


def blacklist_access_token(jti, expires_at):
    remaining_time = int(expires_at - time.time())

    if remaining_time > 0:
        cache.set(
            get_access_blacklist_key(jti),
            True,
            timeout=remaining_time
        )


class CustomJWTAuthentication(JWTAuthentication):

    def authenticate(self, request):
        result = super().authenticate(request)

        if result is None:
            return None

        user, validated_token = result

        jti = validated_token.get("jti")

        if jti and cache.get(get_access_blacklist_key(jti)):
            raise AuthenticationFailed(
                "این توکن باطل شده است. لطفاً دوباره وارد شوید."
            )

        return user, validated_token
