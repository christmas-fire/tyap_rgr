"""Отрисовка дерева вывода с помощью Graphviz и резервной схемы на Canvas."""

from dataclasses import dataclass
import os
import shutil
import tempfile
import tkinter as tk
from typing import Dict, Optional, Tuple

from logic_dpda import TreeNode

try:
    import graphviz
except ImportError:  # pragma: no cover
    graphviz = None  # type: ignore[assignment]

_NONTERMINAL_NODES = frozenset({"S", "B", "I+", "I", "C+", "C", "E"})


@dataclass
class RenderResult:
    """Результат отрисовки дерева вывода."""

    png_path: Optional[str]
    dot_source: str
    warning: Optional[str] = None


def _ensure_graphviz_in_path() -> None:
    """Добавляет стандартные пути Graphviz на Windows в PATH при наличии dot.exe."""
    if shutil.which("dot") is not None:
        return
    candidates = [
        r"C:\Program Files\Graphviz\bin",
        r"C:\Program Files (x86)\Graphviz\bin",
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""), "Programs", "Graphviz", "bin"
        ),
        os.path.join(
            os.environ.get("USERPROFILE", ""),
            "scoop",
            "apps",
            "graphviz",
            "current",
            "bin",
        ),
    ]
    for path in candidates:
        if path and os.path.isfile(os.path.join(path, "dot.exe")):
            os.environ["PATH"] = path + os.pathsep + os.environ.get("PATH", "")
            break


def _safe_label(symbol: str) -> str:
    """Заменяет символы, отсутствующие в шрифте Arial (например ⊣), на читаемые."""
    return symbol.replace("⊣", "EOF")


def _node_style(symbol: str) -> Tuple[str, str]:
    """Возвращает цвет и форму узла дерева вывода."""
    if symbol in {"S", "B"}:
        return "#DCEAFE", "ellipse"
    if symbol in _NONTERMINAL_NODES or symbol in {"<i>", "<b>", "<b><i>", "<s>", "<code>"} or symbol.startswith(
    ("Heading", "Bold", "Italic", "Strike", "Code")
    ):
        return "#E2F7E1", "ellipse"
    if symbol == "λ":
        return "#F3F4F6", "ellipse"
    return "#FFF5D6", "box"


def build_dot_source(root: TreeNode) -> str:
    """Генерирует описание дерева вывода в формате DOT."""
    if graphviz is not None:
        dot = graphviz.Digraph(comment="ParseTree", format="png")
        dot.attr("graph", rankdir="TB", bgcolor="white")
        dot.attr("node", fontname="Arial", fontsize="10", style="filled")
        counter = 0

        def walk(node: TreeNode, parent_id: Optional[str] = None) -> None:
            nonlocal counter
            node_id = f"n{counter}"
            counter += 1
            fill, shape = _node_style(node.symbol)
            dot.node(
                node_id,
                label=_safe_label(node.symbol),
                fillcolor=fill,
                shape=shape,
            )
            if parent_id is not None:
                dot.edge(parent_id, node_id)
            for child in node.children:
                walk(child, node_id)

        walk(root)
        return dot.source

    lines = [
        "digraph ParseTree {",
        '  node [fontname="Arial", fontsize="10", style="filled"];',
    ]
    counter = 0

    def walk_manual(node: TreeNode, parent_id: Optional[str] = None) -> None:
        nonlocal counter
        node_id = f"n{counter}"
        counter += 1
        fill, shape = _node_style(node.symbol)
        label = _safe_label(node.symbol)
        escaped = label.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(
            f'  {node_id} [label="{escaped}", '
            f'fillcolor="{fill}", shape="{shape}"];'
        )
        if parent_id is not None:
            lines.append(f"  {parent_id} -> {node_id};")
        for child in node.children:
            walk_manual(child, node_id)

    walk_manual(root)
    lines.append("}")
    return "\n".join(lines)


def render_tree_png(root: TreeNode) -> RenderResult:
    """Рендерит дерево вывода в PNG с помощью Graphviz."""
    dot_source = build_dot_source(root)
    if graphviz is None:
        return RenderResult(
            png_path=None,
            dot_source=dot_source,
            warning="Пакет graphviz не установлен — использована отрисовка на Canvas.",
        )

    _ensure_graphviz_in_path()
    out_path = os.path.join(tempfile.gettempdir(), "tyap_parse_tree")
    try:
        src = graphviz.Source(dot_source, format="png")
        png_file = src.render(filename=out_path, cleanup=True)
        return RenderResult(png_path=png_file, dot_source=dot_source)
    except Exception as exc:
        return RenderResult(
            png_path=None,
            dot_source=dot_source,
            warning=(
                f"Graphviz (dot) недоступен ({exc}) — "
                "использована отрисовка на Canvas."
            ),
        )


def draw_tree_on_canvas(canvas: tk.Canvas, root: TreeNode) -> None:
    """Резервная отрисовка дерева вывода на tk.Canvas."""
    canvas.delete("all")
    x_step = 95
    y_step = 65
    next_x = 65
    positions: Dict[int, Tuple[int, int]] = {}

    def layout(node: TreeNode, depth: int) -> int:
        nonlocal next_x
        if not node.children:
            x = next_x
            next_x += x_step
        else:
            xs = [layout(ch, depth + 1) for ch in node.children]
            x = (xs[0] + xs[-1]) // 2
        positions[id(node)] = (x, 40 + depth * y_step)
        return x

    layout(root, 0)

    def draw_edges(node: TreeNode) -> None:
        px, py = positions[id(node)]
        for ch in node.children:
            cx, cy = positions[id(ch)]
            canvas.create_line(px, py + 15, cx, cy - 15, arrow=tk.LAST)
            draw_edges(ch)

    def draw_nodes(node: TreeNode) -> None:
        x, y = positions[id(node)]
        fill, shape = _node_style(node.symbol)
        raw_text = _safe_label(node.symbol)
        text = raw_text if len(raw_text) <= 18 else raw_text[:15] + "..."
        half_w = max(22, min(90, len(text) * 4 + 10))
        if shape == "ellipse":
            canvas.create_oval(
                x - half_w,
                y - 15,
                x + half_w,
                y + 15,
                fill=fill,
                outline="#374151",
            )
        else:
            canvas.create_rectangle(
                x - half_w,
                y - 15,
                x + half_w,
                y + 15,
                fill=fill,
                outline="#374151",
            )
        canvas.create_text(x, y, text=text, font=("Arial", 9))
        for ch in node.children:
            draw_nodes(ch)

    draw_edges(root)
    draw_nodes(root)
    bbox = canvas.bbox("all")
    if bbox:
        canvas.configure(
            scrollregion=(
                bbox[0] - 25,
                bbox[1] - 25,
                bbox[2] + 25,
                bbox[3] + 25,
            )
        )
