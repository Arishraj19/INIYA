import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

from backend import server
from core.config import load_config, resolve_api_key, save_config, save_local_secret
from core.coworker import (
    analyze_project_folder,
    apply_file_change,
    build_coworker_messages,
    extract_proposed_edits,
    launch_workspace_app,
    preview_file_diff,
    read_workspace_file,
    run_workspace_verification,
)
from core.mcp_registry import add_mcp_server, list_mcp_servers, test_mcp_server, toggle_mcp_server
from core.memory_graph import index_memory_to_graph, link_memory_relation, query_memory_graph
from core.office_tools import get_office_ocr_capabilities, read_spreadsheet_preview
from core.providers import get_provider_statuses, route_chat
from core.skills import load_skills, match_skills_for_prompt, save_custom_skill
from core.token_optimizer import optimize_coworker_context
from database import db


class TestCoreConfigAndMCP(unittest.TestCase):
    def test_load_and_save_config_temp(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "iniya.config.json"
            default_cfg = load_config(cfg_path)
            self.assertEqual(default_cfg["execution_mode"], "hybrid")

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

        code, mem_add = server.handle_api_request(
            "POST", "/api/memory", {"content": "Prefer modular Python", "category": "project"}
        )
        self.assertEqual(code, 201)
        self.assertEqual(len(mem_add["memories"]), 1)

        code, mem_list = server.handle_api_request("GET", "/api/memory")
        self.assertEqual(code, 200)
        self.assertEqual(mem_list["memories"][0]["content"], "Prefer modular Python")

        code, mem_del = server.handle_api_request(
            "POST", "/api/memory/delete", {"id": mem_add["id"]}
        )
        self.assertEqual(code, 200)
        self.assertEqual(len(mem_del["memories"]), 0)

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

    def test_background_server_serves_api_and_static_frontend(self):
        srv, base_url = server.start_background_server(port=0)
        try:
            health_resp = requests.get(f"{base_url}/api/health", timeout=3)
            self.assertEqual(health_resp.status_code, 200)
            self.assertEqual(health_resp.json()["status"], "ok")

            if (server.FRONTEND_DIST_DIR / "index.html").is_file():
                html_resp = requests.get(f"{base_url}/", timeout=3)
                self.assertEqual(html_resp.status_code, 200)
                self.assertIn("INIYA", html_resp.text)

            self.assertIsNone(server.resolve_static_asset("/../../key.txt"))
        finally:
            srv.shutdown()
            srv.server_close()

    def test_cloud_providers_skills_graph_and_token_optimizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            sec_path = Path(tmp) / "secrets.json"
            save_local_secret("GEMINI_API_KEY", "gem-test-123", sec_path)
            self.assertEqual(resolve_api_key({"api_key_env": "GEMINI_API_KEY"}, sec_path), "gem-test-123")

        cfg = load_config()
        cfg["execution_mode"] = "hybrid"
        mock_gem_resp = MagicMock()
        mock_gem_resp.ok = True
        mock_gem_resp.json.return_value = {"candidates": [{"content": {"parts": [{"text": "Gemini OK"}]}}]}
        mock_oai_resp = MagicMock()
        mock_oai_resp.ok = True
        mock_oai_resp.json.return_value = {"choices": [{"message": {"content": "OpenAI-Compat OK"}}]}

        with patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "g-key",
                "OPENROUTER_API_KEY": "or-key",
                "NVIDIA_API_KEY": "nv-key",
            },
        ):
            with patch("core.providers.requests.post", return_value=mock_gem_resp) as mock_post:
                res = route_chat([{"role": "user", "content": "hi"}], provider_name="gemini", config=cfg)
                self.assertEqual(res["reply"], "Gemini OK")
                # Ensure Gemini API key is passed in header, never query string
                call_kwargs = mock_post.call_args.kwargs
                self.assertEqual(call_kwargs["headers"]["x-goog-api-key"], "g-key")
                self.assertNotIn("params", call_kwargs)

            err_resp = MagicMock()
            err_resp.ok = False
            err_resp.status_code = 404
            err_resp.reason = "Not Found"
            err_resp.json.return_value = {"error": {"message": "models/gemini-2.0-flash is not found?key=secret123"}}
            with patch("core.providers.requests.post", return_value=err_resp):
                with self.assertRaises(RuntimeError) as ctx:
                    route_chat([{"role": "user", "content": "hi"}], provider_name="gemini", config=cfg)
                self.assertNotIn("secret123", str(ctx.exception))
                self.assertIn("Gemini HTTP 404", str(ctx.exception))

            with patch("core.providers.requests.post", return_value=mock_oai_resp):
                res_or = route_chat([{"role": "user", "content": "hi"}], provider_name="openrouter", config=cfg)
                res_nv = route_chat([{"role": "user", "content": "hi"}], provider_name="nvidia", config=cfg)
                self.assertEqual(res_or["reply"], "OpenAI-Compat OK")
                self.assertEqual(res_nv["reply"], "OpenAI-Compat OK")

        statuses = get_provider_statuses(cfg)
        self.assertIn("smollm:135m", statuses["ollama"]["models"])
        self.assertIn("gemini", statuses)
        self.assertIn("openrouter", statuses)
        self.assertIn("nvidia", statuses)

        matched = match_skills_for_prompt("/docx /ocr extract scanned PDF into Word")
        cmds = {s["command"] for s in matched}
        self.assertTrue({"/docx", "/ocr"}.issubset(cmds))
        with tempfile.TemporaryDirectory() as sk_dir:
            save_custom_skill("sql-helper", "SQL tuning", "Use indexes.", skills_dir=Path(sk_dir))
            loaded = load_skills(Path(sk_dir))
            self.assertEqual(loaded[0]["command"], "/sql-helper")

        caps = get_office_ocr_capabilities()
        self.assertIn("excel", caps)
        with tempfile.TemporaryDirectory() as csv_dir:
            csv_file = Path(csv_dir) / "sample.csv"
            csv_file.write_text("name,score\nINIYA,100\n", encoding="utf-8")
            preview = read_spreadsheet_preview(csv_file)
            self.assertEqual(preview["sheets"]["default"][1][0], "INIYA")

        with tempfile.TemporaryDirectory() as mcp_dir:
            mcp_path = Path(mcp_dir) / "mcp.json"
            add_mcp_server("py-check", "python", args=["--version"], path=mcp_path)
            toggled = toggle_mcp_server("py-check", False, path=mcp_path)
            self.assertFalse(toggled[0]["enabled"])
            tested = test_mcp_server("py-check", path=mcp_path)
            self.assertTrue(tested["executable_found"])

        index_memory_to_graph("INIYA uses SQLite and smollm:135m for low RAM", category="project")
        link_memory_relation("INIYA", "supports", "Gemini")
        graph_res = query_memory_graph("INIYA Gemini SQLite")
        self.assertGreater(len(graph_res["triples"]), 0)

        opt = optimize_coworker_context(
            "Explain INIYA Gemini setup",
            graph_context=graph_res,
            matched_skills=matched,
            raw_memories=[{"content": "verbose " * 200}],
        )
        self.assertGreater(opt["token_stats"]["saved_tokens"], 0)

    def test_interconnections_edit_parser_auto_permission_and_launch(self):
        with tempfile.TemporaryDirectory() as ws:
            root = Path(ws)
            (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")
            (root / "main.py").write_text("import helper\nprint(helper.VALUE)\n", encoding="utf-8")

            report = analyze_project_folder(root)
            self.assertIn("main.py -> helper.py", report["interconnections"])

            reply_md = "Fixed bug:\n```python:helper.py\nVALUE = 42\n```\n"
            edits = extract_proposed_edits(reply_md)
            self.assertEqual(len(edits), 1)
            self.assertEqual(edits[0]["path"], "helper.py")

            with patch("backend.server.route_chat", return_value={"provider": "ollama", "model": "smollm:135m", "reply": reply_md}):
                code, chat_res = server.handle_api_request(
                    "POST",
                    "/api/coworker/chat",
                    {
                        "goal": "Fix VALUE bug",
                        "workspace": ws,
                        "permission_mode": "auto",
                    },
                )
            self.assertEqual(code, 200)
            self.assertEqual(len(chat_res["applied_edits"]), 1)
            self.assertTrue(chat_res["applied_edits"][0]["written"])
            self.assertTrue(chat_res["verification"]["passed"])
            self.assertEqual((root / "helper.py").read_text(encoding="utf-8"), "VALUE = 42\n")

            mock_proc = MagicMock(pid=4321)
            with patch("core.coworker.subprocess.Popen", return_value=mock_proc):
                code_l, launch_res = server.handle_api_request(
                    "POST", "/api/workspace/launch", {"workspace": ws, "entry": "main.py"}
                )
            self.assertEqual(code_l, 200)
            self.assertEqual(launch_res["pid"], 4321)
            self.assertEqual(launch_res["launched"], "main.py")


if __name__ == "__main__":
    unittest.main()
