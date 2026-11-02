from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desktop import runtime
from desktop import install


class LocalEnvironmentTests(unittest.TestCase):
    def test_cloud_config_is_overridden_and_secrets_survive_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "core-be-teramina-main").mkdir()
            (root / "core-be-teramina-main/.env").write_text(
                "MONGODB_URI=mongodb+srv://remote.example/cloud\nOPENAI_API_KEY=cloud-key\n"
                "GOOGLE_APPLICATION_CREDENTIALS=/cloud/key.json\n")
            with patch.object(runtime, "ROOT", root), patch.object(runtime, "DATA", root):
                first = runtime.environment()
                second = runtime.environment()
            self.assertEqual(first["MONGODB_URI"], "mongodb://127.0.0.1:28117/teramina_desktop")
            self.assertEqual(first["OPENAI_API_KEY"], "")
            self.assertEqual(first["GOOGLE_APPLICATION_CREDENTIALS"], "")
            self.assertEqual(first["DJANGO_SECRET_KEY"], second["DJANGO_SECRET_KEY"])
            self.assertEqual(first["JWT_SECRET_KEY"], second["JWT_SECRET_KEY"])
            self.assertEqual((root / "secrets.json").stat().st_mode & 0o777, 0o600)
            self.assertEqual(first["DJANGO_SETTINGS_MODULE"], "desktop.settings")

    def test_unlisted_shell_secrets_are_not_inherited(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runtime, "ROOT", Path(directory)), patch.object(runtime, "DATA", Path(directory)), \
                    patch.dict("os.environ", {"UNLISTED_CLOUD_API_KEY": "private"}):
                self.assertNotIn("UNLISTED_CLOUD_API_KEY", runtime.environment())


class InstallationTests(unittest.TestCase):
    def test_activation_retains_the_previous_app(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app, candidate = root / "Teramina.app", root / "candidate.app"
            app.mkdir()
            candidate.mkdir()
            (app / "version").write_text("previous")
            (candidate / "version").write_text("new")
            with patch.object(install, "APP", app):
                backup = install.activate(candidate)
            self.assertEqual((app / "version").read_text(), "new")
            self.assertEqual((backup / "version").read_text(), "previous")

    def test_failed_activation_restores_the_previous_app(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "Teramina.app"
            app.mkdir()
            (app / "version").write_text("previous")
            with patch.object(install, "APP", app):
                with self.assertRaises(FileNotFoundError):
                    install.activate(root / "missing-candidate.app")
            self.assertEqual((app / "version").read_text(), "previous")


if __name__ == "__main__":
    unittest.main()
