---
title: Hardware resource limits
description: How to run heavy workloads (ML, RAG, build, test suite, transcoding, render, big data) without exhausting the CPU, RAM or GPU of the user's machine, including with several agents on the same machine.
---

# Hardware resource limits
> The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.


> Guidance for agents: when launching any heavy workload, **respect the hardware limits of the machine where the plugin runs**. Do not saturate CPU, RAM or GPU to the point of freezing the desktop, I/O or the user's other tasks. When a workload may exceed these limits, **warn first** and, if in doubt, ask for confirmation (recommended option first).

This document is a cross-cutting reference: several agents point to it before running intensive work. Its goal is to give **generic, portable patterns**: you adjust the numbers to **your** hardware with the commands in the next section.

> The diagnostic commands use common Linux utilities (`nproc`, `free`, `nvidia-smi`).
> On other systems, adapt to the equivalent (`sysctl`/Activity Monitor on macOS;
> Task Manager/`Get-CimInstance` on Windows). The logic of the caps is the same on any platform.

---

## When to apply

These limits apply **always** whenever a command can aggressively consume CPU/RAM/GPU:

- Local ML training or inference (PyTorch, TensorFlow, JAX, Hugging Face Transformers).
- RAG, embedding generation, reranking.
- Parallel builds (`make -j`, `cmake --build -j`, `cargo build -j`, `ninja`, batch imports).
- Audio/video transcoding (`ffmpeg -threads`).
- Massive compression/decompression (`zstd -T`, `xz -T`, `tar` pipelines).
- Big data / batch processing (local Spark, pandas/polars on large datasets).
- Test suites, browser tests, containers and type checking of large projects, especially
  with several agents on the same machine (§11).
- **Any command with a `-j N`, `--threads N`, `--jobs N` flag or equivalent.**

---

## 1. Find out your hardware limits

Before setting caps, measure the machine. Run:

```bash
# CPU cores (logical)
nproc

# Total and free memory, in human-readable format
free -h

# NVIDIA GPU: model, total VRAM and VRAM in use
nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv

# Configured swap (size and current use)
swapon --show
```

