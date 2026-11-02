"""Exercise copied Python packages and research assets from an unrelated directory."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def verify(app):
    resources = app / "Contents/Resources"
    paths = json.loads((resources / "paths.json").read_text())
    assert all(not Path(value).is_absolute() for value in paths.values())
    root = resources / "runtime"
    source = Path(__file__).resolve().parent.parent
    assert not (root / "core-be-teramina-main/.env").exists()
    for path in root.rglob("*"):
        if path.is_symlink():
            assert not path.resolve().is_relative_to(source), path
    program = '''
import io, pathlib, sys
root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root / "core-be-teramina-main"))
from openpyxl import Workbook
from teramina.research.inputs import read_excel
from teramina.research.code_sandbox import run_agent
import numpy
assert pathlib.Path(numpy.__file__).is_relative_to(root)
book = Workbook()
book.active.append(["Cycle", "Day", "Weight"])
book.active.append(["bundle-test", 1, 2])
buffer = io.BytesIO()
book.save(buffer)
assert len(read_excel(buffer.getvalue(), "test.xlsx")[0]["rows"]) == 2
source = "def solve(task): return task['value'] * 2\\ndef propose(source, feedback, count, generation, seed): return []"
result, _ = run_agent(source, "solve", [{"value": 21}])
assert result == [42], result
print("PASS: bundled Python imports, Excel reader and isolated WASM computation")
'''
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run([str(resources / paths["python"]), "-I", "-c", program, str(root)],
                       cwd=directory, env={"HOME": str(Path.home()), "PATH": os.defpath, "LANG": "en_US.UTF-8"},
                       check=True, timeout=45)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
