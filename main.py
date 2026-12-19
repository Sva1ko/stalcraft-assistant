import sys, json, urllib.request, urllib.parse
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QStackedWidget, QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QFormLayout, QDoubleSpinBox, QSpinBox, QComboBox,
    QFrame, QMessageBox, QSplitter, QPlainTextEdit
)
from PySide6.QtWebEngineWidgets import QWebEngineView

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
ITEMS_FILE = DATA_DIR / "items_ru.json"
MARKERS_FILE = DATA_DIR / "map_markers.json"
PRICES_FILE = DATA_DIR / "prices.json"
MAP_URL = "https://stalcraft.wiki/maps"
ITEMS_URL = "https://cdn.stalcraft.wiki/exbo_item_parser/listing.json"

STYLE = """
QMainWindow, QWidget { background: #101214; color: #e7e7e7; font-family: Segoe UI; font-size: 10pt; }
QLabel#brand { color: #e34b43; font-size: 17pt; font-weight: 800; letter-spacing: 1px; }
QLabel#muted { color: #92999f; }
QPushButton { background: #202428; color: #e7e7e7; border: 1px solid #343a40; border-radius: 7px; padding: 9px 12px; text-align: left; }
QPushButton:hover { background: #2a3035; border-color: #e34b43; }
QPushButton:checked { background: #482321; border-color: #e34b43; color: white; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit { background: #1b2024; border: 1px solid #343a40; border-radius: 6px; padding: 8px; color: white; }
QTableWidget { background: #171b1e; alternate-background-color: #1d2226; gridline-color: #343a40; border: 1px solid #343a40; }
QHeaderView::section { background: #252b30; color: #e7e7e7; padding: 8px; border: 0; }
QFrame#panel { background: #171b1e; border: 1px solid #30373c; border-radius: 10px; }
"""

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def write_json(path, data):
    DATA_DIR.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

class ItemLoader(QThread):
    loaded = Signal(list, str)
    def run(self):
        try:
            req = urllib.request.Request(ITEMS_URL, headers={"User-Agent": "STALCRAFT-Assistant/0.4"})
            with urllib.request.urlopen(req, timeout=20) as response:
                raw = json.loads(response.read().decode("utf-8"))
            parsed = []
            for item in raw:
                name = item.get("name", "")
                if isinstance(name, dict):
                    name = name.get("ru") or name.get("en") or "Без названия"
                parsed.append({
                    "id": str(item.get("id", "")),
                    "name": str(name),
                    "category": str(item.get("category", "Другое")),
                    "where": "",
                    "note": "Справочная запись; места фарма добавляются отдельно."
                })
            write_json(ITEMS_FILE, parsed)
            self.loaded.emit(parsed, f"База предметов обновлена: {len(parsed)} записей.")
        except Exception as exc:
            self.loaded.emit([], f"Не удалось обновить базу предметов: {exc}")

