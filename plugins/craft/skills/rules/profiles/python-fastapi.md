# python-fastapi profile

The engineering rules for a Python web app built with FastAPI. This profile wins over the shared rules in `engineering.md`, and the project rules in `docs/engineering.md` win over it (`docs/adr/0011`).

Each rule is one bullet that starts with a bold name, such as `**Catch narrowly.**`. A rule that overrides a shared rule ends with `Replaces: engineering.md **<name>**`. A rule earns its place only as a choice between valid options, or as a habit that agents get wrong although they know better.

## Structure

- **Domain modules, not layer folders.** Put the code of one concept in one module named after it, in a `src/<package>/` layout. Do not add layer folders such as `services/`, `repositories/`, `schemas/`, or `crud/`. Source: Ousterhout.
- **Thin routes.** A route function reads the request, calls a plain function of a domain module, and turns its result or its error into a response. Domain modules do not import FastAPI. Source: Ousterhout.
- **An app factory with a lifespan.** A `create_app()` function builds the app. Its `lifespan` creates and closes the shared clients, such as the database engine and HTTP clients. No client is made at import time, and no code uses `@app.on_event`, which FastAPI deprecated. Source: FastAPI Lifespan Events.
- **Shared clients through Depends.** A route gets a shared client from a dependency function, as an `Annotated[<type>, Depends(<function>)]` parameter, so a test can swap it with `app.dependency_overrides`. Source: FastAPI Dependencies.
- **Settings read once.** One settings object reads the environment at startup and goes into `create_app()`. No other code reads `os.environ`, except the entry point of a command-line tool, which may read it once at its start. Source: FastAPI Settings and Environment Variables.
- **No blocking call in async def.** An `async def` function awaits all of its I/O. A route that calls blocking code, such as sync SQLAlchemy, a sync HTTP client, or a file read, is a plain `def`, so FastAPI runs it in its thread pool. Source: FastAPI Concurrency and async / await.
- **Fakes through the app factory.** A test passes fakes into `create_app()` or `app.dependency_overrides`, and drives the app with `TestClient`. It does not `patch()` a module path of the app. Source: FastAPI Testing; FastAPI Testing Dependencies with Overrides.

## Naming

- **No grab-bag modules.** No `utils.py`, `helpers.py`, `common.py`, or `misc.py`. Name a module after the concept it holds. Source: Ousterhout.
- **Underscore for module-internal names.** A function, class, or constant that only its own module uses starts with `_`. Source: PEP 8.
- **Plain pytest tests.** Test files are `test_<feature>.py`, and tests are plain functions with fixtures, not `unittest.TestCase` classes. Source: pytest docs.

## Libraries

- **uv for dependencies.** Add a dependency with `uv add` or `uv add --dev`, commit `uv.lock`, and install with `uv sync --frozen` in CI. No `pip install`, `requirements.txt`, or Poetry. Source: uv docs.
- **The Pydantic v2 API.** Use `model_dump`, `model_validate`, `field_validator`, and `ConfigDict`, not the v1 `dict()`, `parse_obj`, `@validator`, or `class Config`. Source: Pydantic Migration Guide.
- **SQLAlchemy 2.0 style.** When the project uses SQLAlchemy, query with `select()` and `Session.execute()` or `Session.scalars()`, and map with `Mapped[...]` and `mapped_column()`. Do not use the legacy `Session.query()`. Source: SQLAlchemy 2.0 Migration.
- **Schema changes through Alembic.** When the project has a relational database, each change to its schema is an Alembic migration. App code does not call `metadata.create_all()`. Source: Alembic Tutorial.
- **Ruff, a type checker, and pytest.** Lint and format with Ruff, type-check with ty or the type checker the project has, and test with pytest and pytest-cov. Do not add black, isort, or flake8: Ruff replaces them. Source: Ruff docs.
- **Logging, not print.** Each module logs through `logging.getLogger(__name__)`. App code does not call `print`. The entry point of a command-line tool may print the output that its user reads. Source: Python Logging HOWTO; Ruff T201.

## Error handling

