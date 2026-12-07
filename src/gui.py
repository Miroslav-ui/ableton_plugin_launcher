import random

from PyQt5.QtCore import QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from actions import (
    clean_database_junk,
    export_backup_json,
    import_backup_json,
    inspect_plugin,
    open_in_explorer,
    remove_plugin,
    run_folder_scan,
    save_plugin_details,
    send_chain_to_ableton,
    send_to_ableton,
)
from database import (
    add_plugin_to_chain,
    create_chain,
    delete_chain,
    get_chains,
    get_plugins,
    remove_chain_item,
)
from scanner import CATEGORIES_7, detect_description
from smart_search import smart_recommend

CLEAN_DARK_STYLE = """
QWidget, QDialog {
    background-color: #0e1014;
    color: #e6e9ef;
    font-family: "Segoe UI";
    font-size: 13px;
    outline: none;
}
QLabel {
    background-color: transparent;
}
QWidget#pluginRow {
    background-color: transparent;
}
QFrame#sidebar, QFrame#card {
    background-color: #151820;
    border: 1px solid #232834;
    border-radius: 12px;
}
QLabel#sectionTitle {
    color: #7c8598;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.9px;
}
QLabel#fieldLabel {
    color: #8b94a8;
    font-size: 12px;
    font-weight: 500;
    margin-top: 4px;
}
QLabel#rowTitle {
    color: #f1f5f9;
    font-size: 14px;
    font-weight: 600;
}
QLabel#rowSub {
    color: #7c8598;
    font-size: 12px;
}
QLabel#rowBadge {
    background-color: #1d222e;
    color: #9aa4b8;
    border: 1px solid #2b3242;
    border-radius: 5px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 600;
}
QLabel#countBadge {
    background-color: #1d222e;
    color: #9aa4b8;
    border: 1px solid #2b3242;
    border-radius: 6px;
    padding: 5px 10px;
    font-weight: 600;
    font-size: 12px;
}
QLineEdit, QComboBox, QListWidget, QTextEdit {
    background-color: #101319;
    color: #eef1f6;
    border: 1px solid #262c3a;
    border-radius: 8px;
    padding: 8px 10px;
    outline: none;
}
QLineEdit:focus, QComboBox:focus, QListWidget:focus, QTextEdit:focus {
    border: 1px solid #3b82f6;
    background-color: #12161e;
    outline: none;
}
QListWidget#catList::item {
    padding: 8px 12px;
    border-radius: 8px;
    margin: 2px 0;
    color: #c5ccd8;
}
QListWidget#catList::item:hover {
    background-color: #1c212c;
    color: #ffffff;
}
QListWidget#catList::item:selected {
    background-color: #2563eb;
    color: #ffffff;
    font-weight: 600;
}
QListWidget#pluginList {
    padding: 4px;
}
QListWidget#pluginList::item {
    border-radius: 8px;
    margin: 2px 0;
}
QListWidget#pluginList::item:hover {
    background-color: #191e28;
}
QListWidget#pluginList::item:selected {
    background-color: #1e335c;
}
QPushButton {
    background-color: #1e232e;
    color: #e5e8ef;
    border: 1px solid #2e3646;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #262d3b;
    border-color: #3b4559;
}
QPushButton:pressed {
    background-color: #171b24;
}
QPushButton:disabled {
    background-color: #181c24;
    color: #6b7280;
    border-color: #232834;
}
QPushButton#accent {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    font-weight: 600;
}
QPushButton#accent:hover {
    background-color: #3b82f6;
}
QPushButton#rowHeart {
    background-color: transparent;
    border: none;
    border-radius: 8px;
    font-size: 18px;
    color: #7c8598;
    padding: 0px;
}
QPushButton#rowHeart:hover {
    background-color: #252b39;
    color: #f43f5e;
}
QPushButton#rowHeart[fav="true"] {
    color: #f43f5e;
}
QPushButton#danger {
    background-color: #231418;
    color: #fca5a5;
    border: 1px solid #472129;
}
QPushButton#danger:hover {
    background-color: #321a20;
}
QMenu {
    background-color: #171b24;
    color: #e6e9ef;
    border: 1px solid #2d3546;
    border-radius: 8px;
    padding: 5px;
}
QMenu::item {
    padding: 7px 22px 7px 12px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background: #262d3b;
    margin: 4px 8px;
}
"""


class ScanWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished_scan = pyqtSignal(int)

    def __init__(self, folder_path):
        super().__init__()
        self.folder_path = folder_path

    def run(self):
        count = run_folder_scan(
            self.folder_path,
            on_progress=lambda cur, total, name: self.progress.emit(cur, total, name),
        )
        self.finished_scan.emit(count)


class AbletonWorker(QThread):
    finished_send = pyqtSignal(bool, str)

    def __init__(self, plugin_name, plugin_id=None):
        super().__init__()
        self.plugin_name = plugin_name
        self.plugin_id = plugin_id

    def run(self):
        ok, msg = send_to_ableton(self.plugin_name, plugin_id=self.plugin_id)
        self.finished_send.emit(ok, msg)


class ChainWorker(QThread):
    finished_chain = pyqtSignal(bool, str)

    def __init__(self, plugin_entries):
        super().__init__()
        self.plugin_entries = plugin_entries

    def run(self):
        ok, msg = send_chain_to_ableton(self.plugin_entries)
        self.finished_chain.emit(ok, msg)


class PluginRowWidget(QWidget):
    favorite_toggled = pyqtSignal(dict)

    def __init__(self, plugin_data, show_category=True, show_uses=False, parent=None):
        super().__init__(parent)
        self.setObjectName("pluginRow")
        self.plugin_data = plugin_data
        self.is_fav = bool(plugin_data.get("favorite"))
        self._hovered = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        self.name_lbl = QLabel(plugin_data["name"])
        self.name_lbl.setObjectName("rowTitle")
        self.name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        top_row.addWidget(self.name_lbl)

        if show_category:
            badge = QLabel(plugin_data.get("category") or "Utility")
            badge.setObjectName("rowBadge")
            badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            top_row.addWidget(badge)

        if show_uses:
            uses = plugin_data.get("use_count") or 0
            use_badge = QLabel(f"запусков: {uses}")
            use_badge.setObjectName("rowBadge")
            use_badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            top_row.addWidget(use_badge)

        top_row.addStretch()
        text_col.addLayout(top_row)

        note = (plugin_data.get("note") or "").strip()
        desc = (plugin_data.get("description") or detect_description(plugin_data["name"])).strip()
        sub_text = f"Заметка: {note}  ·  {desc}" if note else desc
        if len(sub_text) > 105:
            sub_text = sub_text[:102] + "..."

        self.sub_lbl = QLabel(sub_text)
        self.sub_lbl.setObjectName("rowSub")
        self.sub_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_col.addWidget(self.sub_lbl)

        layout.addLayout(text_col, 1)

        self.heart_btn = QPushButton("")
        self.heart_btn.setObjectName("rowHeart")
        self.heart_btn.setFixedSize(34, 34)
        self.heart_btn.setCursor(Qt.PointingHandCursor)
        self.heart_btn.setToolTip("Избранное")
        self.heart_btn.clicked.connect(self.on_heart_clicked)
        layout.addWidget(self.heart_btn)

        self._refresh_heart()

    def _refresh_heart(self):
        if self.is_fav:
            self.heart_btn.setText("♥")
            self.heart_btn.setProperty("fav", "true")
        elif self._hovered:
            self.heart_btn.setText("♡")
            self.heart_btn.setProperty("fav", "false")
        else:
            self.heart_btn.setText("")
            self.heart_btn.setProperty("fav", "false")
        self.heart_btn.style().unpolish(self.heart_btn)
        self.heart_btn.style().polish(self.heart_btn)

    def enterEvent(self, event):
        self._hovered = True
        self._refresh_heart()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._refresh_heart()
        super().leaveEvent(event)

    def on_heart_clicked(self):
        self.is_fav = not self.is_fav
        self.plugin_data["favorite"] = self.is_fav
        self._refresh_heart()
        self.favorite_toggled.emit(self.plugin_data)


