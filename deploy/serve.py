"""Bima Sahayak on a Hugging Face Space: the container's entrypoint.

Runs the same server as the laptop demo (``prototype/app.py``: the API under
``/api/`` and the built React app from ``web/dist``), bound to ``0.0.0.0`` on
``$PORT`` (7860), after getting the spend ledger ready.

The ledger (``src/bima/llm/budget.py``) is what holds the site to its $25
``demo_site`` cap. A free Space's disk is wiped on every restart, so a ledger
kept only in the container would forget what was spent and the cap would
restart at $25 each time. Two modes, chosen by the environment:

``dataset`` (``BIMA_LEDGER_REPO`` and the ``HF_LEDGER_TOKEN`` secret set)
    On boot the ledger is downloaded from that private dataset repository;
    while running, a changed ledger is uploaded every ``BIMA_LEDGER_SYNC_S``
    seconds (default 60) and once more on shutdown. The cap then holds across
    restarts, less at most one sync interval of spend after a hard crash.
    If the download fails for any reason other than "no ledger there yet",
    the boot falls back to ``none`` and never uploads, so a network blip can
    never overwrite the real history with a shorter one.

``none`` (the default)
    The ledger starts from the seed built into the image (the ``demo_site``
    spend recorded when the image was built), and this boot may spend at most
    ``BIMA_SITE_BOOT_CAP_USD`` (default $5): the rest of the cap is held by a
    reservation that never settles. Across N restarts the site could spend up
    to N x that amount on top of the seed, which is why the owner is asked to
    also set a $25 spend limit on the Anthropic workspace the key belongs to.

Either way every other task's cap is held at boot, so a code path that still
charges a research cap (``A1_advisor``, ``A4A5_claims``, ...) is refused on the
Space instead of finding a fresh, unspent cap in an empty ledger.

Nothing here prints a secret: the status lines name settings, never values.

    python deploy/serve.py           # in the image: CMD
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import signal
import sys
import threading
from decimal import Decimal
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

SITE_TASK = os.environ.get("BIMA_SITE_TASK", "demo_site")
SEED = ROOT / "deploy" / "ledger_seed.jsonl"
HOLD_PURPOSE = "site boot hold"
LEDGER_FILE = "spend.jsonl"


def ledger_path() -> Path:
    """Where the container's ledger lives (writable, wiped on restart)."""
    explicit = os.environ.get("BIMA_SPEND_LEDGER")
    if explicit:
        return Path(explicit)
    return Path(os.environ.get("BIMA_LEDGER_DIR", "/tmp/bima")) / LEDGER_FILE


def store_mode() -> str:
    if os.environ.get("BIMA_LEDGER_REPO") and os.environ.get("HF_LEDGER_TOKEN"):
        return "dataset"
    return "none"


def boot_cap() -> Decimal:
    return Decimal(os.environ.get("BIMA_SITE_BOOT_CAP_USD", "5"))


# ---- the ledger --------------------------------------------------------------

