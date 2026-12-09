#!/usr/bin/env python3
"""The builder's steps, from a disc image to the folder the console runs.

    python pipeline.py --iso /path/to/your.iso [--jobs N] [--events]

Runs from the builder bundle (app/source/builder/pipeline.py, with the tools in
app/tools). Every step leaves a result the next run recognises, so a run that was
stopped carries on where it was. The whole output goes to app/work/build.log.

Nothing here contains or fetches the game. The disc image is yours; the downloads are
title update 6, the patch the supported game version needs, from the same public archive
at the same pinned revision as upstream's own launcher, and Bot Warfare, the bot players
mod for the Xbox 360 game, from its own release; each checked by its SHA-256.
"""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parent
APP = SRC.parent
TOOLS = pathlib.Path(os.environ.get("MW2_PS5_TOOLS") or APP / "tools").resolve()
WORK = pathlib.Path(os.environ.get("MW2_BUILDER_WORK") or APP / "work").resolve()
OUTPUT = pathlib.Path(os.environ.get("MW2_BUILDER_OUTPUT") or APP.parent / "output").resolve()
EXE = ".exe" if os.name == "nt" else ""
TITLE_ID = "PPSA93342"

# Title update 6 for the USA/Europe disc: upstream's launcher/src/setup.rs names the
# same file at the same commit.
UPDATE_NAME = "TU_10LC20N_0000018000000.00000000001GA"
UPDATE_URL = ("https://raw.githubusercontent.com/PaulCombal/xbox360-title-updates/"
              "b053668bfd9d3b59314f04a348004c186f6bf29b/games/"
              "Call%20of%20Duty%20-%20Modern%20Warfare%202%20%28USA%2C%20Europe%29/TU6/" + UPDATE_NAME)
UPDATE_SHA256 = "a508a9ce3b4e774ce8fe773a7f44daf37b8e34a0a0852167cb571ebc27662157"
UPDATE_BYTES = 1646592

# Bot Warfare for the Xbox 360 game (codxenon's port of ineedbots' iw4_bot_warfare): its
# release, as published. The build adds this port's settings (ps5/assets/bot_warfare-mp.cfg).
BOTS_NAME = "iw4bw-2.6.0-xenon.zip"
BOTS_URL = "https://github.com/codxenon/iw4-bot-warfare-xenon/releases/download/v2.6.0-xenon/" + BOTS_NAME
BOTS_SHA256 = "b53b04abbf83135b33d9c63a7d88d28c801a8c60468b282ea69f89c577ae21c8"
BOTS_BYTES = 2975030

# (id, what the person sees). The order is the order they run in.
STEPS = [
    ("check", "Check this computer"),
    ("update", "Get title update 6"),
    ("bots", "Get the bot players"),
    ("extract", "Read your disc image"),
    ("recompile", "Translate the game code"),
    ("prompts", "Draw the PlayStation button prompts"),
    ("compile", "Compile for the PS5"),
    ("stage", "Put the app folder together"),
]
# Compiler units a full build starts: the progress bar's denominator.
COMPILE_UNITS = 145
NEED_FREE_GB = 14

EVENTS = False
LOG = None


class Stop(Exception):
    """A step failed in a way the person can act on: (what happened, what to do)."""

    def __init__(self, message, hint=""):
        super().__init__(message)
        self.message, self.hint = message, hint


def emit(kind, **fields):
    if EVENTS:
        print("@@" + json.dumps({"t": kind, **fields}), flush=True)


