import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import kitsune_oc_auxiliary as app

FIXTURE = {
    "Kernel": {"Add": [
        {"BundlePath": "Lilu.kext", "Enabled": True},
        {"BundlePath": "WhateverGreen.kext", "Enabled": True},
    ]},
    "ACPI": {"Add": [{"Path": "SSDT-EC.aml", "Enabled": True}]},
    "Misc": {"Security": {"SecureBootModel": "Disabled"}},
    "NVRAM": {"Add": {app.NVRAM_GUID: {
        "boot-args": "-v", "csr-active-config": bytes.fromhex("030a0000")}}},
    "PlatformInfo": {"Generic": {"SystemProductName": "MacPro6,1"}},
}


class TestAuxiliary(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.config = Path(self.td.name) / "config.plist"
        with open(self.config, "wb") as f:
            plistlib.dump(FIXTURE, f)

    def tearDown(self):
        self.td.cleanup()

    def test_summarize(self):
        s = app.summarize(app.load_config(self.config))
        self.assertEqual(s["smbios"], "MacPro6,1")
        self.assertEqual(s["boot_args"], "-v")
        self.assertEqual(len(s["kexts"]), 2)

    def test_set_boot_args_with_backup(self):
        cfg = app.load_config(self.config)
        app.set_boot_args(cfg, "-v keepsyms=1")
        bak = app.save_config(self.config, cfg)
        self.assertTrue(Path(bak).is_file())
        self.assertIn(".bak-", str(bak))
        s = app.summarize(app.load_config(self.config))
        self.assertEqual(s["boot_args"], "-v keepsyms=1")

    def test_toggle_kext(self):
        cfg = app.load_config(self.config)
        app.toggle_entry(cfg, "Kernel", "BundlePath", "WhateverGreen", False)
        s = app.summarize(cfg)
        self.assertIn(("WhateverGreen.kext", False), s["kexts"])
        with self.assertRaises(ValueError):
            app.toggle_entry(cfg, "Kernel", "BundlePath", "NoSuch", True)

    def test_csr_preset(self):
        cfg = app.load_config(self.config)
        app.set_csr_preset(cfg, "enabled")
        s = app.summarize(cfg)
        self.assertEqual(s["csr_active_config"], "00000000")
        with self.assertRaises(ValueError):
            app.set_csr_preset(cfg, "bogus")

    def test_cli_show(self):
        self.assertEqual(app.main(["show", str(self.config)]), 0)


if __name__ == "__main__":
    unittest.main()