class EditPluginDialog(QDialog):
    def __init__(self, plugin_data, parent=None):
        super().__init__(parent)
        self.plugin_data = plugin_data
        self.setWindowTitle(f"Изменить: {plugin_data['name']}")
        self.resize(440, 340)
        self.setStyleSheet(CLEAN_DARK_STYLE)

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(300)
        self.save_timer.timeout.connect(self.save_now)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(8)

        title = QLabel(plugin_data["name"])
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #ffffff;")
        title.setWordWrap(True)
        layout.addWidget(title)

        uses = plugin_data.get("use_count") or 0
        meta = QLabel(f"Запусков в Ableton: {uses}  ·  {plugin_data['file_path']}")
        meta.setStyleSheet("color: #7c8598; font-size: 11px;")
        meta.setWordWrap(True)
        layout.addWidget(meta)

        lbl_cat = QLabel("Раздел")
        lbl_cat.setObjectName("fieldLabel")
        layout.addWidget(lbl_cat)

        self.category_box = QComboBox()
        self.category_box.addItems(CATEGORIES_7)
        cat_val = plugin_data.get("category")
        if cat_val in CATEGORIES_7:
            self.category_box.setCurrentText(cat_val)
        self.category_box.currentTextChanged.connect(self.save_now)
        layout.addWidget(self.category_box)

        lbl_desc = QLabel("Для чего / описание")
        lbl_desc.setObjectName("fieldLabel")
        layout.addWidget(lbl_desc)

        self.desc_edit = QTextEdit()
        self.desc_edit.setFixedHeight(88)
        desc_val = plugin_data.get("description") or detect_description(plugin_data["name"])
        self.desc_edit.setPlainText(desc_val)
        self.desc_edit.textChanged.connect(lambda: self.save_timer.start())
        layout.addWidget(self.desc_edit)

        lbl_note = QLabel("Заметка под трек")
        lbl_note.setObjectName("fieldLabel")
        layout.addWidget(lbl_note)

        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Например: крутить cutoff аккуратно")
        self.note_edit.setText(plugin_data.get("note") or "")
        self.note_edit.textChanged.connect(lambda: self.save_timer.start())
        layout.addWidget(self.note_edit)

        bottom = QHBoxLayout()
        self.status_lbl = QLabel("Изменения сохраняются автоматически")
        self.status_lbl.setStyleSheet("color: #7c8598; font-size: 12px;")

        close_btn = QPushButton("Готово")
        close_btn.setObjectName("accent")
        close_btn.clicked.connect(self.accept)

        bottom.addWidget(self.status_lbl, 1)
        bottom.addWidget(close_btn)
        layout.addSpacing(6)
        layout.addLayout(bottom)

    def save_now(self):
        cat = self.category_box.currentText()
        desc = self.desc_edit.toPlainText().strip()
        note = self.note_edit.text().strip()
        fav = bool(self.plugin_data.get("favorite"))

        save_plugin_details(self.plugin_data["id"], cat, fav, note, desc)
        self.plugin_data["category"] = cat
        self.plugin_data["description"] = desc
        self.plugin_data["note"] = note
        self.status_lbl.setText("Сохранено")

    def closeEvent(self, event):
        self.save_now()
        super().closeEvent(event)

    def accept(self):
        self.save_now()
        super().accept()


