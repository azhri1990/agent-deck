# Sandbox + Container Tooling Sweep — Termux/Android arm64 (2026-12-20)

Scope: NET-NEW only. Already installed (excluded as candidates): proot 5.1.107.105,
proot-distro 5.11.0 (debian rootfs), unshare, chroot, termux-chroot, util-linux
(prlimit/timeout/nice/ionice/taskset/setpriv/nsenter all present on PATH).
Nothing was installed during this sweep; probes used existing binaries only.

## Device constraints — measured on this phone (evidence for every REJECT below)

- Kernel: `Linux 6.1.157-android14-11-... aarch64 Android`; app UID 10948, `CapEff=0`,
  `Seccomp: 2`, `Seccomp_filters: 1` (Android zygote filter).
- `unshare --user --map-root-user true` -> `Invalid argument` (CLONE_NEWUSER blocked).
- `unshare --mount|--net|--pid --fork true` -> `Operation not permitted`.
- Landlock probe (syscall 444, `landlock_create_ruleset(NULL,0,0)` via existing python):
  `res=-1 errno=38 ENOSYS` -> LANDLOCK NOT IMPLEMENTED in this Android kernel.
- `/dev/kvm` does not exist -> no KVM/hypervisor acceleration for app UID.
- `/sys/fs/cgroup` exists but list/stat -> `Permission denied`, not writable ->
  no cgroup CPU/mem limits, no nsjail/isolate/runc cgroup v2 control.
- Consequence: anything needing user/mount/net/pid namespaces, Landlock, cgroups,
  overlay mounts, or /dev/kvm **cannot work in stock Termux**, even inside a
  proot-distro glibc rootfs (the kernel/seccomp block is below proot). Such tools
  only work on rooted devices, desktop Linux, or inside a VM (QEMU-TCG / GVX).

## Sources swept

GitHub search API (repos + topics sandbox/container/nsjail/rootless-containers;
unauth rate limit hit mid-sweep, retried spaced 6-7s), GitLab API v4 project search,
F-Droid (search endpoint 404; used package pages + `/api/v1/packages/<id>`),
Termux apt (`apt-cache search/policy/show`: main, root, tur, glibc repos),
crates.io API, PyPI JSON API, npm registry search, Hacker News Algolia API,
Bluesky `app.bsky.feed.searchPosts`, Reddit via Arctic Shift
(`api.arctic-shift.photon-reddit.com` — DNS resolution failed for every query
on this device; recorded as attempted/unavailable, no Reddit evidence used).

## Registry

Verdict key: ADD = installable + useful now | TEST = plausible, needs on-device trial |
REJECT = kernel-/privilege-blocked on stock Android | SKIP = not isolation / overlaps existing.

