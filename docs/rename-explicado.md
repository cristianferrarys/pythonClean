# Renombrar tareas explicado paso a paso

Esta guía explica cómo se agregó **`PATCH /tasks/{task_id}`** para cambiarle el título a una tarea: qué cambió en cada capa, en qué orden y por qué. Es la continuación de [`delete-explicado.md`](delete-explicado.md), así que conviene leer esa primero.

> **Resumen en una línea:** la tarea sabe renombrarse a sí misma y valida el título nuevo; el caso de uso verifica que sea tuya y la guarda con `save`; el endpoint lee el título del body y responde **200**, **404** o **422**.

---

## Índice

1. [Qué tiene de nuevo respecto de delete](#1-qué-tiene-de-nuevo-respecto-de-delete)
2. [Paso 1: el dominio](#2-paso-1-el-dominio)
3. [Paso 2: el repositorio (no se toca)](#3-paso-2-el-repositorio-no-se-toca)
4. [Paso 3: el caso de uso](#4-paso-3-el-caso-de-uso)
5. [Paso 4: el schema, la DI y el endpoint](#5-paso-4-el-schema-la-di-y-el-endpoint)
6. [Paso 5: los tests](#6-paso-5-los-tests)
7. [Paso 6: el refactor](#7-paso-6-el-refactor)
8. [Los errores del camino (y qué enseña cada uno)](#8-los-errores-del-camino-y-qué-enseña-cada-uno)
9. [404 vs 422](#9-404-vs-422)
10. [Equivalencias con Spring](#10-equivalencias-con-spring)
11. [Comprobá que lo entendiste](#11-comprobá-que-lo-entendiste)

---

## 1. Qué tiene de nuevo respecto de delete

Delete y rename siguen la misma receta: **dominio → repositorio → caso de uso → DI → endpoint → tests**. Las diferencias son tres:

| | Delete | Rename |
|---|---|---|
| Regla de negocio | Ninguna sobre los datos | **El título no puede quedar vacío** |
| Dónde vive la regla | — | En la **entidad** `Task` |
| ¿Método nuevo en el repo? | Sí, `delete` | **No**, alcanza con `save` |
| Body del request | No tiene | `{"title": "..."}` |
| Respuesta | 204, sin contenido | 200, con la tarea actualizada |

---

## 2. Paso 1: el dominio

`app/tasks/domain/task.py`

```python
def _clean_title(title: str) -> str:
    clean_title = title.strip()
    if not clean_title:
        raise InvalidTaskTitle("Task title cannot be empty")
    return clean_title


@dataclass
class Task:
    ...

    @classmethod
    def create(cls, title: str, owner_id: UUID, weather: Weather | None = None) -> Task:
        clean_title = _clean_title(title)
        return cls(id=uuid4(), title=clean_title, owner_id=owner_id, weather=weather)

    def complete(self) -> None:
        self.completed = True

    def rename(self, new_title: str) -> None:
        self.title = _clean_title(new_title)
```

### `@classmethod` vs método de instancia

Esta es **la idea central** de toda la feature:

| | Recibe | Para qué | Ejemplo | Java |
|---|---|---|---|---|
| `@classmethod` | `cls`, la clase | **Fabricar** un objeto nuevo | `create` | método `static` |
| Método normal | `self`, el objeto | **Cambiar** un objeto que ya existe | `complete`, `rename` | método de instancia |

Renombrar no es crear una tarea nueva: es cambiarle el título a **una tarea que ya existe**. Por eso `rename` usa `self` y no devuelve nada (`-> None`), igual que `complete`.

Una analogía: `Task` es el **plano** de una casa y `task` es **la casa construida**. Para pintar una pared, la pintás en la casa, no en el plano.

### ¿Por qué la validación vive en la entidad?

Porque la regla "un título no puede estar vacío" es del **negocio**, no de HTTP. Si viviera en el endpoint, cualquier otro camino (un script, una tarea programada, otro caso de uso) podría saltársela. Viviendo en `Task`, **es imposible tener una tarea con título vacío**, venga de donde venga.

---

## 3. Paso 2: el repositorio (no se toca)

En un primer intento se agregó un método `rename` al `TaskRepository`. **Estaba mal**, y se sacó.

El repositorio no sabe qué es "completar" ni qué es "renombrar": solo sabe **guardar** y **buscar**. El patrón es siempre el mismo:

1. Traer la entidad del repo (`find_by_id`).
2. Cambiarla usando sus métodos de dominio (`task.rename(...)`).
3. Guardarla (`save`).

El `save` del adaptador SQLAlchemy usa `merge`, que inserta si la fila no existe y actualiza si existe. Por eso sirve tanto para crear como para modificar.

> **Regla práctica:** si cada acción de negocio tuviera su método en el repo (`rename`, `complete`, `archive`...), la lógica se te va de a poco a la infraestructura. El repo es una herramienta tonta a propósito.

---

## 4. Paso 3: el caso de uso

`app/tasks/application/rename_task.py`

```python
class RenameTask:
    def __init__(self, repository: TaskRepository, unit_of_work: UnitOfWork) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work

    def execute(self, new_title: str, task_id: UUID, user_id: UUID) -> Task:
        with self._unit_of_work:
            task = self._repository.find_by_id(task_id)
            if task is None or not task.is_owned_by(user_id):
                raise TaskNotFound(f"Task {task_id} not found")
            task.rename(new_title)
            self._repository.save(task)
            self._unit_of_work.commit()
        return task
```

Es casi idéntico a `CompleteTask`. Solo cambian dos líneas: recibe `new_title` y llama a `task.rename(new_title)` en lugar de `task.complete()`.

Si el título es inválido, `task.rename` lanza `InvalidTaskTitle` **antes** del `save` y del `commit`. No se guarda nada, y el `with` hace rollback.

---

## 5. Paso 4: el schema, la DI y el endpoint

### El schema del body

`app/tasks/presentation/schemas.py`

```python
class RenameTaskRequest(BaseModel):
    title: str
```

Es tu DTO de entrada, como un `record` con `@RequestBody` en Spring. Pydantic valida que venga un `title` y que sea un string. Si no viene, responde 422 solo.

### La DI

`app/tasks/presentation/dependencies.py`

```python
def get_rename_task(repository: RepositoryDep, unit_of_work: UnitOfWorkDep) -> RenameTask:
    return RenameTask(repository, unit_of_work)
```

### El endpoint

`app/tasks/presentation/router.py`

```python
@router.patch("/{task_id}", status_code=200)
def rename_task(
    request: RenameTaskRequest,
    task_id: UUID,
    current_user: CurrentUser,
    use_case: Annotated[RenameTask, Depends(get_rename_task)],
) -> TaskResponse:
    task = use_case.execute(new_title=request.title, task_id=task_id, user_id=current_user.id)
    return TaskResponse.from_domain(task)
```

FastAPI sabe de dónde sacar cada parámetro:

| Parámetro | De dónde sale | Por qué |
|---|---|---|
| `request` | Body JSON | Es un `BaseModel` |
| `task_id` | URL | Coincide con `{task_id}` del path |
| `current_user` | Header `Authorization` | Es una dependencia que lee el JWT |
| `use_case` | DI | Es un `Depends(...)` |

¿Por qué **PATCH** y no PUT? PUT significa "reemplazá el recurso entero". PATCH significa "cambiá una parte". Acá solo cambia el título.

---

## 6. Paso 5: los tests

Se escribieron **de adentro hacia afuera**, igual que el código.

### Dominio: `tests/tasks/domain/test_task.py`

```python
def test_rename_strips_title_and_keeps_id():
    task = Task.create(title="primer titulo", owner_id=OWNER)
    new_title = "  New  "
    task_id = task.id

    task.rename(new_title)

    assert task.title == "New"
    assert task.id == task_id


@pytest.mark.parametrize("title", ["", "   "])
def test_rename_rejects_empty_title(title):
    task = Task.create(title="primer titulo", owner_id=OWNER)
    task_title = task.title

    with pytest.raises(InvalidTaskTitle):
        task.rename(title)

    assert task.title == task_title
```

- **Arrange / Act / Assert**: preparás, ejecutás **una** acción, verificás. Separados por una línea en blanco.
- **`assert task.id == task_id`**: este assert es el que habría detectado el primer intento, que creaba una tarea nueva con otro id.
- **`pytest.raises`**: el test pasa solo si adentro del `with` se lanza **esa** excepción. Si se lanza otra, el test falla.
- **`parametrize`**: corre el mismo test una vez por cada valor. Un test, dos casos.

### Caso de uso: `tests/tasks/application/test_use_cases.py`

Cada test cuenta una historia:

| Test | Historia | Qué se verifica |
|---|---|---|
| `test_owner_can_rename_their_task` | Alice renombra su tarea | Título nuevo **en el repo** + commit |
| `test_other_user_cannot_rename_the_task_and_gets_not_found` | Bob intenta renombrar la de Alice | `TaskNotFound` + sin commit + título viejo |
| `test_rename_task_raises_and_does_not_commit_when_missing` | Alice renombra una tarea inexistente | `TaskNotFound` + sin commit |

```python
def test_owner_can_rename_their_task(repository, unit_of_work):
    task = Task.create(title="old me", owner_id=ALICE)
    repository.save(task)
    rename_task = RenameTask(repository, unit_of_work)

    rename_task.execute(new_title="New title", task_id=task.id, user_id=ALICE)

    assert repository.find_by_id(task.id).title == "New title"
    assert unit_of_work.committed is True
```

`repository` y `unit_of_work` son **fixtures**: pytest los inyecta por nombre, como un `@BeforeEach` de JUnit. Fijate que el assert lee **del repositorio**, porque lo que se quiere probar es que se **guardó**, no solo que cambió en memoria.

### HTTP: `tests/tasks/presentation/test_task_ownership.py`

| Test | Request | Esperado |
|---|---|---|
| `test_owner_can_rename_their_task` | Alice, título `"  New title  "` | 200 y título `"New title"` |
| `test_user_cannot_rename_someone_elses_task` | Bob sobre la tarea de Alice | 404 y la tarea de Alice intacta |
| `test_rename_with_blank_title_is_rejected` | Alice, título `"   "` | 422 |

```python
response = client.patch(
    f"/tasks/{task['id']}",
    json={"title": "  New title  "},   # el body: tu RenameTaskRequest
    headers=alice,                     # el JWT de Alice
)
```

Cambiar `headers=alice` por `headers=bob` es, literalmente, **hacerse pasar por otro usuario**. Así se prueba el IDOR.

---

## 7. Paso 6: el refactor

Al principio, `create` y `rename` tenían las mismas tres líneas de validación. Con los tests ya en verde, se extrajeron a `_clean_title`. Ese es el ciclo de TDD:

```
🔴 Rojo      →  🟢 Verde        →  🔵 Refactor
test falla     código mínimo     mejorar la estructura
               que lo hace pasar sin cambiar el comportamiento
```

La regla de oro del refactor: **no se toca ningún test**. Si siguen en verde, cambiaste la estructura sin cambiar el comportamiento.

Y la red funcionó: en el primer intento, `_clean_title` no tenía `return`, y **tres tests fallaron al instante**. Sin tests, ese bug llegaba a producción.

---

## 8. Los errores del camino (y qué enseña cada uno)

| Error | Síntoma | Lección |
|---|---|---|
| `rename` como `@classmethod` con `uuid4()` | Creaba una tarea **nueva**, con otro id | Cambiar un objeto existente → método de instancia con `self` |
| `cls(title=...)` sin `id` ni `owner_id` | `TypeError: missing 2 required positional arguments` | Un dataclass exige todos los campos sin default |
| `rename` en el repositorio | Lógica de negocio en la infraestructura | El repo solo guarda y busca; la entidad se cambia sola |
| `task["title"]`, `task.title()` | `TypeError` | Un dataclass no es un dict; un `str` no es una función |
| `task.rename(task.title, ...)` | Se renombraba al **mismo** título | El caso de uso tiene que **recibir** el dato nuevo |
| Borrar la validación al pasar a instancia | `rename("   ")` respondía 200 | 140 tests en verde no prueban nada si ninguno toca lo que cambiaste |
| `Task.rename(title)` en el test | `missing 1 required positional argument` | `Task` es la clase; `task` es tu objeto |
| `_clean_title` sin `return` | `title=None` | En Python, una función sin `return` devuelve `None` |
| `-> str \| None` para callar al editor | El tipo escondía el bug | Si el tipo no coincide, casi siempre está mal el código, no el tipo |
| Esperar 404 con título vacío | `assert 422 == 404` | Ver la sección siguiente |

---

## 9. 404 vs 422

| Código | Significa | Excepción | Cuándo |
|---|---|---|---|
| **404** | "Eso que buscás no existe" | `TaskNotFound` | La tarea no existe **o no es tuya** |
| **422** | "Te entendí, pero lo que mandaste no es válido" | `InvalidTaskTitle` | El título está vacío |

Para acordarte: **404 es un problema del "quién/cuál"; 422 es un problema del "qué mandaste"**.

Las dos traducciones ya existían en `app/tasks/presentation/error_handlers.py`, así que no hubo que tocar nada para que el rename respondiera bien.

---

## 10. Equivalencias con Spring

| Este proyecto | Spring |
|---|---|
| `Task.rename` | Método de instancia en la entidad (dominio rico) |
| `_clean_title` | Método `private static` reutilizado |
| `RenameTask` + `with unit_of_work` | `@Service` + `@Transactional` |
| `RenameTaskRequest` | DTO con `@RequestBody` |
| `@router.patch(...)` | `@PatchMapping` |
| `repository.save(task)` con `merge` | `repository.save(entity)` de Spring Data |
| fixtures de pytest | `@BeforeEach` / `@Mock` |
| `pytest.raises` | `assertThrows` |
| `parametrize` | `@ParameterizedTest` + `@ValueSource` |

---

## 11. Comprobá que lo entendiste

1. ¿Qué pasaría si `rename` fuera un `@classmethod` que devuelve una tarea nueva, y el caso de uso guardara esa tarea nueva?
2. ¿Por qué no hizo falta agregar ningún método al `TaskRepository`?
3. Si mañana el título tuviera un máximo de 100 caracteres, ¿en cuántos lugares tendrías que cambiar el código? ¿Por qué?
4. En el test de Bob, ¿por qué no alcanza con `assert repository.find_by_id(task.id) is not None`?
5. Un cliente manda `{"titulo": "x"}`, con la clave mal escrita. ¿Qué responde la API y quién lo decide?
