import hashlib
import re

from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import Agent


class AgentKey(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        match = re.fullmatch(
            rb"Bearer ([A-Za-z0-9_-]{43})", get_authorization_header(request)
        )
        if not match:
            raise AuthenticationFailed("Agent credential required.")
        digest = hashlib.sha256(match[1]).hexdigest()
        agent = Agent.objects.filter(key_digest=digest).first()
        if agent is None:
            raise AuthenticationFailed("Invalid agent credential.")
        return agent, digest


def locked_agent(request):
    # Recheck under the same row lock used by revocation, before committing writes.
    agent = (
        Agent.objects.select_for_update()
        .filter(pk=request.user.pk, key_digest=request.auth)
        .first()
    )
    if not agent:
        raise AuthenticationFailed("Credential expired.")
    return agent
