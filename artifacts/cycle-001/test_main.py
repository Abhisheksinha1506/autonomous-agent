import subprocess, sys, pathlib

def test_main_runs():
    here = pathlib.Path(__file__).parent
    r = subprocess.run([sys.executable, "main.py"], cwd=here,
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
