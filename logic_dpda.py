from dataclasses import dataclass, field
from itertools import product
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

EMPTY_SYMBOLS = {"λ", "lambda", "eps", "epsilon", "ε", ""}

INLINE_TAGS = ("***", "**", "*", "~~")
TAG_SHORT = {"***": "3", "**": "2", "*": "1", "~~": "~"}
OPEN_HTML = {"***": "<i><b>", "**": "<b>", "*": "<i>", "~~": "<s>"}
CLOSE_HTML = {"***": "</b></i>", "**": "</b>", "*": "</i>", "~~": "</s>"}
NODE_LABELS = {
    "***": "<i><b>",
    "**": "<b>",
    "*": "<i>",
    "~~": "<s>",
    "`": "<code>",
}


@dataclass
class TreeNode:
    """Узел дерева вывода грамматики."""

    symbol: str
    children: List["TreeNode"] = field(default_factory=list)


def get_grammar_and_sdts_text() -> str:
    """Возвращает формальное описание КС-грамматики и СУ-схемы."""
    lines = [
        "КС-грамматика G = ({S, B, I+, I, C+, C, E}, {h1-6, ***, **, *, ~~, `, text, \\n}, P, S):",
        "   P:",
        "      S   -> B S | λ",
        "      B   -> h1-6 I+ E | I+ E | \\n",
        "      E   -> \\n | λ",
        "      I+  -> text I | *** I+ *** I | ** I+ ** I "
        "| * I+ * I | ~~ I+ ~~ I | ` C+ ` I",
        "      I   -> text I | *** I+ *** I | ** I+ ** I "
        "| * I+ * I | ~~ I+ ~~ I | ` C+ ` I | λ",
        "      C+  -> text C",
        "      C   -> text C | λ",
        "",
        "СУ-схема T = ({S, B, I+, I, C+, C, E}, {h1-6, ***, **, *, ~~, `, text, \\n}, {<h1-6>,</h1-6>,<i>,</i>,<b>,</b>,<s>,</s>,<code>,</code>,text,\n}, R, S):",
        "   R:",
        "      (1)  S -> B S,              B S",
        "      (2)  S -> λ,                λ",
        "      (3)  B -> h1-6 I+ E,        <h1-6> I+ </h1-6> E  (k = 1..6)",
        "      (4)  B -> I+ E,           I+ E",
        "      (5)  B -> \\n,               \\n",
        "      (6)  E -> \\n,             \\n",
        "      (7)  E -> λ,              λ",
        "      (8)  I+ -> *** I+ *** I,    <i><b> I+ </b></i> I",
        "      (9)  I+ -> ** I+ ** I,      <b> I+ </b> I",
        "      (10) I+ -> * I+ * I,        <i> I+ </i> I",
        "      (11) I+ -> ~~ I+ ~~ I,      <s> I+ </s> I",
        "      (12) I+ -> ` C+ ` I,        <code> C+ </code> I",
        "      (13) I+ -> text I,          text I",
        "      (14) I  -> λ,               λ",
        "      (15) C+ -> text C,          text C",
        "      (16) C  -> text C | λ,      text C | λ",
    ]
    return "\n".join(lines)


def _format_state(base: str, mask: Tuple[str, ...]) -> str:
    if not mask:
        return base
    codes = ",".join(TAG_SHORT[t] for t in mask)
    return f"{base}[{codes}]"


def _parse_mask_from_state(state: str) -> Tuple[str, ...]:
    if "[" not in state:
        return ()
    inside = state[state.index("[") + 1 : state.index("]")]
    rev_map = {v: k for k, v in TAG_SHORT.items()}
    return tuple(rev_map[c] for c in inside.split(",") if c)


