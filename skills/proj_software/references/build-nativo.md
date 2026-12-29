# Native build (C/C++, CMake, Qt)

> Moved from the `SKILL.md` of `proj_software`. Read it before the first build of a project that compiles native code.
> Section numbers refer to `SKILL.md`.

### Native build (C/C++, CMake, Qt)

Applies where the project compiles native code; the values are configurable examples.

- **Common compilation cache:** `ccache` in a single folder, shared by all worktrees (`CCACHE_DIR=/var/tmp/ccache`), and build outside the code tree (`cmake -B <pasta de build>`).
- **Selective ctest:** only the targets that depend on the changed files, through the CMake graph. Everything runs when `CMakeLists.txt`, toolchain or preset changes.
- **Qt widget test with `QT_QPA_PLATFORM=offscreen` runs on the host**; only what needs a real window is isolated.
- **Memory ceiling adjustable per project:** linking a large C++ program may need more than the default ceiling.
- **Fast linker** (`mold`) where the project accepts it.
- **Precompiled header** (`target_precompile_headers`) only for stable headers, which almost never change.
- **`-ftime-trace`** (Clang) once before optimizing build time, to measure where it goes.
