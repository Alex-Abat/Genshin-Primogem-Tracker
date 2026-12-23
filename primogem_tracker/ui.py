"""Qt-интерфейс приложения Genshin Primogem Tracker."""

import json
from datetime import date, datetime, timedelta

from PySide6.QtCore import QDate, QSize, Qt
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QDateEdit,
)

from .database import Store
from .planner import PRIMOS_PER_PULL


WINDOW_SIZE = (980, 620)
WEEKDAY_NAMES = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")

MAIN_STYLE = """
QWidget { background:#20293a; color:#e8edf5; font-family:'Segoe UI'; font-size:9pt; }
QGroupBox { background:#29364a; border:1px solid #b99a62; border-radius:7px; margin-top:6px; padding:4px; font-weight:bold; }
QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 5px; color:#d8c69b; }
QPushButton { background:#344760; color:#f5f1df; padding:3px 7px; border:1px solid #c2aa78; border-radius:5px; }
QPushButton:hover { background:#465d78; }
QPushButton:pressed { background:#26394f; }
QPushButton#primaryButton { background:#b99a62; color:#20293a; font-weight:bold; }
QPushButton#dangerButton { color:#ffd7d7; border-color:#9a6262; }
QPushButton#spendButton { color:#ffd7d7; border-color:#9a6262; }
QSpinBox,QComboBox,QDateEdit { background:#263650; color:#f5f1df; padding:3px; border:1px solid #7f91aa; border-radius:4px; }
QProgressBar { background:#263650; height:14px; text-align:center; border:1px solid #7f91aa; border-radius:4px; }
QProgressBar::chunk { background:#c7ae76; border-radius:3px; }
QLabel { background:transparent; }
QLabel#balanceValue { color:#fff4c7; font-size:58pt; font-weight:bold; }
QLabel#pullValue { color:#d8c69b; font-size:14pt; font-weight:bold; }
QLabel#rewardAmount { color:#bdc9dc; font-size:8pt; }
QLabel#status { color:#d8c69b; min-height:18px; }
QLabel#goalTitle { background:#3a4961; border:1px solid #d8c69b; border-radius:6px; padding:5px; color:#fff4c7; font-size:11pt; font-weight:bold; }
QFrame#dayCard { background:#263650; border:1px solid #53647d; border-radius:6px; }
QScrollArea { background:transparent; }
"""

HISTORY_STYLE = """
QWidget { background:#20293a; color:#e8edf5; font-family:'Segoe UI'; font-size:9pt; }
QTableWidget { background:#242f43; alternate-background-color:#29364a; gridline-color:#59677c; }
QHeaderView::section { background:#344760; color:#d8c69b; padding:4px; border:1px solid #59677c; }
"""


def format_number(number):
    """Форматирует числа с пробелами для удобного чтения."""
    return f"{number:,}".replace(",", " ")