def say(text):
    print(text, flush=True)
    if LOG:
        LOG.write(text + "\n")
        LOG.flush()


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build_env():
    env = os.environ.copy()
    env.update(MW2_PS5_TOOLS=str(TOOLS), MW2_ROOT=str(SRC), MW2_XENON_DIR=str(TOOLS / "bin"), MW2_GENERATED_IN_PLACE="1",
               MW2_PS5_PROMPTS_TOOL=str(TOOLS / ("bin/ps5_prompts" + EXE)),
               MW2_PS5_MENUS_TOOL=str(TOOLS / ("bin/ps5_menus" + EXE)),
               MW2_PS5_FONT=str(TOOLS / "fonts/DejaVuSans-Bold.ttf"), CARGO_HOME_MW2=str(WORK / "cargo-home"),
               PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return env


def run(step, command, on_line=None):
    """A tool of the build: its output to the log and the screen, each line offered to
    `on_line`. Returns the lines; a failure raises with the last of them."""
    command = [str(part) for part in command]
    say("$ " + " ".join(command))
    process = subprocess.Popen(command, cwd=SRC, env=build_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace")
    lines = []
    for line in process.stdout:
        line = line.rstrip("\r\n")
        lines.append(line)
        del lines[:-400]
        say(line)
        if on_line:
            on_line(line)
    if process.wait():
        raise Stop("The step stopped with an error (%s)." % pathlib.Path(command[0]).name,
                   "\n".join(line for line in lines[-12:] if line.strip()))
    return lines


def marks():
    path = WORK / "done.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def mark(step, value):
    done = marks()
    done[step] = value
    (WORK / "done.json").write_text(json.dumps(done, indent=1) + "\n")


def clear_tree(path):
    def writable(function, target, _):
        os.chmod(target, 0o700)
        function(target)
    if path.is_dir():
        shutil.rmtree(path, onerror=writable)
    elif path.exists():
        path.unlink()


# ---- the steps ----

def step_check(args):
    problems = []
    manifest = TOOLS / "manifest.json"
    if not manifest.is_file():
        raise Stop("The builder's tools are missing.",
                   "Unpack the whole builder download again. Run it from the unpacked folder, not from inside the archive.")
    listed = json.loads(manifest.read_text())
    missing = [name for name, size in listed["files"].items()
               if not (TOOLS / name).is_file() or (TOOLS / name).stat().st_size != size]
    if missing:
        raise Stop("%d of the builder's own files are missing or damaged, for example %s." % (len(missing), missing[0]),
                   "An antivirus program may have removed them, or the download was cut short. Unpack the builder again, "
                   "and if it happens twice, allow this folder in your antivirus.")
    say("    tools: %d files present, version %s" % (len(listed["files"]), listed.get("version", "?")))
    WORK.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(WORK).free / 1e9
    say("    free disk space: %.0f GB" % free)
    have = (SRC / "mw2/game").is_dir() and len(list((SRC / "mw2/game").iterdir())) > 100
    if free < (4 if have else NEED_FREE_GB):
        problems.append("Only %.0f GB is free on this drive; the build needs about %d GB." % (free, NEED_FREE_GB))
    if os.name == "nt" and len(str(SRC)) > 110:
        problems.append("The builder is in a very long folder path. Move it somewhere short, such as C:\\mw2-ps5-builder.")
    if os.name != "nt" and not shutil.which(os.environ.get("MW2_HOST_CC") or "cc"):
        problems.append("No C compiler is installed. Install one first: on Ubuntu or Debian `sudo apt install gcc`, "
                        "on Fedora `sudo dnf install gcc`, on Arch `sudo pacman -S gcc`.")
    iso = pathlib.Path(args.iso) if args.iso else None
    extracted = (SRC / "mw2/default_mp.pe").is_file()
    if iso is None and not extracted:
        problems.append("No disc image was chosen.")
    elif iso is not None and not iso.is_file():
        problems.append("The disc image is not there any more: %s" % iso)
    elif iso is not None and iso.stat().st_size < 1 << 30:
        problems.append("That file is too small to be an Xbox 360 game disc image.")
    if problems:
        raise Stop(problems[0], "\n".join(problems[1:]))


def download(step, url, digest, size, target, what):
    """A pinned file to `target`, checked by its SHA-256; a file there that checks out is kept."""
    if target.is_file() and sha256(target) == digest:
        say("    %s is here and checks out" % what)
        return
    say("    downloading %s (%.1f MB)" % (what, size / 1e6))
    partial = target.with_name(target.name + ".part")
    last = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "mw2-ps5-builder"})
            with urllib.request.urlopen(request, timeout=60) as response, open(partial, "wb") as out:
                got = 0
                for block in iter(lambda: response.read(1 << 16), b""):
                    out.write(block)
                    got += len(block)
                    emit("progress", id=step, value=min(got / size, 1.0))
            if sha256(partial) != digest:
                raise Stop("The downloaded %s is not the expected file." % what,
                           "Try again later. The build will not use a file that fails its check.")
            os.replace(partial, target)
            say("    downloaded and checked (SHA-256 %s)" % digest[:16])
            return
        except (urllib.error.URLError, OSError, TimeoutError) as error:
            last = error
            say("    download attempt %d failed: %s" % (attempt + 1, error))
            time.sleep(2 + attempt * 3)
    raise Stop("%s could not be downloaded." % (what[0].upper() + what[1:]),
               "Check that this computer is online, then press Build again. (%s)\nIf you already have the file %s, "
               "put it in %s and press Build again." % (last, target.name, target.parent))


def step_update(args):
    folder = WORK / "tu"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / UPDATE_NAME
    if args.tu:
        shutil.copyfile(args.tu, target)
    download("update", UPDATE_URL, UPDATE_SHA256, UPDATE_BYTES, target, "title update 6")


