# Native build (C/C++, CMake, Qt)

> Moved from the `SKILL.md` of `proj_jogo`. Read it before the first build of a game or engine that compiles native code.
> Section numbers refer to `SKILL.md`.

### Native build (C/C++, CMake, Qt)

Applies where the game or engine compiles native code; the values are configurable examples.

- **Shared compilation cache:** `ccache` in a single folder, shared by all worktrees (`CCACHE_DIR=/var/tmp/ccache`), and the build outside the code tree (`cmake -B <build folder>`).
- **Selective ctest:** only the targets that depend on the changed files, through the CMake graph. Everything runs when `CMakeLists.txt`, the toolchain or the preset changes.
- **Qt widget test with `QT_QPA_PLATFORM=offscreen` runs on the host**; only what needs a real window is isolated.
- **Memory ceiling adjustable per project:** linking a large C++ project may need more than the default ceiling.
- **Fast linker** (`mold`) where the project accepts it.
- **Precompiled header** (`target_precompile_headers`) only for stable headers that rarely change.
- **`-ftime-trace`** (Clang) once before optimizing build time, to measure where it goes.
