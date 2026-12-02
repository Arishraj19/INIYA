"""
MyCloudAgent - PyQt5 desktop application.

Replaces the Streamlit dashboard with a faster, richer native Windows UI
while keeping the same backend: Ollama chat (ai.ollama_provider) + SQLite
tasks (database.db).
"""

import sys
import threading

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QLineEdit, QPushButton, QListWidget,
    QListWidgetItem, QMessageBox, QGroupBox, QFormLayout,
    QDialog, QDialogButtonBox
)
from PyQt5.QtCore import Qt, pyqtSignal

from ai.ollama_provider import OllamaProvider
from database.db import (
    add_task,
    get_task_counts,
    init_db,
    list_tasks,
    log_execution,
    update_task_status,
)


class AddTaskDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Task")
        layout = QVBoxLayout(self)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Task title")
        layout.addWidget(self.title_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def title(self):
        return self.title_edit.text().strip()


class ChatWidget(QWidget):
    reply_received = pyqtSignal(str, str, bool)
    request_finished = pyqtSignal()

    def __init__(self, ollama: OllamaProvider, parent=None):
        super().__init__(parent)
        self.ollama = ollama
        self.history: list[dict] = []
        layout = QVBoxLayout(self)

        self.chat_area = QListWidget()
        self.chat_area.setWordWrap(True)
        layout.addWidget(self.chat_area)

        input_layout = QHBoxLayout()
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("Ask MyCloudAgent anything...")
        self.input_edit.returnPressed.connect(self.send_message)
        input_layout.addWidget(self.input_edit)

        self.send_btn = QPushButton("Send")
        self.send_btn.clicked.connect(self.send_message)
        input_layout.addWidget(self.send_btn)
        layout.addLayout(input_layout)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        self.reply_received.connect(self._handle_reply)
        self.request_finished.connect(self._reset_ui)

    def append_message(self, role: str, text: str):
        item = QListWidgetItem(f"{role.capitalize()}: {text}")
        item.setFlags(item.flags() | Qt.ItemIsSelectable)
        self.chat_area.addItem(item)
        self.chat_area.scrollToBottom()

    def _handle_reply(self, role: str, text: str, is_error: bool):
        self.append_message(role, text)
        if not is_error:
            self.history.append({"role": role, "content": text})
            self.history = self.history[-20:]
        log_execution(
            "ai_chat",
            provider="ollama",
            model=self.ollama.model,
            success=not is_error,
            details=text[:200] if is_error else None,
        )

    def send_message(self):
        prompt = self.input_edit.text().strip()
        if not prompt:
            return
        self.input_edit.clear()
        self.append_message("user", prompt)
        self.history.append({"role": "user", "content": prompt})
        self.history = self.history[-20:]
        messages_snapshot = list(self.history)

        self.status_label.setText("Thinking...")
        self.send_btn.setEnabled(False)

        def worker():
            try:
                reply = self.ollama.chat(messages_snapshot)
                self.reply_received.emit("assistant", reply, False)
            except Exception as exc:
                self.reply_received.emit("system", f"Error: {exc}", True)
            finally:
                self.request_finished.emit()

        threading.Thread(target=worker, daemon=True).start()

    def _reset_ui(self):
        self.send_btn.setEnabled(True)
        self.status_label.setText("")


class TasksWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.task_list = QListWidget()
        layout.addWidget(self.task_list)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("Add Task")
        self.add_btn.clicked.connect(self.add_task)
        btn_layout.addWidget(self.add_btn)

        self.done_btn = QPushButton("Mark Selected Done")
        self.done_btn.clicked.connect(self.mark_done)
        btn_layout.addWidget(self.done_btn)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh)
        btn_layout.addWidget(self.refresh_btn)

        layout.addLayout(btn_layout)
        self.refresh()

    def refresh(self):
        self.task_list.clear()
        for t in list_tasks(50):
            item = QListWidgetItem(
                f"#{t['id']} - {t['title']} [{t['status']}]"
            )
            item.setData(Qt.UserRole, t["id"])
            self.task_list.addItem(item)

    def add_task(self):
        dlg = AddTaskDialog(self)
        if dlg.exec_():
            title = dlg.title()
            if title:
                task_id = add_task(title)
                log_execution("task_added", task_id=task_id, details=title)
                self.refresh()

    def mark_done(self):
        current = self.task_list.currentItem()
        if not current:
            QMessageBox.warning(self, "Select task", "Please select a task first.")
            return
        task_id = current.data(Qt.UserRole)
        update_task_status(task_id, "Completed")
        log_execution("task_completed", task_id=task_id)
        self.refresh()


class DashboardWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.metric_group = QGroupBox("Task Overview")
        form = QFormLayout()
        self.total_lbl = QLabel("0")
        self.pending_lbl = QLabel("0")
        self.completed_lbl = QLabel("0")
        form.addRow("Total tasks:", self.total_lbl)
        form.addRow("Pending:", self.pending_lbl)
        form.addRow("Completed:", self.completed_lbl)
        self.metric_group.setLayout(form)
        layout.addWidget(self.metric_group)

        self.recent_list = QListWidget()
        layout.addWidget(QLabel("Recent activity:"))
        layout.addWidget(self.recent_list)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_btn)

        self.refresh()

    def refresh(self):
        counts = get_task_counts()
        self.total_lbl.setText(str(counts.get("total", 0)))
        self.pending_lbl.setText(str(counts.get("Pending", 0)))
        self.completed_lbl.setText(str(counts.get("Completed", 0)))

        self.recent_list.clear()
        for t in list_tasks(5):
            item = QListWidgetItem(f"#{t['id']} - {t['title']} [{t['status']}]")
            self.recent_list.addItem(item)


class SettingsWidget(QWidget):
    def __init__(self, ollama: OllamaProvider, status, parent=None):
        super().__init__(parent)
        self.ollama = ollama
        self.status = status
        layout = QVBoxLayout(self)

        self.running_lbl = QLabel()
        self.model_lbl = QLabel()
        self.models_lbl = QLabel()
        layout.addWidget(QLabel("AI runtime"))
        layout.addWidget(self.running_lbl)
        layout.addWidget(self.model_lbl)
        layout.addWidget(self.models_lbl)

        self.refresh_btn = QPushButton("Re-check Ollama status")
        self.refresh_btn.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_btn)

        self.refresh()

    def refresh(self):
        st = self.ollama.check_status()
        self.status.running = st.running
        self.status.installed_models = st.installed_models
        self.status.error = st.error
        if st.running:
            self.running_lbl.setText("Ollama: running")
            self.model_lbl.setText(f"Selected model: {self.ollama.model}")
            models_text = ", ".join(st.installed_models) if st.installed_models else "None"
            self.models_lbl.setText(f"Installed models: {models_text}")
        else:
            self.running_lbl.setText(f"Ollama: offline\n{st.error}")
            self.model_lbl.setText("")
            self.models_lbl.setText("")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MyCloudAgent")
        self.resize(900, 700)

        init_db()
        self.ollama = OllamaProvider()
        self.status = self.ollama.check_status()

        tabs = QTabWidget()
        tabs.addTab(DashboardWidget(), "Dashboard")
        tabs.addTab(ChatWidget(self.ollama), "AI Workspace")
        tabs.addTab(TasksWidget(), "Tasks")
        tabs.addTab(SettingsWidget(self.ollama, self.status), "Settings")

        self.setCentralWidget(tabs)

        # Status bar
        if self.status.running:
            self.statusBar().showMessage(f"Ollama running - model: {self.status.recommended_model}")
        else:
            self.statusBar().showMessage(f"Ollama offline: {self.status.error}")


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()