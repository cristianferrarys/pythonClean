# Borrar tareas explicado paso a paso

Esta guía explica cómo se agregó **`DELETE /tasks/{task_id}`**: qué cambió en cada capa, en qué orden y por qué. Es la continuación de [`ownership-explicado.md`](ownership-explicado.md), así que conviene leer esa primero.

> **Resumen en una línea:** el dominio declara que se puede borrar, los adaptadores lo implementan, el caso de uso verifica que la tarea sea tuya y el endpoint responde **204**. Si la tarea no existe o es de otro usuario, la respuesta es **404**.

---

## Índice

1. [El orden importa: de adentro hacia afuera](#1-el-orden-importa-de-adentro-hacia-afuera)
2. [Paso 1: el puerto (dominio)](#2-paso-1-el-puerto-dominio)
3. [Paso 2: los adaptadores (infraestructura)](#3-paso-2-los-adaptadores-infraestructura)
4. [Paso 3: el caso de uso (aplicación)](#4-paso-3-el-caso-de-uso-aplicación)
5. [Paso 4: la inyección de dependencias](#5-paso-4-la-inyección-de-dependencias)
6. [Paso 5: el endpoint](#6-paso-5-el-endpoint)
7. [Paso 6: los tests](#7-paso-6-los-tests)
8. [Las decisiones de diseño](#8-las-decisiones-de-diseño)
9. [El bug que apareció en el camino](#9-el-bug-que-apareció-en-el-camino)
10. [Equivalencias con Spring](#10-equivalencias-con-spring)
11. [La receta para cualquier feature](#11-la-receta-para-cualquier-feature)
12. [Comprobá que lo entendiste](#12-comprobá-que-lo-entendiste)

---

## 1. El orden importa: de adentro hacia afuera

En Clean Architecture las dependencias apuntan **hacia el dominio**. Por eso construimos en este orden:

```
domain  →  infrastructure  →  application  →  presentation
(puerto)   (adaptadores)      (caso de uso)    (DI + endpoint)
```

Si empezás por el endpoint, terminás metiendo lógica en el controller "porque total ya estaba ahí". Empezando por adentro, cada capa nueva se apoya en algo que ya existe y está testeado.

---

## 2. Paso 1: el puerto (dominio)

`app/tasks/domain/task_repository.py`

```python
@abstractmethod
def delete(self, task_id: UUID) -> None: ...
```

Es lo mismo que agregar un método a una `interface` en Java. El dominio dice *"necesito poder borrar una tarea"* y **no sabe ni le importa** si eso pasa en SQLite, en memoria o en otro motor.

---

## 3. Paso 2: los adaptadores (infraestructura)

Al cambiar la interfaz, **todas** las implementaciones tienen que cumplirla. Si te olvidás de una, Python no te deja instanciarla (`TypeError: Can't instantiate abstract class`).

### En memoria

`app/tasks/infrastructure/in_memory_task_repository.py`

```python
def delete(self, task_id: UUID) -> None:
    self._tasks.pop(task_id, None)
```

El `None` como segundo argumento evita el `KeyError` si el id no existe.

### SQLAlchemy

`app/tasks/infrastructure/sqlalchemy_task_repository.py`

```python
def delete(self, task_id: UUID) -> None:
    model = self._session.get(TaskModel, task_id)
    if model is None:
        return
    self._session.delete(model)
    self._session.flush()
```

| Línea | Qué hace |
|---|---|
| `session.get(...)` | Busca la fila. Si no existe, no hay nada que borrar. |
| `session.delete(model)` | **Marca** el objeto para borrar. Todavía no fue a la base. |
| `session.flush()` | Manda el `DELETE` a la base **dentro de la transacción**, pero **sin commitear**. |

¿Por qué hace falta el `flush`? Porque sin él, un `find_by_id` en la misma transacción podría seguir devolviendo la tarea desde el *identity map* de la sesión. Con el `flush`, la sesión ya sabe que no existe.

¿Y por qué no un `commit`? Porque **el repositorio no decide cuándo termina la transacción**. Esa decisión es del Unit of Work, que la maneja el caso de uso.

### Idempotencia

Los dos adaptadores se comportan igual: borrar algo que no existe **no falla**. Eso los hace intercambiables, y el test de contrato lo verifica.

---

## 4. Paso 3: el caso de uso (aplicación)

`app/tasks/application/delete_task.py`

```python
class DeleteTask:
    def __init__(self, repository: TaskRepository, unit_of_work: UnitOfWork) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work

    def execute(self, task_id: UUID, user_id: UUID) -> None:
        with self._unit_of_work:
            task = self._repository.find_by_id(task_id)
            if task is None or not task.is_owned_by(user_id):
                raise TaskNotFound(f"Task {task_id} not found")
            self._repository.delete(task_id)
            self._unit_of_work.commit()
```

Este es tu `@Service` + `@Transactional`:

1. `with self._unit_of_work:` abre la transacción.
2. Busca la tarea.
3. **Regla de autorización:** si no existe **o no es tuya**, lanza `TaskNotFound`.
4. Borra.
5. Commitea. Si algo falló antes, nunca se llega acá y el `with` hace rollback.

Fijate que el caso de uso depende de **interfaces** (`TaskRepository`, `UnitOfWork`), no de SQLAlchemy. Por eso se puede testear con el repositorio en memoria.

---

## 5. Paso 4: la inyección de dependencias

`app/tasks/presentation/dependencies.py`

```python
def get_delete_task(repository: RepositoryDep, unit_of_work: UnitOfWorkDep) -> DeleteTask:
    return DeleteTask(repository, unit_of_work)
```

Cumple el rol de un `@Bean`: arma el caso de uso con sus dependencias reales. FastAPI resuelve `RepositoryDep` y `UnitOfWorkDep` solo, usando la misma sesión de base para los dos.

---

## 6. Paso 5: el endpoint

`app/tasks/presentation/router.py`

```python
@router.delete("/{task_id}", status_code=204)
def delete_task(
    task_id: UUID,
    current_user: CurrentUser,
    use_case: Annotated[DeleteTask, Depends(get_delete_task)],
) -> None:
    use_case.execute(task_id=task_id, user_id=current_user.id)
```

- **204 No Content**: se borró y no hay nada para devolver.
- `task_id: UUID`: FastAPI valida el formato. Si mandás `abc`, responde 422 sin llegar al caso de uso.
- `current_user`: el usuario sale del **JWT**, nunca del body ni de la URL. Si viniera del cliente, cualquiera podría decir que es otro.
- `TaskNotFound` → 404: lo traduce el exception handler que ya existía. No hizo falta tocarlo.

El controller no tiene lógica: solo traduce de HTTP al caso de uso.

---

## 7. Paso 6: los tests

Hay un nivel de test por capa, y cada uno prueba algo distinto.

| Nivel | Archivo | Qué prueba |
|---|---|---|
| Contrato | `tests/tasks/infrastructure/test_task_repository_contract.py` | Que **los dos adaptadores** borren igual. |
| Caso de uso | `tests/tasks/application/test_use_cases.py` | La regla de negocio y la transacción. |
| HTTP | `tests/tasks/presentation/test_task_ownership.py` | El flujo completo con dos usuarios reales. |

### Los tres casos del caso de uso

```python
# 1. El dueño borra: desaparece y se commitea
assert repository.find_by_id(task.id) is None
assert unit_of_work.committed is True

# 2. Otro usuario intenta borrar: 404, no se commitea y la tarea sigue
with pytest.raises(TaskNotFound): ...
assert unit_of_work.committed is False
assert repository.find_by_id(task.id) is not None

# 3. Id inexistente: 404 y no se commitea
```

Las aserciones sobre `committed` son importantes: no alcanza con que tire la excepción, también hay que verificar que **no quedó nada a medio hacer**.

### El intento de IDOR

```python
def test_user_cannot_delete_someone_elses_task(client, alice, bob):
    alices_task = _create(client, alice, "Alice's secret plan")

    response = client.delete(f"/tasks/{alices_task['id']}", headers=bob)

    assert response.status_code == 404
    assert len(client.get("/tasks", headers=alice).json()) == 1
```

Bob conoce el id de una tarea de Alice e intenta borrarla. Recibe 404 y la tarea de Alice sigue ahí.

---

## 8. Las decisiones de diseño

| Decisión | Por qué |
|---|---|
| **404 y no 403** para tareas ajenas | Un 403 confirma que la tarea existe. Con 404, Bob no puede distinguir "no existe" de "no es tuya". |
| **Borrado físico** (no `deleted_at`) | Es lo más simple para un template. Un *soft delete* sirve si necesitás auditoría o "papelera", pero obliga a filtrar en todas las consultas. |
| **Repo idempotente, caso de uso estricto** | El repo es una herramienta tonta: borrar algo inexistente no es un error. La regla "si no existe es 404" es de negocio, así que vive en el caso de uso. |
| **`flush` en el repo, `commit` en el UoW** | El repo nunca cierra transacciones. Si el caso de uso hiciera dos operaciones, las dos se commitean juntas o ninguna. |

---

## 9. El bug que apareció en el camino

Durante la implementación quedó escrito esto:

```python
if task is None or not None:
    raise TaskNotFound(...)
```

`not None` siempre es `True`, así que la condición entera siempre es `True` y **siempre** tiraba 404, incluso para el dueño. El test `test_owner_can_delete_their_task` lo detectó.

La versión correcta:

```python
if task is None or not task.is_owned_by(user_id):
```

La lección: el test del **camino feliz** también importa. Si solo hubiéramos testeado los casos de error, este bug pasaba.

---

## 10. Equivalencias con Spring

| Este proyecto | Spring |
|---|---|
| `TaskRepository` (ABC) | `interface TaskRepository` |
| `SqlAlchemyTaskRepository` | `@Repository` con JPA |
| `session.flush()` | `entityManager.flush()` |
| `DeleteTask` + `with unit_of_work` | `@Service` + `@Transactional` |
| `get_delete_task` | `@Bean` / constructor injection |
| `@router.delete(..., status_code=204)` | `@DeleteMapping` + `@ResponseStatus(NO_CONTENT)` |
| `CurrentUser` | `@AuthenticationPrincipal` |
| exception handler de `TaskNotFound` | `@ControllerAdvice` + `@ExceptionHandler` |

---

## 11. La receta para cualquier feature

1. **Dominio**: ¿hace falta un método nuevo en la entidad o en el puerto?
2. **Adaptadores**: implementalo en **todos** + test de contrato.
3. **Caso de uso**: reglas de negocio y autorización + tests con el repo en memoria.
4. **DI**: la función `get_...` en `dependencies.py`.
5. **Endpoint**: método HTTP, status code, schema de entrada y salida.
6. **Test HTTP**: con dos usuarios, para probar que nadie toca lo ajeno.

---

## 12. Comprobá que lo entendiste

1. ¿Qué pasaría si `SqlAlchemyTaskRepository.delete` hiciera `commit()` en lugar de `flush()`?
2. ¿Por qué el repositorio no lanza `TaskNotFound` cuando el id no existe?
3. Si mañana quisieras un *soft delete*, ¿qué capas tendrías que cambiar y cuáles no?
4. ¿Por qué `user_id` no se recibe como parámetro del endpoint?
5. ¿Qué test habría fallado si el caso de uso no verificara `is_owned_by`?
