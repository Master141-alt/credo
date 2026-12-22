import sys
import os
import sqlite3
import hashlib
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMessageBox, QStackedWidget,
    QTableWidget, QTableWidgetItem, QAbstractItemView,
    QHeaderView, QDialog, QFormLayout, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt

DB_NAME = "credo.db"


class ProfileDialog(QDialog):
    def __init__(self, login, role, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Профиль пользователя")
        self.setMinimumWidth(380)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        header = QLabel("Личная карточка пользователя")
        header.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50;")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)

        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                border-radius: 8px;
                padding: 15px;
            }
            QLabel {
                border: none;
                font-size: 13px;
                color: #2c3e50;
            }
        """)
        form = QFormLayout(card)
        form.setSpacing(10)

        info = self.get_user_details(login, role)
        for key, value in info.items():
            key_lbl = QLabel(f"<b>{key}:</b>")
            val_lbl = QLabel(str(value))
            val_lbl.setWordWrap(True)
            form.addRow(key_lbl, val_lbl)

        layout.addWidget(card)

        close_btn = QPushButton("Закрыть")
        close_btn.setFixedHeight(32)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #2c3e50;
                color: white;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #34495e; }
        """)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

    def get_user_details(self, login, role):
        role_map = {
            "admin": "Администратор",
            "prepod": "Преподаватель",
            "teacher": "Преподаватель",
            "student": "Ученик",
            "parent": "Родитель"
        }
        data = {
            "Логин": login,
            "Роль в системе": role_map.get(role, role)
        }

        try:
            with sqlite3.connect(DB_NAME) as conn:
                cur = conn.cursor()
                cur.execute("SELECT id FROM users WHERE login = ?", (login,))
                u_row = cur.fetchone()
                if not u_row:
                    return data
                user_id = u_row[0]

                if role in ("prepod", "teacher"):
                    cur.execute("""
                        SELECT t.full_name, s.title, t.email, t.phone
                        FROM teacher t
                        LEFT JOIN subjects s ON t.subject_id = s.id
                        WHERE t.user_id = ?
                    """, (user_id,))
                    row = cur.fetchone()
                    if row:
                        data["ФИО"] = row[0] or "—"
                        data["Ведёт предмет"] = row[1] or "—"
                        data["Почта"] = row[2] or "—"
                        data["Телефон"] = row[3] or "—"

                elif role == "admin":
                    cur.execute("SELECT full_name, position, email, phone FROM admins WHERE user_id = ?", (user_id,))
                    row = cur.fetchone()
                    if row:
                        data["ФИО"] = row[0] or "—"
                        data["Должность"] = row[1] or "—"
                        data["Почта"] = row[2] or "—"
                        data["Телефон"] = row[3] or "—"

                elif role == "student":
                    cur.execute("SELECT full_name, class_name, email, phone FROM students WHERE user_id = ?",
                                (user_id,))
                    row = cur.fetchone()
                    if row:
                        data["ФИО"] = row[0] or "—"
                        data["Класс"] = row[1] or "—"
                        data["Почта"] = row[2] or "—"
                        data["Телефон"] = (row[3] if len(row) > 3 and row[3] else "—")

                elif role == "parent":
                    cur.execute("""
                        SELECT p.full_name, st.full_name, st.class_name, p.phone, p.email
                        FROM parents p
                        LEFT JOIN students st ON p.student_id = st.id
                        WHERE p.user_id = ?
                    """, (user_id,))
                    row = cur.fetchone()
                    if row:
                        data["ФИО"] = row[0] or "—"
                        data["Ребёнок"] = f"{row[1]} ({row[2]})" if row[1] else "—"
                        data["Телефон"] = row[3] or "—"
                        data["Почта"] = row[4] or "—"

        except Exception as e:
            data["Примечание"] = f"Ошибка чтения БД: {e}"

        return data