class GoalDialog(QDialog):
    """Диалог настройки параметров плана накопления."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setWindowTitle("План накоплений")

        self.pulls = QSpinBox()
        self.pulls.setRange(1, 500)
        self.pulls.setValue(cfg["weekly_goal_pulls"])
        self.days = QSpinBox()
        self.days.setRange(1, 31)
        self.days.setSuffix(" дн.")
        self.days.setValue(cfg.get("plan_days", 7))
        self.start = QDateEdit()
        self.start.setCalendarPopup(True)
        self.start.setDisplayFormat("dd.MM.yyyy")
        self.start.setDateRange(QDate(2000, 1, 1), QDate(2100, 12, 31))
        self.start.setDate(QDate.currentDate())
        self.spread = QSpinBox()
        self.spread.setRange(0, 30)
        self.spread.setSuffix("%")
        self.spread.setValue(cfg["spread_percent"])
        self.mode = QComboBox()
        self.mode.addItem("Случайный с ограничением разброса", "random")
        self.mode.addItem("Равномерный", "equal")
        self.mode.setCurrentIndex(0 if cfg["distribution"] == "random" else 1)
        self.carry = QCheckBox("Переносить недобор на оставшиеся дни")
        self.carry.setChecked(cfg["carry_over"])

        form = QFormLayout()
        form.addRow("Цель, круток:", self.pulls)
        form.addRow("Количество дней:", self.days)
        form.addRow("Дата начала:", self.start)
        form.addRow("Распределение:", self.mode)
        form.addRow("Разброс:", self.spread)
        form.addRow("", self.carry)

        button = QPushButton("Сохранить план")
        button.clicked.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(QLabel("1 крутка = 160 примогемов"))
        layout.addWidget(button)

    def values(self):
        return {
            "weekly_goal_pulls": self.pulls.value(),
            "plan_days": self.days.value(),
            "plan_start": self.start.date().toPython(),
            "spread_percent": self.spread.value(),
            "distribution": self.mode.currentData(),
            "carry_over": self.carry.isChecked(),
        }


class HistoryWindow(QDialog):
    """Отдельное окно с сохранёнными операциями по балансу."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("История операций")
        self.resize(680, 500)
        self.setWindowIcon(QIcon(str(parent.base / "assets" / "history.svg")))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Дата и время", "Изменение", "Баланс", "Операция"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 175)
        self.table.setColumnWidth(1, 90)
        self.table.setColumnWidth(2, 90)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self.table)
        self.setStyleSheet(HISTORY_STYLE)

    def closeEvent(self, event):
        self.parentWidget().history_closed()
        super().closeEvent(event)