def create_markdown_dpdt() -> Dict[str, Any]:
    """Создаёт формальный МП-преобразователь для языка разметки Markdown -> HTML."""
    all_masks: List[Tuple[str, ...]] = []
    for bits in product((False, True), repeat=len(INLINE_TAGS)):
        mask = tuple(tag for tag, flag in zip(INLINE_TAGS, bits) if flag)
        all_masks.append(mask)

    Q: Set[str] = {"q0", "q_nl", "qf"}
    for mask in all_masks:
        Q.add(_format_state("q_need", mask))
        Q.add(_format_state("q1", mask))
        Q.add(_format_state("q_code_need", mask))
        Q.add(_format_state("q_code", mask))

    heading_tokens = {f"h{k}" for k in range(1, 7)}
    V: Set[str] = (
        heading_tokens
        | {"***", "**", "*", "~~", "`", "text", "\\n", "⊣"}
    )
    V_prime: Set[str] = {
        "<h1>..<h6>", "</h1>..</h6>", "<b>", "</b>",
        "<i>", "</i>", "<s>", "</s>", "<code>", "</code>", "text", "\\n",
    }
    Z: Set[str] = {"z0"} | heading_tokens | set(INLINE_TAGS) | {"`"}

    transitions: Dict[
        Tuple[str, str, str],
        Tuple[str, Tuple[str, ...], str],
    ] = {}

    # 1. Начало документа (q0) и начало новой строки (q_nl)
    for start_state in ("q0", "q_nl"):
        for k in range(1, 7):
            hk = f"h{k}"
            transitions[(start_state, hk, "z0")] = (
                "q_need",
                (hk, "z0"),
                f"<h{k}>",
            )
        for tag in INLINE_TAGS:
            transitions[(start_state, tag, "z0")] = (
                _format_state("q_need", (tag,)),
                (tag, "z0"),
                OPEN_HTML[tag],
            )
        transitions[(start_state, "`", "z0")] = (
            "q_code_need",
            ("`", "z0"),
            "<code>",
        )
        transitions[(start_state, "text", "z0")] = ("q1", ("z0",), "text")
        transitions[(start_state, "\\n", "z0")] = ("q_nl", ("z0",), "\n")

    transitions[("q_nl", "⊣", "z0")] = ("qf", (), "")

    # 2. Обязательное непустое содержимое внутри заголовка или тега (q_need)
    for mask in all_masks:
        q_need = _format_state("q_need", mask)
        q_next_1 = _format_state("q1", mask)
        q_c_need = _format_state("q_code_need", mask)

        for z in Z:
            transitions[(q_need, "text", z)] = (q_next_1, (z,), "text")
            transitions[(q_need, "`", z)] = (q_c_need, ("`", z), "<code>")
            for tag in INLINE_TAGS:
                if tag not in mask:
                    new_mask = tuple(t for t in INLINE_TAGS if t in mask or t == tag)
                    transitions[(q_need, tag, z)] = (
                        _format_state("q_need", new_mask),
                        (tag, z),
                        OPEN_HTML[tag],
                    )

    # 3. Продолжение строки и закрытие тегов (q1)
    for mask in all_masks:
        q_curr = _format_state("q1", mask)
        q_c_need = _format_state("q_code_need", mask)

        for z in Z:
            transitions[(q_curr, "text", z)] = (q_curr, (z,), "text")
            transitions[(q_curr, "`", z)] = (q_c_need, ("`", z), "<code>")
            for tag in INLINE_TAGS:
                if tag not in mask:
                    new_mask = tuple(t for t in INLINE_TAGS if t in mask or t == tag)
                    transitions[(q_curr, tag, z)] = (
                        _format_state("q_need", new_mask),
                        (tag, z),
                        OPEN_HTML[tag],
                    )

        for tag in mask:
            reduced_mask = tuple(t for t in mask if t != tag)
            transitions[(q_curr, tag, tag)] = (
                _format_state("q1", reduced_mask),
                (),
                CLOSE_HTML[tag],
            )

    # Завершение строки (\n) или всей цепочки (⊣) возможно только при mask == ()
    transitions[("q1", "\\n", "z0")] = ("q_nl", ("z0",), "\n")
    transitions[("q1", "⊣", "z0")] = ("qf", (), "")
    for k in range(1, 7):
        hk = f"h{k}"
        transitions[("q1", "\\n", hk)] = ("q_nl", (), f"</h{k}>\n")
        transitions[("q1", "⊣", hk)] = ("qf", (), f"</h{k}>")

    # 4. Состояния встроенного кода (`...`)
    for mask in all_masks:
        q_c_need = _format_state("q_code_need", mask)
        q_c = _format_state("q_code", mask)
        q_ret = _format_state("q1", mask)

        transitions[(q_c_need, "text", "`")] = (q_c, ("`",), "text")
        transitions[(q_c, "text", "`")] = (q_c, ("`",), "text")
        transitions[(q_c, "`", "`")] = (q_ret, (), "</code>")

    return {
        "Q": Q,
        "V": V,
        "V_prime": V_prime,
        "Z": Z,
        "delta": "δ",
        "q0": "q0",
        "z0": "z0",
        "F": {"qf"},
        "transitions": transitions,
    }


