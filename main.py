import tkinter as tk

from gui import MarkdownTranslatorGUI


def main() -> None:
    root = tk.Tk()
    MarkdownTranslatorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
