# Ownership de tareas explicado paso a paso

Esta guía explica cómo se hizo que **cada usuario vea y modifique solo sus propias tareas**: qué cambió en cada capa, en qué orden y por qué. Es la continuación de [`auth-explicado.md`](auth-explicado.md); conviene leer esa primero.

> **Resumen en una línea:** cada tarea guarda el id de su dueño (`owner_id`), y los casos de uso reciben el id del usuario logueado para filtrar y validar. Si intentás tocar una tarea ajena, la respuesta es la misma que si no existiera: **404**.

---

## Índice

1. [El problema: autenticación no es autorización](#1-el-problema-autenticación-no-es-autorización)
2. [El ataque que estamos evitando: IDOR](#2-el-ataque-que-estamos-evitando-idor)
3. [Dónde va cada responsabilidad](#3-dónde-va-cada-responsabilidad)
4. [Paso 1: dominio](#4-paso-1-dominio)
5. [Paso 2: repositorio](#5-paso-2-repositorio)
6. [Paso 3: casos de uso](#6-paso-3-casos-de-uso)
7. [Paso 4: presentation](#7-paso-4-presentation)
8. [Paso 5: la migración (la parte delicada)](#8-paso-5-la-migración-la-parte-delicada)
9. [Las 4 decisiones de diseño](#9-las-4-decisiones-de-diseño)
10. [Cómo se testea](#10-cómo-se-testea)
11. [Equivalencias con Spring](#11-equivalencias-con-spring)
12. [Comprobá que lo entendiste](#12-comprobá-que-lo-entendiste)

---

## 1. El problema: autenticación no es autorización

| | Pregunta | Ejemplo | Dónde está en el proyecto |
|---|---|---|---|
| **Autenticación** | ¿Quién sos? | "Este token es de Alice" | `auth/` → `get_current_user` |
| **Autorización** | ¿Qué podés hacer? | "Alice solo puede tocar sus tareas" | `tasks/application/` → casos de uso |

Antes de este cambio teníamos solo autenticación: para entrar a `/tasks` había que estar logueado, pero **una vez adentro, cualquiera veía y completaba todas las tareas**. Es como un edificio con portero que te pide el documento en la puerta, pero adentro todas las oficinas están abiertas.

---

## 2. El ataque que estamos evitando: IDOR

**IDOR** (*Insecure Direct Object Reference*) es uno de los errores de seguridad más comunes en APIs. Pasa cuando la API confía en el id que manda el cliente sin verificar que ese objeto le pertenezca.

```
Bob está logueado (token válido).
Bob descubre el id de una tarea de Alice: 11e0def8-...
                    (por un log, un link compartido, o probando)

PATCH /tasks/11e0def8-.../complete
Authorization: Bearer <token de Bob>

Antes:  200 OK  → Bob completó la tarea de Alice   ❌
Ahora:  404     → "Task 11e0def8-... not found"    ✅
```

Esta es la prueba real que hicimos con el servidor levantado:

```
Alice lists:  ['Alice secret plan']
Bob lists:    ['Bob groceries']
Bob tries to complete Alice's task (IDOR):
  {"detail":"Task 11e0def8-... not found"}  [HTTP 404]
Alice's task after the attack:
  [('Alice secret plan', False)]          ← sigue sin completar
```

---

## 3. Dónde va cada responsabilidad

| Capa | Responsabilidad | Archivo |
|---|---|---|
| **Domain** | La tarea **sabe de quién es** y responde "¿sos de este usuario?" | `tasks/domain/task.py` |
| **Domain (puerto)** | El repositorio solo ofrece búsquedas **acotadas al dueño** | `tasks/domain/task_repository.py` |
| **Application** | **Decide** quién puede ver o modificar qué | `tasks/application/*.py` |
| **Infrastructure** | Guarda `owner_id` y filtra en SQL | `tasks/infrastructure/*.py` |
| **Presentation** | Toma el usuario del token y le pasa **su id** al caso de uso | `tasks/presentation/router.py` |

> **¿Por qué la regla de autorización va en los casos de uso y no en el router?**
> Porque es una **regla de negocio** ("una tarea solo la completa su dueño"). Si estuviera en el router, el día que agregues otra entrada (un CLI, un job, una cola de mensajes) tendrías que acordarte de repetirla. En el caso de uso, cualquier entrada la respeta automáticamente.

---

## 4. Paso 1: dominio

`app/tasks/domain/task.py`

```python
@dataclass
class Task:
    id: UUID
    title: str
    owner_id: UUID                    # ← nuevo: de quién es la tarea
    completed: bool = False
    weather: Weather | None = None

    @classmethod
    def create(cls, title: str, owner_id: UUID, weather: Weather | None = None) -> Task:
        ...

    def is_owned_by(self, user_id: UUID) -> bool:     # ← nuevo
        return self.owner_id == user_id
```

### Decisión clave: `owner_id` es un UUID, no un `User`

Podríamos haber escrito `owner: User`, importando la entidad de `auth`. **No lo hicimos a propósito:**

```
❌ app/tasks/domain/task.py  →  from app.auth.domain.user import User
   tasks depende de auth: si cambia User, se rompe tasks.

✅ owner_id: UUID
   tasks solo sabe "esta tarea pertenece al id X". No sabe qué es un usuario,
   ni que existe un email o una contraseña.
```

Es el mismo principio de la sección 10 de la guía de auth: **las features son independientes**. Se conectan solo por un identificador.

### ¿Por qué `is_owned_by()` y no `task.owner_id == user_id` directamente?

Por dos motivos:
1. **Lenguaje del negocio:** `task.is_owned_by(user)` se lee como la regla.
2. **Un solo lugar para cambiarla:** si mañana existen tareas *compartidas*, se cambia este método y nada más.

---

## 5. Paso 2: repositorio

`app/tasks/domain/task_repository.py`

```python
# Antes
def find_all(self) -> list[Task]: ...

# Ahora
def find_all_by_owner(self, owner_id: UUID) -> list[Task]: ...
```

### ¿Por qué **eliminar** `find_all` en lugar de agregar el nuevo al lado?

Porque si queda, tarde o temprano alguien lo usa por comodidad y vuelve a mostrar las tareas de todos. **La forma más segura de evitar un error es que el código ni siquiera permita cometerlo.** Si el método no existe, no se puede llamar.

En Java es como no exponer `findAll()` en tu `JpaRepository` y ofrecer solo `findAllByOwnerId(UUID ownerId)`.

### Los dos adaptadores

**En memoria** (`in_memory_task_repository.py`): filtra en Python.
```python
def find_all_by_owner(self, owner_id: UUID) -> list[Task]:
    return [task for task in self._tasks.values() if task.is_owned_by(owner_id)]
```

**SQLAlchemy** (`sqlalchemy_task_repository.py`): filtra **en la base** (`WHERE owner_id = ?`).
```python
def find_all_by_owner(self, owner_id: UUID) -> list[Task]:
    models = self._session.scalars(
        select(TaskModel).where(TaskModel.owner_id == owner_id)
    ).all()
    return [_to_domain(model) for model in models]
```

> ⚠️ **Nunca** traigas todas las filas para filtrar en Python con SQLAlchemy: con un millón de tareas, traerías un millón para quedarte con diez. El filtro va en la consulta.

### El modelo de la tabla

`app/tasks/infrastructure/task_model.py`

```python
owner_id: Mapped[UUID] = mapped_column(Uuid, index=True)
```

- **`index=True`:** cada listado filtra por dueño, así que sin índice la base recorre la tabla entera en cada request.
- **Sin `ForeignKey("users.id")`:** ver la [decisión ③](#-sin-foreign-key-a-users).

---

## 6. Paso 3: casos de uso

Acá vive **la regla de autorización**.

### `CreateTask`: la tarea nace con dueño

```python
def execute(self, title: str, owner_id: UUID) -> Task:
    task = Task.create(title=title, owner_id=owner_id, weather=self._current_weather())
    ...
```

### `ListTasks`: solo las tuyas

```python
def execute(self, owner_id: UUID) -> list[Task]:
    return self._repository.find_all_by_owner(owner_id)
```

### `CompleteTask`: el corazón de la autorización

`app/tasks/application/complete_task.py`

```python
def execute(self, task_id: UUID, user_id: UUID) -> Task:
    with self._unit_of_work:
        task = self._repository.find_by_id(task_id)
        if task is None or not task.is_owned_by(user_id):     # ← la regla
            raise TaskNotFound(f"Task {task_id} not found")
        task.complete()
        self._repository.save(task)
        self._unit_of_work.commit()
    return task
```

Fijate en la condición: **"no existe" y "no es tuya" se tratan igual**, con el mismo error y el mismo mensaje. Ver la [decisión ①](#-404-y-no-403).

---

## 7. Paso 4: presentation

`app/tasks/presentation/router.py`

```python
@router.post("", status_code=201, response_model=TaskResponse)
def create_task(request: CreateTaskRequest,
                current_user: CurrentUser,                      # ← del token
                use_case: Annotated[CreateTask, Depends(get_create_task)]):
    task = use_case.execute(title=request.title, owner_id=current_user.id)
    return TaskResponse.from_domain(task)
```

Los tres endpoints siguen el mismo patrón: piden `current_user: CurrentUser` y le pasan `current_user.id` al caso de uso.

### ⚠️ El id del dueño sale del TOKEN, nunca del request

```
❌ POST /tasks  {"title": "...", "owner_id": "<id de otro>"}
   Si el owner_id viniera en el body, cualquiera crearía tareas a nombre de otro.

✅ owner_id = current_user.id
   El token está firmado por el servidor: no se puede falsificar.
```

Por eso `CreateTaskRequest` **no tiene** un campo `owner_id`, y `TaskResponse` tampoco lo devuelve: el cliente no lo necesita, porque ya sabe que son sus tareas.

### ¿Y el `dependencies=[Depends(get_current_user)]` del router?

Se mantiene como **red de seguridad**: si mañana alguien agrega un endpoint a este router y se olvida de pedir `current_user`, igual va a exigir un token. ¿Se ejecuta dos veces? No: FastAPI **cachea** las dependencias por request, así que `get_current_user` corre una sola vez aunque lo pidan el router y el endpoint.

---

## 8. Paso 5: la migración (la parte delicada)

Agregar una columna obligatoria a una tabla que **ya tiene datos** es uno de los momentos más peligrosos en la vida de una base de datos. Acá aparecieron **dos problemas**, y los dos los encontraron los tests antes de llegar a tu base.

### Problema 1: ¿qué hacemos con las tareas que ya existen?

Autogenerate escribió esto:
```python
batch_op.add_column(sa.Column('owner_id', sa.Uuid(), nullable=False))
```

`NOT NULL` significa que toda fila tiene que tener dueño. ¿Y las tareas creadas **antes** de que existieran los usuarios? No tienen a quién pertenecer.

| Opción | Problema |
|---|---|
| Asignarlas a algún usuario | ¿A cuál? Ninguno es el dueño real de esos datos |
| Columna *nullable* | Tareas huérfanas invisibles, y el dominio tendría que aceptar "tareas sin dueño" |
| **Borrarlas antes de agregar la columna** ✅ | Se pierden, pero son datos de prueba de desarrollo |

```python
def upgrade() -> None:
    op.execute("DELETE FROM tasks")     # ← migración de DATOS, no solo de esquema
    ...
```

> ⚠️ **En producción esto sería inaceptable.** Ahí harías una migración en etapas: (1) columna *nullable*, (2) un script que asigna dueños reales según alguna regla de negocio, (3) recién entonces `NOT NULL`. La decisión de borrar solo vale porque es un proyecto de aprendizaje con datos descartables.

**Este paso es irreversible:** `downgrade()` saca la columna, pero las tareas borradas no vuelven. Antes de correr la migración sobre una base con datos que te importen, **hacé un backup**: `cp tasks.db tasks.db.bak`.

### Problema 2: una limitación de SQLite

Aun borrando todo, falló:
```
sqlite3.OperationalError: Cannot add a NOT NULL column with default value NULL
```

**SQLite no permite `ALTER TABLE ADD COLUMN ... NOT NULL` sin un valor por defecto, ni siquiera si la tabla está vacía.** Es una limitación de su `ALTER TABLE`, que es muy básico.

La solución es pedirle a Alembic que **recree la tabla**:
```python
with op.batch_alter_table('tasks', schema=None, recreate='always') as batch_op:
```

Con `recreate='always'`, Alembic:
1. crea `_alembic_tmp_tasks` con el esquema nuevo;
2. copia las filas;
3. borra la tabla vieja;
4. renombra la nueva a `tasks`.

En Postgres o MySQL este rodeo no hace falta, pero tampoco molesta.

### La lección

**Autogenerate es un borrador.** Detecta *qué* cambió en el esquema, pero no sabe *qué hacer con tus datos* ni conoce las limitaciones de cada motor. Por eso el README dice "revisá el archivo generado", y por eso ahora hay un test que migra **una base con datos**:

```python
def test_owner_migration_works_on_a_database_with_existing_tasks(...):
    command.upgrade(alembic_config, "d7442b051613")      # esquema viejo
    # inserta una tarea "legacy", sin dueño
    command.upgrade(alembic_config, "head")               # migra
    assert remaining == 0                                 # se borró, sin explotar
```

---

## 9. Las 4 decisiones de diseño

### ① 404 y no 403

| Respuesta | Qué le dice al atacante |
|---|---|
| `403 Forbidden` | "Esa tarea **existe**, pero no es tuya" → confirma que adivinaste un id válido |
| `404 Not Found` | "No hay nada acá" → no aprende nada |

Es la misma idea que el mensaje genérico del login (sección 7 ① de la guía de auth): **no filtrar información**. GitHub hace lo mismo: un repo privado ajeno te da 404, no 403.

### ② El repositorio no tiene "find all"

Ya explicado en el [paso 2](#5-paso-2-repositorio): la API más segura es la que **no permite** el error.

### ③ Sin foreign key a `users`

| Con `ForeignKey("users.id")` | Sin FK (lo que hicimos) |
|---|---|
| ✅ La base garantiza que el dueño existe | ✅ `tasks` no depende del esquema de `auth` |
| ❌ La tabla `tasks` queda atada a la tabla `users` | ✅ Podrías mover `auth` a otro servicio o base |
| ❌ Los tests de `tasks` necesitan crear la tabla `users` | ❌ Integridad garantizada por la app, no por la base |

Elegimos la independencia entre features, coherente con `owner_id: UUID` en el dominio. **No es la única respuesta correcta:** en un monolito que nunca se va a separar, la FK es perfectamente válida. Lo importante es elegir sabiendo qué se gana y qué se pierde.

> **Dato:** SQLite ni siquiera verifica las foreign keys por defecto: hay que activarlo con `PRAGMA foreign_keys = ON`. Así que en SQLite una FK no hubiera protegido nada sin configuración extra.

### ④ El dueño sale del token, nunca del body

Ya explicado en el [paso 4](#7-paso-4-presentation). Es la regla de oro: **el cliente nunca te dice quién es; te lo prueba con el token.**

---

## 10. Cómo se testea

| Nivel | Archivo | Qué prueba |
|---|---|---|
| Domain | `tests/tasks/domain/test_task.py` | `owner_id` se guarda, `is_owned_by` responde bien |
| Contrato | `tests/tasks/infrastructure/test_task_repository_contract.py` | `find_all_by_owner` devuelve solo las del dueño, **en los dos adaptadores** |
| Casos de uso | `tests/tasks/application/test_use_cases.py` | Bob no puede completar la tarea de Alice: `TaskNotFound` y **sin commit** |
| HTTP, 1 usuario | `tests/tasks/presentation/test_task_router.py` | los endpoints de siempre, con `@WithMockUser` (override) |
| HTTP, **2 usuarios reales** | `tests/tasks/presentation/test_task_ownership.py` | registro y login reales por `/auth`, aislamiento total, IDOR → 404 |
| Migración | `tests/shared/infrastructure/test_migrations.py` | migrar una base **con tareas existentes** no explota |

### El test más importante: dos usuarios de verdad

`test_task_ownership.py` **no** usa el atajo de `dependency_overrides[get_current_user]`. Registra a Alice y a Bob por `/auth/register`, hace login por `/auth/token` y usa sus tokens. Así prueba el circuito completo: token → usuario → id → caso de uso → filtro.

```python
def test_user_cannot_complete_someone_elses_task(client, alice, bob):
    alices_task = _create(client, alice, "Alice's secret plan")

    response = client.patch(f"/tasks/{alices_task['id']}/complete", headers=bob)

    assert response.status_code == 404
    still_pending = client.get("/tasks", headers=alice).json()[0]
    assert still_pending["completed"] is False      # ← el ataque no tuvo efecto
```

Fijate que no alcanza con verificar el 404: también se verifica que **la tarea no cambió**. Un endpoint podría responder 404 *después* de haber modificado algo.

### Los tests que el cambio rompió (y estuvo bien que se rompieran)

Al agregar `owner_id` obligatorio se pusieron rojos tests de varias capas. Eso es **bueno**: cada uno marcó un lugar del código que asumía "tareas sin dueño". En particular:
- `test_migrations_are_in_sync_with_models` detectó que cambiamos `TaskModel` sin migración, otra vez.
- Los tests del Unit of Work usaban `find_all`, que ya no existe.

---

## 11. Equivalencias con Spring

| Spring | Este proyecto |
|---|---|
| `@PreAuthorize("@taskSecurity.isOwner(#id)")` | `if not task.is_owned_by(user_id)` en el caso de uso |
| `findAllByOwnerId(UUID ownerId)` en un `JpaRepository` | `find_all_by_owner(owner_id)` en el puerto |
| `@ManyToOne User owner` | `owner_id: UUID` (sin relación, a propósito) |
| `@AuthenticationPrincipal User user` → `user.getId()` | `current_user: CurrentUser` → `current_user.id` |
| Flyway con un script de datos `V5__assign_owners.sql` | `op.execute("DELETE FROM tasks")` en la migración |

**Una diferencia de filosofía:** en Spring es común poner la autorización en anotaciones (`@PreAuthorize`) sobre el controller o el service. Acá la regla es **código explícito en el caso de uso**: se lee, se testea sin levantar el framework y no depende de magia de proxies.

---

## 12. Comprobá que lo entendiste

1. ¿Cuál es la diferencia entre autenticación y autorización? ¿Cuál faltaba? → [1](#1-el-problema-autenticación-no-es-autorización)
2. ¿Qué es un IDOR y cómo lo prevenimos? → [2](#2-el-ataque-que-estamos-evitando-idor)
3. ¿Por qué `Task` tiene `owner_id: UUID` y no `owner: User`? → [4](#4-paso-1-dominio)
4. ¿Por qué eliminamos `find_all` en vez de dejarlo? → [5](#5-paso-2-repositorio)
5. ¿Por qué un 404 y no un 403? → [9 ①](#-404-y-no-403)
6. ¿Por qué el `owner_id` no viene en el body del request? → [7](#7-paso-4-presentation)
7. ¿Qué hubiera pasado si corrías la migración autogenerada sin revisarla? → [8](#8-paso-5-la-migración-la-parte-delicada)
8. ¿Cómo harías la migración en producción, con datos reales? → [8, problema 1](#problema-1-qué-hacemos-con-las-tareas-que-ya-existen)

### Ejercicio propuesto: borrar una tarea

Agregá `DELETE /tasks/{task_id}` aplicando todo lo de esta guía:

1. **Puerto:** `TaskRepository.delete(task_id)`, en los dos adaptadores y con un test de contrato.
2. **Caso de uso:** `DeleteTask.execute(task_id, user_id)`. Si no existe **o no es tuya** → `TaskNotFound`. Dentro del Unit of Work.
3. **Router:** `@router.delete("/{task_id}", status_code=204)` con `current_user: CurrentUser`.
4. **Tests:** el dueño la borra (204), otro usuario recibe 404 **y la tarea sigue existiendo**.

Pista: no necesita migración. ¿Por qué?
