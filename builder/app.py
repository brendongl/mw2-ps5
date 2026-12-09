#!/usr/bin/env python3
"""The builder's window: a page in the browser, served from this computer only.

    python app.py [your.iso]              open the window
    python app.py --no-window --iso X     build in the terminal instead (pipeline.py)

The page talks to this program over 127.0.0.1 with a key only it was given. Nothing is
sent anywhere except the things the page says: the title update and Bot Warfare
downloads, and the copy to the console address the person types.
"""
import argparse
import ftplib
import http.server
import json
import os
import pathlib
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline  # noqa: E402

UI = HERE / "ui"
VERSION = (HERE / "VERSION").read_text().strip()
KEY = secrets.token_urlsafe(18)
REMOTE = "/data/homebrew/" + pipeline.TITLE_ID
FTP_PORTS = (2121, 1337, 2120)
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".woff2": "font/woff2", ".svg": "image/svg+xml", ".txt": "text/plain; charset=utf-8"}


class State:
    """Everything the page shows. One lock; the page reads a copy once a second."""

    def __init__(self):
        self.lock = threading.RLock()
        self.saved = self.load()
        self.iso = self.saved.get("iso", "")
        self.iso_note = {}
        self.steps = [{"id": name, "title": title, "state": "waiting", "progress": None, "note": "", "seconds": None}
                      for name, title in pipeline.STEPS]
        self.build = {"state": "idle", "started": None, "ended": None, "message": "", "hint": ""}
        self.send = {"state": "idle", "host": self.saved.get("host", ""), "port": self.saved.get("port", ""), "sent": 0,
                     "total": 0, "files": 0, "file": "", "message": "", "hint": "", "started": None}
        self.result = None
        self.log = []
        self.browsing = False
        self.process = None
        self.last_seen = time.time()
        self.find_result()

    def load(self):
        try:
            return json.loads((pipeline.WORK / "window.json").read_text())
        except (OSError, ValueError):
            return {}

    def save(self):
        pipeline.WORK.mkdir(parents=True, exist_ok=True)
        (pipeline.WORK / "window.json").write_text(json.dumps(
            {"iso": self.iso, "host": self.send["host"], "port": self.send["port"]}))

    def find_result(self):
        folder = pipeline.OUTPUT / pipeline.TITLE_ID
        try:
            manifest = json.loads((folder / "manifest.json").read_text())
            size = sum(item["bytes"] for item in manifest["files"].values())
            self.result = {"folder": str(folder), "bytes": size, "files": len(manifest["files"]),
                           "build": manifest["self_sha256"][:12]}
        except (OSError, ValueError, KeyError):
            self.result = None

    def snapshot(self):
        with self.lock:
            return {"version": VERSION, "iso": self.iso, "iso_note": self.iso_note, "steps": self.steps, "build": self.build,
                    "send": self.send, "result": self.result, "log": self.log[-160:], "remote": REMOTE,
                    "system": "windows" if os.name == "nt" else "linux", "need_free_gb": pipeline.NEED_FREE_GB,
                    "jobs": pipeline.default_jobs(), "now": time.time(),
                    "log_file": str(pipeline.WORK / "build.log"), "can_browse": can_browse()}


STATE = None


# ---- choosing the disc image ----

def can_browse():
    if os.name == "nt":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and bool(
        shutil.which("zenity") or shutil.which("kdialog"))


def browse():
    """The system's own file dialog. Returns the chosen path, or "" if it was closed."""
    title = "Choose your Modern Warfare 2 disc image"
    if os.name == "nt":
        # In a process of its own: Tk wants the main thread, and a request does not
        # have it. If the bundled Python's Tk is unusable, PowerShell's dialog.
        snippet = ("import sys,tkinter;from tkinter import filedialog;r=tkinter.Tk();r.withdraw();"
                   "r.attributes('-topmost',True);"
                   "p=filedialog.askopenfilename(parent=r,title=sys.argv[1],"
                   "filetypes=[('Disc images','*.iso'),('All files','*.*')]);"
                   "sys.stdout.buffer.write(p.encode('utf-8'))")
        done = subprocess.run([sys.executable, "-c", snippet, title], capture_output=True)
        if done.returncode == 0:
            return done.stdout.decode("utf-8", "replace").strip().replace("/", "\\")
        else:
            script = ("Add-Type -AssemblyName System.Windows.Forms;$f=New-Object System.Windows.Forms.Form;$f.TopMost=$true;"
                      "$d=New-Object System.Windows.Forms.OpenFileDialog;$d.Title='%s';"
                      "$d.Filter='Disc images (*.iso)|*.iso|All files (*.*)|*.*';"
                      "if($d.ShowDialog($f) -eq 'OK'){[Console]::OutputEncoding=[Text.Encoding]::UTF8;$d.FileName}" % title)
            done = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", script], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace")
            return done.stdout.strip()
    if shutil.which("zenity"):
        command = ["zenity", "--file-selection", "--title=" + title, "--file-filter=Disc images | *.iso *.ISO",
                   "--file-filter=All files | *"]
    else:
        command = ["kdialog", "--title", title, "--getopenfilename", str(pathlib.Path.home()), "*.iso *.ISO|Disc images"]
    done = subprocess.run(command, capture_output=True, text=True)
    return done.stdout.strip()


