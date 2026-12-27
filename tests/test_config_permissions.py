"""The sign-in file is private from the moment it exists."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from zaff import config


@unittest.skipIf(os.name == "nt", "POSIX permissions")
class ConfigPermissions(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(os.umask, os.umask(0))  # the loosest umask: nothing hidden by it

    def test_private_while_being_written_and_after(self):
        modes = []
        real_dump = config.json.dump

        def dump(payload, f, **kw):
            modes.append(stat.S_IMODE(os.fstat(f.fileno()).st_mode))
            real_dump(payload, f, **kw)

        with mock.patch.object(config.json, "dump", dump):
            config.Config(access_token="secret").save()
        self.assertEqual(modes, [0o600])
        self.assertEqual(stat.S_IMODE(config.config_path().stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(config.config_dir().stat().st_mode), 0o700)
        self.assertEqual(config.Config.load().access_token, "secret")

    def test_a_failed_save_keeps_the_old_file_and_leaves_no_copy(self):
        config.Config(access_token="old").save()
        with mock.patch.object(config.json, "dump", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                config.Config(access_token="new").save()
        self.assertEqual(config.Config.load().access_token, "old")
        self.assertEqual([p.name for p in Path(config.config_dir()).iterdir()], ["config.json"])


if __name__ == "__main__":
    unittest.main()
