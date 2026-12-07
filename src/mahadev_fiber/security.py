"""Authentication dependencies for write endpoints."""
import hmac
from typing import Annotated
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mahadev_fiber.config import Settings, get_settings

_bearer = HTTPBearer(auto_error=False)

def require_api_token(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)], settings: Annotated[Settings, Depends(get_settings)]) -> None:
    """Require a configured bearer token; fail closed when it is absent."""
    if settings.api_token is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="API authentication is not configured")
    if credentials is None or not hmac.compare_digest(credentials.credentials, settings.api_token.get_secret_value()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing bearer token", headers={"WWW-Authenticate": "Bearer"})