def look_at_iso(path):
    """What can be said about the file before the build reads it properly."""
    path = path.strip().strip('"')
    if not path:
        return {"ok": False, "text": ""}
    file = pathlib.Path(path).expanduser()
    if not file.exists():
        return {"ok": False, "text": "There is no file at that path."}
    if file.is_dir():
        return {"ok": False, "text": "That is a folder. Choose the .iso file itself."}
    size = file.stat().st_size
    if file.suffix.lower() in (".rar", ".zip", ".7z"):
        return {"ok": False, "text": "That is a compressed archive. Unpack it first and choose the .iso inside."}
    if size < 1 << 30:
        return {"ok": False, "text": "That file is %.0f MB: too small to be an Xbox 360 game disc." % (size / 1e6)}
    return {"ok": True, "text": "%.2f GB. The build checks that it is the supported disc when it reads it." % (size / 1e9)}


# ---- the build ----

def start_build():
    with STATE.lock:
        if STATE.build["state"] == "running" or STATE.send["state"] == "running":
            return
        for step in STATE.steps:
            step.update(state="waiting", progress=None, note="", seconds=None)
        STATE.build = {"state": "running", "started": time.time(), "ended": None, "message": "", "hint": ""}
        STATE.log = []
        STATE.save()
    threading.Thread(target=run_build, daemon=True).start()


def run_build():
    command = [sys.executable, "-u", str(HERE / "pipeline.py"), "--events"]
    if STATE.iso:
        command += ["--iso", STATE.iso]
    options = {"start_new_session": True} if os.name != "nt" else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                               errors="replace", **options)
    with STATE.lock:
        STATE.process = process
    for line in process.stdout:
        line = line.rstrip("\r\n")
        with STATE.lock:
            if line.startswith("@@"):
                try:
                    apply_event(json.loads(line[2:]))
                except ValueError:
                    pass
            else:
                STATE.log.append(line)
                del STATE.log[:-600]
    code = process.wait()
    with STATE.lock:
        STATE.process = None
        STATE.build["ended"] = time.time()
        if STATE.build["state"] == "stopping":
            STATE.build.update(state="stopped", message="Stopped. Press Build to carry on from where it was.")
            for step in STATE.steps:
                if step["state"] == "running":
                    step["state"] = "waiting"
        elif code == 0:
            STATE.build["state"] = "done"
            STATE.find_result()
        else:
            STATE.build["state"] = "failed"
            if not STATE.build["message"]:
                STATE.build.update(message="The build stopped unexpectedly.", hint="The log below has the details.")


def apply_event(event):
    kind = event.get("t")
    step = next((step for step in STATE.steps if step["id"] == event.get("id")), None)
    if kind == "step" and step:
        step["state"] = event["state"]
        if event["state"] == "done":
            step.update(progress=1.0, seconds=event.get("seconds"))
        if event["state"] == "running":
            step["began"] = time.time()
        if event["state"] == "failed":
            STATE.build.update(message=event.get("message", ""), hint=event.get("hint", ""))
    elif kind == "progress" and step:
        step["progress"] = event.get("value")
        if "note" in event:
            step["note"] = event["note"]


def stop_build():
    with STATE.lock:
        process = STATE.process
        if not process or STATE.build["state"] != "running":
            return
        STATE.build["state"] = "stopping"
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


# ---- sending the result to the console ----

class SendStop(Exception):
    def __init__(self, message, hint=""):
        super().__init__(message)
        self.message, self.hint = message, hint