class ChainsDialog(QDialog):
    def __init__(self, parent=None, preselect_plugin_id=None):
        super().__init__(parent)
        self.setWindowTitle("Цепочки плагинов (Chains)")
        self.resize(760, 480)
        self.setStyleSheet(CLEAN_DARK_STYLE)
        self.chains = []
        self.all_plugins = get_plugins("All")
        self.preselect_plugin_id = preselect_plugin_id
        self.chain_worker = None
        self.build_ui()
        self.reload_chains()

    def build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        left = QFrame()
        left.setObjectName("card")
        left.setFixedWidth(260)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(8)

        lbl_l = QLabel("МОИ ЦЕПОЧКИ")
        lbl_l.setObjectName("sectionTitle")
        left_layout.addWidget(lbl_l)

        new_row = QHBoxLayout()
        self.new_chain_edit = QLineEdit()
        self.new_chain_edit.setPlaceholderText("Например: Вокал")
        add_chain_btn = QPushButton("+")
        add_chain_btn.setObjectName("accent")
        add_chain_btn.setFixedWidth(38)
        add_chain_btn.clicked.connect(self.on_create_chain)
        new_row.addWidget(self.new_chain_edit, 1)
        new_row.addWidget(add_chain_btn)
        left_layout.addLayout(new_row)

        self.chain_list = QListWidget()
        self.chain_list.setObjectName("catList")
        self.chain_list.currentRowChanged.connect(self.on_chain_selected)
        left_layout.addWidget(self.chain_list, 1)

        del_chain_btn = QPushButton("Удалить цепочку")
        del_chain_btn.setObjectName("danger")
        del_chain_btn.clicked.connect(self.on_delete_chain)
        left_layout.addWidget(del_chain_btn)

        right = QFrame()
        right.setObjectName("card")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(14, 14, 14, 14)
        right_layout.setSpacing(10)

        lbl_r = QLabel("СОСТАВ ЦЕПОЧКИ")
        lbl_r.setObjectName("sectionTitle")
        right_layout.addWidget(lbl_r)

        add_plugin_row = QHBoxLayout()
        self.plugin_combo = QComboBox()
        self.plugin_combo.setEditable(True)
        preselect_idx = 0
        for idx, p in enumerate(self.all_plugins):
            self.plugin_combo.addItem(f"{p['name']}  ({p['category']})", p["id"])
            if self.preselect_plugin_id and p["id"] == self.preselect_plugin_id:
                preselect_idx = idx
        if self.all_plugins:
            self.plugin_combo.setCurrentIndex(preselect_idx)

        add_item_btn = QPushButton("Добавить")
        add_item_btn.clicked.connect(self.on_add_plugin)
        add_plugin_row.addWidget(self.plugin_combo, 1)
        add_plugin_row.addWidget(add_item_btn)
        right_layout.addLayout(add_plugin_row)

        self.items_list = QListWidget()
        self.items_list.setObjectName("catList")
        right_layout.addWidget(self.items_list, 1)

        btn_row = QHBoxLayout()
        rem_item_btn = QPushButton("Убрать плагин")
        rem_item_btn.clicked.connect(self.on_remove_item)

        self.load_btn = QPushButton("Загрузить цепочку в Ableton")
        self.load_btn.setObjectName("accent")
        self.load_btn.clicked.connect(self.on_load_chain)

        btn_row.addWidget(rem_item_btn)
        btn_row.addWidget(self.load_btn, 1)
        right_layout.addLayout(btn_row)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #93c5fd; font-size: 12px;")
        right_layout.addWidget(self.status_lbl)

        root.addWidget(left)
        root.addWidget(right, 1)

    def current_chain(self):
        row = self.chain_list.currentRow()
        if 0 <= row < len(self.chains):
            return self.chains[row]
        return None

    def reload_chains(self, keep_id=None):
        self.chains = get_chains()
        self.chain_list.blockSignals(True)
        self.chain_list.clear()
        target_row = 0
        for idx, ch in enumerate(self.chains):
            self.chain_list.addItem(f"{ch['name']}  ({len(ch['items'])})")
            if keep_id and ch["id"] == keep_id:
                target_row = idx
        self.chain_list.blockSignals(False)
        if self.chains:
            self.chain_list.setCurrentRow(target_row)
            self.on_chain_selected(target_row)
        else:
            self.items_list.clear()

    def on_chain_selected(self, row):
        self.items_list.clear()
        if 0 <= row < len(self.chains):
            for idx, item in enumerate(self.chains[row]["items"], start=1):
                self.items_list.addItem(f"{idx}. {item['name']}  ·  {item['category']}")

    def on_create_chain(self):
        name = self.new_chain_edit.text().strip()
        if not name:
            return
        cid = create_chain(name)
        self.new_chain_edit.clear()
        self.reload_chains(keep_id=cid)

    def on_delete_chain(self):
        ch = self.current_chain()
        if not ch:
            return
        delete_chain(ch["id"])
        self.reload_chains()

    def on_add_plugin(self):
        ch = self.current_chain()
        if not ch:
            self.status_lbl.setText("Сначала создай и выбери цепочку слева.")
            return
        idx = self.plugin_combo.currentIndex()
        plugin_id = self.plugin_combo.itemData(idx)
        if not plugin_id:
            return
        add_plugin_to_chain(ch["id"], plugin_id)
        self.reload_chains(keep_id=ch["id"])

    def on_remove_item(self):
        ch = self.current_chain()
        item_row = self.items_list.currentRow()
        if not ch or item_row < 0 or item_row >= len(ch["items"]):
            return
        remove_chain_item(ch["items"][item_row]["item_id"])
        self.reload_chains(keep_id=ch["id"])

    def on_load_chain(self):
        ch = self.current_chain()
        if not ch or not ch["items"]:
            self.status_lbl.setText("Добавь хотя бы один плагин в цепочку.")
            return
        if self.chain_worker and self.chain_worker.isRunning():
            return
        entries = [(it["plugin_id"], it["name"]) for it in ch["items"]]
        self.load_btn.setEnabled(False)
        self.status_lbl.setText(f"Загрузка цепочки «{ch['name']}» в Ableton...")
        self.chain_worker = ChainWorker(entries)
        self.chain_worker.finished_chain.connect(self.on_chain_finished)
        self.chain_worker.start()

    def on_chain_finished(self, _, msg):
        self.load_btn.setEnabled(True)
        self.status_lbl.setText(msg)


class LauncherWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VST Launcher")
        self.resize(1020, 680)
        self.setStyleSheet(CLEAN_DARK_STYLE)
        self.current_plugins = []
        self.worker = None
        self.ableton_worker = None
        self.build_ui()
        self.refresh_plugins()

    def build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        # --- Левая панель разделов ---
        cat_panel = QFrame()
        cat_panel.setObjectName("sidebar")
        cat_panel.setFixedWidth(210)
        cat_layout = QVBoxLayout(cat_panel)
        cat_layout.setContentsMargins(12, 14, 12, 14)
        cat_layout.setSpacing(8)

        cat_title = QLabel("РАЗДЕЛЫ")
        cat_title.setObjectName("sectionTitle")
        cat_layout.addWidget(cat_title)

        self.cat_list = QListWidget()
        self.cat_list.setObjectName("catList")
        for label in ["All", "Favorites", "Recent"] + CATEGORIES_7:
            self.cat_list.addItem(QListWidgetItem(label))
        self.cat_list.setCurrentRow(0)
        self.cat_list.currentRowChanged.connect(lambda _: self.on_category_list_changed())
        cat_layout.addWidget(self.cat_list, 1)

        chains_btn = QPushButton("Цепочки (Chains)")
        chains_btn.setObjectName("accent")
        chains_btn.clicked.connect(self.open_chains_dialog)
        cat_layout.addWidget(chains_btn)

        backup_row = QHBoxLayout()
        backup_row.setSpacing(6)
        export_btn = QPushButton("Экспорт")
        export_btn.setToolTip("Сохранить заметки, избранное и цепочки в JSON")
        export_btn.clicked.connect(self.export_json)
        import_btn = QPushButton("Импорт")
        import_btn.setToolTip("Загрузить резервную копию из JSON")
        import_btn.clicked.connect(self.import_json)
        backup_row.addWidget(export_btn)
        backup_row.addWidget(import_btn)
        cat_layout.addLayout(backup_row)

        clean_btn = QPushButton("Очистить хлам из БД")
        clean_btn.clicked.connect(self.clean_junk)
        cat_layout.addWidget(clean_btn)

        # --- Главная панель со списком ---
        mid_panel = QFrame()
        mid_panel.setObjectName("card")
        mid_layout = QVBoxLayout(mid_panel)
        mid_layout.setContentsMargins(14, 14, 14, 14)
        mid_layout.setSpacing(10)

        scan_row = QHBoxLayout()
        scan_row.setSpacing(8)
        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText("Пусто = стандартные папки VST3 / VST")

        browse_btn = QPushButton("Папка")
        browse_btn.clicked.connect(self.select_folder)

        self.scan_btn = QPushButton("Сканировать")
        self.scan_btn.setObjectName("accent")
        self.scan_btn.clicked.connect(self.start_scan)

        scan_row.addWidget(self.folder_edit, 1)
        scan_row.addWidget(browse_btn)
        scan_row.addWidget(self.scan_btn)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по названию, описанию или заметке...")
        self.search_edit.textChanged.connect(lambda _: self.refresh_plugins())

        random_btn = QPushButton("Случайный")
        random_btn.setToolTip("Выбрать случайный плагин из текущего списка")
        random_btn.clicked.connect(self.pick_random_plugin)

        self.count_label = QLabel("0 шт.")
        self.count_label.setObjectName("countBadge")

        search_row.addWidget(self.search_edit, 1)
        search_row.addWidget(random_btn)
        search_row.addWidget(self.count_label)

        smart_row = QHBoxLayout()
        smart_row.setSpacing(8)
        self.smart_edit = QLineEdit()
        self.smart_edit.setPlaceholderText("Умный подбор: «яркий плак», «жирный 808», «почистить вокал»...")
        self.smart_edit.returnPressed.connect(self.run_smart_search)

        smart_btn = QPushButton("Подобрать")
        smart_btn.setObjectName("accent")
        smart_btn.clicked.connect(self.run_smart_search)

        smart_clear_btn = QPushButton("×")
        smart_clear_btn.setFixedWidth(34)
        smart_clear_btn.setToolTip("Сбросить умный подбор")
        smart_clear_btn.clicked.connect(self.clear_smart_search)

        smart_row.addWidget(self.smart_edit, 1)
        smart_row.addWidget(smart_btn)
        smart_row.addWidget(smart_clear_btn)

        self.plugin_list = QListWidget()
        self.plugin_list.setObjectName("pluginList")
        self.plugin_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.plugin_list.customContextMenuRequested.connect(self.show_plugin_context_menu)
        self.plugin_list.itemDoubleClicked.connect(self.on_item_double_clicked)

        bottom_bar = QHBoxLayout()
        self.status_label = QLabel("Двойной клик — открыть в Ableton · ПКМ — изменить, проводник, проверка")
        self.status_label.setStyleSheet("color: #7c8598; font-size: 12px;")
        bottom_bar.addWidget(self.status_label, 1)

        mid_layout.addLayout(scan_row)
        mid_layout.addLayout(search_row)
        mid_layout.addLayout(smart_row)
        mid_layout.addWidget(self.plugin_list, 1)
        mid_layout.addLayout(bottom_bar)

        root.addWidget(cat_panel)
        root.addWidget(mid_panel, 1)

    def current_category(self):
        item = self.cat_list.currentItem()
        return item.text() if item else "All"

    def selected_plugin(self):
        row = self.plugin_list.currentRow()
        if 0 <= row < len(self.current_plugins):
            return self.current_plugins[row]
        return None

    def on_category_list_changed(self):
        self.smart_edit.clear()
        self.refresh_plugins()

    def select_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Выбери папку с плагинами")
        if path:
            self.folder_edit.setText(path)

    def start_scan(self):
        if self.worker and self.worker.isRunning():
            return
        folder = self.folder_edit.text().strip()
        self.scan_btn.setEnabled(False)
        self.status_label.setText("Сканирование...")
        self.worker = ScanWorker(folder)
        self.worker.progress.connect(self.on_scan_progress)
        self.worker.finished_scan.connect(self.on_scan_finished)
        self.worker.start()

    def on_scan_progress(self, current, total, name):
        self.status_label.setText(f"Сканирование: {current}/{total} — {name}")

    def on_scan_finished(self, count):
        self.scan_btn.setEnabled(True)
        self.status_label.setText(f"Готово. Найдено: {count}")
        self.refresh_plugins()

    def clean_junk(self):
        removed = clean_database_junk()
        self.refresh_plugins()
        QMessageBox.information(self, "Очистка", f"Удалено мусорных записей: {removed}")

    def open_chains_dialog(self):
        sel = self.selected_plugin()
        dlg = ChainsDialog(self, preselect_plugin_id=sel["id"] if sel else None)
        dlg.exec_()
        if self.current_category() == "Recent":
            self.refresh_plugins()

    def export_json(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить резервную копию", "vst_launcher_backup.json", "JSON (*.json)"
        )
        if not path:
            return
        try:
            p_cnt, c_cnt = export_backup_json(path)
            QMessageBox.information(
                self, "Экспорт готов", f"Сохранено плагинов: {p_cnt}\nЦепочек: {c_cnt}"
            )
        except Exception as exc:
            QMessageBox.warning(self, "Ошибка экспорта", str(exc))

    def import_json(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбери файл резервной копии", "", "JSON (*.json)"
        )
        if not path:
            return
        try:
            p_cnt, c_cnt = import_backup_json(path)
            self.refresh_plugins()
            QMessageBox.information(
                self, "Импорт готов", f"Обновлено плагинов: {p_cnt}\nВосстановлено цепочек: {c_cnt}"
            )
        except Exception as exc:
            QMessageBox.warning(self, "Ошибка импорта", str(exc))

    def pick_random_plugin(self):
        if not self.current_plugins:
            return
        idx = random.randrange(len(self.current_plugins))
        self.plugin_list.setCurrentRow(idx)
        self.plugin_list.scrollToItem(self.plugin_list.item(idx))

    def _populate_plugin_list(self, plugins, show_category=True, show_uses=False, keep_id=None):
        self.current_plugins = plugins
        self.count_label.setText(f"{len(plugins)} шт.")

        self.plugin_list.blockSignals(True)
        self.plugin_list.clear()

        target_row = -1
        for idx, item in enumerate(plugins):
            list_item = QListWidgetItem()
            list_item.setSizeHint(QSize(0, 56))
            self.plugin_list.addItem(list_item)

            row_widget = PluginRowWidget(
                item,
                show_category=show_category,
                show_uses=show_uses,
            )
            row_widget.favorite_toggled.connect(self.on_row_favorite_toggled)
            self.plugin_list.setItemWidget(list_item, row_widget)

            if keep_id is not None and item["id"] == keep_id:
                target_row = idx

        self.plugin_list.blockSignals(False)
        if target_row >= 0:
            self.plugin_list.setCurrentRow(target_row)

    def run_smart_search(self):
        query = self.smart_edit.text().strip()
        if not query:
            self.refresh_plugins()
            return

        all_plugins = get_plugins("All")
        matched = smart_recommend(query, all_plugins, limit=15)
        self._populate_plugin_list(matched, show_category=True, show_uses=False)

        if matched:
            self.status_label.setText(f"Умный подбор под «{query}»: лучшие совпадения сверху")
            self.plugin_list.setCurrentRow(0)
        else:
            self.status_label.setText(f"По запросу «{query}» ничего не нашлось — попробуй другие слова")

    def clear_smart_search(self):
        self.smart_edit.clear()
        self.status_label.setText("Двойной клик — открыть в Ableton · ПКМ — изменить, проводник, проверка")
        self.refresh_plugins()

    def refresh_plugins(self, keep_id=None):
        cat = self.current_category()
        search = self.search_edit.text()
        plugins = get_plugins(cat, search)
        show_cat = cat in ("All", "Favorites", "Recent")
        show_uses = cat == "Recent"
        self._populate_plugin_list(plugins, show_category=show_cat, show_uses=show_uses, keep_id=keep_id)

    def on_row_favorite_toggled(self, plugin_data):
        save_plugin_details(
            plugin_data["id"],
            plugin_data.get("category") or "Utility",
            bool(plugin_data.get("favorite")),
            plugin_data.get("note") or "",
            plugin_data.get("description") or detect_description(plugin_data["name"]),
        )
        if self.current_category() == "Favorites" and not plugin_data.get("favorite"):
            self.refresh_plugins()
        else:
            state = "добавлен в избранное" if plugin_data.get("favorite") else "убран из избранного"
            self.status_label.setText(f"{plugin_data['name']} — {state}")

    def show_plugin_context_menu(self, pos):
        item = self.plugin_list.itemAt(pos)
        if not item:
            return
        row_idx = self.plugin_list.row(item)
        if row_idx < 0 or row_idx >= len(self.current_plugins):
            return

        self.plugin_list.setCurrentRow(row_idx)
        plugin = self.current_plugins[row_idx]

        menu = QMenu(self)
        act_open = menu.addAction("Открыть в Ableton")
        act_edit = menu.addAction("Изменить (раздел, описание, заметка)...")
        fav_text = "Убрать из избранного" if plugin.get("favorite") else "Добавить в избранное"
        act_fav = menu.addAction(fav_text)
        menu.addSeparator()
        act_folder = menu.addAction("Открыть в проводнике")
        act_check = menu.addAction("Проверить через pedalboard")
        menu.addSeparator()
        act_delete = menu.addAction("Убрать из базы")

        chosen = menu.exec_(self.plugin_list.viewport().mapToGlobal(pos))
        if not chosen:
            return

        if chosen == act_open:
            self.trigger_ableton(plugin["name"], plugin_id=plugin["id"])
        elif chosen == act_edit:
            self.open_edit_dialog(plugin)
        elif chosen == act_fav:
            plugin["favorite"] = not bool(plugin.get("favorite"))
            self.on_row_favorite_toggled(plugin)
            if self.smart_edit.text().strip():
                self.run_smart_search()
            else:
                self.refresh_plugins(keep_id=plugin["id"])
        elif chosen == act_folder:
            open_in_explorer(plugin["file_path"])
        elif chosen == act_check:
            self.check_plugin(plugin)
        elif chosen == act_delete:
            remove_plugin(plugin["id"])
            self.status_label.setText(f"Удалён из базы: {plugin['name']}")
            if self.smart_edit.text().strip():
                self.run_smart_search()
            else:
                self.refresh_plugins()

    def open_edit_dialog(self, plugin):
        dlg = EditPluginDialog(plugin, self)
        dlg.exec_()
        if self.smart_edit.text().strip():
            self.run_smart_search()
        else:
            self.refresh_plugins(keep_id=plugin["id"])

    def trigger_ableton(self, plugin_name, plugin_id=None):
        if not plugin_name:
            return
        if self.ableton_worker and self.ableton_worker.isRunning():
            return
        QApplication.clipboard().setText(plugin_name)
        self.status_label.setText(f"Отправка в Ableton: {plugin_name}...")
        self.ableton_worker = AbletonWorker(plugin_name, plugin_id=plugin_id)
        self.ableton_worker.finished_send.connect(self.on_ableton_finished)
        self.ableton_worker.start()

    def on_ableton_finished(self, ok, msg):
        self.status_label.setText(msg)
        if ok and self.current_category() == "Recent":
            self.refresh_plugins()

    def on_item_double_clicked(self, item):
        row_index = self.plugin_list.row(item)
        if 0 <= row_index < len(self.current_plugins):
            row = self.current_plugins[row_index]
            self.trigger_ableton(row["name"], plugin_id=row["id"])

    def check_plugin(self, plugin):
        reply = QMessageBox.question(
            self,
            "Проверка pedalboard",
            f"Проверить {plugin['name']} через pedalboard?\nНекоторые плагины могут загружаться пару секунд или закрыть окно при сбое.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        _, message = inspect_plugin(plugin["file_path"])
        self.status_label.setText(message)