def format_configuration(
    state: str, remaining_input: str, stack: Tuple[str, ...], output_tape: str
) -> str:
    """Форматирует конфигурацию в строку"""
    rem_str = remaining_input.replace("\n", "\\n") if remaining_input else "λ"
    stack_str = "".join(stack) if stack else "λ"
    out_str = output_tape.replace("\n", "\\n") if output_tape else "λ"
    return f"({state},{rem_str},{stack_str},{out_str})"


def _get_next_token(
    remaining_input: str, state: str, stack: Tuple[str, ...]
) -> Tuple[Optional[Tuple[str, str, int]], Optional[str]]:
    """Выделяет следующую лексему из непрочитанной части входной цепочки"""
    if not remaining_input:
        return None, None

    if remaining_input.startswith("⊣"):
        return ("⊣", "⊣", 1), None

    if remaining_input.startswith("\n"):
        return ("\\n", "\n", 1), None

    in_code = state.startswith("q_code")
    at_line_start = state in {"q0", "q_nl"}

    if in_code:
        if remaining_input.startswith("`"):
            return ("`", "`", 1), None
        end = 0
        while end < len(remaining_input):
            if remaining_input[end] in {"\n", "⊣", "`"}:
                break
            end += 1
        val = remaining_input[:end]
        return ("text", val, end), None

    if at_line_start and remaining_input.startswith("#"):
        count = 0
        while count < len(remaining_input) and remaining_input[count] == "#":
            count += 1
        after = remaining_input[count : count + 1]
        if after in {" ", "\t", "\n", "⊣", ""}:
            if count > 6:
                hashes = "#" * count
                return (
                    None,
                    f"лексическая ошибка: недопустимый уровень заголовка "
                    f"'{hashes}' (поддерживаются уровни от 1 до 6)",
                )
            consumed = count
            while (
                consumed < len(remaining_input)
                and remaining_input[consumed] in {" ", "\t"}
            ):
                consumed += 1
            return (f"h{count}", remaining_input[:consumed], consumed), None

    if remaining_input.startswith("*"):
        run_length = 0
        while (
            run_length < len(remaining_input)
            and remaining_input[run_length] == "*"
        ):
            run_length += 1

        closing_length = 0
        first_closing_marker: Optional[str] = None
        for marker in stack:
            if marker not in {"*", "**", "***"}:
                break
            if first_closing_marker is None:
                first_closing_marker = marker
            closing_length += len(marker)
            if (
                closing_length == run_length
                and first_closing_marker is not None
            ):
                return (
                    first_closing_marker,
                    first_closing_marker,
                    len(first_closing_marker),
                ), None
            if closing_length > run_length:
                break

    for sym in ("***", "**", "*", "~~", "`"):
        if remaining_input.startswith(sym):
            return (sym, sym, len(sym)), None

    end = 0
    while end < len(remaining_input):
        ch = remaining_input[end]
        if ch in {"\n", "⊣", "*", "`"}:
            break
        if remaining_input[end:].startswith("~~"):
            break
        end += 1

    val = remaining_input[:end]
    return ("text", val, end), None


def _diagnose_syntax_error(
    state: str,
    token_type: Optional[str],
    token_val: Optional[str],
    top_stack: str,
    stack: Tuple[str, ...],
    delta_sym: str,
) -> str:
    """Формирует понятное сообщение об ошибке при отсутствии перехода"""
    sym_str = "\\n" if token_type == "\\n" else (token_val if token_val else "λ")
    missing_rule = f"отсутствует переход {delta_sym}({state},{sym_str},{top_stack})"

    if state == "q0" and token_val == "⊣":
        msg = "пустая входная строка"
    elif state.startswith("q_need"):
        if token_type in {"\\n", "⊣"}:
            if top_stack.startswith("h"):
                lvl = int(top_stack[1:])
                msg = f"пустой заголовок после '{'#' * lvl}'"
            else:
                msg = f"не закрыт маркер '{top_stack}' (пустое содержимое)"
        elif token_val == top_stack:
            msg = f"пустой блок форматирования '{top_stack}{top_stack}'"
        elif token_val in INLINE_TAGS:
            msg = (
                f"недопустимый маркер '{token_val}' "
                f"(ожидалось содержимое внутри '{top_stack}')"
            )
        else:
            msg = f"ожидалось содержимое после '{top_stack}'"
    elif state.startswith("q_code_need"):
        if token_val == "`":
            msg = "пустой блок встроенного кода '``'"
        else:
            msg = "не закрыт маркер встроенного кода '`'"
    elif state.startswith("q_code"):
        msg = "не закрыт маркер встроенного кода '`' до конца строки"
    elif state.startswith("q1"):
        if token_type in {"\\n", "⊣"}:
            msg = f"в строке не закрыт маркер '{top_stack}'"
        elif token_val in INLINE_TAGS:
            if token_val in stack and top_stack != token_val:
                msg = (
                    f"нарушен порядок закрытия тегов: ожидался маркер "
                    f"'{top_stack}', встречен '{token_val}'"
                )
            elif top_stack != "z0" and not top_stack.startswith("h"):
                msg = (
                    f"неожиданный маркер '{token_val}' "
                    f"(ожидалось закрытие '{top_stack}')"
                )
            else:
                msg = f"неожиданный маркер '{token_val}'"
        else:
            msg = f"неожиданная лексема '{sym_str}'"
    else:
        msg = "синтаксическая ошибка разбора"

    return f"{missing_rule} ({msg})"


