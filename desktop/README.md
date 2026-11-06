# Teramina on this Mac

This first desktop version runs the React UI inside a native macOS WebKit window,
with Django, MongoDB, Redis, a Celery worker and Celery beat on the same computer.
Open `~/Applications/Teramina.app`. Closing the window or pressing Command-Q stops
the services. Reopening preserves the database and creates a fresh owner session.

Research JSON exports open the native Mac Save dialog. Choose a destination or
cancel; replacing an existing file happens only after the download finishes.
Failed downloads display an error and preserve the previous file.

The installed app includes its own backend source, Python packages, frontend assets,
MongoDB, Redis and Node binaries. It no longer reads these from this repository.
It is built for this computer, not a portable installer: its Python interpreter
and some native libraries still use this Mac's Homebrew installation. Keep that
Python installation available. The repository is needed only for development and
rebuilding, not for normal use. To install an update:

```sh
core-be-teramina-main/.venv/bin/python desktop/install.py
```

The installer stages a new app, moves it to test relocation, quits the running
app, and runs native UI/export checks against the staged runtime. Only a passing
candidate replaces `~/Applications/Teramina.app`. The previous app is retained as
`~/Applications/Teramina.previous-<timestamp>.app`. The database stays in Application
Support throughout. A failed filesystem replacement automatically restores the
previous app. To roll back later, quit Teramina, move the current app aside and
rename the chosen previous app to `Teramina.app`. App rollback does not roll back
database contents or substitute for a data backup.
Older development-linked backups still require the repository that built them.

## Local data and access

All desktop data is stored in `~/Library/Application Support/Teramina/`:

- `mongo/`: persistent MongoDB database, named `teramina_desktop`.
- `redis/`: persistent background-job queue.
- `uploads/`: files saved using Django's default storage API.
- `secrets.json`: generated Django and JWT secrets; keep these private.
- `*.log`: launcher and individual service logs.

The app creates `owner@teramina.local` automatically and uses the existing signed
access/refresh-token implementation. It does not require Firebase sign-in or use
the development-token bypass. The Mac account is the access boundary; this is a
single-user local installation. MongoDB and Redis listen only on loopback, without
separate database passwords. Other processes on this Mac can access them.

Services use dedicated loopback ports: frontend 15173, API 18000, MongoDB 28117,
Redis 16379. Startup fails if any of these ports is already occupied. It does not
reuse or stop unrelated services. Logs explain startup failures.

The desktop database starts empty. Existing development or cloud data is not
copied automatically. Import Excel data in the research workspace. For a full
backup, quit Teramina and copy the entire Application Support/Teramina directory.
Restore only while the app is closed, retaining the database version compatibility
of the original installation. Removing the app does not delete its data.

## Scope of this first version

Local research, spreadsheet processing and numerical calculations run locally.
The desktop build skips Firebase initialization, disables analytics configuration,
and excludes the web service worker. The launcher ignores the backend's existing
cloud configuration. Google Sheets, cloud uploads, hosted AI and other external
integrations are not configured in this version; they still need internet access
and a subsequent explicit desktop integration setup. Django default-storage uploads
are local; older features that call cloud storage directly are not converted.

The app uses Django's local server, with desktop-only settings and DEBUG disabled.
It is intended for personal use on this Mac, not network hosting. A signed,
fully portable application and automatic updates are subsequent packaging work.
Bundled database binaries are updated by rebuilding the app.

## Dependencies and rebuilding

Building requires the existing backend `.venv`, frontend `node_modules`, Yarn,
Xcode Command Line Tools (`swiftc`), Node, MongoDB and Redis. At least 2 GB free disk
space is required to stage the candidate. The installed runtime uses bundle-relative
paths; launching from Finder does not depend on shell startup files. Local `.env`
files and credentials are excluded; inherited shell credentials are discarded.

The installer copies packages from the backend `.venv`. Prepare that environment
with Python 3.11 and `pip install --require-hashes -r requirements-dev.lock`, following
the [local development guide](../LOCAL_DEVELOPMENT.md), before rebuilding. Use a
fresh environment when matching the lock exactly; installing over an existing one
does not remove extra packages. Repository changes take effect in the installed
app only after rebuilding and installing it.

On this Intel macOS 12 machine MongoDB 7.0.45 runs successfully. MongoDB's current
documentation lists newer macOS versions as supported; this older OS is a local
compatibility setup, not an upstream-supported deployment:
[MongoDB macOS installation](https://www.mongodb.com/docs/v7.0/tutorial/install-mongodb-on-os-x/).

MongoDB was installed from the official `mongodb/brew` tap, without database tools
or mongosh. Redis 7.2.16 was built locally to avoid Homebrew's newer toolchain:

```sh
mkdir -p desktop/dist/deps
curl -fL https://download.redis.io/releases/redis-7.2.16.tar.gz -o desktop/dist/deps/redis.tar.gz
tar -xzf desktop/dist/deps/redis.tar.gz -C desktop/dist/deps
make -C desktop/dist/deps/redis-7.2.16 -j2 redis-server
core-be-teramina-main/.venv/bin/python desktop/install.py
```

The installer prefers a `redis-server` on PATH and otherwise uses this local build.
It does not start Homebrew services or register login items.

## Verification

```sh
core-be-teramina-main/.venv/bin/python -m unittest desktop.test_runtime -v
# Quit Teramina first; this test starts and stops the same local services.
core-be-teramina-main/.venv/bin/python desktop/test_native.py
```

For runtime diagnostics, launch the installed `Contents/Resources/runtime/desktop/runtime.py`
using `Contents/Resources/runtime/core-be-teramina-main/.venv/bin/python` and
check `http://127.0.0.1:18000/health/`. Stop it before opening the Mac app. Never
publish `ready.json`, which temporarily contains the desktop session credentials.

Verified on this Mac: native Swift compilation, desktop frontend production build,
configuration isolation test, authenticated profile and research API access,
unauthenticated rejection, Excel import, persistence across app restart, native
launch issuing workspace requests, and normal quit releasing all four service
ports. The temporary imported workbook was removed after verification. Native
WebKit verification also covers research-workspace rendering, Blob JSON export,
replacement of an existing export, cancellation preserving that file, and cleanup
of temporary downloads. Screenshots and test output are in
`desktop/dist/native-test/`. The test automates the save destination; the normal
app displays an NSSavePanel. Other export formats and cloud integrations have not
been verified.

Packaging verification also imports the copied Python packages in isolated mode
from an unrelated working directory, reads a generated Excel workbook, executes a
small calculation inside the bundled WASM sandbox, and rejects symlinks back into
the repository. Installation tests cover retaining the previous app and restoring
it if replacement fails.
