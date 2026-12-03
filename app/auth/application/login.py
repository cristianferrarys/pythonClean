from app.auth.domain.password import InvalidCredentials, PasswordHasher
from app.auth.domain.token_service import TokenService
from app.auth.domain.user_repository import UserRepository


class Login:
    def __init__(
        self,
        repository: UserRepository,
        password_hasher: PasswordHasher,
        token_service: TokenService,
    ) -> None:
        self._repository = repository
        self._password_hasher = password_hasher
        self._token_service = token_service

    def execute(self, email: str, password: str) -> str:
        user = self._repository.find_by_email(email.strip().lower())
        # Always verify, even for unknown users (see PasswordHasher.verify).
        password_hash = user.password_hash if user else None
        if not self._password_hasher.verify(password, password_hash) or user is None:
            raise InvalidCredentials("Invalid email or password")
        return self._token_service.issue(user.id)
