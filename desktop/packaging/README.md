# Windows packaging

Build the frontend with `npm ci` and `npm run build`, then run `cargo build --release --locked` inside `src-tauri` on a configured Windows build host.

The offline payload requires the official Python 3.13.12 embedded AMD64 ZIP and two pinned wheels. Obtain the wheels in `vendor/` using pip download with binary-only, no-dependency options for Windows AMD64, Python 3.13. The required filenames and SHA-256 hashes are in `stage.py`. The packaging script verifies each hash before extraction. See `stage.py` for its release-directory and Python ZIP arguments and `setup.nsi` for installer configuration. Stage into a fresh directory.

The repository excludes downloaded wheels, executables and generated payloads. Review the build and installer scripts before running them.
