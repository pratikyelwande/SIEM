from rest_framework.authentication import SessionAuthentication
from rest_framework.throttling import UserRateThrottle


class BrowserSession(SessionAuthentication):
    def authenticate_header(self, request):
        return "Session"


class SignInThrottle(UserRateThrottle):
    scope = "signin"
