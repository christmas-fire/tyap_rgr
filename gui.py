import os
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Optional

from logic_dpda import (
    TreeNode,
    create_markdown_dpdt,
    get_grammar_and_sdts_text,
    run_dpdt,
)
from visualizer import draw_tree_on_canvas, render_tree_png


class MarkdownTranslatorGUI:
    """Главное окно графического интерфейса."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("РГР")
        self.root.geometry("1080x680")
        self.root.minsize(860, 540)

        self.dpdt = create_markdown_dpdt()
        self.last_input: str = ""
        self.last_trace: str = ""
        self.last_html: str = ""
        self.last_tree: Optional[TreeNode] = None
        self.last_success: bool = False
        self._tree_photo: Optional[tk.PhotoImage] = None

        self._build_menu()
        self._build_ui()

    def _build_menu(self) -> None:
        """Создаёт верхнее меню строго по требованиям задания и макета."""
        menubar = tk.Menu(self.root)

        menubar.add_command(label="Автор", command=self.show_author)
        menubar.add_command(label="Тема", command=self.show_theme)
        menubar.add_command(label="Справка", command=self.show_help)
        menubar.add_command(label="Расчёты", command=self.show_calculations)

        save_menu = tk.Menu(menubar, tearoff=0)
        save_menu.add_command(
            label="1. Без расчетов", command=self.save_without_calculations
        )
        save_menu.add_command(
            label="2. С расчетами", command=self.save_with_calculations
        )
        menubar.add_cascade(label="Запись результатов в файл", menu=save_menu)

        self.root.config(menu=menubar)
        self.root.bind("<F5>", lambda _event: self.run_translation())

    def _build_ui(self) -> None:
        """Создаёт 3 кнопки, две области (ввод/вывод) и строку ошибок."""
        btn_bar = ttk.Frame(self.root, padding=(10, 8))
        btn_bar.pack(fill=tk.X)

        ttk.Button(
            btn_bar,
            text="Транслировать (F5)",
            command=self.run_translation,
        ).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Button(
            btn_bar,
            text="Загрузить пример",
            command=self.load_from_file,
        ).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Button(
            btn_bar,
            text="Очистить",
            command=self.clear_input,
        ).pack(side=tk.LEFT)

        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        # Левая форма: ввод входной цепочки Markdown
        left_frame = ttk.LabelFrame(
            main_paned, text="Входная цепочка", padding=6
        )
        self.input_box = scrolledtext.ScrolledText(
            left_frame, wrap=tk.WORD, font=("Consolas", 11), undo=True
        )
        self.input_box.pack(fill=tk.BOTH, expand=True)
        main_paned.add(left_frame, weight=1)

        # Правая часть: вкладки «Результат», «Расчеты», «Дерево вывода»
        right_frame = ttk.Frame(main_paned)
        self.notebook = ttk.Notebook(right_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Вкладка 1: Результат (открыта по умолчанию)
        res_tab = ttk.Frame(self.notebook, padding=6)
        self.result_box = scrolledtext.ScrolledText(
            res_tab, wrap=tk.WORD, font=("Consolas", 11), state=tk.DISABLED
        )
        self.result_box.pack(fill=tk.BOTH, expand=True)
        self.notebook.add(res_tab, text="Результат")

        # Вкладка 2: Расчеты (все такты автомата)
        calc_tab = ttk.Frame(self.notebook, padding=6)
        self.calc_box = scrolledtext.ScrolledText(
            calc_tab, wrap=tk.WORD, font=("Consolas", 10), state=tk.DISABLED
        )
        self.calc_box.pack(fill=tk.BOTH, expand=True)
        self.notebook.add(calc_tab, text="Расчеты")

        # Вкладка 3: Дерево вывода (отрисовка графа)
        tree_tab = ttk.Frame(self.notebook, padding=6)
        self.tree_canvas = tk.Canvas(tree_tab, bg="white")
        v_scroll = ttk.Scrollbar(
            tree_tab, orient=tk.VERTICAL, command=self.tree_canvas.yview
        )
        h_scroll = ttk.Scrollbar(
            tree_tab, orient=tk.HORIZONTAL, command=self.tree_canvas.xview
        )
        self.tree_canvas.configure(
            yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set
        )
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.tree_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.notebook.add(tree_tab, text="Дерево вывода")

        main_paned.add(right_frame, weight=1)

        # Нижняя строка ошибок
        error_frame = ttk.Frame(self.root, padding=(10, 0, 10, 8))
        error_frame.pack(fill=tk.X, side=tk.BOTTOM)

        self.error_var = tk.StringVar(value="Ошибок нет.")
        self.error_label = tk.Label(
            error_frame,
            textvariable=self.error_var,
            anchor=tk.W,
            justify=tk.LEFT,
            relief=tk.SUNKEN,
            bd=1,
            padx=8,
            pady=5,
            fg="#1F2937",
            bg="#F9FAFB",
            font=("Segoe UI", 10),
        )
        self.error_label.pack(fill=tk.X)

    @staticmethod
    def _set_readonly_text(
        widget: scrolledtext.ScrolledText, content: str
    ) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.configure(state=tk.DISABLED)

    def _set_error_status(self, message: str, is_error: bool) -> None:
        self.error_var.set(message)
        if is_error:
            self.error_label.configure(fg="#B91C1C", bg="#FEF2F2")
        else:
            self.error_label.configure(fg="#065F46", bg="#ECFDF5")

    def run_translation(self) -> bool:
        """Запускает МП-преобразователь на введённой цепочке."""
        raw_input = self.input_box.get("1.0", tk.END)
        if raw_input.endswith("\n"):
            raw_input = raw_input[:-1]

        try:
            accepted, trace_line, html_out, reason, parse_tree = run_dpdt(
                self.dpdt, raw_input
            )

            self.last_input = raw_input
            self.last_trace = trace_line
            self.last_tree = parse_tree
            self.last_success = accepted

            self._set_readonly_text(self.calc_box, trace_line)

            if accepted:
                self.last_html = html_out
                self._set_readonly_text(self.result_box, html_out)
                render_res = render_tree_png(parse_tree)
                self._render_tree_view(parse_tree, render_res.png_path)
                if render_res.warning:
                    self._set_error_status(
                        f"Перевод выполнен успешно. ({render_res.warning})",
                        is_error=False,
                    )
                else:
                    self._set_error_status(
                        "Ошибок нет. Перевод успешно выполнен.",
                        is_error=False,
                    )
                return True

            self.last_html = ""
            self._set_readonly_text(self.result_box, "")
            self.tree_canvas.delete("all")
            self._set_error_status(f"Ошибка: {reason}", is_error=True)
            return False

        except Exception as exc:
            self.last_success = False
            self.last_html = ""
            self._set_readonly_text(self.result_box, "")
            self.tree_canvas.delete("all")
            self._set_error_status(f"Ошибка обработки: {exc}", is_error=True)
            return False

    def _render_tree_view(
        self, tree: TreeNode, png_path: Optional[str]
    ) -> None:
        self.tree_canvas.delete("all")
        if png_path:
            try:
                self._tree_photo = tk.PhotoImage(file=png_path)
                self.tree_canvas.create_image(
                    10, 10, anchor=tk.NW, image=self._tree_photo
                )
                self.tree_canvas.configure(
                    scrollregion=(
                        0,
                        0,
                        self._tree_photo.width() + 20,
                        self._tree_photo.height() + 20,
                    )
                )
                return
            except tk.TclError:
                pass
        draw_tree_on_canvas(self.tree_canvas, tree)

    def load_from_file(self) -> None:
        """Кнопка «Загрузить пример»: открывает .txt в текущей директории."""
        try:
            file_path = filedialog.askopenfilename(
                title="Выберите файл с входной цепочкой",
                initialdir=os.getcwd(),
                filetypes=[
                    ("Текстовые файлы (*.txt)", "*.txt"),
                    ("Markdown файлы (*.md)", "*.md"),
                    ("Все файлы (*.*)", "*.*"),
                ],
            )
            if not file_path:
                return

            with open(file_path, "r", encoding="utf-8") as file_obj:
                content = file_obj.read()

            self.input_box.delete("1.0", tk.END)
            self.input_box.insert("1.0", content)
            self._set_error_status(
                f"Файл загружен: {os.path.basename(file_path)}",
                is_error=False,
            )
        except Exception as exc:
            self._set_error_status(
                f"Ошибка чтения файла: {exc}", is_error=True
            )

    def clear_input(self) -> None:
        """Кнопка «Очистить»: очищает форму для ввода входной цепочки."""
        self.input_box.delete("1.0", tk.END)
        self.error_label.configure(fg="#1F2937", bg="#F9FAFB")
        self.error_var.set("Поле ввода очищено.")

    def show_author(self) -> None:
        """Пункт меню «Автор»."""
        messagebox.showinfo(
            "Автор",
            "Бабешко Александр Владимирович\n"
            "Группа ИП-314",
        )

    def show_theme(self) -> None:
        """Пункт меню «Тема»."""
        messagebox.showinfo(
            "Тема",
            "Блок 7. Мини-компилятор\n"
            "(12) Написать транслятор из простого языка разметки в HTML. То есть, создать\n"
            "парсер для языка, где *текст* становится <i>текст</i>, **текст** — <b>текст</b>,\n"
            "и т.д."
        )

    def show_help(self) -> None:
        """Пункт меню «Справка» — формат входных данных и инструкция."""
        win = tk.Toplevel(self.root)
        win.title("Справка")
        win.geometry("680x500")
        win.transient(self.root)

        box = scrolledtext.ScrolledText(
            win, wrap=tk.WORD, font=("Consolas", 10), padx=10, pady=10
        )
        box.pack(fill=tk.BOTH, expand=True)

        example = (
            "# Заголовок первого уровня\n"
            "## Заголовок второго уровня\n"
            "Обычный текст с *курсивом*, **жирным**, ***жирным курсивом***,\n"
            "~~зачёркнутым~~ текстом и `фрагментом кода`."
        )

        help_text = (
            "Инструкция по работе:\n"
            "1. Введите текст на языке разметки в левое поле (или нажмите\n"
            "   «Загрузить пример» для выбора текстового файла).\n"
            "2. Нажмите «Транслировать (F5)».\n"
            "3. В правой части выберите вкладку:\n"
            "   - «Результат» — готовый HTML;\n"
            "   - «Расчеты» — все такты МП-преобразователя;\n"
            "   - «Дерево вывода» — граф дерева вывода.\n"
            "4. При ошибке разбора её описание появится в нижней строке.\n\n"
            "Поддерживаемые конструкции:\n"
            "  # текст                 -> <h1>текст</h1> (и так вплоть до <h6>)\n"
            "  *текст*                 -> <i>текст</i>\n"
            "  **текст**               -> <b>текст</b>\n"
            "  ***текст***             -> <i><b>текст</b></i>\n"
            "  ~~текст~~               -> <s>текст</s>\n"
            "  `текст`                 -> <code>текст</code>\n\n"
            "Пример входных данных:\n"
            "----------------------------------------\n"
            f"{example}\n"
            "----------------------------------------\n\n"
            f"{get_grammar_and_sdts_text()}\n"
        )
        box.insert("1.0", help_text)
        box.configure(state=tk.DISABLED)

        ttk.Button(win, text="Закрыть", command=win.destroy).pack(pady=8)

    def show_calculations(self) -> None:
        """Пункт меню «Расчёты»: отображает такты работы МП-преобразователя."""
        self.run_translation()
        self.notebook.select(1)

        win = tk.Toplevel(self.root)
        win.title("Расчёты")
        win.geometry("760x420")
        win.transient(self.root)

        box = scrolledtext.ScrolledText(
            win, wrap=tk.WORD, font=("Consolas", 10), padx=10, pady=10
        )
        box.pack(fill=tk.BOTH, expand=True)
        box.insert(
            "1.0",
            self.last_trace if self.last_trace else "Нет данных о тактах.",
        )
        box.configure(state=tk.DISABLED)

        ttk.Button(win, text="Закрыть", command=win.destroy).pack(pady=8)

    def save_without_calculations(self) -> None:
        """Пункт меню «1. Без расчетов»: сохраняет только выходной HTML."""
        if not self.run_translation():
            return

        try:
            path = filedialog.asksaveasfilename(
                title="Сохранить результат без расчетов",
                initialdir=os.getcwd(),
                defaultextension=".html",
                filetypes=[
                    ("HTML-файл (*.html)", "*.html"),
                    ("Текстовый файл (*.txt)", "*.txt"),
                ],
            )
            if not path:
                return

            with open(path, "w", encoding="utf-8") as file_obj:
                file_obj.write(self.last_html)

            self._set_error_status(
                f"Результат сохранён в файл: {path}", is_error=False
            )
        except Exception as exc:
            self._set_error_status(
                f"Ошибка записи файла: {exc}", is_error=True
            )

    def save_with_calculations(self) -> None:
        """Пункт меню «2. С расчетами»: входная цепочка, такты и HTML."""
        if not self.run_translation():
            return

        try:
            path = filedialog.asksaveasfilename(
                title="Сохранить результат с расчетами",
                initialdir=os.getcwd(),
                defaultextension=".txt",
                filetypes=[("Текстовый файл (*.txt)", "*.txt")],
            )
            if not path:
                return

            report = (
                "Входная цепочка:\n"
                f"{self.last_input}\n\n"
                "Такты работы МП-преобразователя:\n"
                f"{self.last_trace}\n\n"
                "Выходная цепочка:\n"
                f"{self.last_html}\n"
            )
            with open(path, "w", encoding="utf-8") as file_obj:
                file_obj.write(report)

            self._set_error_status(
                f"Отчёт с расчётами сохранён в файл: {path}", is_error=False
            )
        except Exception as exc:
            self._set_error_status(
                f"Ошибка записи файла: {exc}", is_error=True
            )
