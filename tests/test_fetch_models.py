"""scripts/fetch_models.py: a verified download must leave a loadable models/.

A8 found that the script verified the files against the committed manifest
but never wrote ``models/MANIFEST.json``, which is what ``bima.api.models``
looks for. On a laptop that had only run the script, every model screen said
"no models/MANIFEST.json on this machine" with all the files present.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location("fetch_models",
                                                  ROOT / "scripts" / "fetch_models.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fake(tmp_path: Path):
    models = tmp_path / "models"
    (models / "outcome").mkdir(parents=True)
    blob = b"not a real model"
    (models / "outcome" / "model.joblib").write_bytes(blob)
    manifest = tmp_path / "models_manifest.json"
    manifest.write_text(json.dumps({"artefacts": [{
        "name": "outcome", "path": "outcome/model.joblib",
        "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}]}),
        encoding="utf-8")
    return models, manifest


def test_verify_only_writes_the_manifest_the_app_loads(tmp_path, monkeypatch):
    fm = _module()
    models, manifest = _fake(tmp_path)
    monkeypatch.setattr(fm, "MANIFEST", manifest)
    monkeypatch.setattr(sys, "argv", ["fetch_models.py", "--verify-only", "--dest", str(models)])
    fm.main()
    written = models / "MANIFEST.json"
    assert written.exists()
    assert json.loads(written.read_text(encoding="utf-8")) == json.loads(
        manifest.read_text(encoding="utf-8"))

    sys.path.insert(0, str(ROOT / "src"))
    from bima.api.models import LocalProvider
    ok, why = LocalProvider(models).verify("outcome")
    assert ok, why


def test_a_mismatched_file_writes_no_manifest(tmp_path, monkeypatch):
    fm = _module()
    models, manifest = _fake(tmp_path)
    (models / "outcome" / "model.joblib").write_bytes(b"tampered")
    monkeypatch.setattr(fm, "MANIFEST", manifest)
    monkeypatch.setattr(sys, "argv", ["fetch_models.py", "--verify-only", "--dest", str(models)])
    try:
        fm.main()
    except SystemExit as stop:
        assert stop.code != 0
    assert not (models / "MANIFEST.json").exists()
