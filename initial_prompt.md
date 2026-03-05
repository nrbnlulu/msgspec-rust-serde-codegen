your goal is to implement the spec in the [@README.md](file:///home/dev/Desktop/oss/msgspec-rust-serde-codegen/README.md).

each testcase is essentially a folder with a python file and a rust crate that will use the [@testcase-server](file:///home/dev/Desktop/oss/msgspec-rust-serde-codegen/tests/testcase-server)  (that should expose an api for creating a minimal axum app with a single endpoint that accepts the testcase type that is tested and returns the same thing accepted back to whoever called it)
now the python testcase would have its msgpsec structs passed to [@geenerate](file:///home/dev/Desktop/oss/msgspec-rust-serde-codegen/src/msgspec_serde_codegen/__init__.py?symbol=geenerate#L6:7) with the correct path, and the crate that is in the testcase would use the generated crate (as a dependency) to create an executable of that axum app I told you.
then the testcase would run the axum app binarry, will wait until `/health` works, then it will send the desired data to `/test-case`

make sure that you have an helper to start the [@testcase-server](file:///home/dev/Desktop/oss/msgspec-rust-serde-codegen/tests/testcase-server) with an available port and wait until its ready (health).

use httpx (async) for testing in python side.

required test cases:
- builtins
- enums
- inheritance
- vectors (builtins, enums, inheritance)