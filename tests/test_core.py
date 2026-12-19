# -*- coding: utf-8 -*-
"""Unit tests for AtmoStudio core logic."""

from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from atmostudio.app_config import ASSETS_DIR, DEFAULT_REPOS, load_preset_text, resolve_base_dirs
from atmostudio.check_deps import ensure_dependencies, find_missing_packages, parse_requirement_names
from atmostudio.env_bootstrap import _is_windows_store_stub, find_missing_packages_for_python, install_packages_for_python
import bump_version
from atmostudio.custom_assets import (
    convert_to_bootlogo,
    convert_to_hekate_background,
    convert_to_hekate_icon,
    list_custom_config_items,
    remove_custom_config_item,
    render_hekate_ipl_ini,
    save_custom_config_content,
)
from atmostudio.github_client import ReleaseAsset, ReleaseInfo, load_releases_cache, save_releases_cache
from atmostudio.packager import (
    UpdateProtectionOptions,
    ZipUpdateSelection,
    build_pure_pack,
    classify_zip_entry,
    is_protected_path,
    update_tf_card,
    update_tf_from_pack_zip,
    write_manifest,
)
from atmostudio.tf_detector import eject_tf_drive, inspect_tf_card


class TestAtmoStudioCore(unittest.TestCase):
    def test_assets_exist(self) -> None:
        self.assertTrue((ASSETS_DIR / "atmostudio.ico").is_file())
        self.assertTrue((ASSETS_DIR / "atmostudio.png").is_file())

    def test_dependency_parser(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            req = Path(tmp) / "requirements.txt"
            req.write_text("# comment\n\nrequests>=2.31.0  # inline\nPillow==10.0.0\n", encoding="utf-8")
            self.assertEqual(parse_requirement_names(req), ["requests", "Pillow"])
        self.assertEqual(find_missing_packages(), [])

    def test_presets_load(self) -> None:
        self.assertIn("atmosphere", DEFAULT_REPOS)
        self.assertIn("hekate", DEFAULT_REPOS)
        self.assertIn("sys_patch", DEFAULT_REPOS)
        self.assertIn("[config]", load_preset_text("hekate_ipl.ini.tpl"))
        self.assertIn("nintendo", load_preset_text("hosts_default.txt"))

    def test_protected_paths(self) -> None:
        opts = UpdateProtectionOptions()
        self.assertTrue(is_protected_path("bootloader/hekate_ipl.ini", opts))
        self.assertTrue(is_protected_path("atmosphere/config/system_settings.ini", opts))
        self.assertTrue(is_protected_path("atmosphere/hosts/default.txt", opts))
        self.assertTrue(is_protected_path("config/tesla/config.ini", opts))
        self.assertTrue(is_protected_path("atmosphere/contents/010000000007E51A/exefs.nsp", opts))
        self.assertFalse(is_protected_path("atmosphere/contents/420000000000000B/exefs.nsp", opts, allow_sys_patch_id=True))
        self.assertFalse(is_protected_path("atmosphere/package3", opts))
        self.assertFalse(is_protected_path("bootloader/sys/nyx.bin", opts))
        self.assertFalse(is_protected_path("switch/daybreak.nro", opts))

        skip_sw = UpdateProtectionOptions(skip_switch_dir=True)
        self.assertTrue(is_protected_path("switch/daybreak.nro", skip_sw))

    def test_update_tf_preserves_gdb_config_and_hosts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            tf = tmp_dir / "tf"
            (tf / "atmosphere" / "config").mkdir(parents=True)
            (tf / "atmosphere" / "hosts").mkdir(parents=True)
            (tf / "atmosphere" / "contents" / "0100123456780000").mkdir(parents=True)

            gdb_cfg = "[atmosphere]\nenable_htc=u8!0x1\ndebug_mode=u8!0x1\n"
            hosts_txt = "127.0.0.1 *nintendo.*\n"
            (tf / "atmosphere" / "config" / "system_settings.ini").write_text(gdb_cfg, encoding="utf-8")
            (tf / "atmosphere" / "hosts" / "emummc.txt").write_text(hosts_txt, encoding="utf-8")
            (tf / "atmosphere" / "contents" / "0100123456780000" / "cheat.txt").write_text("KEEP", encoding="utf-8")
            (tf / "atmosphere" / "package3").write_bytes(b"OLD_AMS")

            ams_zip = tmp_dir / "ams.zip"
            with zipfile.ZipFile(ams_zip, "w") as z:
                z.writestr("atmosphere/package3", b"NEW_AMS")
                z.writestr("atmosphere/config/system_settings.ini", b"OVERWRITE_BAD")
                z.writestr("atmosphere/hosts/emummc.txt", b"OVERWRITE_BAD")
                z.writestr("atmosphere/contents/0100123456780000/cheat.txt", b"OVERWRITE_BAD")

            sp_zip = tmp_dir / "sp.zip"
            with zipfile.ZipFile(sp_zip, "w") as z:
                z.writestr("atmosphere/contents/420000000000000B/exefs.nsp", b"NEW_SP")

            update_tf_card(
                tf_root=tf,
                versions_to_record={"atmosphere": "1.8.0", "sys_patch": "v1.5.5"},
                atmosphere_zip=ams_zip,
                sys_patch_zip=sp_zip,
                do_backup=True,
                backup_base_dir=tmp_dir / "backups",
                protection=UpdateProtectionOptions(),
            )
            self.assertEqual((tf / "atmosphere" / "package3").read_bytes(), b"NEW_AMS")
            self.assertEqual((tf / "atmosphere" / "config" / "system_settings.ini").read_text(encoding="utf-8"), gdb_cfg)
            self.assertEqual((tf / "atmosphere" / "hosts" / "emummc.txt").read_text(encoding="utf-8"), hosts_txt)
            self.assertEqual((tf / "atmosphere" / "contents" / "0100123456780000" / "cheat.txt").read_text(encoding="utf-8"), "KEEP")
            self.assertEqual((tf / "atmosphere" / "contents" / "420000000000000B" / "exefs.nsp").read_bytes(), b"NEW_SP")

    def test_classify_zip_entry_and_whitelist_update(self) -> None:
        self.assertEqual(classify_zip_entry("atmosphere/package3"), "atmo_core")
        self.assertEqual(classify_zip_entry("hbmenu.nro"), "atmo_core")
        self.assertEqual(classify_zip_entry("bootloader/sys/nyx.bin"), "hekate_core")
        self.assertEqual(classify_zip_entry("hekate_ctcaer_6.2.2.bin"), "hekate_core")
        self.assertEqual(classify_zip_entry("bootloader/payloads/fusee.bin"), "payloads")
        self.assertEqual(classify_zip_entry("payload.bin"), "payloads")
        self.assertEqual(classify_zip_entry("bootloader/hekate_ipl.ini"), "boot_style")
        self.assertEqual(classify_zip_entry("bootloader/bootlogo.bmp"), "boot_style")
        self.assertEqual(classify_zip_entry("atmosphere/contents/420000000000000B/exefs.nsp"), "sys_patch")
        self.assertEqual(classify_zip_entry("atmosphere/contents/0100123456780000/cheat.txt"), "other_contents")
        self.assertEqual(classify_zip_entry("atmosphere/hosts/default.txt"), "hosts")
        self.assertEqual(classify_zip_entry("atmosphere/config/system_settings.ini"), "configs")
        self.assertEqual(classify_zip_entry("switch/DBI.nro"), "switch_apps")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            tf = tmp_dir / "tf"
            (tf / "atmosphere" / "config").mkdir(parents=True)
            (tf / "atmosphere" / "hosts").mkdir(parents=True)
            (tf / "atmosphere" / "contents" / "0100123456780000").mkdir(parents=True)
            (tf / "bootloader").mkdir(parents=True)
            (tf / "switch").mkdir(parents=True)

            (tf / "atmosphere" / "package3").write_bytes(b"OLD_AMS")
            (tf / "atmosphere" / "config" / "system_settings.ini").write_text("GDB_KEEP", encoding="utf-8")
            (tf / "atmosphere" / "hosts" / "emummc.txt").write_text("HOSTS_KEEP", encoding="utf-8")
            (tf / "atmosphere" / "contents" / "0100123456780000" / "mod.bin").write_bytes(b"MOD_KEEP")
            (tf / "bootloader" / "hekate_ipl.ini").write_text("IPL_KEEP", encoding="utf-8")
            (tf / "switch" / "DBI.nro").write_bytes(b"DBI_KEEP")

            pack_zip = tmp_dir / "pack.zip"
            with zipfile.ZipFile(pack_zip, "w") as z:
                z.writestr("atmosphere/package3", b"NEW_AMS")
                z.writestr("bootloader/sys/nyx.bin", b"NEW_NYX")
                z.writestr("bootloader/payloads/fusee.bin", b"NEW_FUSEE")
                z.writestr("payload.bin", b"NEW_PAYLOAD")
                z.writestr("atmosphere/contents/420000000000000B/exefs.nsp", b"NEW_SP")
                z.writestr("atmosphere/config/system_settings.ini", b"BAD_OVERWRITE")
                z.writestr("atmosphere/hosts/emummc.txt", b"BAD_OVERWRITE")
                z.writestr("atmosphere/contents/0100123456780000/mod.bin", b"BAD_OVERWRITE")
                z.writestr("bootloader/hekate_ipl.ini", b"BAD_OVERWRITE")
                z.writestr("switch/DBI.nro", b"BAD_OVERWRITE")

            _bak, updated_n, skipped_n = update_tf_from_pack_zip(
                tf_root=tf,
                pack_zip=pack_zip,
                selection=ZipUpdateSelection(),  # default safe core whitelist
                do_backup=True,
                backup_base_dir=tmp_dir / "backups",
            )
            self.assertEqual(updated_n, 5)
            self.assertEqual(skipped_n, 5)
            self.assertEqual((tf / "atmosphere" / "package3").read_bytes(), b"NEW_AMS")
            self.assertEqual((tf / "bootloader" / "sys" / "nyx.bin").read_bytes(), b"NEW_NYX")
            self.assertEqual((tf / "payload.bin").read_bytes(), b"NEW_PAYLOAD")
            self.assertEqual((tf / "atmosphere" / "contents" / "420000000000000B" / "exefs.nsp").read_bytes(), b"NEW_SP")
            self.assertEqual((tf / "atmosphere" / "config" / "system_settings.ini").read_text(encoding="utf-8"), "GDB_KEEP")
            self.assertEqual((tf / "atmosphere" / "hosts" / "emummc.txt").read_text(encoding="utf-8"), "HOSTS_KEEP")
            self.assertEqual((tf / "atmosphere" / "contents" / "0100123456780000" / "mod.bin").read_bytes(), b"MOD_KEEP")
            self.assertEqual((tf / "bootloader" / "hekate_ipl.ini").read_text(encoding="utf-8"), "IPL_KEEP")
            self.assertEqual((tf / "switch" / "DBI.nro").read_bytes(), b"DBI_KEEP")

            # Verify stale custom background is removed when update_boot_style=True and pack_zip has no background.bmp
            (tf / "bootloader" / "res").mkdir(parents=True, exist_ok=True)
            (tf / "bootloader" / "res" / "background.bmp").write_bytes(b"OLD_BG")
            update_tf_from_pack_zip(
                tf_root=tf,
                pack_zip=pack_zip,
                selection=ZipUpdateSelection(update_boot_style=True),
                do_backup=False,
            )
            self.assertFalse((tf / "bootloader" / "res" / "background.bmp").exists())

            # Verify strip_nosigchk removes kip1patch=nosigchk from hekate_ipl.ini
            (tf / "bootloader" / "hekate_ipl.ini").write_text("[CFW]\nfss0=atmosphere/package3\nkip1patch=nosigchk\n", encoding="utf-8")
            update_tf_from_pack_zip(
                tf_root=tf,
                pack_zip=pack_zip,
                selection=ZipUpdateSelection(update_sys_patch=False, strip_nosigchk=True),
                do_backup=False,
            )
            self.assertNotIn("kip1patch=nosigchk", (tf / "bootloader" / "hekate_ipl.ini").read_text(encoding="utf-8"))

            # Verify checking update_switch_apps & update_other_contents cleans old items (replacing instead of adding)
            (tf / "switch" / "OLD_APP.nro").write_bytes(b"OLD")
            (tf / "switch" / "prod.keys").write_bytes(b"KEYS_KEEP")
            (tf / "atmosphere" / "contents" / "OLD_TID_9999").mkdir(parents=True, exist_ok=True)
            (tf / "atmosphere" / "contents" / "OLD_TID_9999" / "exefs.nsp").write_bytes(b"OLD_MOD")
            pack_zip2 = tmp_dir / "pack2.zip"
            with zipfile.ZipFile(pack_zip2, "w") as z:
                z.writestr("switch/NEW_APP.nro", b"NEW_APP")
                z.writestr("atmosphere/contents/NEW_TID_1111/exefs.nsp", b"NEW_MOD")
            update_tf_from_pack_zip(
                tf_root=tf,
                pack_zip=pack_zip2,
                selection=ZipUpdateSelection(
                    update_atmo_core=False,
                    update_hekate_core=False,
                    update_sys_patch=False,
                    update_payloads=False,
                    update_switch_apps=True,
                    update_other_contents=True,
                ),
                do_backup=False,
            )
            self.assertFalse((tf / "switch" / "OLD_APP.nro").exists())
            self.assertFalse((tf / "switch" / "DBI.nro").exists())
            self.assertTrue((tf / "switch" / "NEW_APP.nro").is_file())
            self.assertEqual((tf / "switch" / "prod.keys").read_bytes(), b"KEYS_KEEP")
            self.assertFalse((tf / "atmosphere" / "contents" / "OLD_TID_9999").exists())
            self.assertTrue((tf / "atmosphere" / "contents" / "NEW_TID_1111" / "exefs.nsp").is_file())
            # sys-patch (420000000000000B) is preserved when update_sys_patch=False
            self.assertTrue((tf / "atmosphere" / "contents" / "420000000000000B" / "exefs.nsp").is_file())

            # Verify update_hosts & update_configs clean old files before writing
            (tf / "config" / "old_plugin").mkdir(parents=True, exist_ok=True)
            (tf / "config" / "old_plugin" / "old.ini").write_text("OLD", encoding="utf-8")
            pack_zip3 = tmp_dir / "pack3.zip"
            with zipfile.ZipFile(pack_zip3, "w") as z:
                z.writestr("atmosphere/hosts/default.txt", b"NEW_HOSTS")
                z.writestr("atmosphere/config/override_config.ini", b"NEW_CFG")
            update_tf_from_pack_zip(
                tf_root=tf,
                pack_zip=pack_zip3,
                selection=ZipUpdateSelection(
                    update_atmo_core=False,
                    update_hekate_core=False,
                    update_sys_patch=False,
                    update_payloads=False,
                    update_hosts=True,
                    update_configs=True,
                ),
                do_backup=False,
            )
            self.assertFalse((tf / "atmosphere" / "hosts" / "emummc.txt").exists())
            self.assertEqual((tf / "atmosphere" / "hosts" / "default.txt").read_bytes(), b"NEW_HOSTS")
            self.assertFalse((tf / "atmosphere" / "config" / "system_settings.ini").exists())
            self.assertFalse((tf / "config" / "old_plugin" / "old.ini").exists())
            self.assertEqual((tf / "atmosphere" / "config" / "override_config.ini").read_bytes(), b"NEW_CFG")

    def test_release_cache_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / "releases_cache.json"
            sample = {
                "atmosphere": ReleaseInfo(
                    key="atmosphere",
                    display_name="Atmosphère",
                    repo="Atmosphere-NX/Atmosphere",
                    tag_name="1.8.0",
                    published_at="2026-01-01",
                    html_url="https://github.com/Atmosphere-NX/Atmosphere",
                    main_asset=ReleaseAsset("atmosphere.zip", "https://example.com/a.zip", 1024),
                    etag='"abc123"',
                )
            }
            save_releases_cache(sample, cache_file=cache_file)
            loaded, updated_at = load_releases_cache(cache_file=cache_file)
            self.assertTrue(bool(updated_at))
            self.assertEqual(loaded["atmosphere"].tag_name, "1.8.0")
            self.assertEqual(loaded["atmosphere"].etag, '"abc123"')
            self.assertTrue(loaded["atmosphere"].from_cache)

    def test_custom_boot_images_and_ini(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = tmp_dir / "src.png"
            Image.new("RGB", (800, 600), (20, 40, 80)).save(src)

            bg = convert_to_hekate_background(src, tmp_dir / "background.bmp")
            icon = convert_to_hekate_icon(src, tmp_dir / "icon.bmp")
            logo = convert_to_bootlogo(src, tmp_dir / "bootlogo.bmp")

            with Image.open(bg) as im:
                self.assertEqual(im.size, (1280, 720))
            with Image.open(icon) as im:
                self.assertEqual(im.size, (192, 192))
            with Image.open(logo) as im:
                self.assertEqual(im.size, (720, 1280))

            ini = render_hekate_ipl_ini({"entry_fusee_name": "My CFW", "bootwait": 5})
            self.assertIn("[My CFW]", ini)
            self.assertIn("bootwait=5", ini)

    def test_tf_card_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "atmosphere" / "contents" / "0100000000001234" / "flags").mkdir(parents=True)
            (root / "atmosphere" / "package3").write_bytes(b"Atmosphere 1.8.0")
            (root / "atmosphere" / "contents" / "0100000000001234" / "flags" / "boot2.flag").write_bytes(b"")
            (root / "bootloader").mkdir(parents=True)
            (root / "bootloader" / "update.bin").write_bytes(b"hekate v6.2.2")
            (root / "bootloader" / "hekate_ipl.ini").write_text("[config]\n", encoding="utf-8")

            report = inspect_tf_card(root)
            self.assertTrue(report.is_valid_switch_sd)
            self.assertEqual(report.atmosphere.version, "1.8.0")
            self.assertEqual(report.hekate.version, "v6.2.2")
            self.assertTrue(report.has_hekate_ipl)
            self.assertEqual(report.contents_count, 1)
            self.assertEqual(report.boot2_modules, ["0100000000001234"])

            write_manifest(root, {"sys_patch": "v1.5.5"})
            (root / "atmosphere" / "contents" / "420000000000000B").mkdir(parents=True)
            (root / "atmosphere" / "contents" / "420000000000000B" / "exefs.nsp").write_bytes(b"dummy")
            report2 = inspect_tf_card(root)
            self.assertEqual(report2.sys_patch.version, "v1.5.5")

    def test_build_pack_with_custom_overlays(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            ams_zip = tmp_dir / "ams.zip"
            hek_zip = tmp_dir / "hek.zip"
            sp_zip = tmp_dir / "sp.zip"
            with zipfile.ZipFile(ams_zip, "w") as z:
                z.writestr("atmosphere/package3", b"AMS")
            with zipfile.ZipFile(hek_zip, "w") as z:
                z.writestr("hekate_ctcaer_6.2.2.bin", b"HEK")
            with zipfile.ZipFile(sp_zip, "w") as z:
                z.writestr("atmosphere/contents/420000000000000B/exefs.nsp", b"SP")

            sw_dir = tmp_dir / "custom_switch"
            sw_dir.mkdir()
            (sw_dir / "DBI.nro").write_bytes(b"NRO")

            ct_dir = tmp_dir / "custom_contents"
            (ct_dir / "420000000007E51A").mkdir(parents=True)
            (ct_dir / "420000000007E51A" / "exefs.nsp").write_bytes(b"OVL")

            pl_dir = tmp_dir / "custom_payloads"
            pl_dir.mkdir()
            (pl_dir / "Lockpick_RCM.bin").write_bytes(b"LOCKPICK")

            cfg_dir = tmp_dir / "custom_configs"
            cfg_content = "[atmosphere]\nenable_am_debug_mode = u8!0x1\nenable_htc = u8!0x0\nenable_standalone_gdbstub = u8!0x1\n"
            cfg_path = save_custom_config_content("test_preset.ini", cfg_content, base_dir=cfg_dir, alias="Test GDB", enabled=True)
            self.addCleanup(lambda: remove_custom_config_item("test_preset.ini", base_dir=cfg_dir))
            self.assertFalse(cfg_path.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertTrue(any(it.name == "test_preset.ini" and it.enabled for it in list_custom_config_items(cfg_dir)))

            pack_dir, zip_out = build_pure_pack(
                output_base_dir=tmp_dir / "out",
                versions={"atmosphere": "1.8.0", "hekate": "v6.2.2", "sys_patch": "v1.5.5"},
                atmosphere_zip=ams_zip,
                fusee_bin=None,
                hekate_zip=hek_zip,
                sys_patch_zip=sp_zip,
                create_zip_archive=False,
                include_custom_switch=True,
                custom_switch_dir=sw_dir,
                include_custom_contents=True,
                custom_contents_dir=ct_dir,
                include_custom_payloads=True,
                custom_payloads_dir=pl_dir,
                include_custom_configs=True,
                custom_configs_dir=cfg_dir,
            )
            self.assertIsNone(zip_out)
            self.assertTrue((pack_dir / "switch" / "DBI.nro").is_file())
            self.assertTrue((pack_dir / "atmosphere" / "contents" / "420000000007E51A" / "exefs.nsp").is_file())
            self.assertTrue((pack_dir / "bootloader" / "payloads" / "Lockpick_RCM.bin").is_file())
            self.assertEqual((pack_dir / "atmosphere" / "config" / "test_preset.ini").read_text(encoding="utf-8"), cfg_content)
            # Default hosts mode writes emummc.txt so SysNAND CFW can connect online
            self.assertTrue((pack_dir / "atmosphere" / "hosts" / "emummc.txt").is_file())
            self.assertFalse((pack_dir / "atmosphere" / "hosts" / "default.txt").exists())

    def test_resolve_base_dirs_frozen_and_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            meipass = tmp_dir / "_MEI123"
            exe_path = tmp_dir / "portable" / "AtmoStudio_v0.2.0.exe"
            bundle_root, project_root = resolve_base_dirs(frozen=True, meipass=meipass, executable=exe_path)
            self.assertEqual(bundle_root, meipass.resolve())
            self.assertEqual(project_root, exe_path.resolve().parent)

            src_mod = tmp_dir / "repo" / "src" / "atmostudio" / "app_config.py"
            src_bundle, src_proj = resolve_base_dirs(frozen=False, module_file=src_mod)
            self.assertEqual(src_bundle, (tmp_dir / "repo").resolve())
            self.assertEqual(src_proj, (tmp_dir / "repo").resolve())

    def test_bump_version_and_changelog(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            init_file = tmp_dir / "__init__.py"
            changelog_file = tmp_dir / "CHANGELOG.md"
            init_file.write_text('APP_NAME = "AtmoStudio"\nAPP_VERSION = "0.1.0"\n', encoding="utf-8")
            changelog_file.write_text("# Changelog\n\n## v0.1.0\n- init\n", encoding="utf-8")

            old_v, new_v = bump_version.bump_version(
                "patch", notes=["fix bug"], init_file=init_file, changelog_file=changelog_file, release_date="2026-12-19"
            )
            self.assertEqual((old_v, new_v), ("0.1.0", "0.1.1"))
            old_v, new_v = bump_version.bump_version(
                "minor", notes=["add feature"], init_file=init_file, changelog_file=changelog_file, release_date="2026-12-19"
            )
            self.assertEqual((old_v, new_v), ("0.1.1", "0.2.0"))
            old_v, new_v = bump_version.bump_version(
                "major", notes=["breaking"], init_file=init_file, changelog_file=changelog_file, release_date="2026-12-19"
            )
            self.assertEqual((old_v, new_v), ("0.2.0", "1.0.0"))
            self.assertIn('APP_VERSION = "1.0.0"', init_file.read_text(encoding="utf-8"))
            cl = changelog_file.read_text(encoding="utf-8")
            self.assertIn("## v1.0.0 (2026-12-19)", cl)
            self.assertIn("- breaking", cl)

            # dry-run does not modify file
            d_old, d_new = bump_version.bump_version("patch", init_file=init_file, changelog_file=changelog_file, dry_run=True)
            self.assertEqual((d_old, d_new), ("1.0.0", "1.0.1"))
            self.assertIn('APP_VERSION = "1.0.0"', init_file.read_text(encoding="utf-8"))

    def test_env_bootstrap_and_check_deps(self) -> None:
        self.assertTrue(_is_windows_store_stub(Path(r"C:\Users\A\AppData\Local\Microsoft\WindowsApps\python.exe")))
        self.assertFalse(_is_windows_store_stub(Path(r"C:\Program Files\Python312\python.exe")))

        with tempfile.TemporaryDirectory() as tmp:
            req = Path(tmp) / "reqs.txt"
            req.write_text("fakepkg>=1.0\n", encoding="utf-8")
            fake_py = Path(sys.executable)

            with mock.patch("atmostudio.env_bootstrap.subprocess.run") as mrun:
                mrun.return_value = mock.Mock(returncode=0, stdout='["fakepkg"]\n')
                self.assertEqual(find_missing_packages_for_python(fake_py, req), ["fakepkg"])

                mrun.return_value = mock.Mock(returncode=0)
                self.assertTrue(install_packages_for_python(fake_py, req))
                args = mrun.call_args[0][0]
                self.assertEqual(args, [str(fake_py), "-m", "pip", "install", "-r", str(req)])

            with mock.patch("atmostudio.check_deps.sys.frozen", True, create=True):
                self.assertEqual(ensure_dependencies(req), 0)

    def test_eject_tf_drive_validation_and_verify(self) -> None:
        ok, msg = eject_tf_drive("not-a-drive")
        self.assertFalse(ok)
        self.assertIn("无效", msg)

        with mock.patch("atmostudio.tf_detector._is_drive_accessible", side_effect=[True, False]):
            with mock.patch("atmostudio.tf_detector._eject_via_win32", return_value=(True, "")):
                ok, msg = eject_tf_drive("Z:\\")
                self.assertTrue(ok)
                self.assertIn("Z:\\", msg)

        with mock.patch("atmostudio.tf_detector._is_drive_accessible", return_value=True):
            with mock.patch("atmostudio.tf_detector._eject_via_win32", return_value=(False, "locked")):
                with mock.patch("atmostudio.tf_detector._eject_via_shell"):
                    with mock.patch("time.sleep"):
                        ok, msg = eject_tf_drive("Z:\\")
                        self.assertFalse(ok)
                        self.assertIn("locked", msg)


if __name__ == "__main__":
    unittest.main()
