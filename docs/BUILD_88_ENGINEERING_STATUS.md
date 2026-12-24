# Build 88 engineering status

Build 88 is a narrow correction to the fifth accepted engineering priority: reproducible Windows builds.

- Dependency-lock generator now pairs pip 25.3 with pip-tools 7.5.2, the upstream release that declares pip 25.3 compatibility.
- The selected Python interpreter is used only to create a disposable resolver virtual environment; the established sibling `D:\askozero_ai_hub\training_env` is not modified.
- The generator verifies exact resolver versions before compiling all runtime/build/test requirement inputs and atomically publishes only a validated SHA-256 lock.
- Existing Test → Release gates remain in place. No fabricated lock file is added to the source archive.

The other four engineering priorities (resource monitoring, model memory planning, LoRA lifecycle and process reliability) are carried forward unchanged from Build 87.

## Windows acceptance

1. Extract the full Build 88 source archive into `D:\askozero_ai_hub\ASKOZERO VOL 2`.
2. Run `BUILD_TEST.bat`; confirm the generator logs `pip 25.3 / pip-tools 7.5.2` and creates `requirements.lock`.
3. Confirm all Test checks and the development app succeed.
4. Run `BUILD_RELEASE.bat` only after Test passes.
5. Confirm the application launches and user data/model folders remain intact.