def _events(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def merge_seed(path: Path, seed: Path) -> int:
    """Append each seed event the ledger does not have yet, unchanged.

    Unchanged (not through ``Ledger.import_events``, which adds marks) so the
    same event pulled back into the project's ledger later is recognised as
    already there. Returns how many were added."""
    have = {(e.get("id"), e.get("event")) for e in _events(path)}
    added = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        for line in (seed.read_text(encoding="utf-8").splitlines()
                     if seed.exists() else []):
            if not line.strip():
                continue
            ev = json.loads(line)
            if (ev.get("id"), ev.get("event")) in have:
                continue
            fh.write(json.dumps(ev, sort_keys=True) + "\n")
            have.add((ev.get("id"), ev.get("event")))
            added += 1
    return added


def hold_other_caps(ledger, site_task: str) -> list[str]:
    """Reserve what is left of every open cap except the site's, so nothing
    but ``site_task`` can be charged here. Holds never settle, so a held cap
    stays held on every later boot of a persisted ledger."""
    from bima.llm.budget import LEGACY_CAPS, NEEDS_APPROVAL

    held = []
    summary = ledger.summary()
    for task in sorted(ledger.caps):
        if task == site_task or task in LEGACY_CAPS:
            continue
        left = summary.tasks[task].remaining
        if left <= 0:
            continue
        ledger.reserve(task, left, model="none",
                       purpose=f"{HOLD_PURPOSE}: only {site_task} is charged on the site",
                       approval=("site boot hold, not spend" if task in NEEDS_APPROVAL
                                 else None))
        held.append(task)
    return held


def hold_site_beyond(ledger, site_task: str, allowed: Decimal) -> Decimal:
    """Hold all of the site's remaining cap but ``allowed``. Returns the hold."""
    left = ledger.summary().tasks[site_task].remaining
    hold = left - allowed
    if hold <= 0:
        return Decimal(0)
    ledger.reserve(site_task, hold, model="none",
                   purpose=(f"{HOLD_PURPOSE}: ledger not persisted, this boot may "
                            f"spend at most ${allowed}"))
    return hold


def download_ledger(repo: str, token: str, dest: Path) -> str:
    """'ok', 'absent' (first boot: nothing uploaded yet) or 'failed: <kind>'."""
    try:
        from huggingface_hub import hf_hub_download
        try:
            from huggingface_hub.errors import EntryNotFoundError
        except ImportError:                                      # older releases
            from huggingface_hub.utils import EntryNotFoundError
    except ImportError:
        return "failed: huggingface_hub is not installed"
    try:
        got = hf_hub_download(repo, LEDGER_FILE, repo_type="dataset", token=token,
                              local_dir=str(dest.parent / "_download"))
    except EntryNotFoundError:
        return "absent"
    except Exception as exc:                                     # noqa: BLE001
        return f"failed: {type(exc).__name__}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        # The process restarted in a container that kept /tmp: the local copy
        # may be ahead of the last sync, so add what it lacks, drop nothing.
        merge_seed(dest, Path(got))
    else:
        dest.write_bytes(Path(got).read_bytes())
    return "ok"


def prepare_ledger(path: Path, *, mode: str, seed: Path = SEED,
                   site_task: str = SITE_TASK, allowed: Decimal | None = None,
                   download=download_ledger, caps: dict | None = None,
                   total_cap: Decimal | None = None) -> dict:
    """Get the ledger ready before the first request. Returns what happened
    (no secrets), which the boot prints and ``/api/health`` does not see.
    ``caps`` and ``total_cap`` are for tests; the site uses the module's."""
    from bima.llm.budget import Ledger

    status: dict = {"path": str(path), "requested_store": mode, "site_task": site_task}
    if mode == "dataset":
        got = download(os.environ["BIMA_LEDGER_REPO"], os.environ["HF_LEDGER_TOKEN"], path)
        status["download"] = got
        if got.startswith("failed"):
            # Fail closed: a ledger we could not read is not overwritten later.
            mode = "none"
    status["store"] = mode
    status["seed_events_added"] = merge_seed(path, seed)

    ledger = Ledger(path, caps=caps, total_cap=total_cap)
    if site_task not in ledger.caps:
        status["warning"] = (f"no cap named {site_task!r} in bima.llm.budget: every "
                             f"paid call will be refused and the site answers from templates")
        status["held_tasks"] = hold_other_caps(ledger, site_task)
        return status
    status["held_tasks"] = hold_other_caps(ledger, site_task)
    if mode == "none":
        status["boot_hold_usd"] = str(hold_site_beyond(
            ledger, site_task, boot_cap() if allowed is None else allowed))
    site = ledger.summary().tasks[site_task]
    status["site_cap_usd"] = str(site.cap)
    status["site_spent_usd"] = f"{site.settled:.4f}"
    status["site_left_this_boot_usd"] = f"{site.remaining:.4f}"
    return status


class LedgerSync(threading.Thread):
    """Upload the ledger to the dataset whenever it has changed."""

    def __init__(self, path: Path, repo: str, token: str, every_s: float) -> None:
        super().__init__(daemon=True, name="ledger-sync")
        self.path, self.repo, self.token, self.every_s = path, repo, token, every_s
        self._halt = threading.Event()
        self._last: tuple[int, int] | None = None
        self.failures = 0

    def _signature(self) -> tuple[int, int] | None:
        try:
            st = self.path.stat()
        except OSError:
            return None
        return st.st_size, st.st_mtime_ns

    def flush(self) -> None:
        sig = self._signature()
        if sig is None or sig == self._last:
            return
        try:
            from huggingface_hub import HfApi
            HfApi(token=self.token).upload_file(
                path_or_fileobj=self.path.read_bytes(), path_in_repo=LEDGER_FILE,
                repo_id=self.repo, repo_type="dataset",
                commit_message="site spend ledger")
            self._last = sig
        except Exception as exc:                                 # noqa: BLE001
            self.failures += 1
            print(f"  ledger sync failed ({type(exc).__name__}); will retry", flush=True)

    def run(self) -> None:
        self._last = self._signature()      # what was just downloaded or seeded
        while not self._halt.wait(self.every_s):
            self.flush()

    def stop(self) -> None:
        self._halt.set()
        self.flush()


# ---- the HTTP server --------------------------------------------------------

def load_app():
    """``prototype/app.py`` as a module (it is a script, not a package)."""
    spec = importlib.util.spec_from_file_location("bima_demo_app",
                                                  ROOT / "prototype" / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_handler(base):
    class SiteHandler(base):
        """The demo handler plus headers a public site should send. No CORS
        header at all: the page and the API share one origin, so browsers
        refuse cross-origin reads by default."""

        def end_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "same-origin")
            super().end_headers()

    return SiteHandler


def main() -> None:
    path = ledger_path()
    os.environ["BIMA_SPEND_LEDGER"] = str(path)   # every Ledger() in the app uses it
    mode = store_mode()
    status = prepare_ledger(path, mode=mode)

    app = load_app()
    port = int(os.environ.get("PORT", "7860"))
    host = os.environ.get("BIMA_HOST", "0.0.0.0")  # noqa: S104 - a container
    caps = app.SETTINGS.capabilities()
    root, which = app._static_root()

    print("  Bima Sahayak - Hugging Face Space", flush=True)
    print(f"  Serving  {which}")
    print(f"  Mode     {caps['mode']} (explanations: {caps['explanations']}, "
          f"voice: {caps['voice']})")
    if caps["reason"]:
        print(f"           {caps['reason']}")
    print(f"  Model    {os.environ.get('BIMA_SITE_MODEL', '(default)')}")
    print(f"  Ledger   {json.dumps(status, sort_keys=True)}", flush=True)

    sync = None
    if status["store"] == "dataset":
        sync = LedgerSync(path, os.environ["BIMA_LEDGER_REPO"],
                          os.environ["HF_LEDGER_TOKEN"],
                          float(os.environ.get("BIMA_LEDGER_SYNC_S", "60")))
        sync.start()

    server = ThreadingHTTPServer((host, port), make_handler(app.Handler))
    server.daemon_threads = True

    def stop(*_):
        threading.Thread(target=server.shutdown, daemon=True).start()

    with contextlib.suppress(ValueError):           # not the main thread (tests)
        signal.signal(signal.SIGTERM, stop)
    print(f"  Listening on {host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if sync is not None:
            sync.stop()
        print("  stopped.", flush=True)


if __name__ == "__main__":
    main()
