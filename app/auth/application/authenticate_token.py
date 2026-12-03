from app.auth.domain.token_service import InvalidToken, TokenService
from app.auth.domain.user import User
from app.auth.domain.user_repository import UserRepository


class AuthenticateToken:
    def __init__(self, repository: UserRepository, token_service: TokenService) -> None:
        self._repository = repository
        self._token_service = token_service

    def execute(self, token: str) -> User:
        user_id = self._token_service.verify(token)
        user = self._repository.find_by_id(user_id)
        if user is None:
            # A valid signature for a user that no longer exists is still invalid.
            raise InvalidToken("Token user does not exist")
        return user