| Name | Source | Version (2026-12-20) | Termux installability | What it improves | Overlap | Verdict |
|---|---|---|---|---|---|---|
| udocker | https://github.com/indigo-dc/udocker (apt main) | 1.3.17-5 (PyPI 1.3.17) | BIONIC (apt main, deps proot+python+resolv-conf present) | Run OCI/Docker image tarballs with proot exec, no daemon, no ns, no root; pull layers via curl | proot-distro (image-centric vs distro-centric) | ADD |
| qemu-user-x86-64 | https://packages.termux.org / apt main | 1:11.1.4 | BIONIC (apt main, aarch64) | Run x86_64 Linux binaries on arm64 phone; pair with `qemu-x86_64 -L <sysroot>` inside proot | none (in-tree qemu-system is separate) | ADD |
| qemu-user-aarch64 | apt main | 1:11.1.4 | BIONIC (apt main) | Run aarch64 glibc binaries (e.g. from debian rootfs) natively-speed without proot ptrace per-syscall | qemu-user-x86-64 | ADD |
| cpulimit | apt main | 0.2-2 | BIONIC (apt main) | Hard CPU cap for runaway/untrusted code (SIGSTOP throttle); complements present prlimit/timeout/nice | prlimit (present) | ADD |
| GVX / rungvx (gVisor-derived systrap) | https://github.com/gfire-sigs/gvx (HN 2026-12-05 "Unprivileged Linux Containers via gVisor (macOS, Windows, Android)") | v0.41.10052026121400 (2026-12-17), android-arm64 tar 26.6MB + gvx-android.aar | ANDROID-BIONIC-GO (GOOS=android arm64, CGO_ENABLED=0 PIE `.so`; linux-arm64 build is glibc and will NOT load on bionic) | **Only candidate found with a real Android syscall sandbox**: guest ELF/OCI in-process via gVisor systrap, no VM/daemon/root; upstream docs explicitly handle untrusted_app limits (no /dev/kvm, no /etc/resolv.conf, W^X, mseal/statx traps, 32-child ceiling, skips Landlock on android) | gVisor upstream (below); proot | TEST (priority 1) |
| rish-shizuku + Shizuku app | https://github.com/RikkaApps/Shizuku (apt TUR: tur.kcubeterm.com) | Shizuku v13.6.0 (2025-05-25); rish-shizuku 13.6.0 | BIONIC (apt TUR) + APK side-load (NOT on F-Droid: package page 404) | Escapes Termux app domain to Android `shell` UID via adb/Shizuku; only path that might unlock namespaces/bwrap or pm/appops helpers without root | wireless adb (already used) | TEST |
| termux-containers | https://github.com/BHznJNs/termux-containers | git HEAD pushed 2026-10-31, 66 stars, no pinned release seen | BIONIC (python 3.10+ script over proot-distro, `bash install.sh`) | Declarative YAML services (apply/start/stop/status) for OCI images on proot-distro, no daemon; directory/file binds | proot-distro (adds service mgmt) | TEST |
| Gondolin + qemu-system-aarch64-headless | https://github.com/earendil-works/gondolin / npm @earendil-works/gondolin; apt main qemu-system | Gondolin 0.15.0 (npm); qemu-system-aarch64-headless 1:11.1.4 | npm (Node) + BIONIC apt, but QEMU backend on Android = TCG only | True micro-VM isolation for agent code, programmable HTTP egress/secret injection, snapshot/resume guest ~200MB | qemu-user (VM vs user-mode); microsandbox | TEST (heavy/slow: no /dev/kvm, TCG boot minutes) |
| bubblewrap (bwrap) | https://github.com/containers/bubblewrap | apt termux-root 0.13.1; upstream pushed 2026-11-25 | ROOT-REPO apt (rooted-device repo); BIONIC compile trivial but runtime needs CLONE_NEWUSER | Gold-standard unprivileged sandbox on desktop (HN 2026-01-15: agents vs .env) | firejail/nsjail; GVX host lockdown | TEST* only via rish/Shizuku shell UID; REJECT in stock Termux (EINVAL probe above) |
| isolated-vm / secure-exec (npm) | https://www.npmjs.com/package/isolated-vm | isolated-vm 7.0.3; secure-exec 0.2.22 | npm native build on Termux Node (unverified) | In-process V8 isolate for untrusted JS/TS only (no FS/syscall escape by design) | Gondolin/QEMU for non-JS | TEST (JS niche only) |
| nsjail | https://github.com/google/nsjail (4242 stars, pushed 2026-12-09); GitLab AOSP fork glab-forks/android/platform/external/nsjail | upstream HEAD | GLIBC-ONLY realistic; needs mount/user/net/pid ns + cgroups + seccomp | Standard CTF/agent code jail on desktop | bwrap/firejail/minijail | REJECT (all ns probes fail; cgroup EPERM) |
| firejail | https://github.com/netblue30/firejail (7784 stars, pushed 2026-12-15); GitLab Firejail/firejail_ci mirror | upstream HEAD; **no Termux apt package** | Source build possible in proot-debian glibc rootfs, still kernel-blocked | Profile-based desktop sandbox (namespaces+seccomp+SUID helper) | bwrap/nsjail | REJECT |
| bubblejail | https://github.com/igo95862/bubblejail; PyPI bubblejail 0.2 is a placeholder ("use AUR") | 0.2 placeholder | DESKTOP (bwrap + XDG portals) | Friendly bwrap profiles for desktop apps | bwrap | REJECT |
| minijail | https://github.com/google/minijail (403 stars, pushed 2026-12-17) | upstream HEAD | AOSP platform component (external/minijail in Android source) | ChromeOS/Android-platform containment (init/vendor domains) | nsjail | REJECT (needs platform/root domains, not app-usable) |
| gVisor (runsc) upstream | https://github.com/google/gvisor | weekly releases | Linux ptrace/systrap/KVM; KVM absent here, landlock host-lockdown absent | Userspace-kernel container runtime on desktop | GVX (GVX tracks upstream, Android-adapted) | SKIP (use GVX instead) |
| runc | https://github.com/opencontainers/runc; apt termux-root | apt 1.6.1 / 1.6.0 | ROOT-REPO apt; needs userns+mount+cgroup+overlay | OCI runtime under Docker/Podman | crun/youki/podman | REJECT |
| crun | https://github.com/containers/crun (4271 stars, pushed 2026-12-18) | upstream HEAD | C, glibc/musl desktop; no Termux apt | Fast OCI runtime | runc/youki | REJECT |
| youki | https://github.com/youki-dev/youki (7758 stars, pushed 2026-12-18); crates.io youki 0.8.0 | 0.8.0 (2026-11-23) | CARGO/MUSL static builds for android-arm64 plausible, runtime still needs ns/cgroup/mount | Rust OCI runtime | runc/crun | REJECT (buildable != runnable on stock Android) |
| podman (+podman-compose) | https://github.com/containers/podman; topic:rootless-containers top hit podman-compose 6297 stars | upstream HEAD | needs crun/runc + userns + overlay/storage + cgroups | Rootless containers on desktop | runc/lxc/distrobox | REJECT |
| dockerd + docker-cli | apt termux-root | 24.0.6-1 | ROOT-REPO apt; needs root, ns, cgroups, iptables | Docker daemon | containerd/runc | REJECT (only inside GVX/QEMU-TCG VM later) |
| lxc / lxc-static | apt termux-root | 1:3.1.0-4 | ROOT-REPO apt | System containers | runc/podman | REJECT |
| distrobox | https://github.com/89luca89/distrobox (13192 stars, pushed 2026-12-15) | upstream HEAD | shell script over podman/docker | Distro dev environments inside terminal | podman/toolbox | REJECT (backend impossible) |
| toolbox (toolbx) | https://github.com/containers/toolbox (via toolbx-images org) | upstream HEAD | podman-runc | Fedora-style dev containers | distrobox/podman | REJECT |
| rootlesskit | https://github.com/rootless-containers/rootlesskit (1326 stars) | upstream HEAD | needs kernel userns (`newuidmap`) | Fake-root to bootstrap rootless containers/k8s | podman/usernetes | REJECT (CLONE_NEWUSER EINVAL) |
| apptainer (singularity) | https://github.com/apptainer/apptainer (2051 stars) | upstream HEAD | setuid-root helper + kernel ns | HPC app containers | podman | REJECT |
| landrun | https://github.com/Zouuup/landrun (2369 stars, pushed 2026-11-21) | upstream HEAD | GO; Landlock-only sandbox | Lightweight firejail alternative | firejail/rstrict | REJECT (Landlock ENOSYS errno 38) |
| rstrict / seabox / cageforge-linux | crates.io rstrict 0.1.14, seabox 0.1.0, cageforge-linux 0.14.1 | as listed | CARGO, Linux-only | Rust landlock (+seccomp/bwrap) sandbox libs | landrun | REJECT |
| zygo-cli | crates.io zygo-cli 0.1.10; https://github.com/mhmtskrc2/zygo | 0.1.10 (2026-11-10) | CARGO | Daemonless rootless warm OCI sandbox (libcontainer-style) | youki/nucleus | REJECT (ns-based, immature 0.1.x) |
| nucleus-container | crates.io nucleus-container 0.9.2; https://github.com/wiggum-cc/nucleus | 0.9.2 (2026-12-16) | CARGO | Agent sandbox via cgroups+namespaces+seccomp+Landlock+gVisor | zygo/youki | REJECT (every listed mechanism blocked) |
| isolate / gojudge / sandboxd (nsjail daemons) | IOI isolate lineage; https://github.com/huseynovvusal/gojudge; swayam5342/sandboxd (Go, nsjail daemon, pushed 2026-12-14) | various | desktop Linux services | Judge/agent untrusted-code runners | nsjail | REJECT |
| microsandbox | PyPI microsandbox 0.8.7 | 0.8.7 | microVM (KVM/WHV/Hypervisor.framework) | Fast VM sandboxes for agents | Gondolin/Firecracker | REJECT (no /dev/kvm) |
| Firecracker / Kata / Cloud Hypervisor (grouped) | upstream hypervisor projects | - | needs /dev/kvm | MicroVM runtimes | Gondolin/microsandbox | REJECT |
| Drop | https://droprun.sh (HN 2026-09-22, rootless + gVisor) | site 2026 | Linux desktop (landlock/ns/gVisor) | Agent/package sandbox preserving host env | GVX/bwrap | REJECT for Android (no android build) |
| systemd-nspawn | coreos/systemd (in proot-distro debian rootfs) | debian HEAD | needs ns+mount+cgroup | Container exec inside distro rootfs | proot-distro | REJECT (kernel-blocked even in rootfs) |
| Cortex Terminal | https://github.com/ssfuisu/cortex (131 stars) | latest release APK arm64 | ANDROID APK (separate app), Ubuntu 26.04 glibc loader tricks, no proot | Native-speed Ubuntu terminal app | proot-distro glibc rootfs | SKIP (not a sandbox; separate app UID, no Termux pipe-in) |
| fakechroot-glibc | apt glibc repo | 2.20.2 | BIONIC+glibc-packaging (glibc/stable repo) | LD_PRELOAD fake chroot for glibc binaries | proot (already) | SKIP |
| Shelter (work profile) | F-Droid net.typeblog.shelter 1.9.1 (445) | 1.9.1 | ANDROID APP (F-Droid verified via /api/v1/packages) | Android work-profile app isolation (separate UID/files for apps) | Shizuku | SKIP (app-level only; does not sandbox Termux-spawned code) |
| HN/Bluesky social signals (no installable) | HN Algolia: bubblewrap 102 hits, firejail 3071, gVisor 189+GVX/Drop 2026-09/12; Bluesky searchPosts qemu/termux (qemu-system-x86-64-headless "works, 5min boot"; "Run Real Docker on Android via QEMU" 2026-06-14) | - | - | Corroborates: desktop tools dominate, QEMU-TCG is the proven Android VM path, GVX is the only 2026 Android-native sandbox entrant | - | - |

