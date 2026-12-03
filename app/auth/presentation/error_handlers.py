"""Maps auth domain errors to HTTP responses."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.auth.domain.password import InvalidCredentials, WeakPassword
from app.auth.domain.token_service import InvalidToken
from app.auth.domain.user import EmailAlreadyRegistered, InvalidEmail

_BEARER_CHALLENGE = {"WWW-Authenticate": "Bearer"}


async def _unprocessable(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": str(exc)},
    )


async def _email_already_registered(_: Request, exc: EmailAlreadyRegistered) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


async def _invalid_credentials(_: Request, exc: InvalidCredentials) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": str(exc)},
        headers=_BEARER_CHALLENGE,
    )


async def _invalid_token(_: Request, __: InvalidToken) -> JSONResponse:
    # Generic message on purpose: never tell an attacker why a token failed.
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": "Could not validate credentials"},
        headers=_BEARER_CHALLENGE,
    )


def register_auth_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(InvalidEmail, _unprocessable)
    app.add_exception_handler(WeakPassword, _unprocessable)
    app.add_exception_handler(EmailAlreadyRegistered, _email_already_registered)
    app.add_exception_handler(InvalidCredentials, _invalid_credentials)
    app.add_exception_handler(InvalidToken, _invalid_token)