def connect(host, port):
    ports = [int(port)] if str(port).strip() else list(FTP_PORTS)
    last = None
    for candidate in ports:
        try:
            ftp = ftplib.FTP()
            ftp.connect(host, candidate, timeout=8)
            ftp.login()
            ftp.sock.settimeout(120)
            return ftp, candidate
        except (OSError, EOFError, ftplib.Error) as error:
            last = error
    tried = ", ".join(str(candidate) for candidate in ports)
    raise SendStop("No FTP server answered at %s (tried port %s)." % (host, tried),
                   "Check the address in the console's network settings, that the console and this computer are on the "
                   "same network, and that your homebrew setup's FTP server is running. (%s)" % last)


def remote_sizes(ftp, folder):
    """Sizes of what is already in a console folder, where the server can tell."""
    sizes = {}
    try:
        for name, facts in ftp.mlsd(folder):
            if facts.get("type") == "file" and "size" in facts:
                sizes[name] = int(facts["size"])
        return sizes
    except (ftplib.Error, OSError, EOFError):
        pass
    try:
        for name in ftp.nlst(folder):
            name = name.rsplit("/", 1)[-1]
            try:
                size = ftp.size(folder + "/" + name)
                if size is not None:
                    sizes[name] = size
            except (ftplib.Error, OSError):
                pass
    except (ftplib.Error, OSError, EOFError):
        pass
    return sizes


def make_folders(ftp, folder):
    path = ""
    for part in folder.strip("/").split("/"):
        path += "/" + part
        try:
            ftp.mkd(path)
        except ftplib.Error:
            pass


def run_send(host, port):
    send = STATE.send
    try:
        folder = pathlib.Path(STATE.result["folder"])
        manifest = json.loads((folder / "manifest.json").read_text())
        names = sorted(manifest["files"]) + ["manifest.json"]
        # The two files a loader recognises an app by go last: a copy cut short is
        # then never taken for a whole app.
        last = [name for name in ("sce_sys/param.json", "eboot.bin") if name in names]
        names = [name for name in names if name not in last] + last
        sizes = {name: (folder / name).stat().st_size for name in names}
        with STATE.lock:
            send.update(total=sum(sizes.values()), sent=0, files=0, file="connecting")
        ftp, used = connect(host, port)
        with STATE.lock:
            send["port"] = str(used)
            STATE.save()
        ftp.voidcmd("TYPE I")
        known = {}
        for name in names:
            if send["state"] != "running":
                raise SendStop("Stopped. Press Send to carry on; files already there are not sent again.")
            parent = REMOTE + ("/" + name.rsplit("/", 1)[0] if "/" in name else "")
            if parent not in known:
                make_folders(ftp, parent)
                known[parent] = remote_sizes(ftp, parent)
            base = name.rsplit("/", 1)[-1]
            with STATE.lock:
                send["file"] = name
            if known[parent].get(base) == sizes[name] and name not in last and name != "manifest.json":
                with STATE.lock:
                    send["sent"] += sizes[name]
                    send["files"] += 1
                continue

            def moved(block):
                with STATE.lock:
                    send["sent"] += len(block)
                if send["state"] != "running":
                    raise SendStop("Stopped. Press Send to carry on; files already there are not sent again.")

            with open(folder / name, "rb") as stream:
                ftp.storbinary("STOR " + REMOTE + "/" + name, stream, blocksize=1 << 18, callback=moved)
            with STATE.lock:
                send["files"] += 1
        try:
            ftp.quit()
        except (ftplib.Error, OSError, EOFError):
            pass
        with STATE.lock:
            send.update(state="done", file="", message="%d files are on the console in %s." % (len(names), REMOTE))
    except SendStop as error:
        with STATE.lock:
            send.update(state="stopped" if error.message.startswith("Stopped") else "failed", message=error.message,
                        hint=error.hint)
    except (OSError, EOFError, ftplib.Error) as error:
        with STATE.lock:
            send.update(state="failed", message="The copy was interrupted.",
                        hint="Press Send again: it carries on with the files that are not there yet. (%s)" % error)
    except Exception as error:
        with STATE.lock:
            send.update(state="failed", message="The copy could not be started.", hint=str(error))


def start_send(host, port):
    host = host.strip()
    with STATE.lock:
        if STATE.send["state"] == "running" or STATE.build["state"] == "running" or not STATE.result:
            return
        STATE.send.update(state="running", host=host, port=str(port).strip(), message="", hint="", started=time.time())
        STATE.save()
    threading.Thread(target=run_send, args=(host, port), daemon=True).start()


