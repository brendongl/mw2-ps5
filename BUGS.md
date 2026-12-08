## 2026-12-08: Heavy four-player rendering below target
- **Symptom:** Four-player Derail misses the60fps MVP target; a16-map run also skipped520,765 draws after arena overflow.
- **Cause:** CPU-side draw preparation dominates; GPU averages about3ms. Fixed512MiB arena exhaustion is confirmed separately. Intrusive diagnostic copy analysis contributed to slowdown.
- **Fix:** Expensive diagnostic analysis is opt-in; test release renderer with bounded automation. Test1536MiB arena without lowering rendering quality. Byte-verified index reuse and sparse constant copies remain opt-in experiments.
- **Verified:** Partial. Matched clean tests: baseline46.1fps, reduceddiagnostics55.9, releaserenderer56.6. Directrecording51.9 andindexcache56.0 didnotimprove; bothdisabled. Largerarena all-map test and sparseconstants A/B pending. Eight host suites andstrict host/native builds pass, notconsole performance proof.

## 2026-12-08: Intrusive native sampling hangs shutdown
- **Symptom:** profile1 reached180s deadline and stopped ring consumer but remainedalive30s later; ownprocessrequiredhelperclose.
- **Cause:** Suspected signal interaction with native synchronization; not isolated. Readable10632thread samples are diagnostic snapshots, not CPUtime or unwoundbacktraces.
- **Fix:** Sampling remains explicitly opt-in and OFF for acceptance/release. New sample files use0644 topermitownedhelperreadback.
- **Verified:** Partial containment: subsequent nonsampling run on sameSELF exitsnormally after300s. Sampling shutdown itself remains failed; do notuseitforacceptance.

## 2026-12-08: Intrusive diagnostics in native frame benchmarks
- **Symptom:** Three-player Derail diagnostic run averages48.9fps, while many gameplay seconds reach60.
- **Cause:** Confirmed diagnostic build hashes vertex bytes and allocates/sorts overlap spans per copy; contribution to observed slowdown is suspected, not yet measured.
- **Fix:** Keep cheap copy counters; require MW2_ARENA_COPY_ANALYSIS=1 for repeat/overlap analysis. Report disabled analysis explicitly. Release rendering unchanged.
- **Verified:** Partial: same300s Derail inputs improved46.1→55.9fps; p95 35.3→27.9ms, noarenaoverflow in either. Hostchecks/nativeartifactaudit pass. Stillbelow60target; release-renderer measurement next. Arena overflow in the16-map sweep is a separate unresolved failure.

## 2026-12-08: Native startup depended on chdir
- **Symptom:** Native PPSA93342 exited1 before creating its game log.
- **Cause:** Confirmed on FW12.20: `chdir("/data/mw2-ps5")` returns-1, errno1/EPERM. Native ABI probe used absolute paths and did not exercise this operation.
- **Fix:** Explicit absolute paths for persistent directories, profile/save root, settings and pipeline cache; startup log before Rust initialization.
- **Verified:** The corrected SELF e0bf852ca968 reaches the guest entry, creates its profile and initializes Vulkan and AudioOut. Strict host build passes. Gameplay acceptance remains separate.

## 2026-12-08: SDL native display backend was not selected
- **Symptom:** SDL reported `No available video device`, and the game continued headless.
- **Cause:** Compiled offscreen backend requires an SDL driver hint. libc setenv alone did not make that hint visible in this native runtime; SDL3 reads its own environment snapshot.
- **Fix:** Explicit SDL_SetHint for native video/audio drivers before runtime threads start.
- **Verified:** SELF ff2c26406526 opens VideoOut1920x1080 at59.94Hz and a1920x1080 Vulkan swapchain. Presenter starts. Picture remains black: separate unresolved runtime/presentation investigation, not proof of playable graphics.

## 2026-12-08: Local UDP blocked native guest startup
- **Symptom:** Black screen after11startup frames, empty GPU queue; interrupting recvfrom resumed loading then reported WSAEINTR.
- **Cause:** Native FreeBSD-style FIONBIO and F_SETFL fail EACCES. Upstream discarded nonblocking setup errors, leaving a blocking socket even in offline mode.
- **Fix:** Native SO_NBIO socket option, shared with the ABI probe; propagate setup errors in bind/lazy creation/connect/ioctl. Desktop retains its standard-library implementation.
- **Verified:** Bounded native probe e5ac5520d55f confirms empty receive returns WouldBlock, real loopback data arrives and SO_NBIO works with standard receive. Updated game4a3bfefcb9b8 renders the native1920x1080 multiplayer menu. Shared-code probe4c6e028d4a75 passes empty receive, real packet/source and blocking-mode restoration. Its earlier immediate receive assertion raced asynchronous UDP delivery; bounded polling corrected the test. Gameplay remains unverified.

## 2026-12-08: Offscreen SDL focus discarded controller state
- **Symptom:** Native pad open/read/connected succeeded, but menu button presses had no effect.
- **Cause:** SDL suppresses joystick events when a window exists without keyboard focus. The native offscreen window never receives desktop focus. Original host test had no window, hiding this condition.
- **Fix:** Set SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS in native pad initialization; console focus remains owned by ScePad.
- **Verified:** New real-SDL offscreen-window regression failed8 button/reconnect checks before the fix, passes all after. All four host suites pass. Native0bf42993fd8f built/audited; hardware input verification pending.