def _build_grammar_parse_tree(
    tokens: List[Tuple[str, str]], complete: bool = True
) -> TreeNode:
    """Строит дерево, явно раскрывая нетерминалы и продукции КС-грамматики."""
    position = 0

    def peek() -> Optional[Tuple[str, str]]:
        return tokens[position] if position < len(tokens) else None

    def take(expected: Optional[str] = None) -> Tuple[str, str]:
        nonlocal position
        token = peek()
        if token is None and not complete and expected is not None:
            # Ожидаемый терминал показывается как незавершённый лист.
            return expected, ""
        if token is None or (expected is not None and token[0] != expected):
            found = token[0] if token else "конец токенов"
            raise ValueError(
                f"Не удалось построить дерево по грамматике: "
                f"ожидался токен {expected!r}, получен {found!r}"
            )
        position += 1
        return token

    def terminal(token_type: str, token_val: str) -> TreeNode:
        if token_val == "" and not complete:
            label = f"… {token_type}"
        elif token_type == "text":
            label = f"{token_val!r}"
        elif token_type.startswith("h"):
            label = f"{token_val!r}"
        elif token_type == "\\n":
            label = r"\\n"
        else:
            label = token_type
        return TreeNode(label)

    def epsilon(node: TreeNode) -> None:
        node.children.append(TreeNode("λ"))

    def parse_s() -> TreeNode:
        node = TreeNode("S")
        if peek() is None:
            if not complete:
                return node
            # S -> λ
            epsilon(node)
            return node

        # S -> B S
        node.children.append(parse_b())
        node.children.append(parse_s())
        return node

    def parse_b() -> TreeNode:
        node = TreeNode("B")
        token = peek()
        if token is None:
            raise ValueError("Для B отсутствует входной токен")

        if token[0] == "\\n":
            # B -> \n
            node.children.append(terminal(*take("\\n")))
            return node

        if token[0].startswith("h"):
            # B -> h1-6 I+ E
            node.children.append(terminal(*take(token[0])))
            node.children.append(parse_i("I+", frozenset()))
            node.children.append(parse_e())
            return node

        # B -> I+ E
        node.children.append(parse_i("I+", frozenset()))
        node.children.append(parse_e())
        return node

    def parse_e() -> TreeNode:
        node = TreeNode("E")
        if peek() is None and not complete:
            return node
        if peek() is not None and peek()[0] == "\\n":
            # E -> \n
            node.children.append(terminal(*take("\\n")))
        else:
            # E -> λ
            epsilon(node)
        return node

    def parse_i(name: str, stops: frozenset[str]) -> TreeNode:
        node = TreeNode(name)
        token = peek()
        if token is None or token[0] == "\\n" or token[0] in stops:
            if name == "I":
                if token is None and not complete:
                    return node
                # I -> λ
                epsilon(node)
                return node
            if token is None and not complete:
                return node
            raise ValueError("I+ не может быть пустым по заданной грамматике")

        kind, value = token
        if kind == "text":
            # I+ -> text I | I -> text I
            node.children.append(terminal(*take("text")))
            node.children.append(parse_i("I", stops))
        elif kind in INLINE_TAGS:
            # I+/I -> маркер I+ маркер I
            open_tag, open_value = take(kind)
            node.children.append(terminal(open_tag, open_value))
            node.children.append(parse_i("I+", frozenset({kind})))
            close_tag, close_value = take(kind)
            node.children.append(terminal(close_tag, close_value))
            node.children.append(parse_i("I", stops))
        elif kind == "`":
            # I+/I -> ` C+ ` I
            open_tag, open_value = take("`")
            node.children.append(terminal(open_tag, open_value))
            node.children.append(parse_c())
            close_tag, close_value = take("`")
            node.children.append(terminal(close_tag, close_value))
            node.children.append(parse_i("I", stops))
        else:
            raise ValueError(f"Токен {kind!r} не подходит для {name}")
        return node

    def parse_c() -> TreeNode:
        node = TreeNode("C+")
        node.children.append(terminal(*take("text")))
        node.children.append(parse_c_tail())
        return node

    def parse_c_tail() -> TreeNode:
        node = TreeNode("C")
        if peek() is not None and peek()[0] == "text":
            # C -> text C
            node.children.append(terminal(*take("text")))
            node.children.append(parse_c_tail())
        elif peek() is None and not complete:
            return node
        else:
            # C -> λ
            epsilon(node)
        return node

    root = parse_s()
    if position != len(tokens):
        raise ValueError(
            f"После разбора грамматики остался токен {tokens[position][0]!r}"
        )
    return root


