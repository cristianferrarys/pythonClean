# Python Clean Architecture Template

A FastAPI template built with **Clean Architecture** and **Screaming Architecture**: business rules live in plain Python, and frameworks (FastAPI, SQLAlchemy) are replaceable details. Use it as the starting point for new services. The `tasks` feature is a complete reference example to copy.

## Quick path

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt  # app + pytest + coverage + ruff (production: requirements.txt)
cp .env.example .env
echo "JWT_SECRET_KEY=$(openssl rand -hex 32)" >> .env  # required, app won't start without it
alembic upgrade head          # create/update the database schema
uvicorn app.main:app --reload # http://localhost:8000/docs
```

Verify everything works:

```bash
pytest
```

### With Docker

Only needs Docker and a `.env` with `JWT_SECRET_KEY` (steps 4–5 above):

```bash
docker compose up --build   # migrates, then serves http://localhost:8000/docs
```

- The image installs **runtime dependencies only** (`requirements.txt`) and runs as a non-root user.
- Pending migrations run on every start; with none pending, it is a no-op.
- The SQLite database lives in the `db-data` volume and survives rebuilds.
  `docker compose down -v` deletes it.
- `.env` is never copied into the image (`.dockerignore`); Compose injects it at runtime.

## The one rule

**Dependencies point inward.** Outer layers know inner layers, never the opposite.

```
presentation  ──►  application  ──►  domain
      │                                ▲
      └──►  infrastructure ──implements┘ (ports)
```

| Layer | Contains | May import | Must NOT import |
|-------|----------|------------|-----------------|
| `domain` | Entities, business rules, domain errors, repository **ports** | Python stdlib only | FastAPI, SQLAlchemy, Pydantic, anything else in `app` |
| `application` | Use cases (one class per action) | `domain`, `shared/application` | FastAPI, SQLAlchemy, `infrastructure` |
| `infrastructure` | Adapters: ORM models, repositories, external clients | `domain`, `application`, frameworks | `presentation` |
| `presentation` | Routers, request/response schemas, error handlers, **composition root** | Everything | — |

## Project structure

```
app/
├── main.py                        # create_app(): assembles the FastAPI app
├── shared/                        # Cross-feature building blocks
│   ├── application/
│   │   └── unit_of_work.py        # UnitOfWork port (transactions)
│   ├── infrastructure/
│   │   ├── settings.py            # Typed config (pydantic-settings)
│   │   ├── logging.py             # Console logging for app.* and httpx
│   │   ├── database.py            # Engine, Session factory, ORM Base
│   │   ├── sqlalchemy_unit_of_work.py
│   │   └── in_memory_unit_of_work.py
│   └── presentation/
│       └── dependencies.py        # Request-scoped Session and UnitOfWork
├── auth/                          # Registration, login (JWT), route guard
│   ├── domain/                    # User, PasswordHasher/TokenService/UserRepository ports
│   ├── application/               # RegisterUser, Login, AuthenticateToken
│   ├── infrastructure/            # Argon2, PyJWT, SQLAlchemy adapters + fakes
│   └── presentation/              # /auth routes, get_current_user guard
└── tasks/                         # One folder per feature (screaming)
    ├── domain/
    │   ├── task.py                # Entity + domain errors
    │   ├── task_repository.py     # Port (ABC)
    │   └── weather.py             # Weather value object + WeatherProvider port
    ├── application/
    │   ├── create_task.py         # Use cases
    │   ├── complete_task.py
    │   └── list_tasks.py
    ├── infrastructure/
    │   ├── task_model.py          # ORM model (NOT the domain entity)
    │   ├── sqlalchemy_task_repository.py
    │   ├── in_memory_task_repository.py
    │   ├── open_meteo_weather_provider.py  # External API adapter (anti-corruption)
    │   └── fake_weather_provider.py
    └── presentation/
        ├── schemas.py             # Request/response DTOs
        ├── router.py              # HTTP endpoints, no logic
        ├── dependencies.py        # Composition root: ports → adapters
        └── error_handlers.py      # Domain errors → HTTP status codes
