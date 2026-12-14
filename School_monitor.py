import sqlite3
import os
import sys
import hashlib
from PyQt6.QtWidgets import (
    QMessageBox, QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QAbstractItemView
)
from PyQt6.QtCore import Qt

DB_NAME = "credo.db"


class MainWindow(QWidget):
    def __init__(self, login: str, role: str):
        super().__init__()
        self.login = login
        self.role = role

        self.setWindowTitle(f"Credo — {self.role}")
        self.setFixedSize(750, 500)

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

        self.infa_btn = QPushButton("Profile")
        self.infa_btn.clicked.connect(self.show_info)

        self.exit_btn = QPushButton("Выход")
        self.exit_btn.clicked.connect(self.logout)

        top_bar.addWidget(self.table_btn)
        top_bar.addStretch()
        top_bar.addWidget(self.infa_btn)
        top_bar.addWidget(self.exit_btn)

        layout.addLayout(top_bar)
        layout.addStretch()
        return page

    def create_table_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        top_bar = QHBoxLayout()
        back_btn = QPushButton("Back")
        back_btn.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        top_bar.addWidget(back_btn)
        top_bar.addStretch()

        if self.role == "prepod":
            add_btn = QPushButton("Добавить")
            add_btn.clicked.connect(self.add_row)
            top_bar.addWidget(add_btn)

            save_btn = QPushButton("Сохранить")
            save_btn.clicked.connect(self.save_grades)
            top_bar.addWidget(save_btn)

        layout.addLayout(top_bar)

        self.table = QTableWidget()
        if self.role == "student":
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
                    if col_idx in (0, 5):
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.table.setItem(row_idx, col_idx, item)

            self.table.resizeColumnsToContents()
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
        QMessageBox.information(
            self,
            "Профиль",
            f"Пользователь: {self.login}\nВаша роль: {self.role}"
        )

    def logout(self):
        self.auth_win = AuthWindow()
        self.auth_win.show()
        self.close()
class AuthWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Creed")
        self.setFixedSize(400, 600)

        if not os.path.exists(DB_NAME):
            QMessageBox.critical(self, "Ошибка", f"База данных '{DB_NAME}' не найдена в папке проекта!")

        main_layout = QVBoxLayout(self)
        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack)

        self.login_page = self.create_login()
        self.register = self.create_register()

        self.stack.addWidget(self.login_page)
        self.stack.addWidget(self.register)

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

        reg_button = QPushButton("Регистрация")
        reg_button.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        layout.addWidget(reg_button)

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
                self.main_win = MainWindow(login, role)
                self.main_win.show()
                self.close()
            else:
                QMessageBox.critical(self, "Ошибка", "Неверный логин или пароль!")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Ошибка БД", f"Ошибка при работе с базой: {e}")

    def create_register(self):
        parent = QWidget()
        layout = QVBoxLayout(parent)

        enter_label = QLabel("Регистрация в Credо")
        layout.addWidget(enter_label, alignment=Qt.AlignmentFlag.AlignCenter)

        self.login = QLineEdit()
        self.login.setPlaceholderText("Логин")
        layout.addWidget(self.login)

        self.password = QLineEdit()
        self.password.setPlaceholderText("Пароль")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.password)

        self.repeat_password = QLineEdit()
        self.repeat_password.setPlaceholderText("Повторите пароль")
        self.repeat_password.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.repeat_password)

        button = QPushButton("Зарегистрироваться")
        button.clicked.connect(self.check_register)
        layout.addWidget(button)

        login_button = QPushButton("Назад ко входу")
        login_button.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        layout.addWidget(login_button)

        return parent

    def check_register(self):
        login = self.login.text().strip()
        pwd = self.password.text()
        rep_pwd = self.repeat_password.text()

        if not login or not pwd or not rep_pwd:
            QMessageBox.warning(self, "Ошибка", "Заполни все поля!")
            return

        if pwd != rep_pwd:
            self.password.clear()
            self.repeat_password.clear()
            QMessageBox.critical(self, "Ошибка", "Пароли не совпадают!")
            return

        pwd_hash = hashlib.sha256(pwd.encode("utf-8")).hexdigest()
        try:
            with sqlite3.connect(DB_NAME) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO users (login, password_hash) VALUES (?, ?)",
                    (login, pwd_hash)
                )
                conn.commit()

            self.login.clear()
            self.password.clear()
            self.repeat_password.clear()

            QMessageBox.information(self, "Успех", "Регистрация прошла успешно!")
            self.main_win = MainWindow(login, "student")
            self.main_win.show()
            self.close()
        except sqlite3.IntegrityError:
            QMessageBox.critical(self, "Ошибка", "Такой логин уже занят!")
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