class PriceLoader(QThread):
    loaded = Signal(list, str)
    def run(self):
        # Intentionally does not invent live auction data. Public API availability/authentication
        # and regional market semantics must be confirmed before querying.
        cached = read_json(PRICES_FILE, [])
        self.loaded.emit(cached, "Показываю сохранённые цены. Автоматический источник аукциона ещё не подтверждён.")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("STALCRAFT Assistant — RU")
        self.resize(1380, 850)
        self.setMinimumSize(1080, 680)
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)

        sidebar = QFrame()
        sidebar.setFixedWidth(230)
        sidebar.setObjectName("panel")
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 18, 14, 14)
        brand = QLabel("STALCRAFT")
        brand.setObjectName("brand")
        side.addWidget(brand)
        sub = QLabel("ASSISTANT  /  RU")
        sub.setObjectName("muted")
        side.addWidget(sub)
        side.addSpacing(20)

        self.stack = QStackedWidget()
        self.buttons = []
        pages = [("⌖  Карта и отметки", 0), ("⌕  Предметы", 1), ("₽  Аукцион / цены", 2),
                 ("◈  Калькулятор", 3), ("⚙  Настройки", 4)]
        for label, index in pages:
            b = QPushButton(label)
            b.setCheckable(True)
            b.clicked.connect(lambda checked=False, i=index: self.show_page(i))
            side.addWidget(b)
            self.buttons.append(b)
        side.addStretch()
        footer = QLabel("Регион: RU — Россия\\nВерсия 0.4.0")
        footer.setObjectName("muted")
        side.addWidget(footer)

        self.stack.addWidget(self.map_page())
        self.stack.addWidget(self.items_page())
        self.stack.addWidget(self.prices_page())
        self.stack.addWidget(self.calculator_page())
        self.stack.addWidget(self.settings_page())
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.show_page(0)

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.buttons):
            b.setChecked(i == index)

    def page_heading(self, title, desc):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(4, 4, 4, 4)
        h = QLabel(title)
        h.setStyleSheet("font-size: 20pt; font-weight: 700;")
        d = QLabel(desc)
        d.setObjectName("muted")
        l.addWidget(h)
        l.addWidget(d)
        return w, l

    def map_page(self):
        page, layout = self.page_heading("Карта и пользовательские отметки", "Карта сообщества открывается внутри приложения. Отметки сохраняются локально.")
        controls = QHBoxLayout()
        self.marker_name = QLineEdit()
        self.marker_name.setPlaceholderText("Название отметки")
        self.marker_info = QLineEdit()
        self.marker_info.setPlaceholderText("Описание / что искать")
        add = QPushButton("＋ Добавить отметку")
        add.clicked.connect(self.add_marker)
        controls.addWidget(self.marker_name, 1)
        controls.addWidget(self.marker_info, 2)
        controls.addWidget(add)
        layout.addLayout(controls)

        split = QSplitter()
        self.map_view = QWebEngineView()
        self.map_view.setUrl(MAP_URL)
        split.addWidget(self.map_view)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(4, 0, 0, 0)
        lbl = QLabel("МОИ ОТМЕТКИ")
        lbl.setStyleSheet("font-weight: 700; color: #e34b43;")
        rv.addWidget(lbl)
        self.markers_table = QTableWidget(0, 2)
        self.markers_table.setHorizontalHeaderLabels(["Название", "Описание"])
        self.markers_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        rv.addWidget(self.markers_table, 1)
        delete = QPushButton("Удалить выбранную отметку")
        delete.clicked.connect(self.delete_marker)
        rv.addWidget(delete)
        split.addWidget(right)
        split.setSizes([850, 300])
        layout.addWidget(split, 1)
        self.refresh_markers()
        return page

    def refresh_markers(self):
        self.markers = read_json(MARKERS_FILE, [])
        self.markers_table.setRowCount(len(self.markers))
        for r, marker in enumerate(self.markers):
            self.markers_table.setItem(r, 0, QTableWidgetItem(marker.get("name", "")))
            self.markers_table.setItem(r, 1, QTableWidgetItem(marker.get("info", "")))

    def add_marker(self):
        name = self.marker_name.text().strip()
        info = self.marker_info.text().strip()
        if not name:
            QMessageBox.information(self, "Отметка", "Введи название отметки.")
            return
        self.markers = read_json(MARKERS_FILE, [])
        self.markers.append({"name": name, "info": info, "created": datetime.now().isoformat(timespec="minutes")})
        write_json(MARKERS_FILE, self.markers)
        self.marker_name.clear()
        self.marker_info.clear()
        self.refresh_markers()

    def delete_marker(self):
        row = self.markers_table.currentRow()
        if row < 0:
            return
        self.markers = read_json(MARKERS_FILE, [])
        if row < len(self.markers):
            self.markers.pop(row)
            write_json(MARKERS_FILE, self.markers)
        self.refresh_markers()

    def items_page(self):
        page, layout = self.page_heading("База предметов RU", "Локальная база с поиском и категориями. Места поиска можно дополнять своими заметками.")
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск предмета…")
        self.category = QComboBox()
        self.category.addItem("Все категории")
        refresh = QPushButton("⟳ Обновить базу")
        refresh.clicked.connect(self.refresh_items)
        top.addWidget(self.search, 1)
        top.addWidget(self.category)
        top.addWidget(refresh)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Предмет", "Категория", "Где искать", "ID / заметка"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.items = read_json(ITEMS_FILE, [])
        self.search.textChanged.connect(self.filter_items)
        self.category.currentTextChanged.connect(self.filter_items)
        layout.addLayout(top)
        layout.addWidget(self.table, 1)
        self.items_status = QLabel(f"Локально сохранено: {len(self.items)} предметов.")
        self.items_status.setObjectName("muted")
        layout.addWidget(self.items_status)
        self.filter_items()
        return page

    def refresh_items(self):
        self.items_status.setText("Загружаю базу…")
        self.item_loader = ItemLoader()
        self.item_loader.loaded.connect(self.items_loaded)
        self.item_loader.start()

    def items_loaded(self, items, message):
        self.items_status.setText(message)
        if items:
            self.items = items
            selected = self.category.currentText()
            self.category.blockSignals(True)
            self.category.clear()
            self.category.addItem("Все категории")
            self.category.addItems(sorted({x.get("category", "Другое") for x in items}))
            idx = self.category.findText(selected)
            if idx >= 0:
                self.category.setCurrentIndex(idx)
            self.category.blockSignals(False)
            self.filter_items()

    def filter_items(self, *_):
        q = self.search.text().casefold()
        cat = self.category.currentText()
        rows = [x for x in self.items
                if q in " ".join(str(x.get(k, "")) for k in ("name", "category", "where", "note", "id")).casefold()
                and (cat == "Все категории" or x.get("category") == cat)]
        self.table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            for c, key in enumerate(("name", "category", "where", "note")):
                self.table.setItem(r, c, QTableWidgetItem(item.get(key, "")))

    def prices_page(self):
        page, layout = self.page_heading("Аукцион и цены RU", "Рыночный мониторинг STALDATA + собственные заметки по ценам.")
        info = QLabel("Ниже встроен внешний мониторинг аукциона. Проверь, что выбран регион RU — Россия: предложения и история продаж могут обновляться с задержкой.")
        info.setObjectName("muted")
        info.setWordWrap(True)
        layout.addWidget(info)

        self.market_view = QWebEngineView()
        self.market_view.setUrl("https://staldata.org/auction")
        self.market_view.setMinimumHeight(390)
        layout.addWidget(self.market_view, 2)

        note = QFrame()
        note.setObjectName("panel")
        nl = QVBoxLayout(note)
        title = QLabel("Личные заметки по ценам")
        title.setStyleSheet("font-size: 13pt; font-weight: 700; color: #e34b43;")
        nl.addWidget(title)
        form = QFormLayout()
        self.price_item = QLineEdit()
        self.price_item.setPlaceholderText("Название предмета")
        self.price_value = QDoubleSpinBox()
        self.price_value.setMaximum(1_000_000_000)
        self.price_value.setSuffix(" ₽")
        self.price_note = QLineEdit()
        self.price_note.setPlaceholderText("Например: цена продажи / дата / комментарий")
        save = QPushButton("Сохранить цену в мои заметки")
        save.clicked.connect(self.save_price)
        form.addRow("Предмет:", self.price_item)
        form.addRow("Цена:", self.price_value)
        form.addRow("Примечание:", self.price_note)
        form.addRow(save)
        nl.addLayout(form)
        layout.addWidget(note)
        self.price_table = QTableWidget(0, 3)
        self.price_table.setHorizontalHeaderLabels(["Предмет", "Цена", "Примечание"])
        self.price_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.price_table, 1)
        self.refresh_prices()
        return page

    def refresh_prices(self):
        self.prices = read_json(PRICES_FILE, [])
        self.price_table.setRowCount(len(self.prices))
        for r, p in enumerate(self.prices):
            self.price_table.setItem(r, 0, QTableWidgetItem(p.get("item", "")))
            self.price_table.setItem(r, 1, QTableWidgetItem(f"{p.get('price', 0):,.2f} ₽".replace(",", " ")))
            self.price_table.setItem(r, 2, QTableWidgetItem(p.get("note", "")))

    def save_price(self):
        item = self.price_item.text().strip()
        if not item:
            QMessageBox.information(self, "Цена", "Введи название предмета.")
            return
        self.prices = read_json(PRICES_FILE, [])
        self.prices.append({"item": item, "price": self.price_value.value(),
                            "note": self.price_note.text().strip() or datetime.now().strftime("Добавлено %d.%m.%Y")})
        write_json(PRICES_FILE, self.prices)
        self.price_item.clear()
        self.price_note.clear()
        self.refresh_prices()

    def calculator_page(self):
        page, layout = self.page_heading("Деление добычи", "Расчёт чистой суммы и выплаты каждому участнику.")
        panel = QFrame()
        panel.setObjectName("panel")
        form = QFormLayout(panel)
        form.setContentsMargins(20, 20, 20, 20)
        self.total = QDoubleSpinBox()
        self.total.setMaximum(1_000_000_000)
        self.total.setDecimals(2)
        self.total.setSuffix(" ₽")
        self.count = QSpinBox()
        self.count.setRange(1, 50)
        self.count.setValue(2)
        self.fee = QDoubleSpinBox()
        self.fee.setRange(0, 100)
        self.fee.setSuffix(" %")
        self.names = QLineEdit()
        self.names.setPlaceholderText("Имена через запятую (необязательно)")
        form.addRow("Сумма продажи:", self.total)
        form.addRow("Количество игроков:", self.count)
        form.addRow("Общие расходы:", self.fee)
        form.addRow("Участники:", self.names)
        calc = QPushButton("Рассчитать доли")
        calc.clicked.connect(self.calculate)
        form.addRow(calc)
        self.result = QLabel("Введи сумму и количество участников.")
        self.result.setStyleSheet("font-size: 14pt; font-weight: 700; color: #65d68a; padding: 12px;")
        layout.addWidget(panel)
        layout.addWidget(self.result)
        layout.addStretch()
        return page

    def calculate(self):
        net = self.total.value() * (1 - self.fee.value() / 100)
        count = self.count.value()
        each = net / count
        names = [x.strip() for x in self.names.text().split(",") if x.strip()]
        lines = [f"{names[i] if len(names) == count else 'Игрок ' + str(i+1)}: {each:,.2f} ₽" for i in range(count)]
        self.result.setText((f"К распределению: {net:,.2f} ₽\\n" + "\\n".join(lines)).replace(",", " "))

    def settings_page(self):
        page, layout = self.page_heading("Настройки", "Региональная конфигурация.")
        panel = QFrame()
        panel.setObjectName("panel")
        form = QFormLayout(panel)
        form.setContentsMargins(20, 20, 20, 20)
        form.addRow("Регион:", QLabel("RU — Россия"))
        form.addRow("Язык:", QLabel("Русский"))
        form.addRow("Папка данных:", QLabel(str(DATA_DIR)))
        layout.addWidget(panel)
        layout.addStretch()
        return page

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