def step_dpdt(
    dpdt: Dict[str, Any],
    state: str,
    remaining_input: str,
    stack: Tuple[str, ...],
    output_tape: str,
) -> Tuple[bool, str, str, Tuple[str, ...], str, str, str, str]:
    """Выполняет один такт автомата"""
    if not stack:
        return (
            False,
            state,
            remaining_input,
            stack,
            output_tape,
            "критическая ошибка: стек пуст — дальнейший такт невозможен",
            "",
            "",
        )

    transitions = dpdt["transitions"]
    delta_sym = dpdt["delta"]
    top_stack = stack[0]

    token_info, lex_err = _get_next_token(remaining_input, state, stack)
    if lex_err is not None:
        return False, state, remaining_input, stack, output_tape, lex_err, "", ""

    if token_info is not None:
        token_type, token_val, consumed_chars = token_info
        key_sym = (state, token_type, top_stack)

        if key_sym in transitions:
            next_state, stack_out, out_piece = transitions[key_sym]
            next_remaining = remaining_input[consumed_chars:]
            next_stack = stack_out + stack[1:]
            emitted = out_piece.replace("text", token_val)
            return (
                True,
                next_state,
                next_remaining,
                next_stack,
                output_tape + emitted,
                "",
                token_type,
                token_val,
            )

    t_type = token_info[0] if token_info else None
    t_val = token_info[1] if token_info else None
    reason = _diagnose_syntax_error(
        state, t_type, t_val, top_stack, stack, delta_sym
    )
    return False, state, remaining_input, stack, output_tape, reason, "", ""


def run_dpdt(
    dpdt: Dict[str, Any],
    input_string: str,
    on_step: Optional[Callable[[TreeNode], None]] = None,
) -> Tuple[bool, str, str, str, TreeNode]:
    """Запускает автомат"""
    normalized = input_string.replace("\r\n", "\n").replace("\r", "\n")
    if normalized.strip() in EMPTY_SYMBOLS:
        remaining_input = "⊣"
    else:
        remaining_input = (
            normalized if normalized.endswith("⊣") else normalized + "⊣"
        )

    state: str = dpdt["q0"]
    stack: Tuple[str, ...] = (dpdt["z0"],)
    output_tape = ""

    root = TreeNode("S")
    parsed_tokens: List[Tuple[str, str]] = []

    configs: List[str] = []
    visited = {(state, remaining_input, stack)}
    stop_reason = ""

    while True:
        configs.append(
            format_configuration(state, remaining_input, stack, output_tape)
        )

        (
            moved,
            next_state,
            next_remaining,
            next_stack,
            next_output,
            reason,
            tok_type,
            tok_val,
        ) = step_dpdt(dpdt, state, remaining_input, stack, output_tape)

        if moved:
            if tok_type != "⊣":
                parsed_tokens.append((tok_type, tok_val))
            root = _build_grammar_parse_tree(parsed_tokens, complete=False)
            if on_step is not None:
                on_step(root)
            state, remaining_input, stack, output_tape = (
                next_state,
                next_remaining,
                next_stack,
                next_output,
            )
            if (state, remaining_input, stack) in visited:
                configs.append(
                    format_configuration(
                        state, remaining_input, stack, output_tape
                    )
                )
                return (
                    False,
                    "├─".join(configs),
                    "",
                    "обнаружено зацикливание автомата",
                    root,
                )
            visited.add((state, remaining_input, stack))
        else:
            stop_reason = reason
            break

    output_line = "├─".join(configs)

    if state not in dpdt["F"]:
        return (
            False,
            output_line,
            output_tape,
            f"цепочка не перевела автомат в конечное состояние "
            f"(остановка в '{state}'): {stop_reason}",
            root,
        )

    root = _build_grammar_parse_tree(parsed_tokens)
    return True, output_line, output_tape, "перевод успешно выполнен", root
