# Autenticación JWT explicada paso a paso

Esta guía explica cómo funciona el login del proyecto: qué hace cada archivo, en qué orden se ejecuta y **por qué** se tomó cada decisión. Está pensada para leerse de arriba hacia abajo.

> **Resumen en una línea:** el usuario se registra (guardamos un *hash* de su contraseña), hace login (le damos un *token* firmado) y en cada request manda ese token para demostrar quién es.

---

## Índice

1. [Los tres flujos](#1-los-tres-flujos)
2. [Conceptos antes del código](#2-conceptos-antes-del-código)
3. [Mapa de archivos por capa](#3-mapa-de-archivos-por-capa)
4. [Flujo 1: registro](#4-flujo-1-registro)
5. [Flujo 2: login](#5-flujo-2-login)
6. [Flujo 3: request protegida](#6-flujo-3-request-protegida)
7. [Las 5 decisiones de seguridad](#7-las-5-decisiones-de-seguridad)
8. [Configuración: el secreto JWT](#8-configuración-el-secreto-jwt)
9. [Cómo se testea cada capa](#9-cómo-se-testea-cada-capa)
10. [El refactor de `shared/presentation`](#10-el-refactor-de-sharedpresentation)
11. [Equivalencias con Spring Security](#11-equivalencias-con-spring-security)
12. [Comprobá que lo entendiste](#12-comprobá-que-lo-entendiste)

---

## 1. Los tres flujos

| # | Flujo | Endpoint | Qué entra | Qué sale |
|---|-------|----------|-----------|----------|
| 1 | Registro | `POST /auth/register` | email + contraseña (JSON) | el usuario creado (sin contraseña) |
| 2 | Login | `POST /auth/token` | email + contraseña (formulario) | un `access_token` |
| 3 | Request protegida | `GET/POST/PATCH /tasks...` | header `Authorization: Bearer <token>` | la respuesta normal, o `401` |

```
 Cliente                                   Servidor
   │  1. POST /auth/register {email, pwd}    │
   │ ──────────────────────────────────────► │  guarda email + HASH(pwd)
   │ ◄────────────────────────────────────── │  201 {id, email}
   │                                          │
   │  2. POST /auth/token (form email, pwd)  │
   │ ──────────────────────────────────────► │  compara pwd con el hash
   │ ◄────────────────────────────────────── │  200 {access_token: "eyJ..."}
   │                                          │
   │  3. GET /tasks                           │
   │     Authorization: Bearer eyJ...         │
   │ ──────────────────────────────────────► │  verifica firma del token → usuario
   │ ◄────────────────────────────────────── │  200 [...tareas...]
```

---

## 2. Conceptos antes del código

### 2.1 Hash no es encriptar

| | Encriptar | Hashear |
|---|---|---|
| ¿Se puede volver atrás? | **Sí**, con la clave | **No**, nunca |
| Uso típico | Datos que necesitás leer después | Contraseñas |

Nunca necesitamos *leer* la contraseña del usuario: solo necesitamos **comprobar** que la que escribe ahora es la misma de antes. Para eso alcanza con hashear lo que escribe y comparar con el hash guardado.

Si alguien roba la base de datos, solo se lleva hashes, no contraseñas.

### 2.2 Por qué Argon2 y no SHA-256

SHA-256 es **rápido**, y eso es malo para contraseñas: un atacante con una GPU prueba miles de millones por segundo. **Argon2** es lento *a propósito* y usa mucha memoria, así que probar contraseñas por fuerza bruta se vuelve carísimo.

Un hash guardado se ve así:

```
$argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>
   │        │      │     │   │     │
   │        │      │     │   │     └─ salt aleatorio (por eso el mismo password da hashes distintos)
   │        │      │     │   └─ paralelismo
   │        │      │     └─ iteraciones
   │        │      └─ memoria (64 MB)
   │        └─ versión
   └─ algoritmo
```

El hash lleva adentro todo lo necesario para verificarlo después.

### 2.3 Qué es un JWT

Un JWT (*JSON Web Token*) son tres partes en Base64 separadas por puntos:

```
eyJhbGciOiJIUzI1NiJ9 . eyJzdWIiOiJkN2ExLi4uIiwiZXhwIjoxNzk2MzAyOTc4fQ . 3kF9x...
└──── header ──────┘   └──────────────── payload ─────────────────────┘   └ firma ┘
```

- **Header:** el algoritmo de firma, `{"alg": "HS256"}`.
- **Payload** (los *claims*): lo que el token afirma. En nuestro caso:
  ```json
  {"sub": "d7a125cc-5611-4fb3-a72b-4f15610c96a7", "exp": 1796302978}
  ```
  - `sub` (*subject*): **de quién** es el token, el id del usuario.
  - `exp` (*expiration*): **hasta cuándo** vale, como timestamp Unix (30 minutos por defecto).
- **Firma:** `HMAC-SHA256(header + payload, JWT_SECRET_KEY)`.

> ⚠️ **El payload NO está encriptado**: cualquiera puede decodificarlo y leerlo. Nunca pongas datos sensibles ahí.

**Entonces, ¿qué lo hace seguro?** La **firma**. Solo el servidor conoce `JWT_SECRET_KEY`. Si alguien cambia un solo carácter del payload (por ejemplo, el `sub` para hacerse pasar por otro), la firma deja de coincidir y el token se rechaza.

### 2.4 Por qué "stateless"

El servidor **no guarda** los tokens en ningún lado. Cuando llega uno, verifica la firma y la expiración, y listo. No hay tabla de sesiones.

- ✅ Escala fácil: cualquier instancia del servidor puede validar cualquier token.
- ❌ No se puede "revocar" un token antes de que expire. Por eso la expiración es corta (30 min).

---

## 3. Mapa de archivos por capa

```
app/auth/
├── domain/                          ← reglas puras, sin librerías
│   ├── user.py                      User, InvalidEmail, EmailAlreadyRegistered
│   ├── password.py                  ensure_strong_password, PasswordHasher (puerto),
│   │                                WeakPassword, InvalidCredentials
│   ├── token_service.py             TokenService (puerto), InvalidToken
│   └── user_repository.py           UserRepository (puerto)
├── application/                     ← casos de uso (orquestan)
│   ├── register_user.py             RegisterUser
│   ├── login.py                     Login
│   └── authenticate_token.py        AuthenticateToken
├── infrastructure/                  ← adaptadores (las librerías viven acá)
│   ├── argon2_password_hasher.py    PasswordHasher real (pwdlib + Argon2)
│   ├── jwt_token_service.py         TokenService real (PyJWT)
│   ├── user_model.py                tabla "users" (SQLAlchemy)
│   ├── sqlalchemy_user_repository.py
│   ├── fake_password_hasher.py      ┐
│   ├── fake_token_service.py        ├ para tests
│   └── in_memory_user_repository.py ┘
└── presentation/                    ← HTTP
    ├── schemas.py                   RegisterRequest, UserResponse, TokenResponse
    ├── router.py                    /auth/register, /auth/token, /auth/me
    ├── dependencies.py              composition root + get_current_user (el guard)
    └── error_handlers.py            errores de dominio → 401 / 409 / 422
```

**La idea clave:** el dominio dice "necesito *algo* que hashee contraseñas" (`PasswordHasher`) y "necesito *algo* que emita tokens" (`TokenService`). Que sean Argon2 y JWT es un **detalle de infraestructura**. Mañana podrías cambiar JWT por tokens opacos guardados en Redis, y los casos de uso no se enteran.

---

## 4. Flujo 1: registro

`POST /auth/register` con `{"email": "Ada@Example.com", "password": "correct-horse"}`

### Paso 1: el router recibe el JSON

`app/auth/presentation/router.py`

```python
@router.post("/register", status_code=201, response_model=UserResponse)
def register(request: RegisterRequest, use_case: Annotated[RegisterUser, Depends(get_register_user)]):
    user = use_case.execute(email=request.email, password=request.password)
    return UserResponse.from_domain(user)
```

- Pydantic (`RegisterRequest`) valida la **forma**: que vengan `email` y `password` como strings.
- `Depends(get_register_user)` le pide al composition root un caso de uso armado.
- El router **no tiene lógica**: delega y traduce la respuesta.

### Paso 2: el composition root arma el caso de uso

`app/auth/presentation/dependencies.py`

```python
def get_register_user(repository: UserRepositoryDep,
                      password_hasher: PasswordHasherDep,
                      unit_of_work: UnitOfWorkDep) -> RegisterUser:
    return RegisterUser(repository, password_hasher, unit_of_work)
```

FastAPI resuelve la cadena: sesión de base → repositorio SQLAlchemy → Unit of Work → hasher Argon2. Es tu `@Configuration` con `@Bean`.

### Paso 3: el caso de uso aplica las reglas

`app/auth/application/register_user.py`

```python
def execute(self, email: str, password: str) -> User:
    ensure_strong_password(password)                                        # ① regla de contraseña
    user = User.register(email=email,
                         password_hash=self._password_hasher.hash(password)) # ② hash + entidad
    with self._unit_of_work:
        if self._repository.find_by_email(user.email) is not None:           # ③ ¿email repetido?
            raise EmailAlreadyRegistered(...)
        self._repository.save(user)                                          # ④ guardar
        self._unit_of_work.commit()                                          # ⑤ confirmar
    return user
```

| Paso | Qué pasa | Si falla |
|---|---|---|
| ① | Contraseña de 8 caracteres o más (`domain/password.py`) | `WeakPassword` → **422** |
| ② | Se hashea, y `User.register` normaliza el email (`"Ada@Example.com"` → `"ada@example.com"`) y lo valida | `InvalidEmail` → **422** |
| ③ | Busca si el email ya existe | `EmailAlreadyRegistered` → **409** |
| ④⑤ | Guarda y commitea (lo que aprendiste con el Unit of Work) | — |

> **¿Por qué normalizar el email?** Porque `Ada@Example.com` y `ada@example.com` son la misma casilla. Sin normalizar, la misma persona podría registrarse dos veces.

### Paso 4: la entidad nunca ve la contraseña

`app/auth/domain/user.py`

```python
@dataclass
class User:
    id: UUID
    email: str
    password_hash: str = field(repr=False)   # ← solo el HASH, y oculto en logs
```

`User` **no tiene** un campo `password`. La contraseña en texto plano solo existe unos milisegundos, dentro de `RegisterUser.execute`, y nunca se guarda.

### Paso 5: la respuesta no expone nada sensible

`app/auth/presentation/schemas.py`

```python
class UserResponse(BaseModel):
    id: UUID
    email: str          # ← no hay password ni password_hash
```

Respuesta: `201 {"id": "d7a1...", "email": "ada@example.com"}`

### Paso 6: en la base queda esto

```
users
┌──────────────┬──────────────────┬─────────────────────────────────────┐
│ id           │ email            │ password_hash                       │
├──────────────┼──────────────────┼─────────────────────────────────────┤
│ d7a125cc-... │ ada@example.com  │ $argon2id$v=19$m=65536,t=3,p=4$...  │
└──────────────┴──────────────────┴─────────────────────────────────────┘
```

La columna `email` tiene un **índice único** (migración `d7442b051613`). Es una segunda red: aunque dos requests simultáneas pasen el paso ③ al mismo tiempo, la base rechaza el duplicado.

---

## 5. Flujo 2: login

`POST /auth/token` con el **formulario** `username=ada@example.com&password=correct-horse`

### Paso 1: ¿por qué formulario y por qué "username"?

`app/auth/presentation/router.py`

```python
@router.post("/token", response_model=TokenResponse)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()],
          use_case: Annotated[Login, Depends(get_login)]):
    token = use_case.execute(email=form.username, password=form.password)
    return TokenResponse(access_token=token)
```

El estándar **OAuth2** ("password flow") define que el login se manda como formulario con los campos `username` y `password`. Respetarlo tiene un premio: el botón **Authorize** de Swagger funciona solo. Nosotros usamos el email en el campo `username`. Por eso instalamos `python-multipart`: FastAPI lo necesita para leer formularios.

### Paso 2: el caso de uso verifica

`app/auth/application/login.py`

```python
def execute(self, email: str, password: str) -> str:
    user = self._repository.find_by_email(email.strip().lower())
    password_hash = user.password_hash if user else None
    if not self._password_hasher.verify(password, password_hash) or user is None:
        raise InvalidCredentials("Invalid email or password")
    return self._token_service.issue(user.id)
```

Fijate en dos detalles que parecen raros y son **a propósito** (se explican en la [sección 7](#7-las-5-decisiones-de-seguridad)):

1. Si el usuario **no existe**, igual se llama a `verify(...)` con `None`.
2. El mensaje de error es **el mismo** si el email no existe o si la contraseña es incorrecta.

### Paso 3: Argon2 compara

`app/auth/infrastructure/argon2_password_hasher.py`

```python
def verify(self, password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        self._password_hash.verify(password, self._dummy_hash)  # gasta el mismo tiempo
        return False
    return self._password_hash.verify(password, password_hash)
```

pwdlib lee el algoritmo, los parámetros y el salt **del propio hash guardado**, hashea la contraseña recibida con esos mismos parámetros y compara.

### Paso 4: se emite el JWT

`app/auth/infrastructure/jwt_token_service.py`

```python
def issue(self, user_id: UUID) -> str:
    expires_at = self._clock() + timedelta(minutes=self._expire_minutes)
    claims = {"sub": str(user_id), "exp": expires_at}
    return jwt.encode(claims, self._secret_key, algorithm=self._algorithm)
```

- `sub` = id del usuario. Es lo único que necesitamos para saber quién es.
- `exp` = ahora + 30 minutos.
- `jwt.encode` arma header + payload y los **firma** con `JWT_SECRET_KEY`.
- `self._clock` es un "reloj inyectable": en producción es la hora real, y en los tests le pasamos una fecha fija para poder testear la expiración.

Respuesta: `200 {"access_token": "eyJhbGciOiJIUzI1NiJ9...", "token_type": "bearer"}`

---

## 6. Flujo 3: request protegida

`GET /tasks` con el header `Authorization: Bearer eyJhbGciOi...`

### Paso 1: el router de tasks exige un usuario

`app/tasks/presentation/router.py`

```python
router = APIRouter(prefix="/tasks", tags=["tasks"],
                   dependencies=[Depends(get_current_user)])
```

Esa línea dice: "antes de ejecutar **cualquier** endpoint de este router, resolvé `get_current_user`". Si falla, el endpoint ni se ejecuta.

> **Diferencia con Spring:** en Spring Security hay una *filter chain* global que intercepta todo, y vos configurás qué rutas quedan libres. Acá es al revés: **cada router declara** que necesita autenticación. Es más explícito: abrís el archivo y ves que está protegido.

### Paso 2: la cadena de `get_current_user`

`app/auth/presentation/dependencies.py`

```python
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

def get_current_user(token: Annotated[str, Depends(oauth2_scheme)],
                     authenticate: Annotated[AuthenticateToken, Depends(get_authenticate_token)]) -> User:
    return authenticate.execute(token)
```

FastAPI lo resuelve en este orden:

```
get_current_user
 ├── oauth2_scheme ──────────► lee el header "Authorization: Bearer <token>"
 │                             ¿no hay header? → 401 "Not authenticated" (corta acá)
 └── get_authenticate_token ─► arma AuthenticateToken(repositorio, token_service)
        │
        ▼
 authenticate.execute(token)
```

### Paso 3: verificar el token

`app/auth/application/authenticate_token.py`

```python
def execute(self, token: str) -> User:
    user_id = self._token_service.verify(token)       # ① firma + expiración → id
    user = self._repository.find_by_id(user_id)       # ② ¿el usuario sigue existiendo?
    if user is None:
        raise InvalidToken("Token user does not exist")
    return user
```

Y la verificación real, en `jwt_token_service.py`:

```python
payload = jwt.decode(token, self._secret_key,
                     algorithms=[self._algorithm],              # solo HS256
                     options={"require": ["exp", "sub"]})       # claims obligatorios
return UUID(payload["sub"])
```

`jwt.decode` verifica, en orden:

1. Que el formato sea `xxx.yyy.zzz`.
2. Que el algoritmo del header esté en la lista permitida (`HS256`).
3. Que la **firma** coincida con `JWT_SECRET_KEY`, es decir, que nadie lo haya alterado.
4. Que `exp` no haya pasado.
5. Que estén `exp` y `sub`.

Cualquier falla lanza `jwt.InvalidTokenError`, que el adaptador traduce a `InvalidToken` del dominio. Es la misma idea de capa anticorrupción que con el clima.

### Paso 4: el error se convierte en 401

`app/auth/presentation/error_handlers.py`

| Error de dominio | HTTP | Mensaje |
|---|---|---|
| `InvalidToken` | 401 + `WWW-Authenticate: Bearer` | `Could not validate credentials` (genérico) |
| `InvalidCredentials` | 401 + `WWW-Authenticate: Bearer` | `Invalid email or password` |
| `EmailAlreadyRegistered` | 409 | el detalle |
| `InvalidEmail`, `WeakPassword` | 422 | el detalle |

El header `WWW-Authenticate: Bearer` lo pide el estándar HTTP en un 401: le indica al cliente *cómo* autenticarse.

### Paso 5: usar el usuario dentro de un endpoint

Si un endpoint necesita saber **quién** es el usuario, lo pide como parámetro:

```python
@router.get("/me", response_model=UserResponse)
def me(current_user: CurrentUser) -> UserResponse:     # CurrentUser = Annotated[User, Depends(get_current_user)]
    return UserResponse.from_domain(current_user)
```

Es tu `@AuthenticationPrincipal`. FastAPI cachea `get_current_user` por request: aunque lo pidan el router y el endpoint, se ejecuta una sola vez.

---

## 7. Las 5 decisiones de seguridad

### ① Mismo mensaje para "no existe" y "contraseña incorrecta"

❌ Mal:
```
ghost@example.com + cualquier pwd   → "User not found"
ada@example.com   + pwd incorrecta  → "Wrong password"
```
Con eso, un atacante puede averiguar **qué emails están registrados** (*user enumeration*), y después atacar solo esos.

✅ Bien: siempre `"Invalid email or password"`. Hay un test parametrizado que lo garantiza (`test_login_with_bad_credentials_returns_401_with_same_message`).

### ② Protección contra *timing attack*

Aunque el mensaje sea el mismo, el **tiempo** de respuesta delata:

```
email no existe     → no hay hash para verificar  → responde en  ~2 ms
email existe        → Argon2 verifica (es lento)  → responde en ~50 ms
```

Midiendo tiempos, el atacante vuelve a enumerar usuarios. La solución: si el usuario no existe, **igual** se verifica contra un hash falso (`_dummy_hash`), así los dos casos tardan lo mismo. El test `test_login_with_unknown_email_fails_and_still_checks_a_password` verifica que se haya llamado a `verify` aunque no haya usuario.

### ③ Lista explícita de algoritmos (ataque `alg: none`)

El estándar JWT permite `"alg": "none"`, es decir, un token **sin firma**. Si el servidor confiara en el algoritmo que dice el header, un atacante podría fabricar:

```
{"alg": "none"} . {"sub": "<id de otro usuario>"} .   ← sin firma
```

Con `algorithms=["HS256"]` le decimos a PyJWT que **solo** acepte HS256, sin importar lo que diga el header. El test `test_unsigned_alg_none_token_is_rejected` intenta exactamente ese ataque.

### ④ Secretos que no se filtran en logs

- `User.password_hash` tiene `repr=False`: si alguien hace `print(user)` o lo loguea, el hash no aparece.
- `JWT_SECRET_KEY` es `SecretStr`: se imprime como `SecretStr('**********')`. Para usar el valor real hay que pedirlo explícitamente con `.get_secret_value()`, y eso pasa en un solo lugar (`get_token_service`).

### ⑤ Mensajes genéricos para tokens inválidos

Un token puede fallar por firma, por expiración o por formato. Al cliente siempre le respondemos `"Could not validate credentials"`: no le damos pistas al atacante sobre qué parte de su token falsificado "casi funciona".

---

## 8. Configuración: el secreto JWT

`app/shared/infrastructure/settings.py`

```python
jwt_secret_key: SecretStr = Field(min_length=32)        # obligatorio, sin default
jwt_algorithm: Literal["HS256"] = "HS256"
access_token_expire_minutes: int = Field(default=30, gt=0)
```

| Decisión | Por qué |
|---|---|
| **Sin valor por defecto** | Si hubiera un default, tarde o temprano alguien despliega a producción con él, y con ese secreto público **cualquiera puede firmar tokens**. Sin default, la app no arranca: *fail fast*. |
| **Mínimo 32 caracteres** | HS256 necesita una clave de al menos 256 bits. Una corta se puede adivinar por fuerza bruta. |
| `Literal["HS256"]` | Nadie puede configurar por error un algoritmo débil o `none`. |
| `gt=0` en la expiración | Una expiración de 0 o negativa no tiene sentido; mejor que falle al arrancar. |

**Generar un secreto:**

```bash
echo "JWT_SECRET_KEY=$(openssl rand -hex 32)" >> .env
```

**¿Qué pasa si cambiás el secreto?** Todos los tokens emitidos antes dejan de ser válidos, porque las firmas ya no coinciden, y todos los usuarios tienen que volver a hacer login. Es también la forma de "revocar todo" en una emergencia.

**¿Y en los tests?** `tests/conftest.py` define un secreto de prueba **antes** de que se importe cualquier cosa de la app. pytest carga ese archivo primero automáticamente.

---

## 9. Cómo se testea cada capa

| Capa | Archivo de test | Usa | Qué prueba |
|---|---|---|---|
| Domain | `tests/auth/domain/test_user.py` | objetos puros | email normalizado e inválido, contraseña corta, que el hash no salga en `repr` |
| Application | `tests/auth/application/test_auth_use_cases.py` | **fakes** | registro, duplicados, login, timing attack, token de usuario borrado |
| Infra: Argon2 | `tests/auth/infrastructure/test_argon2_password_hasher.py` | Argon2 real | hash `$argon2`, salt distinto cada vez, verify con `None` |
| Infra: JWT | `tests/auth/infrastructure/test_jwt_token_service.py` | PyJWT real | ida y vuelta, **expirado, firma de otra clave, alterado, `alg: none`, sin `sub`** |
| Infra: repositorio | `tests/auth/infrastructure/test_user_repository_contract.py` | memoria **y** SQLAlchemy | el mismo contrato en los dos adaptadores |
| HTTP | `tests/auth/presentation/test_auth_router.py` | `TestClient` + fakes | códigos 201/409/422/401, header `WWW-Authenticate`, `/auth/me` |
| HTTP tasks | `tests/tasks/presentation/test_task_router.py` | `TestClient` | **todos** los endpoints de `/tasks` devuelven 401 sin token |

### Los fakes, y por qué no hay mocks

- `FakePasswordHasher`: "hashea" como `"fake-hash:" + password` y **anota** cada verificación. Así el test del timing attack puede preguntar: "¿se verificó algo aunque el usuario no existiera?".
- `FakeTokenService`: tokens legibles (`"fake-token:<uuid>"`) y sin firma. Hace que los tests de casos de uso sean instantáneos y fáciles de leer.

### El equivalente a `@WithMockUser`

En los tests de tasks no queremos registrar usuarios y hacer login cada vez. Reemplazamos directamente el guard:

```python
app.dependency_overrides[get_current_user] = lambda: AUTHENTICATED_USER
```

Y para probar que sin autenticación da 401, simplemente **no** hacemos ese override.

---

## 10. El refactor de `shared/presentation`

Antes, `get_session` y `get_unit_of_work` vivían en `app/tasks/presentation/dependencies.py`. Ahora `auth` también los necesita, así que se movieron a:

```
app/shared/presentation/dependencies.py
    get_session()        → una sesión de base por request
    get_unit_of_work()   → UoW sobre esa misma sesión
    SessionDep, UnitOfWorkDep   (atajos con Annotated)
```

**¿Por qué no importarlos desde `tasks`?** Porque así `auth` dependería de `tasks`, y las features tienen que ser **independientes**: si mañana borrás `tasks`, `auth` tiene que seguir funcionando. Lo que comparten varias features va a `shared`.

**¿Cómo sabemos que el refactor no rompió nada?** Corrimos toda la suite antes de agregar código nuevo: 110 tests en verde. Un refactor con tests es un refactor seguro.

---

## 11. Equivalencias con Spring Security

| Spring Security | Este proyecto |
|---|---|
| `SecurityFilterChain` | `dependencies=[Depends(get_current_user)]` en cada router protegido |
| `JwtAuthenticationFilter` | `get_current_user` + `AuthenticateToken` |
| `UserDetailsService.loadUserByUsername` | `UserRepository.find_by_email` |
| `PasswordEncoder` (BCrypt) | Puerto `PasswordHasher` → `Argon2PasswordHasher` |
| `JwtService` / `JwtUtils` | Puerto `TokenService` → `JwtTokenService` |
| `AuthenticationManager.authenticate()` | Caso de uso `Login` |
| `AuthenticationEntryPoint` (401) | `error_handlers.py` (`InvalidToken` / `InvalidCredentials`) |
| `@AuthenticationPrincipal User user` | `current_user: CurrentUser` |
| `@WithMockUser` | `dependency_overrides[get_current_user]` |
| `jwt.secret` en `application.properties` | `JWT_SECRET_KEY` en `.env` (obligatorio) |

---

## 12. Comprobá que lo entendiste

Intentá responder sin mirar el código. Las respuestas están en las secciones indicadas.

1. Si alguien roba la base de datos, ¿puede leer las contraseñas? ¿Por qué? → [2.1](#21-hash-no-es-encriptar)
2. ¿Puede un usuario cambiar el `sub` de su token para hacerse pasar por otro? ¿Qué lo impide? → [2.3](#23-qué-es-un-jwt)
3. ¿Por qué el login responde igual si el email no existe que si la contraseña está mal? → [7 ①](#-mismo-mensaje-para-no-existe-y-contraseña-incorrecta)
4. ¿Para qué se verifica una contraseña contra un hash falso? → [7 ②](#-protección-contra-timing-attack)
5. ¿Qué pasa con los tokens existentes si cambiás `JWT_SECRET_KEY`? → [8](#8-configuración-el-secreto-jwt)
6. ¿Cómo protegerías un router nuevo, por ejemplo `/reports`? → [6, paso 1](#paso-1-el-router-de-tasks-exige-un-usuario)
7. ¿Por qué `get_session` se movió a `shared`? → [10](#10-el-refactor-de-sharedpresentation)

### Ejercicio propuesto: ownership de tareas

Hoy cualquier usuario logueado ve **todas** las tareas. Para que cada uno vea solo las suyas:

1. **Domain:** `Task` gana un `owner_id: UUID`, y `Task.create(...)` lo recibe.
2. **Application:** `CreateTask.execute(title, owner_id)` y `ListTasks.execute(owner_id)`. En `CompleteTask`, si la tarea no es del usuario, se lanza `TaskNotFound` (y no "prohibido", para no revelar que existe).
3. **Infrastructure:** columna `owner_id` en `TaskModel`, el método `find_all_by_owner` en el repositorio y una migración.
4. **Presentation:** los endpoints de tasks reciben `current_user: CurrentUser` y pasan `current_user.id`.

Seguí el checklist de "Adding a new feature" del README y los tests de cada capa como guía.
