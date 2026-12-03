"""Composition root for the auth feature, plus the `get_current_user` guard."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from app.auth.application.authenticate_token import AuthenticateToken
from app.auth.application.login import Login
from app.auth.application.register_user import RegisterUser
from app.auth.domain.password import PasswordHasher
from app.auth.domain.token_service import TokenService
from app.auth.domain.user import User
from app.auth.domain.user_repository import UserRepository
from app.auth.infrastructure.argon2_password_hasher import Argon2PasswordHasher
from app.auth.infrastructure.jwt_token_service import JwtTokenService
from app.auth.infrastructure.sqlalchemy_user_repository import SqlAlchemyUserRepository
from app.shared.infrastructure.settings import get_settings
from app.shared.presentation.dependencies import SessionDep, UnitOfWorkDep

# Reads "Authorization: Bearer <token>"; answers 401 if missing.
# tokenUrl also powers Swagger's "Authorize" button.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def get_user_repository(session: SessionDep) -> UserRepository:
    return SqlAlchemyUserRepository(session)


@lru_cache
def get_password_hasher() -> PasswordHasher:
    # Singleton: Argon2 setup and the dummy hash are computed only once.
    return Argon2PasswordHasher()


def get_token_service() -> TokenService:
    settings = get_settings()
    return JwtTokenService(
        secret_key=settings.jwt_secret_key.get_secret_value(),
        expire_minutes=settings.access_token_expire_minutes,
        algorithm=settings.jwt_algorithm,
    )


UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
PasswordHasherDep = Annotated[PasswordHasher, Depends(get_password_hasher)]
TokenServiceDep = Annotated[TokenService, Depends(get_token_service)]


def get_register_user(
    repository: UserRepositoryDep,
    password_hasher: PasswordHasherDep,
    unit_of_work: UnitOfWorkDep,
) -> RegisterUser:
    return RegisterUser(repository, password_hasher, unit_of_work)


def get_login(
    repository: UserRepositoryDep,
    password_hasher: PasswordHasherDep,
    token_service: TokenServiceDep,
) -> Login:
    return Login(repository, password_hasher, token_service)


def get_authenticate_token(
    repository: UserRepositoryDep, token_service: TokenServiceDep
) -> AuthenticateToken:
    return AuthenticateToken(repository, token_service)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    authenticate: Annotated[AuthenticateToken, Depends(get_authenticate_token)],
) -> User:
    """Guard for protected routes (like Spring Security's JWT filter)."""
    return authenticate.execute(token)


CurrentUser = Annotated[User, Depends(get_current_user)]
