from app.auth.domain.password import PasswordHasher, ensure_strong_password
from app.auth.domain.user import EmailAlreadyRegistered, User
from app.auth.domain.user_repository import UserRepository
from app.shared.application.unit_of_work import UnitOfWork


class RegisterUser:
    def __init__(
        self,
        repository: UserRepository,
        password_hasher: PasswordHasher,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._repository = repository
        self._password_hasher = password_hasher
        self._unit_of_work = unit_of_work

    def execute(self, email: str, password: str) -> User:
        ensure_strong_password(password)
        user = User.register(email=email, password_hash=self._password_hasher.hash(password))
        with self._unit_of_work:
            if self._repository.find_by_email(user.email) is not None:
                raise EmailAlreadyRegistered(f"Email already registered: {user.email}")
            self._repository.save(user)
            self._unit_of_work.commit()
        return user