class MainWindow(QWidget):
    """Главное окно приложения."""

    def __init__(self, base):
        super().__init__()
        self.base = base
        self.cp = base / "config.json"
        self.cfg = self.load_cfg()
        self.store = Store(base / "teyvat_monitor.sqlite3")
        self.setWindowTitle("Genshin Primogem Tracker | ручной счётчик")
        self.setWindowIcon(QIcon(str(base / "assets" / "primogem.svg")))
        self.build()
        self.history_window = HistoryWindow(self)
        self.refresh()
        self.setFixedSize(*WINDOW_SIZE)

    def load_cfg(self):
        data = {
            "weekly_goal_pulls": 20,
            "plan_days": 7,
            "spread_percent": 10,
            "distribution": "random",
            "carry_over": True,
        }
        if self.cp.exists():
            try:
                data.update(json.loads(self.cp.read_text(encoding="utf-8")))
            except Exception:
                pass
        return data

    def save_cfg(self):
        self.cp.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    def svg_pixmap(self, name, size=28):
        pixmap = QPixmap(str(self.base / "assets" / name))
        return pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def build(self):
        """Собирает секции интерфейса с планом слева и основным блоком справа."""
        title_row = self.build_title()
        balance_box = self.build_balance()
        controls = self.build_balance_controls()
        rewards = self.build_rewards()
        plan = self.build_plan()

        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(4)
        main_layout.addLayout(title_row)
        main_layout.addWidget(balance_box)
        main_layout.addLayout(controls)
        main_layout.addWidget(rewards)

        self.status = QLabel("")
        self.status.setObjectName("status")
        main_layout.addWidget(self.status)

        root = QHBoxLayout(self)
        root.setContentsMargins(5, 5, 5, 5)
        root.setSpacing(7)
        root.addWidget(plan, 1)
        root.addWidget(main, 2)
        self.setStyleSheet(MAIN_STYLE)

    def build_title(self):
        title_logo = QLabel()
        title_logo.setPixmap(self.svg_pixmap("genshin.svg", 180))
        self.history_toggle = QPushButton("История")
        self.history_toggle.setIcon(QIcon(str(self.base / "assets" / "history.svg")))
        self.history_toggle.setIconSize(QSize(16, 16))
        self.history_toggle.setToolTip("Показать или закрыть окно истории")
        self.history_toggle.clicked.connect(self.toggle_history)

        layout = QGridLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(1, 0)
        layout.setColumnStretch(2, 1)
        layout.addWidget(title_logo, 0, 1, Qt.AlignCenter)
        layout.addWidget(self.history_toggle, 0, 2, Qt.AlignRight)
        return layout

    def build_balance(self):
        self.balance = QLabel()
        self.balance.setObjectName("balanceValue")
        self.balance.setAlignment(Qt.AlignCenter)
        self.balance.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        balance_icon = QLabel()
        balance_icon.setPixmap(self.svg_pixmap("primogem.svg", 42))
        self.pull = QLabel()
        self.pull.setObjectName("pullValue")
        self.pull.setAlignment(Qt.AlignCenter)

        box = QGroupBox("Текущий баланс")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(8, 4, 8, 5)
        layout.setSpacing(1)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.balance)
        row.addWidget(balance_icon)
        row.addStretch()
        layout.addLayout(row, 1)
        layout.addWidget(self.pull)
        return box

    def build_balance_controls(self):
        self.amount = QSpinBox()
        self.amount.setRange(1, 999999)
        self.amount.setValue(160)
        add = QPushButton("+ Добавить")
        add.setToolTip("Добавить введённое количество")
        add.clicked.connect(lambda: self.op(self.amount.value(), "Получено"))
        spend = QPushButton("− Потратить")
        spend.setObjectName("spendButton")
        spend.setToolTip("Потратить введённое количество")
        spend.clicked.connect(lambda: self.spend(self.amount.value()))
        exact = QPushButton("Точный баланс")
        exact.setToolTip("Задать баланс по данным из игры")
        exact.clicked.connect(self.exact)

        layout = QHBoxLayout()
        layout.addWidget(QLabel("Количество"))
        layout.addWidget(self.amount)
        layout.addWidget(add)
        layout.addWidget(spend)
        layout.addWidget(exact)
        return layout

    def build_rewards(self):
        rewards = QGroupBox("Быстрое получение")
        layout = QGridLayout(rewards)
        layout.setSpacing(5)
        for index, (name, amount) in enumerate(
            (
                ("Обычный сундук", 2),
                ("Изысканный сундук", 5),
                ("Драгоценный сундук", 10),
                ("Роскошный сундук", 40),
                ("Точка телепорта", 5),
                ("Обучение", 1),
            )
        ):
            button = QPushButton()
            button.setMinimumHeight(46)
            button_layout = QVBoxLayout(button)
            button_layout.setContentsMargins(4, 3, 4, 3)
            button_layout.setSpacing(0)
            name_label = QLabel("✦ " + name)
            name_label.setAlignment(Qt.AlignCenter)
            name_label.setAttribute(Qt.WA_TransparentForMouseEvents)
            amount_label = QLabel(f"{amount} примогемов")
            amount_label.setObjectName("rewardAmount")
            amount_label.setAlignment(Qt.AlignCenter)
            amount_label.setAttribute(Qt.WA_TransparentForMouseEvents)
            button_layout.addWidget(name_label)
            button_layout.addWidget(amount_label)
            button.clicked.connect(lambda checked=False, n=name, a=amount: self.fixed_reward(n, a))
            layout.addWidget(button, index // 3, index % 3)

        layout.addWidget(self.build_quest_rewards(), 2, 0, 1, 3)
        layout.addWidget(self.build_achievement_rewards(), 3, 0, 1, 3)
        return rewards

    def build_quest_rewards(self):
        box = QGroupBox("Квесты")
        layout = QHBoxLayout(box)
        for amount in (20, 30, 40, 60):
            button = QPushButton(str(amount))
            button.clicked.connect(lambda checked=False, a=amount: self.fixed_reward("Квест", a))
            layout.addWidget(button)
        custom = QPushButton("Другое")
        custom.clicked.connect(lambda: self.reward("Квест", 60))
        layout.addWidget(custom)
        return box

    def build_achievement_rewards(self):
        box = QGroupBox("Достижения")
        layout = QHBoxLayout(box)
        for amount in (5, 10, 20):
            button = QPushButton(str(amount))
            button.clicked.connect(lambda checked=False, a=amount: self.fixed_reward("Достижение", a))
            layout.addWidget(button)
        custom = QPushButton("Другое")
        custom.clicked.connect(lambda: self.reward("Достижение", 20))
        layout.addWidget(custom)
        return box

    def build_plan(self):
        goal_box = QGroupBox("Цель по плану")
        self.gtitle = QLabel()
        self.gtitle.setObjectName("goalTitle")
        self.gtitle.setWordWrap(True)
        self.gdetail = QLabel()
        self.gdetail.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setMinimumHeight(16)
        self.day_scroll = QScrollArea()
        self.day_scroll.setWidgetResizable(True)
        self.day_scroll.setFrameShape(QFrame.NoFrame)
        self.day_container = QWidget()
        self.day_layout = QVBoxLayout(self.day_container)
        self.day_layout.setContentsMargins(0, 0, 0, 0)
        self.day_layout.setSpacing(5)
        self.day_scroll.setWidget(self.day_container)

        make = QPushButton("Создать / изменить план")
        make.setObjectName("primaryButton")
        make.setToolTip("Создать план или изменить параметры текущего")
        make.clicked.connect(self.make_goal)
        delete = QPushButton("Удалить")
        delete.setObjectName("dangerButton")
        delete.clicked.connect(self.delete_goal)
        goal_icon = QLabel()
        goal_icon.setPixmap(self.svg_pixmap("goal.svg", 26))
        goal_header = QHBoxLayout()
        goal_header.addWidget(goal_icon)
        goal_header.addWidget(self.gtitle, 1)

        layout = QVBoxLayout(goal_box)
        layout.setContentsMargins(7, 6, 7, 7)
        layout.setSpacing(6)
        layout.addLayout(goal_header)
        layout.addWidget(self.gdetail)
        layout.addWidget(self.bar)
        layout.addWidget(self.day_scroll, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(make)
        buttons.addWidget(delete)
        layout.addLayout(buttons)

        plan = QWidget()
        plan_layout = QVBoxLayout(plan)
        plan_layout.setContentsMargins(5, 5, 5, 5)
        plan_layout.addWidget(goal_box)
        return plan

    def set_status(self, text):
        self.status.setText(text)

    def op(self, amount, note):
        self.store.change(amount, note)
        sign = "+" if amount >= 0 else ""
        self.set_status(f"{note}: {sign}{amount} примогемов")
        self.refresh()

    def spend(self, amount):
        if amount > self.store.balance():
            QMessageBox.warning(self, "Недостаточно примогемов", "Количество трат больше текущего баланса.")
            self.set_status("Операция не выполнена: недостаточно примогемов")
            return
        self.op(-amount, "Потрачено")

    def fixed_reward(self, name, amount):
        self.op(amount, name)

    def toggle_history(self):
        if self.history_window.isVisible():
            self.history_window.close()
        else:
            self.history_window.show()
            self.history_window.raise_()
            self.history_window.activateWindow()
            self.history_toggle.setText("Скрыть")

    def history_closed(self):
        self.history_toggle.setText("История")

    def exact(self):
        value, ok = QInputDialog.getInt(
            self,
            "Точный баланс",
            "Баланс примогемов в игре:",
            self.store.balance(),
            0,
            999999,
        )
        if ok:
            self.store.set_balance(value)
            self.set_status("Баланс установлен по точному значению")
            self.refresh()

    def reward(self, name, default):
        value, ok = QInputDialog.getInt(
            self,
            name,
            "Фактическое количество полученных примогемов:",
            default,
            1,
            999999,
        )
        if ok:
            self.fixed_reward(name, value)

    def rebuild_days(self, goal, actual, target):
        """Обновляет карточки дней, не меняя данные плана и общую компоновку."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(5)
        start = date.fromisoformat(goal["week"])

        for index in range(goal["days"]):
            plan_day = start + timedelta(days=index)
            day = plan_day.isoformat()
            plan_amount = target.get(day, 0)
            fact_amount = actual.get(day, 0)
            card = QFrame()
            card.setObjectName("dayCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(6, 4, 6, 4)
            card_layout.setSpacing(2)

            title = QLabel(
                f"{WEEKDAY_NAMES[plan_day.weekday()]}, "
                f"{plan_day.strftime('%d.%m.%Y')}"
            )
            title.setStyleSheet("font-weight:bold;color:#d8c69b;")
            remaining = max(0, plan_amount - fact_amount)
            if fact_amount >= plan_amount and plan_amount > 0:
                state = "Выполнено"
                state_style = "color:#8fd7ad;"
            elif remaining:
                state = f"Осталось {format_number(remaining)}"
                state_style = "color:#cbd5e4;"
            else:
                state = "Без цели"
                state_style = "color:#cbd5e4;"

            values = QLabel(
                f"{format_number(fact_amount)} / {format_number(plan_amount)} прим."
            )
            values.setStyleSheet("font-size:8pt;color:#e8edf5;")
            state_label = QLabel(state)
            state_label.setStyleSheet("font-size:8pt;" + state_style)
            progress = QProgressBar()
            progress.setMinimumHeight(10)
            progress.setMaximum(max(1, plan_amount))
            progress.setValue(max(0, min(plan_amount, fact_amount)))
            progress.setFormat("")

            card_layout.addWidget(title)
            card_layout.addWidget(values)
            card_layout.addWidget(state_label)
            card_layout.addWidget(progress)
            layout.addWidget(card)
        layout.addStretch()
        self.day_container = container
        self.day_scroll.setWidget(container)

    def make_goal(self):
        dialog = GoalDialog(self.cfg, self)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        start = values.pop("plan_start")
        self.cfg.update(values)
        self.save_cfg()
        self.store.create_goal(
            self.cfg["weekly_goal_pulls"],
            self.cfg["spread_percent"],
            self.cfg["distribution"],
            self.cfg["carry_over"],
            day=start,
            days=self.cfg["plan_days"],
        )
        self.refresh()

    def delete_goal(self):
        goal = self.store.goal()
        if not goal:
            return
        if QMessageBox.question(self, "Удалить", "Удалить текущий план?") != QMessageBox.Yes:
            return
        # Обе таблицы используют дату начала плана как общий идентификатор.
        with self.store.db() as db:
            db.execute("DELETE FROM goals WHERE week=?", (goal["week"],))
            db.execute("DELETE FROM targets WHERE week=?", (goal["week"],))
        self.refresh()

    def refresh_history(self):
        rows = self.store.history()
        table = self.history_window.table
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for index, (time, delta, balance_after, note) in enumerate(rows):
            try:
                display_time = datetime.fromisoformat(time).strftime("%H:%M %d.%m.%Y")
            except (TypeError, ValueError):
                display_time = time
            delta_text = ("+" if delta >= 0 else "") + format_number(delta)
            values = [
                display_time,
                delta_text,
                format_number(balance_after),
                note or "",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 1:
                    item.setForeground(Qt.green if delta > 0 else Qt.red)
                table.setItem(index, column, item)
            table.setRowHeight(index, 24)
        table.setSortingEnabled(True)

    def refresh(self):
        balance = self.store.balance()
        font_size = 58 if balance < 100000 else 46
        self.balance.setFont(QFont("Segoe UI", font_size, QFont.Bold))
        self.balance.setText(format_number(balance))
        self.pull.setText(f"{balance // PRIMOS_PER_PULL} целых круток")
        self.refresh_history()

        summary = self.store.summary()
        if summary:
            goal, actual, target, total, net = summary
            self.gtitle.setText(
                f"Цель: {goal['pulls']} круток\n"
                f"{format_number(total)} примогемов"
            )
            self.gdetail.setText(
                f"Чистый прогресс: {format_number(net)} / "
                f"{format_number(total)} · осталось "
                f"{format_number(max(0, total - net))}"
            )
            self.bar.setValue(max(0, min(100, round(net / total * 100))))
            self.rebuild_days(goal, actual, target)
        else:
            self.gtitle.setText("План не создан")
            self.gdetail.setText("Создайте план для начала отсчёта")
            self.bar.setValue(0)
            container = QWidget()
            layout = QVBoxLayout(container)
            empty = QLabel("План появится здесь")
            empty.setAlignment(Qt.AlignCenter)
            layout.addWidget(empty)
            layout.addStretch()
            self.day_container = container
            self.day_scroll.setWidget(container)
