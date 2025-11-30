import sys
import json
from datetime import datetime
from typing import Optional, List
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QTextEdit, QLineEdit, QPushButton, 
                             QListWidget, QListWidgetItem, QLabel, QFrame,
                             QTreeWidget, QTreeWidgetItem, QMessageBox, QDialog,
                             QSplitter, QComboBox, QCheckBox, QStatusBar)
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QColor, QFont, QIcon, QPixmap


# ==================== DATA STRUCTURES ====================

class CommitNode:
    """Node in doubly-linked list representing a commit"""
    def __init__(self, commit_hash: str, message: str, content: str, author: str, timestamp: str):
        self.hash = commit_hash
        self.message = message
        self.content = content
        self.author = author
        self.timestamp = timestamp
        self.parent_hash: Optional[str] = None
        self.next: Optional['CommitNode'] = None
        self.prev: Optional['CommitNode'] = None
        self.files_changed = 0
        self.insertions = 0
        self.deletions = 0

class CommitHistory:
    """Doubly-linked list for managing commit history (like Git's object database)"""
    def __init__(self):
        self.head: Optional[CommitNode] = None
        self.tail: Optional[CommitNode] = None
        self.current: Optional[CommitNode] = None
        self.count = 0
        self.commits_dict = {}  # Hash map for O(1) lookup

    def create_commit(self, message: str, content: str, author: str = "Developer") -> str:
        """Create a new commit (like git commit)"""
        commit_hash = f"{self.count:08x}"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        new_node = CommitNode(commit_hash, message, content, author, timestamp)
        
        if self.tail:
            new_node.prev = self.tail
            self.tail.next = new_node
            new_node.parent_hash = self.tail.hash
        else:
            self.head = new_node
        
        self.tail = new_node
        self.current = new_node
        self.commits_dict[commit_hash] = new_node
        self.count += 1
        
        return commit_hash

    def get_all_commits(self) -> List[CommitNode]:
        """Get all commits in order"""
        commits = []
        node = self.head
        while node:
            commits.append(node)
            node = node.next
        return commits

    def checkout(self, commit_hash: str) -> Optional[str]:
        """Checkout a specific commit (like git checkout)"""
        if commit_hash in self.commits_dict:
            self.current = self.commits_dict[commit_hash]
            return self.current.content
        return None

    def get_current_commit(self) -> Optional[CommitNode]:
        """Get current HEAD commit"""
        return self.current

    def has_previous(self) -> bool:
        """Check if previous commit exists"""
        return self.current is not None and self.current.prev is not None

    def has_next(self) -> bool:
        """Check if next commit exists"""
        return self.current is not None and self.current.next is not None

    def reset_hard(self):
        """Reset to initial state (like git reset --hard HEAD~n)"""
        self.head = None
        self.tail = None
        self.current = None
        self.count = 0
        self.commits_dict.clear()

    def get_log(self) -> str:
        """Get formatted commit log (like git log)"""
        log = "commit history:\n" + "="*60 + "\n"
        node = self.tail
        idx = 1
        while node:
            marker = " (HEAD)" if node == self.current else ""
            log += f"{idx}. [{node.hash}] {marker}\n"
            log += f"   Author: {node.author}\n"
            log += f"   Date: {node.timestamp}\n"
            log += f"   Message: {node.message}\n"
            log += f"   Changes: +{node.insertions}/-{node.deletions}\n"
            log += "-" * 60 + "\n"
            node = node.prev
            idx += 1
        return log

class FileNode:
    """Node in directory tree structure"""
    def __init__(self, name: str, is_file: bool = False):
        self.name = name
        self.is_file = is_file
        self.children: List['FileNode'] = []
        self.parent: Optional['FileNode'] = None
        self.content = "" if is_file else None
        self.hash = ""

    def add_child(self, child: 'FileNode'):
        """Add child to tree"""
        self.children.append(child)
        child.parent = self

    def find_child(self, name: str) -> Optional['FileNode']:
        """Find child by name"""
        for child in self.children:
            if child.name == name:
                return child
        return None

    def get_path(self) -> str:
        """Get full path of file"""
        if self.parent is None:
            return self.name
        return f"{self.parent.get_path()}/{self.name}"

    def to_tree_item(self, parent_item=None) -> QTreeWidgetItem:
        """Convert to QTreeWidgetItem"""
        item = QTreeWidgetItem(parent_item) if parent_item else QTreeWidgetItem()
        icon = "📄" if self.is_file else "📁"
        item.setText(0, f"{icon} {self.name}")
        item.setData(0, Qt.UserRole, self.name)
        item.setData(0, Qt.UserRole + 1, self.is_file)
        
        for child in self.children:
            child.to_tree_item(item)
        
        return item

