import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import server
from core.config import load_config, resolve_api_key, save_config
from core.coworker import (
    analyze_project_folder,
    apply_file_change,
    build_coworker_messages,
    preview_file_diff,
    read_workspace_file,
    run_workspace_verification,
)
from core.mcp_registry import list_mcp_servers
from core.providers import route_chat
from database import db


class TestCoreConfigAndMCP(unittest.TestCase):
    def test_load_and_save_config_temp(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "iniya.config.json"
            default_cfg = load_config(cfg_path)
            self.assertEqual(default_cfg["execution_mode"], "local")

            updated = save_config({"execution_mode": "hybrid"}, cfg_path)
            self.assertEqual(updated["execution_mode"], "hybrid")
            self.assertEqual(load_config(cfg_path)["execution_mode"], "hybrid")

            with self.assertRaises(ValueError):
                save_config({"execution_mode": "invalid"}, cfg_path)

    def test_resolve_api_key_uses_env(self):
        with patch.dict(os.environ, {"TEST_INIYA_KEY": "secret-val"}):
            self.assertEqual(resolve_api_key({"api_key_env": "TEST_INIYA_KEY"}), "secret-val")

    def test_mcp_servers_listed(self):
        servers = list_mcp_servers()
        names = {s["name"] for s in servers}
        self.assertTrue({"filesystem", "sqlite", "git"}.issubset(names))


class TestFolderAnalyzerAndRouting(unittest.TestCase):
    def test_analyze_current_workspace(self):
        report = analyze_project_folder(Path(__file__).resolve().parent.parent)
        self.assertIn("Python", report["detected_stacks"])
        self.assertIn("Rust / Tauri", report["detected_stacks"])
        self.assertIn("app.py", report["entrypoints"])
        self.assertGreater(report["total_files"], 5)

    def test_analyze_flags_missing_gitignore_and_backups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text("print('hi')\n", encoding="utf-8")
            (root / "old_backup.py").write_text("# old\n", encoding="utf-8")
            report = analyze_project_folder(root)
            titles = {f["title"] for f in report["findings"]}
            self.assertIn("Missing .gitignore", titles)
            self.assertIn("Backup Python files inside source tree", titles)

    def test_local_mode_blocks_online_provider(self):
        cfg = load_config()
        cfg["execution_mode"] = "local"
        with self.assertRaises(RuntimeError):
            route_chat([{"role": "user", "content": "hello"}], provider_name="anthropic", config=cfg)

    def test_build_coworker_messages(self):
        msgs = build_coworker_messages("Restructure modules", workflow="restructure")
        self.assertEqual(msgs[0]["role"], "system")
        self.assertIn("Restructure modules", msgs[1]["content"])

    def test_file_diff_apply_backup_verify_and_traversal_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "hello.py"
            target.write_text("print('v1')\n", encoding="utf-8")

            with self.assertRaises(PermissionError):
                read_workspace_file(root, "../outside.txt")

            diff_res = preview_file_diff(root, "hello.py", "print('v2')\n")
            self.assertTrue(diff_res["has_changes"])
            self.assertIn("-print('v1')", diff_res["diff"])
            self.assertIn("+print('v2')", diff_res["diff"])

            apply_res = apply_file_change(root, "hello.py", "print('v2')\n")
            self.assertTrue(apply_res["written"])
            self.assertIsNotNone(apply_res["backup_path"])
            self.assertTrue(Path(apply_res["backup_path"]).is_file())
            self.assertEqual(read_workspace_file(root, "hello.py")["content"], "print('v2')\n")

            verify_res = run_workspace_verification(root)
            self.assertTrue(verify_res["passed"])


class TestBackendDispatcher(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "api_test.db"
        self.patcher = patch.object(db, "DB_PATH", self.db_path)
        self.patcher.start()
        db.init_db()

    def tearDown(self):
        self.patcher.stop()
        self._tmp.cleanup()

    def test_health_tasks_and_analyze_endpoints(self):
        code, health = server.handle_api_request("GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertEqual(health["status"], "ok")

        code, created = server.handle_api_request("POST", "/api/tasks", {"title": "Build INIYA UI"})
        self.assertEqual(code, 201)
        self.assertEqual(created["counts"]["total"], 1)

        code, analysis = server.handle_api_request(
            "POST", "/api/workspace/analyze", {"path": str(Path(__file__).resolve().parent.parent)}
        )
        self.assertEqual(code, 200)
        self.assertIn("Python", analysis["detected_stacks"])

        code, logs = server.handle_api_request("GET", "/api/logs")
        self.assertEqual(code, 200)
        self.assertGreaterEqual(len(logs["logs"]), 2)

        with tempfile.TemporaryDirectory() as ws:
            ws_path = Path(ws)
            (ws_path / "app_demo.py").write_text("x = 1\n", encoding="utf-8")
            code, read_res = server.handle_api_request(
                "POST", "/api/workspace/file", {"workspace": ws, "path": "app_demo.py"}
            )
            self.assertEqual(code, 200)
            self.assertEqual(read_res["content"], "x = 1\n")

            code, diff_res = server.handle_api_request(
                "POST", "/api/workspace/diff", {"workspace": ws, "path": "app_demo.py", "content": "x = 2\n"}
            )
            self.assertEqual(code, 200)
            self.assertTrue(diff_res["has_changes"])

            code, apply_res = server.handle_api_request(
                "POST", "/api/workspace/apply", {"workspace": ws, "path": "app_demo.py", "content": "x = 2\n"}
            )
            self.assertEqual(code, 200)
            self.assertTrue(apply_res["written"])

            code, verify_res = server.handle_api_request(
                "POST", "/api/workspace/verify", {"workspace": ws}
            )
            self.assertEqual(code, 200)
            self.assertTrue(verify_res["passed"])


if __name__ == "__main__":
    unittest.main()