## What actually WORKS on stock Android/Termux (vs desktop/root only)

WORKS (userspace only, no ns/landlock/cgroup/kvm): proot + proot-distro (installed),
udocker (proot-based image exec), qemu-user (ptrace-free emulation), qemu-system TCG
(slow, proven by Bluesky/HN reports), prlimit/timeout/nice/ionice/taskset (present),
cpulimit (apt), git-cloned python tooling over proot-distro (termux-containers),
Node in-process isolates for JS.
DESKTOP/ROOT ONLY: bwrap, firejail, nsjail, minijail, runc, crun, youki, podman,
dockerd, lxc, distrobox, toolbox, rootlesskit, apptainer, landlock tools, isolate,
microsandbox/Firecracker/Kata (KVM), systemd-nspawn.
UNPROVEN-ON-PHYSICAL-DEVICE: GVX android/arm64 — its own docs state CI is x86-64
Android emulator + linux/arm64 runner without Android kernel/SELinux/seccomp, and
"physical ARM64 devices still verify gvx under those constraints"; Termux cannot use
the AAR/Java launcher or a foreground service, so the trial must run the PIE
`librungvx.so` directly with manual `--host-dns`, HOME/TMPDIR under $PREFIX, and
termux-wake-lock. Security caveat: GVX is a young, fast-moving fork
(version scheme v0.41.1005...) — audit release/Sigstore bundle before pointing it
at untrusted code; do not treat the sandbox as trusted by default.

## Recommended isolation stack (stock Android/Termux, unprivileged)

proot-distro debian rootfs bound only to a scratch workspace + scrubbed env
(no host $HOME, no tokens) + prlimit/timeout/nice/cpulimit resource caps +
qemu-user when an x86_64 binary must run + network off by default via proot
binds/env discipline (no ns net isolation exists); trial GVX android systrap
for true syscall-level isolation, and rish/Shizuku only to probe shell-UID
privileges. Everything namespace/landlock/cgroup/KVM-based is REJECT on stock.

## Sweep gaps

Reddit Arctic Shift DNS failed (all subreddits/queries) — no Reddit evidence.
GitHub unauth search rate-limited twice (403) — later queries succeeded spaced.
npm search returned 429 after burst — core npm results captured before limit.
F-Droid `/api/v1/search` 404 — used `/api/v1/packages/<id>` + package pages instead.