class StagingArea:
    """Staging area using stack (like Git's index/staging)"""
    def __init__(self):
        self.staged_files: List[dict] = []  # Stack of staged changes

    def add_to_staging(self, file_path: str, content: str, status: str = "modified"):
        """Add file to staging area"""
        self.staged_files.append({
            "path": file_path,
            "content": content,
            "status": status,
            "timestamp": datetime.now().strftime("%H:%M:%S")
        })

    def pop_staged(self) -> Optional[dict]:
        """Remove last staged file (pop from stack)"""
        if self.staged_files:
            return self.staged_files.pop()
        return None

    def get_staged(self) -> List[dict]:
        """Get all staged files"""
        return self.staged_files.copy()

    def clear_staging(self):
        """Clear staging area"""
        self.staged_files.clear()

    def get_stats(self) -> tuple:
        """Get staging statistics"""
        insertions = sum(len(f["content"]) for f in self.staged_files)
        return len(self.staged_files), insertions

# ==================== MAIN APPLICATION ====================

class GitVersionControlApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🚀 Git Version Control System")
        self.setGeometry(50, 50, 1800, 1000)
        
        # Data structures
        self.history = CommitHistory()
        self.staging_area = StagingArea()
        self.root_dir = self.create_sample_tree()
        self.current_file: Optional[FileNode] = None
        
        self.apply_styling()
        self.setup_ui()
        self.update_status_bar()

    def create_sample_tree(self) -> FileNode:
        """Create sample project tree"""
        root = FileNode("MyProject", is_file=False)
        
        src = FileNode("src", is_file=False)
        root.add_child(src)
        src.add_child(FileNode("main.py", is_file=True))
        src.add_child(FileNode("utils.py", is_file=True))
        src.add_child(FileNode("config.py", is_file=True))
        
        tests = FileNode("tests", is_file=False)
        root.add_child(tests)
        tests.add_child(FileNode("test_main.py", is_file=True))
        tests.add_child(FileNode("test_utils.py", is_file=True))
        
        docs = FileNode("docs", is_file=False)
        root.add_child(docs)
        docs.add_child(FileNode("README.md", is_file=True))
        docs.add_child(FileNode("INSTALL.md", is_file=True))
        
        config = FileNode(".gitignore", is_file=True)
        root.add_child(config)
        
        return root

    def setup_ui(self):
        """Setup main UI layout"""
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)
        
        # Left: Editor
        left_panel = self.create_editor_panel()
        main_layout.addWidget(left_panel, 3)
        
        # Middle: Directory Tree
        middle_panel = self.create_tree_panel()
        main_layout.addWidget(middle_panel, 1)
        
        # Right: History & Staging
        right_panel = self.create_history_panel()
        main_layout.addWidget(right_panel, 2)
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

    def create_editor_panel(self) -> QFrame:
        """Create file editor panel"""
        panel = QFrame()
        panel.setStyleSheet("""
            QFrame {
                background-color: #0d1117;
                border-radius: 10px;
                border: 2px solid #30363d;
            }
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)
        
        # Header
        header = QLabel("📝 Code Editor")
        header.setFont(QFont("Segoe UI", 14, QFont.Bold))
        header.setStyleSheet("color: #58a6ff;")
        layout.addWidget(header)
        
        # File path display
        self.file_path_label = QLabel("No file selected")
        self.file_path_label.setStyleSheet("color: #8b949e; font-style: italic; font-size: 10px;")
        layout.addWidget(self.file_path_label)
        
        # Editor
        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Select a file from the tree or start coding...")
        self.editor.setFont(QFont("Courier New", 11))
        self.editor.setStyleSheet("""
            QTextEdit {
                background-color: #010409;
                color: #c9d1d9;
                border: 2px solid #30363d;
                border-radius: 8px;
                padding: 10px;
                selection-background-color: #58a6ff;
            }
        """)
        layout.addWidget(self.editor)
        
        # Git operations
        git_label = QLabel("📌 Git Operations")
        git_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        git_label.setStyleSheet("color: #79c0ff;")
        layout.addWidget(git_label)
        
        # Staging
        stage_layout = QHBoxLayout()
        stage_btn = QPushButton("➕ Stage File (git add)")
        stage_btn.setStyleSheet(self.get_button_style("#238636", "#2ea043"))
        stage_btn.clicked.connect(self.stage_file)
        stage_layout.addWidget(stage_btn)
        
        unstage_btn = QPushButton("➖ Unstage (git rm --cached)")
        unstage_btn.setStyleSheet(self.get_button_style("#da3633", "#f85149"))
        unstage_btn.clicked.connect(self.unstage_file)
        stage_layout.addWidget(unstage_btn)
        layout.addLayout(stage_layout)
        
        # Commit
        commit_label = QLabel("💾 Commit Changes")
        commit_label.setFont(QFont("Segoe UI", 11, QFont.Bold))
        commit_label.setStyleSheet("color: #a371f7;")
        layout.addWidget(commit_label)
        
        self.commit_msg = QLineEdit()
        self.commit_msg.setPlaceholderText("Commit message (like 'git commit -m \"...\"')")
        self.commit_msg.setFont(QFont("Segoe UI", 11))
        self.commit_msg.setMinimumHeight(40)
        self.commit_msg.setStyleSheet("""
            QLineEdit {
                background-color: #0d1117;
                color: #c9d1d9;
                border: 2px solid #30363d;
                border-radius: 8px;
                padding: 8px 12px;
            }
            QLineEdit:focus {
                border: 2px solid #58a6ff;
                background-color: #010409;
            }
        """)
        layout.addWidget(self.commit_msg)
        
        author_layout = QHBoxLayout()
        author_label = QLabel("Author:")
        author_label.setStyleSheet("color: #c9d1d9;")
        self.author_input = QLineEdit("Developer")
        self.author_input.setStyleSheet("""
            QLineEdit {
                background-color: #0d1117;
                color: #c9d1d9;
                border: 2px solid #30363d;
                border-radius: 6px;
                padding: 6px;
            }
        """)
        author_layout.addWidget(author_label)
        author_layout.addWidget(self.author_input)
        layout.addLayout(author_layout)
        
        commit_btn = QPushButton("✅ Commit Changes (git commit)")
        commit_btn.setStyleSheet(self.get_button_style("#1f6feb", "#388bfd"))
        commit_btn.setMinimumHeight(45)
        commit_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        commit_btn.clicked.connect(self.commit_changes)
        layout.addWidget(commit_btn)
        
        layout.addStretch()
        return panel

    def create_tree_panel(self) -> QFrame:
        """Create directory tree panel"""
        panel = QFrame()
        panel.setStyleSheet("""
            QFrame {
                background-color: #0d1117;
                border-radius: 10px;
                border: 2px solid #30363d;
            }
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)
        
        # Header
        header = QLabel("🗂️ Working Directory")
        header.setFont(QFont("Segoe UI", 12, QFont.Bold))
        header.setStyleSheet("color: #d0bcff;")
        layout.addWidget(header)
        
        # Tree view
        self.tree_view = QTreeWidget()
        self.tree_view.setFont(QFont("Segoe UI", 10))
        self.tree_view.itemClicked.connect(self.on_tree_clicked)
        self.tree_view.setStyleSheet("""
            QTreeWidget {
                background-color: #010409;
                color: #c9d1d9;
                border: 2px solid #30363d;
                border-radius: 8px;
                padding: 8px;
            }
            QTreeWidget::item:hover {
                background-color: #161b22;
                border-radius: 4px;
            }
            QTreeWidget::item:selected {
                background-color: #1f6feb;
                color: #ffffff;
            }
        """)
        
        root_item = self.root_dir.to_tree_item()
        self.tree_view.addTopLevelItem(root_item)
        self.tree_view.expandAll()
        
        layout.addWidget(self.tree_view)
        return panel

    def create_history_panel(self) -> QFrame:
        """Create commit history and staging panel"""
        panel = QFrame()
        panel.setStyleSheet("""
            QFrame {
                background-color: #0d1117;
                border-radius: 10px;
                border: 2px solid #30363d;
            }
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)
        
        # Staging area
        staging_label = QLabel("📦 Staging Area (Index)")
        staging_label.setFont(QFont("Segoe UI", 11, QFont.Bold))
        staging_label.setStyleSheet("color: #79c0ff;")
        layout.addWidget(staging_label)
        
        self.staging_list = QListWidget()
        self.staging_list.setFont(QFont("Segoe UI", 9))
        self.staging_list.setStyleSheet("""
            QListWidget {
                background-color: #010409;
                color: #c9d1d9;
                border: 2px solid #30363d;
                border-radius: 6px;
                padding: 6px;
                max-height: 150px;
            }
            QListWidget::item {
                padding: 6px;
                margin: 3px 0px;
                background-color: #161b22;
                border-radius: 4px;
            }
            QListWidget::item:hover {
                background-color: #0d1117;
                border-left: 3px solid #79c0ff;
            }
        """)
        layout.addWidget(self.staging_list)
        
        # Commit history
        history_label = QLabel("📜 Commit History (HEAD)")
        history_label.setFont(QFont("Segoe UI", 11, QFont.Bold))
        history_label.setStyleSheet("color: #d0bcff;")
        layout.addWidget(history_label)
        
        self.history_list = QListWidget()
        self.history_list.setFont(QFont("Segoe UI", 9))
        self.history_list.itemClicked.connect(self.on_history_clicked)
        self.history_list.setStyleSheet("""
            QListWidget {
                background-color: #010409;
                color: #c9d1d9;
                border: 2px solid #30363d;
                border-radius: 6px;
                padding: 6px;
            }
            QListWidget::item {
                padding: 8px;
                margin: 4px 0px;
                background-color: #161b22;
                border-radius: 4px;
                border-left: 4px solid #79c0ff;
            }
            QListWidget::item:hover {
                background-color: #0d1117;
            }
            QListWidget::item:selected {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #d0bcff, stop:1 #a371f7);
                color: #000000;
                font-weight: bold;
            }
        """)
        layout.addWidget(self.history_list)
        
        # Navigation
        nav_label = QLabel("🔄 Navigation")
        nav_label.setFont(QFont("Segoe UI", 11, QFont.Bold))
        nav_label.setStyleSheet("color: #58a6ff;")
        layout.addWidget(nav_label)
        
        nav_layout = QVBoxLayout()
        nav_layout.setSpacing(8)
        
        prev_btn = QPushButton("⬅️ Previous (git checkout HEAD~1)")
        prev_btn.setStyleSheet(self.get_button_style("#6e40aa", "#a371f7"))
        prev_btn.clicked.connect(self.checkout_previous)
        nav_layout.addWidget(prev_btn)
        
        next_btn = QPushButton("Next (git checkout) ➡️")
        next_btn.setStyleSheet(self.get_button_style("#1f6feb", "#388bfd"))
        next_btn.clicked.connect(self.checkout_next)
        nav_layout.addWidget(next_btn)
        
        layout.addLayout(nav_layout)
        
        # Stats
        self.stats_label = QLabel("Commits: 0 | Staged: 0")
        self.stats_label.setStyleSheet("color: #8b949e; font-size: 9px;")
        layout.addWidget(self.stats_label)
        
        # Reset
        reset_btn = QPushButton("🔴 Reset Repository (git reset --hard)")
        reset_btn.setStyleSheet(self.get_button_style("#da3633", "#f85149"))
        reset_btn.clicked.connect(self.reset_repository)
        layout.addWidget(reset_btn)
        
        return panel

    def on_tree_clicked(self, item: QTreeWidgetItem):
        """Handle file selection from tree"""
        name = item.text(0).replace("📄 ", "").replace("📁 ", "")
        is_file = item.data(0, Qt.UserRole + 1)
        
        if is_file:
            node = self.find_node_by_name(self.root_dir, name)
            if node:
                self.current_file = node
                self.file_path_label.setText(f"📂 {node.get_path()}")
                self.editor.setText(node.content or "# New file - start editing")
                self.show_toast("✅ File loaded", f"{name} ready for editing")

    def find_node_by_name(self, node: FileNode, name: str) -> Optional[FileNode]:
        """Recursively find node by name"""
        if node.name == name:
            return node
        for child in node.children:
            result = self.find_node_by_name(child, name)
            if result:
                return result
        return None

    def stage_file(self):
        """Stage current file (git add)"""
        if not self.current_file:
            self.show_toast("⚠️ No file selected", "Select a file first")
            return
        
        content = self.editor.toPlainText()
        self.current_file.content = content
        self.staging_area.add_to_staging(
            self.current_file.get_path(),
            content,
            "modified"
        )
        self.update_staging_list()
        self.show_toast("✅ Staged", f"{self.current_file.name} added to staging area")

    def unstage_file(self):
        """Unstage last file (git rm --cached)"""
        unstaged = self.staging_area.pop_staged()
        if unstaged:
            self.update_staging_list()
            self.show_toast("✅ Unstaged", f"{unstaged['path']} removed from staging area")
        else:
            self.show_toast("⚠️ Empty staging", "No files to unstage")

    def commit_changes(self):
        """Commit staged changes (git commit)"""
        message = self.commit_msg.text().strip()
        author = self.author_input.text().strip()
        
        if not message:
            self.show_toast("⚠️ Empty message", "Provide a commit message")
            return
        
        staged = self.staging_area.get_staged()
        if not staged:
            self.show_toast("⚠️ Nothing to commit", "Stage files first")
            return
        
        # Collect all staged content
        full_content = "\n".join(f["content"] for f in staged)
        
        commit_hash = self.history.create_commit(message, full_content, author)
        
        # Update commit stats
        current_commit = self.history.get_current_commit()
        if current_commit:
            current_commit.files_changed = len(staged)
            current_commit.insertions = sum(len(f["content"]) for f in staged)
        
        self.staging_area.clear_staging()
        self.commit_msg.clear()
        
        self.update_history_list()
        self.update_staging_list()
        self.update_status_bar()
        
        self.show_toast("✅ Committed!", f"Hash: {commit_hash}\n{message}")

    def checkout_previous(self):
        """Navigate to previous commit"""
        if self.history.has_previous():
            self.history.current = self.history.current.prev
            self.editor.setText(self.history.current.content)
            self.update_history_list()
            self.show_toast("⬅️ Checked out", f"{self.history.current.hash}")
        else:
            self.show_toast("⚠️ No previous", "Already at first commit")

    def checkout_next(self):
        """Navigate to next commit"""
        if self.history.has_next():
            self.history.current = self.history.current.next
            self.editor.setText(self.history.current.content)
            self.update_history_list()
            self.show_toast("➡️ Checked out", f"{self.history.current.hash}")
        else:
            self.show_toast("⚠️ No next", "Already at latest commit")

    def update_history_list(self):
        """Update history list display"""
        self.history_list.clear()
        commits = self.history.get_all_commits()
        
        for commit in reversed(commits):
            marker = " ← HEAD" if commit == self.history.current else ""
            item_text = f"[{commit.hash}]{marker}\n{commit.message}\n{commit.author} • {commit.timestamp}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, commit.hash)
            self.history_list.addItem(item)

    def update_staging_list(self):
        """Update staging area display"""
        self.staging_list.clear()
        staged = self.staging_area.get_staged()
        
        for f in staged:
            item_text = f"{f['path']} [{f['status']}]"
            item = QListWidgetItem(item_text)
            self.staging_list.addItem(item)

    def on_history_clicked(self, item: QListWidgetItem):
        """Handle history selection"""
        commit_hash = item.data(Qt.UserRole)
        content = self.history.checkout(commit_hash)
        if content:
            self.editor.setText(content)
            self.update_history_list()
            self.show_toast("🔍 Checked out", f"Viewing {commit_hash}")

    def reset_repository(self):
        """Reset repository"""
        reply = QMessageBox.question(
            self, "🔴 Reset Repository",
            "This will delete all commits and clear staging!\n\nContinue?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.history.reset_hard()
            self.staging_area.clear_staging()
            self.editor.clear()
            self.commit_msg.clear()
            self.file_path_label.setText("No file selected")
            self.update_history_list()
            self.update_staging_list()
            self.update_status_bar()
            self.show_toast("✅ Reset complete", "Repository cleared")

    def update_status_bar(self):
        """Update status bar"""
        commits = len(self.history.get_all_commits())
        staged_count, staged_size = self.staging_area.get_stats()
        self.stats_label.setText(f"📊 Commits: {commits} | 📦 Staged: {staged_count} | 💾 Size: {staged_size} bytes")

    def show_toast(self, title: str, message: str):
        """Show temporary notification"""
        msg = QMessageBox(self)
        msg.setWindowTitle(title)
        msg.setText(message)
        msg.setStyleSheet("""
            QMessageBox {
                background-color: #0d1117;
            }
            QMessageBox QLabel {
                color: #c9d1d9;
            }
            QMessageBox QPushButton {
                background-color: #1f6feb;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 6px 20px;
                min-width: 60px;
            }
        """)
        msg.exec_()

    def get_button_style(self, bg_color: str, hover_color: str) -> str:
        """Generate button style"""
        return f"""
            QPushButton {{
                background-color: {bg_color};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                opacity: 0.8;
            }}
        """

    def apply_styling(self):
        """Apply global styling (GitHub Dark theme)"""
        self.setStyleSheet("""
            QMainWindow {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                          stop:0 #010409, stop:1 #0d1117);
            }
            QStatusBar {
                background-color: #0d1117;
                color: #8b949e;
                border-top: 1px solid #30363d;
            }
        """)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = GitVersionControlApp()
    window.show()
    sys.exit(app.exec_())