class MainWindow(QWidget):
    def __init__(self, login: str, role: str):
        super().__init__()
        self.login = login
        self.role = role

        self.setWindowTitle(f"Credo — {self.role}")
        self.setMinimumSize(700, 500)

        main_layout = QVBoxLayout(self)
        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack)

        self.menu_page = self.create_menu_page()
        self.table_page = self.create_table_page()

        self.stack.addWidget(self.menu_page)   # индекс 0 (Главное меню)
        self.stack.addWidget(self.table_page)  # индекс 1 (Табель оценок)

    def create_menu_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        top_bar = QHBoxLayout()

        self.table_btn = QPushButton("Таблица")
        self.table_btn.clicked.connect(self.open_table)
        top_bar.addWidget(self.table_btn)

        if self.role == "admin":
            self.users_btn = QPushButton("Пользователи")
            self.users_btn.clicked.connect(self.open_admin_users)
            top_bar.addWidget(self.users_btn)

        top_bar.addStretch()

        self.infa_btn = QPushButton("Profile")
        self.infa_btn.clicked.connect(self.show_info)
        top_bar.addWidget(self.infa_btn)

        self.exit_btn = QPushButton("Выход")
        self.exit_btn.clicked.connect(self.logout)
        top_bar.addWidget(self.exit_btn)

        layout.addLayout(top_bar)

        info_card = QFrame()
        info_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        info_card.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                border-radius: 10px;
                padding: 25px;
            }
        """)

        card_layout = QVBoxLayout(info_card)
        card_layout.setSpacing(15)

        title_label = QLabel("Электронный журнал успеваемости «Credo»")
        title_label.setWordWrap(True)
        title_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #2c3e50; border: none;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        desc_label = QLabel(
            "Добро пожаловать в информационную систему учёта и контроля оценок.\n"
            "Для перехода к журналу успеваемости нажмите кнопку «Таблица».\n"
            "Проверить данные своей учётной записи и уровень прав можно в разделе «Profile»."
        )
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet("font-size: 14px; color: #566573; border: none;")
        desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card_layout.addStretch()
        card_layout.addWidget(title_label)
        card_layout.addWidget(desc_label)
        card_layout.addStretch()

        layout.addSpacing(15)
        layout.addWidget(info_card)
        return page

    def create_table_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        top_bar = QHBoxLayout()
        back_btn = QPushButton("← Назад")
        back_btn.setFixedHeight(30)
        back_btn.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        top_bar.addWidget(back_btn)
        top_bar.addStretch()

        if self.role in ("teacher", "admin"):
            add_btn = QPushButton("Добавить")
            add_btn.setFixedHeight(30)
            add_btn.clicked.connect(self.add_row)
            top_bar.addWidget(add_btn)

            save_btn = QPushButton("Сохранить")
            save_btn.setFixedHeight(30)
            save_btn.setStyleSheet(
                "background-color: #27ae60; color: white; font-weight: bold; border-radius: 4px; padding: 0 12px;"
            )
            save_btn.clicked.connect(self.save_grades)
            top_bar.addWidget(save_btn)

        layout.addLayout(top_bar)

        self.table = QTableWidget()
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                alternate-background-color: #f8f9fa;
                gridline-color: #e0e0e0;
                border: 1px solid #dcdcdc;
                border-radius: 6px;
                font-size: 13px;
            }
            QHeaderView::section {
                background-color: #2c3e50;
                color: white;
                font-weight: bold;
                padding: 8px;
                border: none;
                border-right: 1px solid #34495e;
            }
            QTableWidget::item:selected {
                background-color: #d6eaf8;
                color: #1c2833;
            }
        """)

        if self.role in ("student", "parent"):
            self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        layout.addWidget(self.table)
        return page

    def open_table(self):
        self.load_grades()
        self.stack.setCurrentIndex(1)

    def load_grades(self):
        try:
            with sqlite3.connect(DB_NAME) as conn:
                cursor = conn.cursor()
                if self.role == "student":
                    cursor.execute("""
                        SELECT s.full_name, sub.title, g.grade_date, g.grade_value
                        FROM grades g
                        JOIN students s ON g.student_id = s.id
                        JOIN users u ON s.user_id = u.id
                        JOIN subjects sub ON g.subject_id = sub.id
                        WHERE u.login = ?
                    """, (self.login,))
                elif self.role == "parent":
                    cursor.execute("""
                        SELECT s.full_name, sub.title, g.grade_date, g.grade_value
                        FROM grades g
                        JOIN students s ON g.student_id = s.id
                        JOIN parents p ON p.student_id = s.id
                        JOIN users u ON p.user_id = u.id
                        JOIN subjects sub ON g.subject_id = sub.id
                        WHERE u.login = ?
                    """, (self.login,))
                else:
                    cursor.execute("""
                        SELECT s.full_name, sub.title, g.grade_date, g.grade_value
                        FROM grades g
                        JOIN students s ON g.student_id = s.id
                        JOIN subjects sub ON g.subject_id = sub.id
                    """)
                rows = cursor.fetchall()

            headers = ["№", "Ученик", "Предмет", "Дата", "Оценка", "Средний балл"]
            self.table.setColumnCount(len(headers))
            self.table.setHorizontalHeaderLabels(headers)
            self.table.setRowCount(len(rows))

            avg_map = {}
            for st_name, subj, _, val in rows:
                avg_map.setdefault((st_name, subj), []).append(int(val))

            for row_idx, (st_name, subj, g_date, val) in enumerate(rows):
                grades_list = avg_map[(st_name, subj)]
                avg = round(sum(grades_list) / len(grades_list), 2)
                row_data = [
                    str(row_idx + 1),
                    str(st_name),
                    str(subj),
                    str(g_date),
                    str(val),
                    str(avg)
                ]
                for col_idx, text in enumerate(row_data):
                    item = QTableWidgetItem(text)
                    if col_idx in (0, 3, 4, 5):
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if col_idx in (0, 5):
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.table.setItem(row_idx, col_idx, item)

            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)

        except sqlite3.Error as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить оценки: {e}")

    def add_row(self):
        row_count = self.table.rowCount()
        self.table.insertRow(row_count)
        num_item = QTableWidgetItem(str(row_count + 1))
        num_item.setFlags(num_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.table.setItem(row_count, 0, num_item)

    def save_grades(self):
        try:
            with sqlite3.connect(DB_NAME) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM grades")
                for row in range(self.table.rowCount()):
                    st_item = self.table.item(row, 1)
                    subj_item = self.table.item(row, 2)
                    date_item = self.table.item(row, 3)
                    val_item = self.table.item(row, 4)

                    if st_item and subj_item and date_item and val_item:
                        st_name = st_item.text().strip()
                        subj_title = subj_item.text().strip()
                        g_date = date_item.text().strip()
                        g_val = int(val_item.text().strip())

                        cursor.execute("SELECT id FROM students WHERE full_name = ?", (st_name,))
                        st_row = cursor.fetchone()
                        if not st_row:
                            QMessageBox.warning(self, "Ошибка", f"Ученик '{st_name}' не найден в таблице students!")
                            return

                        cursor.execute("SELECT id FROM subjects WHERE title = ?", (subj_title,))
                        subj_row = cursor.fetchone()
                        if not subj_row:
                            QMessageBox.warning(self, "Ошибка", f"Предмет '{subj_title}' не найден в таблице subjects!")
                            return

                        cursor.execute(
                            "INSERT INTO grades (student_id, subject_id, grade_date, grade_value, quarter) VALUES (?, ?, ?, ?, 1)",
                            (st_row[0], subj_row[0], g_date, g_val)
                        )
                conn.commit()

            self.load_grades()
            QMessageBox.information(self, "Готово", "Изменения успешно сохранены в базу!")
        except ValueError:
            QMessageBox.warning(self, "Ошибка ввода", "Оценка должна быть целым числом (от 2 до 5)!")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось сохранить данные: {e}")

    def show_info(self):
        dialog = ProfileDialog(self.login, self.role, self)
        dialog.exec()

    def logout(self):
        self.auth_win = AuthWindow()
        self.auth_win.show()
        self.close()

    def open_admin_users(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Управление пользователями (Администратор)")
        dlg.setMinimumSize(620, 420)
        v_lay = QVBoxLayout(dlg)

        tbl = QTableWidget()
        tbl.verticalHeader().setVisible(False)
        tbl.setAlternatingRowColors(True)
        tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl.setStyleSheet("""
            QTableWidget { background-color: #ffffff; font-size: 13px; border: 1px solid #dcdcdc; }
            QHeaderView::section { background-color: #2c3e50; color: white; font-weight: bold; padding: 6px; }
            QTableWidget::item:selected { background-color: #d6eaf8; color: #1c2833; }
        """)

        with sqlite3.connect(DB_NAME) as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, login, role FROM users")
            users = cur.fetchall()

        tbl.setColumnCount(3)
        tbl.setHorizontalHeaderLabels(["ID", "Логин", "Роль в системе"])
        tbl.setRowCount(len(users))
        for r, (uid, ulogin, urole) in enumerate(users):
            for c, val in enumerate([str(uid), str(ulogin), str(urole)]):
                it = QTableWidgetItem(val)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                tbl.setItem(r, c, it)

        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v_lay.addWidget(tbl)

        add_bar = QHBoxLayout()
        new_login = QLineEdit()
        new_login.setPlaceholderText("Новый логин")
        new_pass = QLineEdit()
        new_pass.setPlaceholderText("Пароль")
        new_role = QLineEdit()
        new_role.setPlaceholderText("Роль (prepod/student/parent)")

        add_user_btn = QPushButton("Создать")
        add_user_btn.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold; padding: 0 10px;")

        del_user_btn = QPushButton("Удалить")
        del_user_btn.setStyleSheet("background-color: #c0392b; color: white; font-weight: bold; padding: 0 10px;")

        def create_user():
            l, p, r = new_login.text().strip(), new_pass.text().strip(), new_role.text().strip()
            if not l or not p or r not in ("admin", "prepod", "student", "parent"):
                QMessageBox.warning(dlg, "Ошибка", "Заполните все поля и укажите верную роль!")
                return
            p_hash = hashlib.sha256(p.encode("utf-8")).hexdigest()
            try:
                with sqlite3.connect(DB_NAME) as conn:
                    conn.execute("INSERT INTO users (login, password_hash, role) VALUES (?, ?, ?)", (l, p_hash, r))
                    conn.commit()
                QMessageBox.information(dlg, "Готово", f"Пользователь {l} добавлен!")
                dlg.accept()
                self.open_admin_users()
            except sqlite3.IntegrityError:
                QMessageBox.warning(dlg, "Ошибка", "Такой логин уже существует!")

        def delete_user():
            row = tbl.currentRow()
            if row < 0:
                QMessageBox.warning(dlg, "Внимание", "Сначала выберите пользователя в таблице!")
                return
            target_id = tbl.item(row, 0).text()
            target_login = tbl.item(row, 1).text()

            if target_login == self.login:
                QMessageBox.warning(dlg, "Запрещено", "Нельзя удалить собственную учётную запись администратора!")
                return

            reply = QMessageBox.question(
                dlg, "Подтверждение",
                f"Вы действительно хотите удалить пользователя «{target_login}»?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                try:
                    with sqlite3.connect(DB_NAME) as conn:
                        conn.execute("PRAGMA foreign_keys = ON;")
                        conn.execute("DELETE FROM users WHERE id = ?", (target_id,))
                        conn.commit()
                    QMessageBox.information(dlg, "Готово", f"Пользователь «{target_login}» удалён!")
                    dlg.accept()
                    self.open_admin_users()
                except sqlite3.Error as e:
                    QMessageBox.critical(dlg, "Ошибка БД", f"Не удалось удалить пользователя: {e}")

        add_user_btn.clicked.connect(create_user)
        del_user_btn.clicked.connect(delete_user)

        add_bar.addWidget(new_login)
        add_bar.addWidget(new_pass)
        add_bar.addWidget(new_role)
        add_bar.addWidget(add_user_btn)
        add_bar.addWidget(del_user_btn)
        v_lay.addLayout(add_bar)

        dlg.exec()


class AuthWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Credo")
        self.setFixedSize(400, 600)

        if not os.path.exists(DB_NAME):
            QMessageBox.critical(self, "Ошибка", f"База данных '{DB_NAME}' не найдена в папке проекта!")

        main_layout = QVBoxLayout(self)
        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack)

        self.login_page = self.create_login()
        self.stack.addWidget(self.login_page)

    def create_login(self):
        parent = QWidget()
        layout = QVBoxLayout(parent)

        enter_label = QLabel("Вход в Credo")
        layout.addWidget(enter_label, alignment=Qt.AlignmentFlag.AlignCenter)

        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("Логин")
        layout.addWidget(self.login_input)

        self.pass_input = QLineEdit()
        self.pass_input.setPlaceholderText("Пароль")
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.pass_input)

        enter_button = QPushButton("Войти")
        enter_button.clicked.connect(self.secret_code)
        layout.addWidget(enter_button)

        return parent

    def secret_code(self):
        login = self.login_input.text().strip()
        cod = self.pass_input.text()
        self.pass_input.clear()

        if not login or not cod:
            QMessageBox.warning(self, "Ошибка", "Заполни логин и пароль!")
            return

        pwd_hash = hashlib.sha256(cod.encode("utf-8")).hexdigest()
        try:
            with sqlite3.connect(DB_NAME) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT role FROM users WHERE login = ? AND password_hash = ?",
                    (login, pwd_hash)
                )
                user = cursor.fetchone()

            if user:
                role = user[0]
                try:
                    self.main_win = MainWindow(login, role)
                    self.main_win.show()
                    self.close()
                except Exception as e:
                    QMessageBox.critical(self, "Ошибка открытия окна", f"Причина:\n{e}")
            else:
                QMessageBox.critical(self, "Ошибка", "Неверный логин или пароль!")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Ошибка БД", f"Ошибка при работе с базой: {e}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyleSheet('''
        QWidget {
            font-size: 15px;
        }
        QLabel {
            font-size: 25px;
        }
        QLineEdit, QPushButton {
            height: 25px;
        }
    ''')

    win = AuthWindow()
    win.show()
    sys.exit(app.exec())
