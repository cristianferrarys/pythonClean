from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.application.login import Login
from app.auth.application.register_user import RegisterUser
from app.auth.presentation.dependencies import CurrentUser, get_login, get_register_user
from app.auth.presentation.schemas import RegisterRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
def register(
    request: RegisterRequest,
    use_case: Annotated[RegisterUser, Depends(get_register_user)],
) -> UserResponse:
    user = use_case.execute(email=request.email, password=request.password)
    return UserResponse.from_domain(user)


@router.post("/token", response_model=TokenResponse)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    use_case: Annotated[Login, Depends(get_login)],
) -> TokenResponse:
    # OAuth2 standard names the field "username"; we use the email there.
    token = use_case.execute(email=form.username, password=form.password)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def me(current_user: CurrentUser) -> UserResponse:
    return UserResponse.from_domain(current_user)