def open_folder(path):
    if os.name == "nt":
        os.startfile(path)  # noqa: S606 (the output folder, in Explorer)
    else:
        opener = shutil.which("xdg-open")
        if opener:
            subprocess.Popen([opener, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---- the local server ----

class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "mw2-ps5-builder"

    def log_message(self, *args):
        pass

    def local(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def reply(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.local():
            return self.reply(403, {"error": "local only"})
        url = urllib.parse.urlsplit(self.path)
        if url.path == "/api/state":
            if self.headers.get("X-Key") != KEY:
                return self.reply(403, {"error": "key"})
            STATE.last_seen = time.time()
            return self.reply(200, STATE.snapshot())
        if url.path == "/api/log":
            if urllib.parse.parse_qs(url.query).get("k", [""])[0] != KEY:
                return self.reply(403, {"error": "key"})
            try:
                body = (pipeline.WORK / "build.log").read_bytes()
            except OSError:
                body = b""
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="mw2-ps5-build.log"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
        file = (UI / name).resolve()
        if UI not in file.parents or not file.is_file():
            return self.reply(404, {"error": "not found"})
        return self.reply(200, file.read_bytes(), TYPES.get(file.suffix, "application/octet-stream"))

    def do_POST(self):
        if not self.local() or self.headers.get("X-Key") != KEY:
            return self.reply(403, {"error": "key"})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self.reply(400, {"error": "json"})
        action = urllib.parse.urlsplit(self.path).path
        STATE.last_seen = time.time()
        if action == "/api/browse":
            STATE.browsing = True
            try:
                path = browse()
            finally:
                STATE.browsing = False
                STATE.last_seen = time.time()
            if path:
                with STATE.lock:
                    STATE.iso, STATE.iso_note = path, look_at_iso(path)
                    STATE.save()
        elif action == "/api/iso":
            with STATE.lock:
                STATE.iso = str(body.get("path", "")).strip().strip('"')
                STATE.iso_note = look_at_iso(STATE.iso)
                STATE.save()
        elif action == "/api/build":
            start_build()
        elif action == "/api/stop":
            stop_build()
        elif action == "/api/send":
            start_send(str(body.get("host", "")), str(body.get("port", "")))
        elif action == "/api/send-stop":
            with STATE.lock:
                if STATE.send["state"] == "running":
                    STATE.send["state"] = "stopping"
        elif action == "/api/open":
            if STATE.result:
                open_folder(STATE.result["folder"])
        elif action == "/api/quit":
            stop_build()
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        else:
            return self.reply(404, {"error": "not found"})
        return self.reply(200, STATE.snapshot())


def watch(server):
    """Close when the page has been gone a while and nothing is running."""
    while True:
        time.sleep(5)
        busy = (STATE.browsing or STATE.build["state"] in ("running", "stopping")
                or STATE.send["state"] in ("running", "stopping"))
        if not busy and time.time() - STATE.last_seen > 90:
            print("\nThe page was closed. Stopping the builder. Start it again any time.", flush=True)
            server.shutdown()
            return


def main():
    global STATE
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", nargs="?", help="your disc image (dragging it onto the launcher puts it here)")
    parser.add_argument("--no-window", action="store_true", help="build in this terminal; takes pipeline.py's options")
    parser.add_argument("--port", type=int, default=0, help="the local port for the page (default: any free one)")
    parser.add_argument("--no-browser", action="store_true", help="print the page's address instead of opening it")
    if "--no-window" in sys.argv[1:]:
        # The terminal build: everything else on the line is pipeline.py's.
        rest = [value for value in sys.argv[1:] if value != "--no-window"]
        return subprocess.call([sys.executable, "-u", str(HERE / "pipeline.py"), *rest])
    args = parser.parse_args()
    STATE = State()
    if args.image:
        STATE.iso = str(pathlib.Path(args.image).resolve())
    STATE.iso_note = look_at_iso(STATE.iso)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    address = "http://127.0.0.1:%d/?k=%s" % (server.server_address[1], KEY)
    print("MW2 for PS5 builder %s\n" % VERSION)
    print("The builder's page is open in your browser. If it is not, open this address:\n\n    %s\n" % address)
    print("Keep this window open while it works. Close it (or press Ctrl+C) to stop.\n", flush=True)
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(address)).start()
    threading.Thread(target=watch, args=(server,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    stop_build()
    return 0


if __name__ == "__main__":
    sys.exit(main())
