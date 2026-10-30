"""Host-side checks for the Moexa OS image files (ADR 0016).

These check structure and syntax only; they cannot show that the settings
help on the board.
"""

from pathlib import Path
import shutil
import subprocess
import unittest

OS_DIR = Path(__file__).resolve().parents[1] / "Moexa_OS"
OVERLAY = OS_DIR / "overlay"


def sysctl_entries(path: Path) -> list[tuple[str, str]]:
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not key.strip() or not value.strip():
            raise ValueError(f"malformed sysctl line: {line!r}")
        entries.append((key.strip(), value.strip()))
    return entries


def unit_values(path: Path, key: str) -> list[str]:
    return [line.split("=", 1)[1] for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith(f"{key}=")]


class MoexaOsTests(unittest.TestCase):
    def test_sysctl_is_well_formed_and_unique(self):
        entries = sysctl_entries(OVERLAY / "etc/sysctl.d/90-moexa.conf")
        keys = [k for k, _ in entries]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn(("vm.swappiness", "0"), entries)

    def test_package_list_has_no_duplicates_or_desktop(self):
        lines = (OS_DIR / "build/packages.txt").read_text(encoding="utf-8").splitlines()
        packages = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
        self.assertEqual(len(packages), len(set(packages)))
        for package in packages:
            self.assertRegex(package, r"^[a-z0-9][a-z0-9+.-]+$")
        for heavy in ("xserver-xorg", "gnome-core", "task-desktop", "network-manager"):
            self.assertNotIn(heavy, packages)

    def test_services_point_at_overlay_files_and_order_correctly(self):
        units = OVERLAY / "etc/systemd/system"
        (tune_exec,) = unit_values(units / "moexa-tune.service", "ExecStart")
        self.assertTrue((OVERLAY / tune_exec.lstrip("/")).is_file())
        engine = units / "moexa-engine.service"
        self.assertIn("moexa-tune.service", " ".join(unit_values(engine, "After")))
        self.assertEqual(unit_values(engine, "LimitMEMLOCK"), ["infinity"])

    def test_shell_scripts_parse(self):
        sh = shutil.which("sh")
        if sh is None:
            self.skipTest("no POSIX shell on this host")
        for script in (OS_DIR / "build/mkrootfs.sh", OS_DIR / "build/boot-check.sh",
                       OS_DIR / "build/install-overlay.sh",
                       OVERLAY / "usr/local/sbin/moexa-tune"):
            self.assertTrue(script.read_text(encoding="utf-8").startswith("#!/bin/sh\n"))
            subprocess.run([sh, "-n", str(script)], check=True)

    def test_image_files_use_unix_line_endings(self):
        # A carriage return breaks shell scripts and config files on Linux
        # ("set: Illegal option -" in the first Docker build).
        for path in OS_DIR.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"\r", path.read_bytes(), str(path))

    def test_malformed_sysctl_is_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.conf"
            bad.write_text("vm.swappiness\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                sysctl_entries(bad)


if __name__ == "__main__":
    unittest.main()