migrations/                        # Alembic (schema versioning)
Dockerfile, docker-compose.yml     # Container image and local stack
tests/                             # Mirrors app/ structure
```

## Coming from Java / Spring

| Spring | This template |
|--------|---------------|
| `@Entity` | Split in two: domain `Task` (pure) + `TaskModel` (ORM) |
| `interface XRepository` | Port: `ABC` in `domain/` |
| `XRepositoryImpl` | Adapter in `infrastructure/` |
| `@Service` | One use case class per action, with `execute()` |
| `@RestController` | `APIRouter` in `presentation/router.py` |
| DTOs | Pydantic models in `presentation/schemas.py` |
| `@Configuration` + `@Bean` | `presentation/dependencies.py` with `Depends()` |
| `@ControllerAdvice` | `presentation/error_handlers.py` |
| `@Transactional` | `with unit_of_work: ... unit_of_work.commit()` (explicit) |
| `application.properties` | `.env` + `Settings` |
| Flyway | Alembic |
| `@MockBean` | `app.dependency_overrides` with in-memory fakes |
| `SecurityFilterChain` + JWT filter | `Depends(get_current_user)` on protected routers |
| `PasswordEncoder` | `PasswordHasher` port → Argon2 adapter |
| `@AuthenticationPrincipal` | `current_user: CurrentUser` parameter |
| `@WithMockUser` | `dependency_overrides[get_current_user] = lambda: user` |

## Adding a new feature

Example: a `users` feature. Copy the shape of `tasks/` and follow the order below. Write each test **before** its code.

1. **Domain**: `app/users/domain/`
   - [ ] `user.py`: entity with a `create()` factory and its business rules and errors.
   - [ ] `user_repository.py`: port (`ABC`) with only the methods the use cases need.
2. **Application**: `app/users/application/`
   - [ ] One file per use case. Inject the repository port and `UnitOfWork` through the constructor.
   - [ ] Writes go inside `with self._unit_of_work:` and end with `commit()`.
3. **Infrastructure**: `app/users/infrastructure/`
   - [ ] `user_model.py`: ORM model inheriting from `Base`.
   - [ ] `sqlalchemy_user_repository.py`: adapter with `_to_model()` / `_to_domain()` mappers. **No commit inside.**
   - [ ] `in_memory_user_repository.py`: fake for fast tests.
   - [ ] Add both adapters to a contract test (see `tests/tasks/infrastructure/test_task_repository_contract.py`).
4. **Migrations**
   - [ ] Register the model in `migrations/env.py` (`REGISTERED_MODELS`).
   - [ ] `alembic revision --autogenerate -m "create users table"`, then **review** the generated file.
   - [ ] `alembic upgrade head`.
5. **Presentation**: `app/users/presentation/`
   - [ ] `schemas.py`, `router.py`, `error_handlers.py`.
   - [ ] `dependencies.py`: wire the port to the SQLAlchemy adapter and build the use cases.
6. **Wire it up**
   - [ ] In `app/main.py`: `include_router(...)` and register the error handlers.
7. **Verify**
   - [ ] `pytest` passes, including `test_migrations_are_in_sync_with_models`.

## Testing strategy

| Level | Location | Uses | Checks |
|-------|----------|------|--------|
| Domain | `tests/<feature>/domain/` | Plain objects | Business rules |
| Use cases | `tests/<feature>/application/` | In-memory fakes (no mocks) | Orchestration and commit behavior |
| Contract | `tests/<feature>/infrastructure/` | Every adapter of a port | All adapters behave the same |
| HTTP | `tests/<feature>/presentation/` | `TestClient` + `dependency_overrides` | Status codes and payloads |
| Migrations | `tests/shared/infrastructure/` | Temporary SQLite + Alembic | Upgrade, downgrade, model/migration sync |

Prefer **fakes over mocks**: assert on real results ("the task is saved") instead of interactions ("`save` was called").

## Conventions

- **Validation split**: Pydantic validates *shape* (field exists, correct type). The domain validates *business rules* (title not empty). Never duplicate a rule in both.
- **Composition root**: only `presentation/dependencies.py` knows concrete adapters. Swapping SQLite for Postgres = change `DATABASE_URL`; swapping persistence technology = change that file.
- **Config is infrastructure**: `domain` and `application` never call `get_settings()`. Pass values through constructors.
- **Schema changes only through Alembic**: the app never creates tables at startup.
- **External APIs are adapters**: define a port in `domain/`, translate the API's
  JSON and errors into domain types inside the adapter, and call it **outside** the
  Unit of Work block. Use a short timeout.
- **Graceful degradation is a use case decision**: adapters raise a domain error
  (e.g. `WeatherUnavailable`); the use case decides to continue without the data and
  logs a warning. Catch only that error, never a bare `Exception`.

## Configuration

Priority: environment variables > `.env` > defaults (`app/shared/infrastructure/settings.py`).

| Variable | Default | Purpose |
|----------|---------|---------|
| `APP_NAME` | `Python Clean Architecture Template` | API title in Swagger |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` for `app.*` and `httpx` logs |
| `JWT_SECRET_KEY` | **required** | Signs access tokens. Min 32 chars: `openssl rand -hex 32` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token lifetime |
| `DATABASE_URL` | `sqlite:///./tasks.db` | SQLAlchemy connection URL |
| `WEATHER_LATITUDE` | `51.5072` | Location for the weather snapshot (Open-Meteo) |
| `WEATHER_LONGITUDE` | `-0.1276` | Location for the weather snapshot (Open-Meteo) |
| `WEATHER_TIMEOUT_SECONDS` | `3.0` | Max wait for the weather API before degrading |

## Authentication

1. `POST /auth/register` with JSON `{"email": "...", "password": "..."}` (min 8 chars).
2. `POST /auth/token` with a **form** `username=<email>&password=...` → `{"access_token": "...", "token_type": "bearer"}`.
3. Send `Authorization: Bearer <access_token>` to protected routes (all of `/tasks`).

In Swagger (`/docs`), use the **Authorize** button: it runs step 2 for you.

To protect a new router: `APIRouter(..., dependencies=[Depends(get_current_user)])`.
To use the user inside an endpoint: add a `current_user: CurrentUser` parameter.

**Authorization (ownership):** every task has an `owner_id`. Use cases receive the
current user's id and only return or modify that user's tasks. Accessing someone
else's task answers **404**, never 403, so ids of other users' data are not revealed.
Repositories expose `find_all_by_owner`, never an unscoped "find all".
See `docs/ownership-explicado.md`.

## Commands

| Task | Command |
|------|---------|
| Run the API | `uvicorn app.main:app --reload` |
| Run tests | `pytest` |
| Tests with coverage (fails below 80%) | `pytest --cov` |
| Lint (and auto-fix) | `ruff check .` (`ruff check . --fix`) |
| Format code | `ruff format .` |
| Pre-commit check | `ruff check . && ruff format --check . && pytest --cov` |
| New migration | `alembic revision --autogenerate -m "<message>"` |
| Apply migrations | `alembic upgrade head` |
| Revert last migration | `alembic downgrade -1` |
| Run with Docker | `docker compose up --build` |
| Stop (keep data) / stop and delete data | `docker compose down` / `docker compose down -v` |

## Not included yet

- Unified error response format
- Refresh tokens, roles/permissions, rate limiting on login
