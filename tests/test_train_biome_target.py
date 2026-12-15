import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(*args):
    return subprocess.run(
        [sys.executable, str(ROOT / "tools" / "train_biome_models.py"), *args],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )


def test_legacy_woody_target_requires_explicit_opt_in():
    proc = _run(
        "--ifn", "nao_existe.csv", "--maraca", "nao_existe.csv",
        "--cells", "nao_existe.csv", "--out-dir", "nao_existe_out",
        "--target", "agb_mg_ha",
    )
    assert proc.returncode != 0
    output = proc.stdout + proc.stderr
    assert "lenhoso legado" in output
    assert "--allow-woody-target" in output


def test_default_target_help_is_total():
    proc = _run("--help")
    assert proc.returncode == 0
    output = proc.stdout + proc.stderr
    assert "default: agb_total_mg_ha" in output