> **Equivalents per OS.** The commands above are Linux. On other platforms:
>
> | Measure | Linux | macOS | Windows (PowerShell) |
> |---|---|---|---|
> | Logical cores | `nproc` | `sysctl -n hw.logicalcpu` | `$env:NUMBER_OF_PROCESSORS` |
> | Memory | `free -h` | `vm_stat` (4 KB pages) and `sysctl -n hw.memsize` (total) | `Get-CimInstance Win32_OperatingSystem \| Select FreePhysicalMemory,TotalVisibleMemorySize` |
> | Swap | `swapon --show` | `sysctl vm.swapusage` | `Get-CimInstance Win32_PageFileUsage` |
> | NVIDIA GPU | `nvidia-smi ...` | `nvidia-smi` if there is a driver; otherwise the integrated GPU (Activity Monitor) | `nvidia-smi ...` (on the driver's `PATH`) |
>
> The logic of the caps (§2) is the same on every platform; only the command that reads the number changes.

Note three numbers:

- **Total cores** (output of `nproc`).
- **Total RAM** and **typically free RAM** with the desktop and apps open (from `free -h`).
- **Total VRAM** and **VRAM already in use** by other GPU processes (from `nvidia-smi`).

> No NVIDIA GPU (CPU-only, integrated GPU, or AMD/Intel)? `nvidia-smi` will not exist: ignore
> the GPU sections and force execution on CPU (see §4).

---

## 2. Set your caps (portable formulas)

Use these rules of thumb so you do not monopolize the machine. The values are **derived from your
hardware**, not fixed.

### CPU: leave headroom for the desktop and I/O

- **Workload threads = ~80% of the cores**, leaving at least **2-3 free cores**.
- Formula: `cores * 0.8`, with a floor of "total - 2".

```bash
# Recommended threads for parallel workloads (80% of the cores)
THREADS=$(( $(nproc) * 8 / 10 ))
echo "Use at most $THREADS threads"
```

| Total cores (`nproc`) | Suggested threads (~80%) | Free cores |
|---|---|---|
| 4  | 3  | 1 |
| 8  | 6  | 2 |
| 12 | 9  | 3 |
| 16 | 13 | 3 |
| 32 | 25 | 7 |

### RAM: never run close to the total

- **Keep a free buffer** (suggestion: ~30% of total RAM, or at least a few GB) for the desktop,
  browser and I/O cache.
- **Soft cap for the workload = total RAM - buffer.** Example: on a 32 GB machine with a ~10 GB
  buffer, the workload's ceiling is ~20 GB.
- **Do not count on swap** to fit the workload (see §3).

### GPU / VRAM: count only what is left

- **Usable VRAM = total VRAM - VRAM already in use** by other processes (model servers,
  graphics compositor, etc.).
- Size the *batch size*, *context* and model precision to fit the usable VRAM, not the total. On
  small GPUs (e.g. 4-6 GB), prefer **one GPU load at a time** (see §5) and reduce the *batch*
  before assuming it will fit.

---

## 3. Swap is not a workload resource

Swap is often already partly in use and is orders of magnitude slower than RAM. **Do not size a
workload to "fit in swap"**: if the job only works by counting on swap, it will freeze the whole
machine (thrashing). Treat swap as the OS safety net, not as extra available memory.

---

## 4. Mandatory patterns: limit threads (env vars)

Numerical libraries (BLAS, OpenMP, MKL, NumExpr) ignore your cap and try to use **all** cores by
default. Export these variables to contain parallelism to your `THREADS`:

```bash
# Calculate once from your cores (§2)
THREADS=$(( $(nproc) * 8 / 10 ))

export OMP_NUM_THREADS="$THREADS"       # OpenMP (PyTorch, NumPy, SciPy, ...)
export MKL_NUM_THREADS="$THREADS"       # Intel MKL
export OPENBLAS_NUM_THREADS="$THREADS"  # OpenBLAS
export NUMEXPR_NUM_THREADS="$THREADS"   # NumExpr (pandas eval)
export TOKENIZERS_PARALLELISM=false     # HF tokenizers: avoids a thread fork bomb
```

> Replace `"$THREADS"` with a fixed number only if you want to pin the value; the dynamic
> calculation keeps the pattern portable across machines.

---

## 5. Mandatory patterns: GPU / PyTorch

```bash
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True  # reduces VRAM fragmentation
export CUDA_VISIBLE_DEVICES=0                             # pins the GPU in use (adjust the index)
```

- **Fallback for CPU:** when loading a model on the GPU, handle `CUDA out of memory` (OOM) with
  automatic fallback to CPU instead of letting the process die. To force CPU:
  `export CUDA_VISIBLE_DEVICES=""`.
- **One GPU load at a time** on small GPUs: serialize with a lock (see §6). Two heavy processes
  competing for the same VRAM cause OOM even if each would fit on its own.
- **Do not use a strict `ulimit -v`** to contain memory: an aggressive virtual memory ceiling
  blocks the `mmap` of large models (which map files without allocating everything) and breaks
  loading. To limit physical memory, prefer *cgroups* (`systemd-run --user -p
  MemoryMax=...`) to a low `ulimit -v`.
  > **Per OS:** `systemd-run` is Linux (systemd). On macOS there is no systemd or cgroups: limit through the
  > app's configuration (batch/context) or run in a container with `--memory`. On Windows, use a
  > Job Object (process memory limit) or a container with `--memory`; WSL2 accepts a global RAM ceiling via `.wslconfig` (`memory=`).

---

## 6. Priority and serialization

So that a heavy workload does not compete on equal footing with the desktop, and to avoid contention
over GPU/RAM:

```bash
# Runs at lower priority (yields CPU to the rest of the system)
nice -n 5 <heavy command>

# Guarantees ONE instance at a time when the workload saturates GPU or RAM.
# The lock is released when the command exits.
flock -x /tmp/<workload>.lock <heavy command>
```

- **`nice -n 5`** (or higher) on any CPU-intensive command. Work launched by an agent uses the lowest
  priority, `nice -n 19` (§11).
- **`flock`** when the workload saturates a shared resource (VRAM, RAM): it guarantees **one run at
  a time** and prevents two calls from colliding. With several agents on the same machine, every
  heavy job also goes through the machine-wide heavy-job queue, outside the resource lock (§11).

> **Equivalents per OS.** `nice` and `flock` are Unix (Linux/macOS). On macOS, `nice` exists;
> `flock` is not included by default (install it via `brew install flock`, or serialize with your own
> lockfile). On Windows: priority with `Start-Process -Priority BelowNormal` (PowerShell), and
> mutual exclusion with a named mutex or a lockfile; via WSL, `nice` and `flock` work normally.

---

## 7. Recipe: a "safe" wrapper for recurring workloads

For tasks you repeat (RAG, transcoding, builds), instead of remembering the env vars every time,
create a single wrapper on your `PATH` that combines **env vars + `nice` + `flock`**:

```bash
#!/usr/bin/env bash
# Example: a "safe" wrapper for a hypothetical tool `minha-tool`.
# Save it in a directory on your PATH, make it executable (chmod +x) and call the wrapper
# in place of the raw command.
set -euo pipefail

THREADS=$(( $(nproc) * 8 / 10 ))
export OMP_NUM_THREADS="$THREADS"
export MKL_NUM_THREADS="$THREADS"
export OPENBLAS_NUM_THREADS="$THREADS"
export NUMEXPR_NUM_THREADS="$THREADS"
export TOKENIZERS_PARALLELISM=false
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

exec flock -x /tmp/minha-tool.lock nice -n 5 minha-tool "$@"
```

> One-off commands: export the env vars inline on the same line, or reuse a wrapper that
> already exists. Recurring commands: standardize them in the wrapper.

> **Per OS.** The wrapper above is Bash (Linux/macOS; replace `nproc` with `sysctl -n hw.logicalcpu`
> on macOS, where `flock` requires `brew install flock`). On native Windows, write the equivalent
> in PowerShell: the same env vars with `$env:OMP_NUM_THREADS = ...`, priority via
> `Start-Process -Priority BelowNormal` and mutual exclusion via mutex/lockfile. Via WSL, the Bash wrapper
> runs without change.

---

## 8. Applied example: RAG / embeddings on a small GPU

A common scenario where the caps matter: a RAG pipeline with embedding and reranking models running
locally on a GPU with **modest VRAM** (4-6 GB), shared with a model server.

- **Serialize the queries:** process **one at a time** with `flock`. Launching several in parallel
  saturates the VRAM and makes the queries fail (they return warnings with no valid result).
- **Reduce the reranker *batch*:** lower the `top_n` of the retrieval stage (e.g. from ~100 to ~25
  candidates) so the reranking batch fits in the usable VRAM.
- **Reranker device = GPU with automatic CPU fallback** when OOM is detected.
- **Standardize via wrapper** (§7): call the "safe" command instead of the raw binary.

The lesson is general: on a small GPU, **less parallelism + a smaller *batch* + serialization** beats
"running everything at once".

---

## 9. Typical failures these limits prevent

Real incident patterns these caps prevent (use them as warning signs):

- **VRAM OOM:** launching several GPU loads in parallel (e.g.: RAG queries 2 at a time or 3 at a
  time) saturates the VRAM and brings down the batch: the processes return only warnings, with no
  valid output. *Mitigation:* serialize with `flock` (§6).
- **`mmap` failure:** an overly strict `ulimit -v` blocks the `mmap` of a multi-GB model and
  prevents it from loading. *Mitigation:* do not use a low `ulimit -v`; prefer cgroups (§5).
- **Slow system / thrashing:** RAM near 100% and heavily used swap make all other apps slow during
  a heavy batch. *Mitigation:* respect the RAM buffer and do not count on swap (§2, §3).

---

## 10. Procedure before launching a heavy job

If the user's rules define locks for heavy jobs or GPU use, they take precedence over the steps below.

1. **Measure** the hardware (§1) if you do not yet know the machine's numbers.
2. **Export** the thread env vars (§4) and, if there is a GPU, the GPU ones (§5).
3. **Wrap** the command in `nice` and, if it saturates GPU/RAM, in `flock` (§6); or use a "safe"
   wrapper (§7).
4. **With several agents on the same machine, follow §11:** the machine-wide heavy-job queue (or,
   without it, a time cap on each job), reserved cores, a memory and process ceiling per job, and
   the lowest priority; releases come first.
5. **Without locks defined by the user, warn before parallelizing** heavy loads or any batch that
   may exceed the limits.
6. **Ask for authorization before using the GPU.** If in doubt, ask for confirmation, presenting the
   recommended option first. The decision to launch a risky load belongs to the user.

---

## 11. Machine shared by several agents

With several agents or sessions on the same machine, the limit on each command is not enough. Two
heavy jobs together compete for CPU and memory, take longer than one after the other, and can still
fail for lack of memory. The practices below apply to builds, test suites, browser tests, containers
and type checks of large projects. The values are examples: adjust them to your hardware (§1). If
the user's rules define other locks or limits, they take precedence.

- **One heavy job at a time, through a single machine-wide queue.** All agents and sessions send
  heavy work through the same queue. A queue or lock per project is not enough, because the
  contention is over the machine. Use the `pesado` queue where it exists, and the fallback where it
  does not; both are described after this list.
- **Cores reserved for the system.** Heavy work stays off some cores, so the system and the
  assistant keep responding while it runs. With `taskset -c 2-$(( $(nproc) - 1 ))`, cores 0 and 1
  stay free.
- **Memory and process ceiling per job.** Each heavy job runs in a scope with its own ceiling, and a
  runaway test is contained without bringing down the rest:
  `systemd-run --user --scope -p MemoryMax=6G -p TasksMax=400`. The ceiling is adjustable per
  project: the link step of a large C++ project may need more memory than the default.
- **Low priority for agents.** Agent work runs at the lowest priority
  (`nice -n 19`).
- **Releases come first.** The queue serves jobs in order of arrival, and a release placed in it
  would wait behind every job that arrived earlier. So the release runs outside the queue, at normal
  priority; agents keep to one heavy job at a time, at the lowest priority.
- **Waiting without a loop.** Waiting means blocking: the queue command itself blocks until the job
  ends, a process that is already running is awaited by its exact pid
  (`tail --pid=<pid> -f /dev/null`), and a tool is awaited through its end-of-run notice. A waiting
  loop (a short repeated `sleep`, `read -t`, polling at a short interval) burns cores and processes
  without making progress.
- **Tests without a window run on the host, under these limits. Tests that open a window stay isolated**
  (container, virtual display or nested compositor), so they do not touch the screen, the keyboard or the
  focus of whoever is using the machine. A Qt widget test with `QT_QPA_PLATFORM=offscreen` does not open a window
  and runs on the host; only what really needs a window is isolated.
- **Native build with several worktrees.** A shared compilation cache (`ccache` in a single folder,
  shared by all worktrees, for example `CCACHE_DIR=/var/tmp/ccache`)
  avoids recompiling in each worktree what another one has already compiled. The build stays outside the
  code tree (`cmake -B <build folder>`), and a fast linker (`mold`) is used wherever the project accepts it.

**The heavy-job queue (`pesado`).** `pesado` is a FIFO queue for heavy jobs, with a time cap. It
comes from the user's own configuration, not from this plugin; check for it with
`test -x "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bin/pesado"`. Where it exists, every heavy job goes
through it (example values):

```bash
"${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bin/pesado" --teto 15 -- <heavy command>
```

- Jobs run one at a time, in order of arrival, for every project and session on the machine. The
  command blocks, without using CPU, until the job's turn comes and the job ends.
- `--teto` is the time cap, in minutes (default 15). Past it, the queue stops the job, prints a
  notice and returns 124, the same code as `timeout`. Split a long suite into parts that fit under
  the cap.
- `--mem` is the job's memory ceiling (default `6G`); raise it in the project when a large link
  needs more.
- The queue already applies the limits in the list above: cores 0 and 1 free, the lowest priority
  and a scope with a memory and process ceiling. Do not add them again around or inside the
  command.
- `--fila`, in place of `-- <heavy command>`, shows the queue: ticket, pid, wait and command.
- Do not use a `flock` of your own in place of the queue: a job outside `pesado` takes no turn in
  it.

**Without the queue.** Where `pesado` does not exist, nothing on the machine puts the heavy jobs of
different agents and sessions in a queue, and a lock file picked by one agent does not hold back the
agents that do not use it. What is left is to cap each job you start, and to promise no more than
that (example values):

```bash
# Lowest priority and a time cap
timeout 15m nice -n 19 <heavy command>

# On Linux with systemd, also the memory and process ceiling and the reserved cores
timeout 15m systemd-run --user --scope -p MemoryMax=6G -p TasksMax=400 \
  nice -n 19 taskset -c 2-$(( $(nproc) - 1 )) \
  <heavy command>
```

- `nice -n 19` yields the CPU to the rest of the machine, and `timeout` stops a stuck job (exit
  code 124). Neither one keeps another agent's job from running at the same time: they cap each job,
  they do not serialize the jobs.
- Run your own heavy jobs one after the other, never in parallel, and, when orchestrating, give heavy
  work to one agent at a time. If other sessions may also run heavy work, tell the user that nothing
  on the machine serializes it.

> **Per OS.** `systemd-run` and `taskset` are Linux with systemd, and `timeout` and `tail --pid` come
> from GNU coreutils (on macOS, `brew install coreutils` installs them as `gtimeout` and `gtail`).
> In a container, the equivalents are `--cpuset-cpus`, `--memory` and `--pids-limit` (for example
> `docker run --cpuset-cpus=2-7 --memory=6g --pids-limit=400 ...`). On macOS and Windows, use
> the container or the equivalents in §5 and §6.

Pitfalls these practices prevent:

- **Stop a process by its number (pid) or its group, never by text pattern.**
  `pkill -f <pattern>` also matches the text of the command that invoked it and can bring down the
  terminal itself. Save the pid when starting (`$!`) and use `kill <pid>`, or `kill -- -<pgid>`
  for the group.
- **Queue and locks always in the same order.** When a job also needs a resource lock (a port, the
  GPU), the heavy-job queue goes on the outside and the resource lock on the inside. With the order
  swapped between two agents, each holds what the other is waiting for, and both stop.
- **Port free before a browser test.** Before starting the test server, check that the port is free
  (`ss -ltnH 'sport = :<port>'` prints nothing). A server left over from another run makes the test
  check the wrong version and give a false red. When you stop the test, also stop its server.

---

## Quick checklist

- [ ] Caps derived from the real hardware (`nproc`, `free -h`, `nvidia-smi`), not guessed.
- [ ] `OMP/MKL/OPENBLAS/NUMEXPR_NUM_THREADS` exported; `TOKENIZERS_PARALLELISM=false`.
- [ ] At least 2-3 cores and a RAM buffer left free.
- [ ] Workload does not depend on swap to fit.
- [ ] GPU env exported; CPU fallback on OOM; **no** strict `ulimit -v`.
- [ ] `nice` on heavy commands; `flock` when it saturates GPU/RAM (1 instance at a time).
- [ ] User warned before a risky batch; authorization requested before any GPU process.
- [ ] Several agents on the machine: heavy jobs through the `pesado` queue, which applies the reserved cores, the memory and process ceiling and `nice -n 19`; without it, `timeout` and `nice -n 19` on each job, which cap each job but serialize nothing across agents (§11).
- [ ] Waiting blocked on the queue, on the exact pid (`tail --pid`) or on the end-of-run notice, never in a loop; process stopped by pid, never with `pkill -f`.
