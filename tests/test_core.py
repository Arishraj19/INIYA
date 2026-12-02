import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

import app as app_module  # noqa: E402
from ai.ollama_provider import OllamaProvider  # noqa: E402
from database import db  # noqa: E402


class TestDatabaseAndAudit(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        self.patcher = patch.object(db, "DB_PATH", self.db_path)
        self.patcher.start()
        db.init_db()

    def tearDown(self):
        self.patcher.stop()
        self._tmp.cleanup()

    def test_tasks_and_execution_logs(self):
        task_id = db.add_task("Test SQLite audit")
        counts = db.get_task_counts()
        self.assertEqual(counts["total"], 1)
        self.assertEqual(counts["Pending"], 1)

        db.update_task_status(task_id, "Completed")
        tasks = db.list_tasks()
        self.assertEqual(tasks[0]["status"], "Completed")

        log_id = db.log_execution(
            "unit_test",
            task_id=task_id,
            provider="ollama",
            model="llama3.2:3b",
            files_affected=["database/db.py"],
            success=True,
        )
        self.assertGreater(log_id, 0)
        logs = db.list_execution_logs()
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["action"], "unit_test")
        self.assertEqual(logs[0]["success"], 1)


class TestOllamaProvider(unittest.TestCase):
    def test_chat_requires_selected_model(self):
        provider = OllamaProvider()
        with self.assertRaises(RuntimeError):
            provider.chat([{"role": "user", "content": "hi"}])


class TestChatWidgetSignals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp = QApplication.instance() or QApplication([])

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "ui_test.db"
        self.patcher = patch.object(db, "DB_PATH", self.db_path)
        self.patcher.start()
        db.init_db()

    def tearDown(self):
        self.patcher.stop()
        self._tmp.cleanup()

    def test_handle_reply_updates_history_and_logs(self):
        provider = OllamaProvider(model="llama3.2:3b")
        widget = app_module.ChatWidget(provider)
        widget._handle_reply("assistant", "Hello!", False)
        self.assertEqual(widget.chat_area.count(), 1)
        self.assertEqual(widget.history, [{"role": "assistant", "content": "Hello!"}])
        logs = db.list_execution_logs()
        self.assertEqual(logs[0]["action"], "ai_chat")
        self.assertEqual(logs[0]["success"], 1)


class TestPackageImports(unittest.TestCase):
    def test_task_manager_and_cli_imports(self):
        from MyCloudAgent import agent as cli_agent
        from MyCloudAgent.modules import task_manager
        from MyCloudAgent.tools.document_reader import read_txt

        self.assertTrue(callable(task_manager.add_task))
        self.assertTrue(callable(cli_agent.run_agent))
        self.assertEqual(cli_agent._strip_quotes('"C:\\test\\a.txt"'), r"C:\test\a.txt")

        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "note.txt"
            sample.write_text("hello iniya", encoding="utf-8-sig")
            self.assertEqual(read_txt(sample), "hello iniya")


if __name__ == "__main__":
    unittest.main()
