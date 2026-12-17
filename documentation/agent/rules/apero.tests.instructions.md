# APERO tests

- Use `apero.dev` for every unit test and response test. It provides the
  default parameters and loads `DRS_UCONFIG` without accessing an APERO
  profile.
- Keep unit tests deterministic and focused on one behavior. Do not require
  network access, databases, or large data assets; place such coverage in
  separate integration tests.
- Run the narrow package suite from the repository root:

  ```bash
  PYTHONPATH="apero-core" python -m pytest -q apero-core/tests
  PYTHONPATH="apero-core:apero-drs" python -m pytest -q apero-drs/tests
  PYTHONPATH="apero-ri" python -m pytest -q apero-ri/tests
  ```