def step_bots(args):
    folder = WORK / "bots"
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / BOTS_NAME
    download("bots", BOTS_URL, BOTS_SHA256, BOTS_BYTES, archive, "Bot Warfare")
    settings = SRC / "ps5/assets/bot_warfare-mp.cfg"
    mod = folder / "bot_warfare"
    stamp = folder / "bot_warfare.json"
    want = {"archive": BOTS_SHA256, "settings": sha256(settings)}
    if mod.is_dir() and stamp.is_file() and json.loads(stamp.read_text()) == want:
        say("    the bot mod is already unpacked")
        return
    clear_tree(mod)
    stamp.unlink(missing_ok=True)
    prefix = "mods/bot_warfare/"
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            name = entry.filename
            if not name.startswith(prefix) or entry.is_dir():
                continue
            rel = pathlib.PurePosixPath(name[len(prefix):])
            if rel.is_absolute() or ".." in rel.parts or not rel.parts:
                raise Stop("The Bot Warfare archive holds an unsafe path.", name)
            out = mod.joinpath(*rel.parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as source, open(out, "wb") as sink:
                shutil.copyfileobj(source, sink)
    if not (mod / "maps/mp/bots/_bot.gsc").is_file():
        raise Stop("The Bot Warfare archive is not laid out as expected.", "See build.log.")
    # Its own mp.cfg asks for four bots; this port's settings fill the map instead, and
    # the game's Bots screen changes them.
    shutil.copyfile(settings, mod / "mp.cfg")
    stamp.write_text(json.dumps(want))
    say("    unpacked %d files" % sum(1 for f in mod.rglob("*") if f.is_file()))


def xtask(command, iso, extra=()):
    arguments = [TOOLS / ("bin/xtask" + EXE), command, "--title", "mp", "--release", "--tu", WORK / "tu" / UPDATE_NAME]
    if iso:
        arguments += ["--iso", iso]
    return arguments + list(extra)


def step_extract(args):
    state = {"total": 0.0, "done": 0.0}

    def progress(line):
        text = line.strip()
        if text.startswith("extracting ") and text.endswith(" GB"):
            state["total"] = float(text.split()[-2]) * 1e9
        elif text.endswith(" bytes)") and state["total"]:
            state["done"] += int(text.rsplit("(", 1)[1].split()[0])
            emit("progress", id="extract", value=min(state["done"] / state["total"], 1.0),
                 note="%.1f of %.1f GB" % (state["done"] / 1e9, state["total"] / 1e9))

    try:
        run("extract", xtask("prepare", args.iso), progress)
    except Stop as error:
        raise Stop("The disc image could not be read.",
                   "It has to be an Xbox 360 disc image (.iso) of Modern Warfare 2, the USA/Europe disc.\n" + error.hint)
    lock = json.loads((SRC / "ps5/dependencies.lock.json").read_text())
    image = SRC / "mw2/default_mp.pe"
    if not image.is_file() or sha256(image) != lock["guest_pe_sha256"]:
        raise Stop("This is not the supported version of the game.",
                   "The builder supports one disc: Modern Warfare 2 for Xbox 360, USA/Europe, version 1.0.557. "
                   "Other regions and languages are different programs and cannot be built yet.")
    say("    the game on this disc is the supported version")


def step_recompile(args):
    def progress(line):
        if line.startswith("==> 5."):
            emit("progress", id="recompile", value=0.05, note="finding jump tables")
        elif line.startswith("==> 6."):
            emit("progress", id="recompile", value=0.25, note="writing Rust")
        elif line.startswith("==> 7."):
            emit("progress", id="recompile", value=0.95)

    run("recompile", xtask("recompile", args.iso, ["--keep-generated"]), progress)
    title = (SRC / "generated.title").read_text().strip() if (SRC / "generated.title").is_file() else ""
    if title != "mp tu6" or not (SRC / "generated/Cargo.toml").is_file():
        raise Stop("The game code was not generated.", "See build.log for the recompiler's output.")


def step_prompts(args):
    out = WORK / "prompts"
    manifest = out / "manifest.json"
    if manifest.is_file():
        recorded = json.loads(manifest.read_text())
        fresh = all((SRC / "mw2" / name).is_file() and sha256(SRC / "mw2" / name) == digest
                    for name, digest in recorded.get("owned_inputs", {}).items())
        fresh = fresh and all((out / name).is_file() for name in recorded.get("files", {}))
        current = all((SRC / name).is_file() and sha256(SRC / name) == digest
                      for name, digest in recorded.get("generators", {}).items())
        if fresh and current and recorded.get("files"):
            say("    the prompt files are already made")
            return
    clear_tree(out)
    run("prompts", [sys.executable, "-I", SRC / "ps5/assets/build-prompts.py", "--out", out])


def step_compile(args):
    state = {"units": 0}

    def progress(line):
        text = line.strip()
        if text.startswith("Compiling "):
            state["units"] += 1
            emit("progress", id="compile", value=min(state["units"] / COMPILE_UNITS, 0.97) * 0.95,
                 note="%d of about %d parts" % (state["units"], COMPILE_UNITS))
        elif text.startswith("Finished "):
            emit("progress", id="compile", value=0.96, note="linking")
        elif text.startswith("linked:"):
            emit("progress", id="compile", value=0.99, note="signing")

    run("compile", [sys.executable, SRC / "ps5/build.py", "--out", WORK / "build", "--jobs", args.jobs], progress)


def step_stage(args):
    build = json.loads((WORK / "build/build-inputs.json").read_text())
    dest = OUTPUT / TITLE_ID
    manifest = dest / "manifest.json"
    if manifest.is_file() and json.loads(manifest.read_text()).get("self_sha256") != build["self_sha256"]:
        say("    replacing the app folder of an earlier build")
        clear_tree(dest)
    elif dest.exists() and not manifest.is_file():
        clear_tree(dest)
    lines = run("stage", [sys.executable, SRC / "ps5/stage.py", "--build-dir", WORK / "build", "--prompts-dir", WORK / "prompts",
                          "--bots-dir", WORK / "bots/bot_warfare", "--dest", dest, "--link"])
    size = sum(file.stat().st_size for file in dest.rglob("*") if file.is_file())
    emit("result", folder=str(dest), bytes=size, build=build["self_sha256"][:12])
    say("    %s (%.1f GB)" % (dest, size / 1e9))
    return lines


RUNNERS = {"check": step_check, "update": step_update, "bots": step_bots, "extract": step_extract, "recompile": step_recompile,
           "prompts": step_prompts, "compile": step_compile, "stage": step_stage}


def default_jobs():
    cores = os.cpu_count() or 2
    try:
        if os.name == "nt":
            import ctypes

            class Memory(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("free", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                            ("page_free", ctypes.c_ulonglong), ("virtual_total", ctypes.c_ulonglong),
                            ("virtual_free", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]
            status = Memory()
            status.length = ctypes.sizeof(Memory)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            memory = status.total
        else:
            memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (OSError, ValueError, AttributeError):
        memory = 8 << 30
    # Measured: eight jobs at once peaked near 1.6 GB in all. 0.75 GB a job leaves
    # room for everything else the computer is doing.
    return max(1, min(cores, int(memory / (0.75 * (1 << 30)))))


def main():
    global EVENTS, LOG
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--iso", help="your Xbox 360 Modern Warfare 2 disc image")
    parser.add_argument("--tu", help="title update 6, if you have the file and do not want it downloaded")
    parser.add_argument("--jobs", type=int, default=0, help="compiler jobs at once (default: by cores and memory)")
    parser.add_argument("--events", action="store_true", help="machine-readable progress lines for the window")
    parser.add_argument("--describe", action="store_true", help="print the steps as JSON and stop")
    args = parser.parse_args()
    if args.describe:
        print(json.dumps({"steps": STEPS, "jobs": default_jobs(), "need_free_gb": NEED_FREE_GB, "title_id": TITLE_ID}))
        return 0
    EVENTS = args.events
    args.jobs = args.jobs or default_jobs()
    WORK.mkdir(parents=True, exist_ok=True)
    LOG = open(WORK / "build.log", "a", encoding="utf-8", newline="\n")
    say("\n==== build started %s, %d jobs, %s ====" % (time.strftime("%Y-%m-%d %H:%M:%S"), args.jobs, sys.platform))
    started = time.time()
    for name, title in STEPS:
        emit("step", id=name, state="running")
        say("\n==> " + title)
        begun = time.time()
        try:
            RUNNERS[name](args)
        except Stop as error:
            say("\nSTOPPED: " + error.message + ("\n" + error.hint if error.hint else ""))
            emit("step", id=name, state="failed", message=error.message, hint=error.hint)
            return 1
        except Exception as error:  # the log gets the detail; the person gets one line
            import traceback
            say(traceback.format_exc())
            emit("step", id=name, state="failed", message="Something unexpected went wrong in this step.", hint=str(error))
            return 1
        emit("step", id=name, state="done", seconds=round(time.time() - begun, 1))
        say("    done in %d s" % (time.time() - begun))
    emit("done", seconds=round(time.time() - started))
    say("\nFinished in %d min. The app folder is %s" % ((time.time() - started) / 60, OUTPUT / TITLE_ID))
    return 0


if __name__ == "__main__":
    sys.exit(main())