- **Domain errors, mapped at the route.** A domain module raises its own exception class, never `HTTPException`. The route or an exception handler maps it to a status code. Source: FastAPI Handling Errors.
- **Validate at the boundary.** A request body is a Pydantic model with its constraints, such as `Field` limits. Code behind the route trusts the model and does not check it again. Source: FastAPI Request Body; Pydantic Fields.
- **One error body shape.** Every error response, including the 404, the 405, the 422 for an invalid request, and the 500 for an unhandled error, has the same JSON shape. When the shape is not FastAPI's `{"detail": ...}`, the app adds three handlers with `app.add_exception_handler`: for `RequestValidationError`, for Starlette's `HTTPException`, and for `Exception`. The `Exception` handler only builds the 500 response and does not log: Starlette raises the error again after the response, and the server logs it. A test of the 500 body uses `TestClient(app, raise_server_exceptions=False)`. Source: FastAPI Handling Errors; Starlette Exceptions.
- **Broad catches in three places only.** Catch `Exception` only in these places. Around a library that raises bare `Exception`, the handler raises a domain error from it, with `raise <DomainError>(...) from error`. At the top of a loop or process that must go on, such as a worker loop, the handler logs the error with `logger.exception`. The app-level `Exception` handler of **One error body shape.** builds the 500 response, and the server logs the error. A broad catch never ends with only a `# noqa: BLE001` comment. Source: Ruff BLE001; Python Logging HOWTO.

## Metrics

| Metric | Tool | Command | Threshold |
|---|---|---|---|
| `complexity` | radon | `uv run radon cc --json <files>` | shared |
| `crap` | pytest-cov and radon | `uv run pytest --cov=<package> --cov-branch --cov-report=json`, with the radon complexity of each function; a module that no test imports counts as 0% covered | shared |
| `duplication` | jscpd | `node_modules/.bin/jscpd --min-tokens 50 --format python --reporters json --absolute <paths>` | shared |
| `file length` | line count | the line count of the file | shared |

`crap` skips `tests/`. `duplication` skips `tests/` and the Alembic migration scripts in every `versions/` folder of an Alembic script directory: `**/migrations/versions/` and `**/alembic/versions/`.

radon and pytest-cov are uv dev dependencies. jscpd is a dev dependency at an exact version in `package.json`, installed with `npm ci`. `--cov=<package>`, or `source` in the coverage settings, makes a module that no test imports count as 0% covered; bare `--cov` leaves it out, so its functions look covered.

## Sources

- FastAPI Lifespan Events: [Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)
- FastAPI Dependencies: [Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/)
- FastAPI Settings and Environment Variables: [Settings and Environment Variables](https://fastapi.tiangolo.com/advanced/settings/)
- FastAPI Concurrency and async / await: [Concurrency and async / await](https://fastapi.tiangolo.com/async/)
- FastAPI Testing: [Testing](https://fastapi.tiangolo.com/tutorial/testing/)
- FastAPI Testing Dependencies with Overrides: [Testing Dependencies with Overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/)
- FastAPI Handling Errors: [Handling Errors](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- FastAPI Request Body: [Request Body](https://fastapi.tiangolo.com/tutorial/body/)
- Pydantic Migration Guide: [Migration Guide](https://pydantic.dev/docs/validation/latest/get-started/migration/)
- Pydantic Fields: [Fields](https://pydantic.dev/docs/validation/latest/concepts/fields/)
- SQLAlchemy 2.0 Migration: [SQLAlchemy 2.0 - Major Migration Guide](https://docs.sqlalchemy.org/en/20/changelog/migration_20.html)
- Alembic Tutorial: [Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
- uv docs: [Managing dependencies](https://docs.astral.sh/uv/concepts/projects/dependencies/)
- Ruff docs: [Ruff](https://docs.astral.sh/ruff/)
- Ruff BLE001: [blind-except (BLE001)](https://docs.astral.sh/ruff/rules/blind-except/)
- Ruff T201: [print (T201)](https://docs.astral.sh/ruff/rules/print/)
- Python Logging HOWTO: [Logging HOWTO](https://docs.python.org/3/howto/logging.html)
- Starlette Exceptions: [Exceptions](https://starlette.dev/exceptions/)
- PEP 8: [PEP 8 – Style Guide for Python Code](https://peps.python.org/pep-0008/)
- pytest docs: [pytest documentation](https://docs.pytest.org/en/stable/)
- radon docs: [radon documentation](https://radon.readthedocs.io/en/latest/)
- pytest-cov docs: [pytest-cov documentation](https://pytest-cov.readthedocs.io/en/latest/)
- jscpd: [jscpd](https://github.com/kucherenko/jscpd)
- Ousterhout: [A Philosophy of Software Design](https://web.stanford.edu/~ouster/cgi-bin/book.php)
