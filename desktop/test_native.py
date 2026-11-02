"""Native WebKit smoke test. Quit the installed app before running this test."""
import os
import argparse
import json
from pathlib import Path
import plistlib
import subprocess

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "desktop/dist/native-test"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--app", type=Path, default=Path.home() / "Applications/Teramina.app")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name in ("result.txt", "export.json", "workspace.png", "workspace.txt"):
        (OUTPUT / name).unlink(missing_ok=True)
    bundle = OUTPUT / "TeraminaTest.app/Contents"
    (bundle / "MacOS").mkdir(parents=True, exist_ok=True)
    (bundle / "Resources").mkdir(parents=True, exist_ok=True)
    resources = args.app / "Contents/Resources"
    paths = json.loads((resources / "paths.json").read_text())
    if not Path(paths["runtime"]).is_absolute():
        from test_bundle import verify
        verify(args.app)
    (bundle / "Resources/paths.json").write_text(json.dumps({key: str(resources / value) for key, value in paths.items()}))
    with (bundle / "Info.plist").open("wb") as stream:
        plistlib.dump({"CFBundleExecutable": "TeraminaTest", "CFBundleIdentifier": "local.teramina.test",
                      "CFBundleName": "Teramina Test", "CFBundlePackageType": "APPL",
                      "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}}, stream)
    executable = bundle / "MacOS/TeraminaTest"
    subprocess.run(["swiftc", str(ROOT / "desktop/Teramina.swift"),
                    str(ROOT / "desktop/tests/main.swift"), "-o", str(executable),
                    "-framework", "Cocoa", "-framework", "WebKit"], check=True)
    env = {**os.environ, "TERAMINA_TEST_OUTPUT": str(OUTPUT)}
    subprocess.run([str(executable)], env=env, check=True, timeout=150)
    result = (OUTPUT / "result.txt").read_text()
    print(result)
    if not result.startswith("PASS:"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
