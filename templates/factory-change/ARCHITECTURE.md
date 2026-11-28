# Factory change

This path changes the factory that lives in this repository.

- The runtime is the Python standard library.
- Code goes under `src/factory/`.
- Tests go under `tests/`.
- Each run has one evidence log, and only the controller writes it.
- The factory does not take a target outside this repository.
- The coding agent does not write evidence, open a pull request, or move the release pointer.
- Spec approval and review approval are files a human writes through the factory commands.
