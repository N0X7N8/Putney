#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Putney 0.16 — учебный язык, похожий на Python.

Запуск:              python putney.py файл.pty
Интерактивный режим: python putney.py

Конструкции:
    let x = 5                       объявление переменной
    let a, b = 1, 2                 множественное присваивание
    let x, y = [10, 20]             распаковка списка или строки
    f"привет, {name}!"              f-строка с выражениями в { }
    say(a, b, ...)                  печать через пробел
    if / elif (или else if) / else ... end   ветвление
    for x in seq: ... end           цикл по последовательности
    while cond: ... end             цикл-предусловие
    repeat N: ... end               повторить N раз
    switch x: case a, b: ... else: ... end   выбор варианта
    fn имя(a, b=5): ... end         функция (со значениями по умолчанию)
    return [выражение]              возврат из функции
    class Имя: Родитель: ... end    классы с наследованием
    try: ... catch e: ... end       перехват ошибок
    assert условие [, сообщение]    проверка предположения
    global имя                      работа с глобальной переменной
    import "файл.pty" [as имя]      подключение модуля
    x += 1 (также -= *= /= %=)      составные присваивания
    x ** y                          возведение в степень
    pass                            пустая инструкция
    let self.поле = знач            поле объекта внутри метода
    sleep(сек)                      пауза (не больше 60 секунд)
    when(усл, а, б)                 ленивый выбор значения
    break / continue                управление циклами
    x in [1, 2, 3] / not in         проверка вхождения
    'текст' и f'текст {x}!'         одинарные кавычки (как и двойные)
    сп[a:b:шаг]                     срезы с шагом
    class Имя: let поле = знач      поля класса со значениями по умолчанию
    fn init(self, ...): ...         конструктор (вызывается при создании)
    super.метод(...)                вызов метода родителя
    fn str(self): ...               красивое строковое представление объекта
    read/write/append/exists        работа с файлами

Встроенные функции:
    len, str, num, type, input, range (с шагом), abs, min, max, pow, sqrt,
    floor, ceil, round, rand, randint, sum, sort, reverse, split, join,
    upper, lower, zip, reversed, sorted, any, all, bool, instanceof,
    map, filter, ord, chr, choice, copy, sleep,
    read, write, append, exists, exit, when
Константы: pi, e

Методы:
    строки:  .upper() .lower() .contains(s) .split(sep) .strip() .find(s) .count(s)
             .startswith(s) .endswith(s) .replace(a, b) .isdigit() .repeat(n)
    списки:  .append(x) .pop() .sort([fn]) .reverse() .contains(x) .insert(i, x)
             .find(x) .count(x) .clear()
    словари: .keys() .values() .remove(k) .has(k) .get(k) .items() .clear()
             .set(k, v) .contains(k)

Команды REPL: :help  :vars   (выход: exit(), quit, Ctrl+C)
"""

import sys
import os
import math
import random
import functools
import time

sys.setrecursionlimit(15000)

# ----------------------------------------------------------------------------
# Ошибки
# ----------------------------------------------------------------------------

class PutneyError(Exception):
    def __init__(self, msg, line=None, col=None):
        self.msg = msg
        self.line = line
        self.col = col
        super().__init__(self.format())

    def format(self):
        loc = ""
        if self.line is not None:
            loc = " (строка %s" % self.line
            if self.col is not None:
                loc += ", столбец %s" % self.col
            loc += ")"
        return "Ошибка Putney%s: %s" % (loc, self.msg)

class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value

class BreakSignal(Exception):
    pass

class ContinueSignal(Exception):
    pass

# ----------------------------------------------------------------------------
# Лексер
# ----------------------------------------------------------------------------

KEYWORDS = {
    "let", "say", "if", "elif", "else", "for", "in", "while", "repeat",
    "fn", "return", "class", "try", "catch", "assert",
    "switch", "case", "end", "global", "import",
    "and", "or", "not", "true", "false", "none",
    "break", "continue",
    "pass",
}

OPS2 = ("==", "!=", "<=", ">=", "//", "**", "+=", "-=", "*=", "/=", "%=")
OPS1 = "+-*/%<>=,.()[]:{}"

class Token:
    __slots__ = ("kind", "value", "line", "col")
    def __init__(self, kind, value, line, col):
        self.kind = kind
        self.value = value
        self.line = line
        self.col = col

def tokenize(src, fname=""):
    tokens = []
    indents = [0]
    line_no = 0
    i = 0
    n = len(src)
    at_line_start = True
    line_start = 0  # позиция начала текущей строки — для честных столбцов в ошибках

    def tok(kind, value, pos):
        return Token(kind, value, line_no, pos - line_start)

    while i < n:
        if at_line_start:
            # измеряем отступ
            col = 0
            while i < n and src[i] == " ":
                col += 1
                i += 1
            if i < n and src[i] == "\t":
                col += 4 - col % 4
                i += 1
            # пустая строка или комментарий — пропускаем целиком
            if i >= n or src[i] in "\n#":
                while i < n and src[i] != "\n":
                    i += 1
                if i < n:
                    i += 1
                    line_no += 1
                    line_start = i
                continue
            if col > indents[-1]:
                indents.append(col)
                tokens.append(tok("INDENT", col, i))
            else:
                while col < indents[-1]:
                    indents.pop()
                    tokens.append(tok("DEDENT", col, i))
            at_line_start = False
            line_no += 1
            continue

        ch = src[i]
        if ch == "\n":
            tokens.append(tok("NEWLINE", "\n", i))
            i += 1
            line_start = i
            at_line_start = True
            continue
        if ch == " " or ch == "\t":
            i += 1
            continue
        if ch == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch == "f" and i + 1 < n and src[i + 1] in "\"'":
            fstr, i2 = _lex_fstring(src, i, src[i + 1], line_no, line_start)
            tokens.append(fstr)
            i = i2
            continue
        if ch in "\"'":
            q = ch
            j = i + 1
            buf = []
            while j < n and src[j] != q:
                if src[j] == "\\" and j + 1 < n:
                    esc = src[j + 1]
                    buf.append({"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}.get(esc, "\\" + esc))
                    j += 2
                else:
                    buf.append(src[j])
                    j += 1
            if j >= n:
                raise PutneyError("незакрытая строка", line_no, i - line_start)
            tokens.append(tok("STR", "".join(buf), i))
            i = j + 1
            continue
        if ch.isdigit() or (ch == "." and i + 1 < n and src[i + 1].isdigit()):
            j = i
            seen_dot = False
            buf = []
            while j < n:
                c = src[j]
                if c.isdigit():
                    buf.append(c)
                    j += 1
                    continue
                # подчёркивание только между цифрами: 1_000_000, 12_345.6_7
                if c == "_" and buf and j + 1 < n and src[j + 1].isdigit():
                    j += 1
                    continue
                if c == "." and not seen_dot:
                    if j + 1 < n and src[j + 1].isalpha():
                        break
                    seen_dot = True
                    buf.append(c)
                    j += 1
                    continue
                break
            text = "".join(buf)
            tokens.append(tok("NUM", float(text) if seen_dot else int(text), i))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            kind = "KW" if word in KEYWORDS else "NAME"
            tokens.append(tok(kind, word, i))
            i = j
            continue
        two = src[i:i + 2]
        if two in OPS2:
            tokens.append(tok("OP", two, i))
            i += 2
            continue
        if ch in OPS1:
            tokens.append(tok("OP", ch, i))
            i += 1
            continue
        raise PutneyError("неизвестный символ %r" % ch, line_no, i - line_start)

    tokens.append(Token("NEWLINE", "\n", line_no, 0))
    while len(indents) > 1:
        indents.pop()
        tokens.append(Token("DEDENT", 0, line_no, 0))
    tokens.append(Token("EOF", None, line_no, 0))
    return tokens


def _lex_fstring(src, start, quote, line_no, line_start):
    """Лексер f-строки: f"текст {выражение} текст".

    {{ и }} дают литеральные скобки. Внутри { } можно писать строки в кавычках.
    Возвращает токен FSTR со списком частей: ("s", текст) и ("e", исходник выражения).
    """
    i = start + 2  # после f"
    n = len(src)
    parts = []
    buf = []

    while i < n:
        ch = src[i]
        if ch == quote:
            i += 1
            break
        if ch == "\\":
            if i + 1 < n:
                esc = src[i + 1]
                buf.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(esc, "\\" + esc))
                i += 2
            else:
                buf.append(ch)
                i += 1
            continue
        if ch == "{":
            if i + 1 < n and src[i + 1] == "{":
                buf.append("{")
                i += 2
                continue
            if buf:
                parts.append(("s", "".join(buf)))
                buf = []
            j = i + 1
            depth = 1
            expr_buf = []
            while j < n:
                c = src[j]
                if c == "{":
                    depth += 1
                    expr_buf.append(c)
                    j += 1
                elif c == "}":
                    depth -= 1
                    j += 1
                    if depth == 0:
                        break
                    expr_buf.append(c)
                elif c == quote:
                    # строка в кавычках внутри выражения — пропускаем целиком
                    expr_buf.append(c)
                    j += 1
                    while j < n and src[j] != quote:
                        if src[j] == "\\" and j + 1 < n:
                            expr_buf.append(src[j])
                            expr_buf.append(src[j + 1])
                            j += 2
                        else:
                            expr_buf.append(src[j])
                            j += 1
                    if j < n:
                        expr_buf.append('"')
                        j += 1
                else:
                    expr_buf.append(c)
                    j += 1
            if depth != 0:
                raise PutneyError("незакрытая скобка { в f-строке", line_no, start - line_start)
            expr_text = "".join(expr_buf).strip()
            if not expr_text:
                raise PutneyError("пустое выражение {} в f-строке", line_no, start - line_start)
            parts.append(("e", expr_text))
            i = j
            continue
        if ch == "}":
            if i + 1 < n and src[i + 1] == "}":
                buf.append("}")
                i += 2
                continue
            buf.append("}")
            i += 1
            continue
        buf.append(ch)
        i += 1
    else:
        raise PutneyError("незакрытая f-строка", line_no, start - line_start)

    if buf:
        parts.append(("s", "".join(buf)))
    return Token("FSTR", parts, line_no, start - line_start), i


# ----------------------------------------------------------------------------
# Узлы
# ----------------------------------------------------------------------------

class Node:
    __slots__ = ("line",)
    def __init__(self, **kwargs):
        self.line = kwargs.pop("line", None)
        for k, v in kwargs.items():
            if k not in type(self).__slots__:
                raise TypeError("неизвестное поле узла: " + k)
            setattr(self, k, v)

class Num(Node):        __slots__ = ("value",)
class Str(Node):        __slots__ = ("value",)
class NameLit(Node):    __slots__ = ("name",)
class BoolLit(Node):    __slots__ = ("value",)
class NoneLit(Node):    __slots__ = ()
class ListLit(Node):    __slots__ = ("items",)
class DictLit(Node):    __slots__ = ("pairs",)
class FnLit(Node):      __slots__ = ("params", "body", "name")
class BinOp(Node):      __slots__ = ("op", "left", "right")
class UnaryOp(Node):    __slots__ = ("op", "operand")
class Call(Node):       __slots__ = ("func", "args")
class Index(Node):      __slots__ = ("obj", "index")
class Slice(Node):      __slots__ = ("obj", "start", "stop", "step")
class Attribute(Node):  __slots__ = ("obj", "attr")
class LetStmt(Node):    __slots__ = ("targets", "exprs")
class AssignStmt(Node): __slots__ = ("targets", "op", "exprs")
class Print(Node):      __slots__ = ("expr",)
class IfStmt(Node):     __slots__ = ("cond", "body", "elifs", "els")
class ForStmt(Node):    __slots__ = ("var", "seq", "body")
class WhileStmt(Node):  __slots__ = ("cond", "body")
class RepeatStmt(Node): __slots__ = ("count", "body")
class FnDef(Node):      __slots__ = ("name", "params", "body")
class ReturnStmt(Node): __slots__ = ("expr",)
class Switch(Node):     __slots__ = ("subject", "cases", "els")
class AssertStmt(Node): __slots__ = ("cond", "msg")
class TryStmt(Node):    __slots__ = ("body", "ename", "handler")
class GlobalStmt(Node): __slots__ = ("name",)
class ClassDef(Node):   __slots__ = ("name", "parent", "methods", "fields")
class ImportStmt(Node): __slots__ = ("path", "as_name")
class FStr(Node):       __slots__ = ("parts",)
class ChainCmp(Node):   __slots__ = ("first", "rest")
class BreakStmt(Node):  __slots__ = ()
class ContinueStmt(Node): __slots__ = ()
class PassStmt(Node):    __slots__ = ()
class ExprStmt(Node):   __slots__ = ("expr",)

# ----------------------------------------------------------------------------
# Парсер
# ----------------------------------------------------------------------------

class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.pos = 0

    def peek(self):
        return self.toks[self.pos]

    def next(self):
        t = self.toks[self.pos]
        if t.kind != "EOF":
            self.pos += 1
        return t

    def at(self, kind, value=None):
        t = self.peek()
        return t.kind == kind and (value is None or t.value == value)

    def eat_op(self, op):
        if not self.at("OP", op):
            t = self.peek()
            raise PutneyError("ожидался символ %r, найден %r" % (op, t.value), t.line, t.col)
        return self.next()

    def eat_kw(self, kw):
        if not self.at("KW", kw):
            t = self.peek()
            raise PutneyError("ожидалось слово %r, найдено %r" % (kw, t.value), t.line, t.col)
        return self.next()

    def skip_newlines(self):
        while self.at("NEWLINE"):
            self.next()

    # --- программы и блоки ---

    def parse_program(self):
        stmts = []
        while not self.at("EOF"):
            self.skip_newlines()
            while self.at("DEDENT"):
                self.next()
            if self.at("EOF"):
                break
            stmts.append(self.parse_stmt())
        return stmts

    def parse_block(self):
        """Блок после двоеточия: однострочный, с отступом или до end."""
        stmts = []
        if not self.at("NEWLINE"):
            # тело на той же строке
            while True:
                if self.at("NEWLINE") or self.at("EOF"):
                    break
                tv = self.peek()
                if tv.kind == "KW" and tv.value in ("end", "elif", "else", "case"):
                    break
                stmts.append(self.parse_stmt())
            return stmts
        self.skip_newlines()
        if not self.at("INDENT"):
            return stmts
        level = self.next().value
        while True:
            self.skip_newlines()
            if self.at("EOF"):
                break
            if self.at("DEDENT"):
                # блок кончается, только если отступ вернулся на его уровень или выше
                if self.peek().value <= level:
                    self.next()
                    break
                self.next()
                continue
            stmts.append(self.parse_stmt())
        return stmts

    def consume_optional_end(self):
        self.skip_newlines()
        if self.at("KW", "end"):
            self.next()

    def block_after_colon(self):
        body = self.parse_block()
        self.consume_optional_end()
        return body

    # --- инструкции ---

    def parse_stmt(self):
        t = self.peek()
        k, v, l, c = t.kind, t.value, t.line, t.col
        if k == "KW":
            if v == "let":
                return self.let_stmt()
            if v == "say":
                return self.say_stmt()
            if v == "if":
                return self.if_stmt()
            if v == "for":
                return self.for_stmt()
            if v == "while":
                return self.while_stmt()
            if v == "repeat":
                return self.repeat_stmt()
            if v == "fn":
                return self.fn_def()
            if v == "return":
                return self.return_stmt()
            if v == "switch":
                return self.switch_stmt()
            if v == "assert":
                return self.assert_stmt()
            if v == "try":
                return self.try_stmt()
            if v == "global":
                return self.global_stmt()
            if v == "import":
                return self.import_stmt()
            if v == "class":
                return self.class_def()
            if v == "break":
                self.next()
                return BreakStmt(line=l)
            if v == "continue":
                self.next()
                return ContinueStmt(line=l)
            if v == "pass":
                self.next()
                return PassStmt(line=l)
        # присваивание или выражение
        first = self.expr()
        targets = [first]
        while self.at("OP", ","):
            # несколько целей: c, e = e, c или сп[0], сп[2] = 100, 300
            save = self.pos
            self.next()
            tv = self.peek()
            if tv.kind in ("NEWLINE", "EOF") or (tv.kind == "KW" and tv.value in ("end", "else", "elif", "case")):
                self.pos = save
                break
            targets.append(self.expr())
        if self.at("OP", "="):
            for tgt in targets:
                if not isinstance(tgt, (NameLit, Index, Attribute)):
                    raise PutneyError("нельзя присвоить значение этому выражению", l, c)
            self.next()
            exprs = [self.expr()]
            while self.at("OP", ","):
                self.next()
                exprs.append(self.expr())
            return AssignStmt(targets=targets, op="=", exprs=exprs, line=l)
        if self.peek().kind == "OP" and self.peek().value in ("+=", "-=", "*=", "/=", "%="):
            if len(targets) != 1 or not isinstance(targets[0], (NameLit, Index, Attribute)):
                raise PutneyError("слева от %r должна быть переменная, индекс или поле" % self.peek().value, l, c)
            op = self.next().value
            return AssignStmt(targets=targets, op=op, exprs=[self.expr()], line=l)
        if len(targets) > 1:
            raise PutneyError("запятая здесь не нужна", l, c)
        return ExprStmt(expr=first, line=l)

    def let_stmt(self):
        line = self.peek().line
        self.next()
        targets = []
        while True:
            if not self.at("NAME"):
                t = self.peek()
                raise PutneyError("после 'let' нужно имя переменной", t.line, t.col)
            tname = self.next()
            if self.at("OP", "."):
                self.next()
                if not self.at("NAME"):
                    t = self.peek()
                    raise PutneyError("после точки нужно имя поля", t.line, t.col)
                targets.append(Attribute(obj=NameLit(name=tname.value, line=tname.line),
                                         attr=self.next().value, line=tname.line))
            else:
                targets.append(tname.value)
            if self.at("OP", ","):
                self.next()
                continue
            break
        self.eat_op("=")
        exprs = [self.expr()]
        while self.at("OP", ","):
            self.next()
            exprs.append(self.expr())
        if len(targets) == 1 and len(exprs) > 1:
            raise PutneyError("одной переменной нельзя присвоить %d значений" % len(exprs), line, self.peek().col)
        return LetStmt(targets=targets, exprs=exprs, line=line)

    def say_stmt(self):
        line = self.peek().line
        self.next()
        self.eat_op("(")
        args = []
        if not self.at("OP", ")"):
            args.append(self.expr())
            while self.at("OP", ","):
                self.next()
                args.append(self.expr())
        self.eat_op(")")
        return Print(expr=ListLit(items=args, line=line), line=line)

    def if_stmt(self):
        line = self.peek().line
        self.next()
        cond = self.expr()
        self.eat_op(":")
        body = self.parse_block()
        elifs = []
        els = []
        while True:
            save = self.pos
            self.skip_newlines()
            if self.at("KW", "elif"):
                l2 = self.peek().line
                self.next()
                c2 = self.expr()
                self.eat_op(":")
                b2 = self.parse_block()
                elifs.append((c2, b2))
                continue
            if self.at("KW", "else"):
                save = self.pos
                self.next()
                if self.at("KW", "if"):
                    # "else if" — синоним elif
                    self.next()
                    c2 = self.expr()
                    self.eat_op(":")
                    b2 = self.parse_block()
                    elifs.append((c2, b2))
                    continue
                self.pos = save
                self.next()
                self.eat_op(":")
                els = self.parse_block()
                break
            self.pos = save
            break
        self.consume_optional_end()
        return IfStmt(cond=cond, body=body, elifs=elifs, els=els, line=line)

    def for_stmt(self):
        line = self.peek().line
        self.next()
        if not self.at("NAME"):
            t = self.peek()
            raise PutneyError("после 'for' нужно имя переменной", t.line, t.col)
        var = self.next().value
        self.eat_kw("in")
        seq = self.expr()
        self.eat_op(":")
        body = self.block_after_colon()
        return ForStmt(var=var, seq=seq, body=body, line=line)

    def while_stmt(self):
        line = self.peek().line
        self.next()
        cond = self.expr()
        self.eat_op(":")
        body = self.block_after_colon()
        return WhileStmt(cond=cond, body=body, line=line)

    def repeat_stmt(self):
        line = self.peek().line
        self.next()
        count = self.expr()
        self.eat_op(":")
        body = self.block_after_colon()
        return RepeatStmt(count=count, body=body, line=line)

    def fn_def(self):
        line = self.peek().line
        self.next()
        if not self.at("NAME"):
            t = self.peek()
            raise PutneyError("после 'fn' нужно имя функции", t.line, t.col)
        name = self.next().value
        self.eat_op("(")
        params = self.parse_params()
        self.eat_op(")")
        self.eat_op(":")
        body = self.block_after_colon()
        return FnDef(name=name, params=params, body=body, line=line)

    def parse_params(self):
        params = []
        saw_default = False
        if not self.at("OP", ")"):
            while True:
                if not self.at("NAME"):
                    t = self.peek()
                    raise PutneyError("ожидалось имя параметра", t.line, t.col)
                pname = self.next().value
                default = None
                if self.at("OP", "="):
                    self.next()
                    default = self.expr()
                    saw_default = True
                elif saw_default:
                    raise PutneyError("параметр %r без значения по умолчанию идёт после параметра со значением по умолчанию" % pname,
                                      self.peek().line, self.peek().col)
                params.append((pname, default))
                if self.at("OP", ","):
                    self.next()
                    if self.at("OP", ")"):
                        break
                    continue
                break
        return params

    def return_stmt(self):
        line = self.peek().line
        self.next()
        if self.at("NEWLINE") or self.at("EOF") or self.at("KW", "end"):
            return ReturnStmt(expr=None, line=line)
        return ReturnStmt(expr=self.expr(), line=line)

    def switch_stmt(self):
        line = self.peek().line
        base = None  # кейсы допускаются на любом отступе
        self.next()
        subject = self.expr()
        self.eat_op(":")
        tt = self.peek()
        k, v, l, c = tt.kind, tt.value, tt.line, tt.col
        if k == "NEWLINE":
            self.next()
        cases = []
        els = None
        while True:
            k, v, l, c = self.peek().kind, self.peek().value, self.peek().line, self.peek().col
            if k == "INDENT":
                self.next()
                continue
            if k == "DEDENT":
                # забираем отступ, только если дальше снова case/else/end
                save = self.pos
                self.next()
                self.skip_newlines()
                t2 = self.peek()
                if t2.kind == "EOF" or (t2.kind == "KW" and t2.value in ("case", "else", "end")):
                    self.pos = save
                    continue
                self.pos = save
                break
            if k == "NEWLINE":
                self.next()
                continue
            if k == "EOF":
                break
            if k == "KW" and v == "end":
                self.next()
                break
            if k == "KW" and v == "case":
                self.next()
                vals = [self.expr()]
                while self.at("OP", ","):
                    self.next()
                    vals.append(self.expr())
                self.eat_op(":")
                body = self.case_body()
                cases.append((vals, body))
                continue
            if k == "KW" and v == "else":
                self.next()
                self.eat_op(":")
                els = self.case_body()
                continue
            raise PutneyError("ожидался 'case', 'else' или 'end' в блоке switch", l, c)
        return Switch(subject=subject, cases=cases, els=els, line=line)

    def case_body(self):
        if not self.at("NEWLINE"):
            stmts = []
            while True:
                if self.at("NEWLINE") or self.at("EOF"):
                    break
                tv = self.peek()
                if tv.kind == "KW" and tv.value in ("end", "case", "else"):
                    break
                stmts.append(self.parse_stmt())
            return stmts
        return self.parse_block()

    def assert_stmt(self):
        line = self.peek().line
        self.next()
        cond = self.expr()
        msg = None
        if self.at("OP", ","):
            self.next()
            msg = self.expr()
        return AssertStmt(cond=cond, msg=msg, line=line)

    def try_stmt(self):
        line = self.peek().line
        self.next()
        self.eat_op(":")
        body = self.parse_block()
        self.skip_newlines()
        ename = None
        handler = []
        if self.at("KW", "catch"):
            self.next()
            if self.at("NAME"):
                ename = self.next().value
            self.eat_op(":")
            handler = self.parse_block()
        self.consume_optional_end()
        return TryStmt(body=body, ename=ename, handler=handler, line=line)

    def global_stmt(self):
        line = self.peek().line
        self.next()
        if not self.at("NAME"):
            t = self.peek()
            raise PutneyError("после 'global' нужно имя переменной", t.line, t.col)
        return GlobalStmt(name=self.next().value, line=line)

    def import_stmt(self):
        line = self.peek().line
        self.next()
        if self.at("STR"):
            path_node = Str(value=self.next().value, line=line)
        else:
            t = self.peek()
            raise PutneyError('после "import" нужна строка с именем файла: import "файл.pty"', t.line, t.col)
        as_name = None
        if self.at("NAME") and self.peek().value == "as":
            self.next()
            if not self.at("NAME"):
                t = self.peek()
                raise PutneyError('после "as" нужно имя модуля', t.line, t.col)
            as_name = self.next().value
        return ImportStmt(path=path_node, as_name=as_name, line=line)

    def class_def(self):
        line = self.peek().line
        self.next()
        if not self.at("NAME"):
            t = self.peek()
            raise PutneyError("после 'class' нужно имя класса", t.line, t.col)
        name = self.next().value
        self.eat_op(":")
        parent = None
        if self.at("NAME"):
            parent = self.next().value
            if self.at("OP", ":"):
                self.next()
        methods = {}
        fields = {}
        body_level = None  # отступ первого INDENT после заголовка класса
        while True:
            self.skip_newlines()
            t = self.peek()
            k = t.kind
            if k == "EOF":
                break
            if k == "KW" and t.value == "end":
                self.next()
                break
            if k == "INDENT":
                self.next()
                if body_level is None:
                    body_level = t.value
                continue
            if k == "DEDENT":
                if body_level is None or t.value <= body_level:
                    # класс кончился; если сразу за отступом стоит его end — забираем
                    nxt = self.toks[self.pos + 1] if self.pos + 1 < len(self.toks) else None
                    if nxt is not None and nxt.kind == "KW" and nxt.value == "end" and nxt.col == t.value:
                        self.next()   # DEDENT
                        self.next()   # end класса
                    break
                self.next()
                continue
            if k == "NEWLINE":
                if body_level is None:
                    break  # однострочный класс — дальше идёт чужой код
                self.next()
                continue
            if k == "KW" and t.value == "pass":
                self.next()
                continue
            if k == "KW" and t.value == "let":
                self.next()
                if not self.at("NAME"):
                    t2 = self.peek()
                    raise PutneyError("после 'let' в классе нужно имя поля", t2.line, t2.col)
                fname = self.next().value
                self.eat_op("=")
                fields[fname] = self.expr()
                continue
            if k == "KW" and t.value == "fn":
                self.next()
                if not self.at("NAME"):
                    t2 = self.peek()
                    raise PutneyError("ожидалось имя метода", t2.line, t2.col)
                mname = self.next().value
                self.eat_op("(")
                params = self.parse_params()
                self.eat_op(")")
                self.eat_op(":")
                body = self.block_after_colon()
                methods[mname] = FnLit(params=params, body=body, name=mname, line=line)
                continue
            raise PutneyError("внутри класса ожидался метод fn или поле let", t.line, t.col)
        return ClassDef(name=name, parent=parent, methods=methods, fields=fields, line=line)

    # --- выражения ---

    def expr(self):
        return self.or_expr()

    def or_expr(self):
        left = self.and_expr()
        while self.at("KW", "or"):
            line = self.peek().line
            self.next()
            left = BinOp(op="or", left=left, right=self.and_expr(), line=line)
        return left

    def and_expr(self):
        left = self.not_expr()
        while self.at("KW", "and"):
            line = self.peek().line
            self.next()
            left = BinOp(op="and", left=left, right=self.not_expr(), line=line)
        return left

    def not_expr(self):
        if self.at("KW", "not"):
            line = self.peek().line
            self.next()
            return UnaryOp(op="not", operand=self.not_expr(), line=line)
        return self.comparison()

    def comparison(self):
        left = self.additive()
        ops = []
        operands = [left]
        line = None
        while True:
            if self.peek().kind == "OP" and self.peek().value in ("==", "!=", "<", ">", "<=", ">="):
                t = self.next()
                if line is None:
                    line = t.line
                ops.append(t.value)
                operands.append(self.additive())
                continue
            if self.at("KW", "in"):
                t = self.next()
                if line is None:
                    line = t.line
                ops.append("in")
                operands.append(self.additive())
                continue
            if self.at("KW", "not"):
                save = self.pos
                self.next()
                if self.at("KW", "in"):
                    self.next()
                    if line is None:
                        line = self.peek().line
                    ops.append("not in")
                    operands.append(self.additive())
                    continue
                self.pos = save
                break
            break
        if not ops:
            return left
        if line is None:
            line = self.peek().line
        return ChainCmp(first=operands[0], rest=list(zip(ops, operands[1:])), line=line)

    def additive(self):
        left = self.multiplicative()
        while self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            line = self.peek().line
            op = self.next().value
            left = BinOp(op=op, left=left, right=self.multiplicative(), line=line)
        return left

    def multiplicative(self):
        left = self.unary()
        while self.peek().kind == "OP" and self.peek().value in ("*", "/", "%", "//"):
            line = self.peek().line
            op = self.next().value
            left = BinOp(op=op, left=left, right=self.power(), line=line)
        return left

    def power(self):
        """Степень: правоассоциативная и сильнее унарного минуса, как в Python."""
        left = self.postfix()
        if self.at("OP", "**"):
            line = self.peek().line
            self.next()
            return BinOp(op="**", left=left, right=self.unary(), line=line)
        return left

    def unary(self):
        if self.at("OP", "-"):
            line = self.peek().line
            self.next()
            return UnaryOp(op="-", operand=self.unary(), line=line)
        return self.power()

    def postfix(self):
        node = self.primary()
        while True:
            if self.at("OP", "("):
                line = self.peek().line
                self.next()
                args = []
                if not self.at("OP", ")"):
                    args.append(self.expr())
                    while self.at("OP", ","):
                        self.next()
                        args.append(self.expr())
                self.eat_op(")")
                node = Call(func=node, args=args, line=line)
                continue
            if self.at("OP", "["):
                line = self.peek().line
                self.next()
                start = None
                stop = None
                step = None
                is_slice = False
                if not self.at("OP", ":"):
                    start = self.expr()
                if self.at("OP", ":"):
                    is_slice = True
                    self.next()
                    if not self.at("OP", ":") and not self.at("OP", "]"):
                        stop = self.expr()
                    if self.at("OP", ":"):
                        self.next()
                        if not self.at("OP", "]"):
                            step = self.expr()
                self.eat_op("]")
                node = Slice(obj=node, start=start, stop=stop, step=step, line=line) if is_slice \
                    else Index(obj=node, index=start, line=line)
                continue
            if self.at("OP", "."):
                line = self.peek().line
                self.next()
                if not (self.at("NAME") or self.at("KW")):
                    t = self.peek()
                    raise PutneyError("после точки нужно имя метода", t.line, t.col)
                attr = self.next().value
                node = Attribute(obj=node, attr=attr, line=line)
                continue
            break
        return node

    def primary(self):
        t = self.peek()
        k, v = t.kind, t.value
        if k == "NUM":
            self.next()
            return Num(value=v, line=t.line)
        if k == "STR":
            self.next()
            return Str(value=v, line=t.line)
        if k == "FSTR":
            self.next()
            parts = []
            for kind, text in v:
                if kind == "s":
                    parts.append(text)
                else:
                    sub = Parser(tokenize(text))
                    expr_node = sub.expr()
                    while sub.at("NEWLINE") or sub.at("DEDENT"):
                        sub.next()
                    if not sub.at("EOF"):
                        raise PutneyError("лишний текст после выражения внутри { }", t.line, t.col)
                    expr_node.line = t.line
                    parts.append(expr_node)
            return FStr(parts=parts, line=t.line)
        if k == "NAME":
            self.next()
            return NameLit(name=v, line=t.line)
        if k == "KW":
            if v == "true":
                self.next()
                return BoolLit(value=True, line=t.line)
            if v == "false":
                self.next()
                return BoolLit(value=False, line=t.line)
            if v == "none":
                self.next()
                return NoneLit(line=t.line)
            if v == "fn":
                return self.fn_literal()
            if v in ("let", "say", "if", "for", "while", "repeat", "switch", "assert",
                     "try", "class", "global", "return", "break", "continue", "import", "pass"):
                raise PutneyError("слово %r нельзя использовать в выражении" % v, t.line, t.col)
        if k == "OP":
            if v == "(":
                self.next()
                inner = self.expr()
                self.eat_op(")")
                return inner
            if v == "[":
                return self.list_literal()
            if v == "{":
                return self.dict_literal()
        raise PutneyError("неожиданный токен %r" % (v if v is not None else "конец файла"), t.line, t.col)

    def fn_literal(self):
        line = self.peek().line
        self.next()
        if not self.at("OP", "("):
            t = self.peek()
            raise PutneyError("после 'fn' нужны скобки с параметрами", t.line, t.col)
        self.next()
        params = self.parse_params()
        self.eat_op(")")
        self.eat_op(":")
        body = self.parse_inline_or_block()
        return FnLit(params=params, body=body, name=None, line=line)

    def parse_inline_or_block(self):
        """Тело fn: инструкции до end на той же строке, блок с отступом
        или инструкции до end после переноса строки (вызов разбит на две строки)."""
        if self.at("NEWLINE"):
            self.skip_newlines()
            if self.at("INDENT"):
                self.next()
                body = []
                while True:
                    self.skip_newlines()
                    if self.at("DEDENT") or self.at("EOF"):
                        break
                    body.append(self.parse_stmt())
                if self.at("DEDENT"):
                    self.next()
                self.consume_optional_end()
                return body
            stmts = []
            while True:
                self.skip_newlines()
                if self.at("KW", "end"):
                    self.next()
                    break
                # тело fn без end кончается разделителем вызова
                if self.at("OP") and self.peek().value in (",", ")", "]", "}"):
                    break
                if self.at("EOF"):
                    t = self.peek()
                    raise PutneyError("у fn нет завершающего 'end'", t.line, t.col)
                stmts.append(self.parse_stmt())
                if self.at("NEWLINE"):
                    break
            return stmts
        stmts = []
        while True:
            self.skip_newlines()
            if self.at("KW", "end"):
                self.next()
                break
            if self.at("OP") and self.peek().value in (",", ")", "]", "}"):
                break
            if self.at("EOF"):
                t = self.peek()
                raise PutneyError("у fn нет завершающего 'end'", t.line, t.col)
            stmts.append(self.parse_stmt())
            if self.at("NEWLINE"):
                break
        return stmts

    def list_literal(self):
        line = self.peek().line
        self.eat_op("[")
        items = []
        if not self.at("OP", "]"):
            items.append(self.expr())
            while self.at("OP", ","):
                self.next()
                items.append(self.expr())
        self.eat_op("]")
        return ListLit(items=items, line=line)

    def dict_literal(self):
        line = self.peek().line
        self.eat_op("{")
        pairs = []
        if not self.at("OP", "}"):
            while True:
                key = self.primary()
                self.eat_op(":")
                val = self.expr()
                pairs.append((key, val))
                if self.at("OP", ","):
                    self.next()
                    if self.at("OP", "}"):
                        break
                    continue
                break
        self.eat_op("}")
        return DictLit(pairs=pairs, line=line)

# ----------------------------------------------------------------------------
# Значения
# ----------------------------------------------------------------------------

class UserFunction:
    __slots__ = ("params", "body", "env", "name", "cls")
    def __init__(self, params, body, env, name=None):
        self.params = params
        self.body = body
        self.env = env
        self.name = name or "<fn>"
        self.cls = None

class Builtin:
    __slots__ = ("name", "fn", "arities", "lazy")
    def __init__(self, name, fn, arities, lazy=False):
        self.name = name
        self.fn = fn
        self.arities = arities
        self.lazy = lazy

class Instance:
    __slots__ = ("cls_name", "methods", "fields", "chain")
    def __init__(self, cls_name, methods, chain=None):
        self.cls_name = cls_name
        self.methods = methods
        self.fields = {}
        self.chain = chain if chain is not None else [cls_name]

class PutneyClass:
    __slots__ = ("name", "methods", "parent", "fields", "def_env")
    def __init__(self, name, methods, parent=None):
        self.name = name
        self.methods = methods
        self.parent = parent
        self.fields = []
        self.def_env = None

class Module:
    __slots__ = ("name", "fields")
    def __init__(self, name, fields):
        self.name = name
        self.fields = fields

# ----------------------------------------------------------------------------
# Отображение значений
# ----------------------------------------------------------------------------

def type_name(v):
    if v is None: return "none"
    if isinstance(v, bool): return "логическое значение"
    if isinstance(v, (int, float)): return "число"
    if isinstance(v, str): return "строка"
    if isinstance(v, list): return "список"
    if isinstance(v, dict): return "словарь"
    if isinstance(v, (UserFunction, Builtin)): return "функция"
    if isinstance(v, Instance): return "объект"
    if isinstance(v, PutneyClass): return "класс"
    if isinstance(v, Module): return "модуль"
    if isinstance(v, SuperProxy): return "super"
    return type(v).__name__

def repr_value(v):
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return display_value(v)

_str_depth = [0]


def display_value(v):
    if v is None:
        return "none"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e16:
            return str(int(v))
        r = round(v, 12)
        if r == int(r) and abs(r) < 1e16:
            return str(int(r))
        return repr(r)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return "[" + ", ".join(repr_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(repr_value(k) + ": " + repr_value(x) for k, x in v.items()) + "}"
    if isinstance(v, UserFunction):
        return "<функция %s>" % v.name
    if isinstance(v, Builtin):
        return "<встроенная функция %s>" % v.name
    if isinstance(v, Instance):
        if "str" in v.methods and _str_depth[0] < 5:
            _str_depth[0] += 1
            try:
                return display_value(call_value(MethodRef(v.methods["str"], v), [], None))
            finally:
                _str_depth[0] -= 1
        return "<%s>" % v.cls_name
    if isinstance(v, PutneyClass):
        return "<класс %s>" % v.name
    if isinstance(v, Module):
        return "<модуль %s>" % v.name
    if isinstance(v, SuperProxy):
        return "super"
    return str(v)

# ----------------------------------------------------------------------------
# Окружение
# ----------------------------------------------------------------------------

class Env:
    __slots__ = ("vars", "parent", "globals", "root", "cls", "self")
    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent
        self.globals = set()
        self.root = self if parent is None else parent.root
        self.cls = None
        self.self = None

    def get(self, name, line=None):
        e = self
        while e is not None:
            if name in e.vars:
                return e.vars[name]
            e = e.parent
        raise PutneyError("переменная %r не объявлена" % name, line)

    def has(self, name):
        e = self
        while e is not None:
            if name in e.vars:
                return True
            e = e.parent
        return False

    def set(self, name, value, line=None):
        if name in self.globals and self.root is not self:
            self.root.vars[name] = value
            return
        e = self
        while e is not None:
            if name in e.vars:
                e.vars[name] = value
                return
            e = e.parent
        self.vars[name] = value

# ----------------------------------------------------------------------------
# Интерпретатор
# ----------------------------------------------------------------------------

def truthy(v):
    if v is None or v is False:
        return False
    if v is True:
        return True
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, (str, list, dict)):
        return len(v) > 0
    return True

def exec_block(stmts, env):
    for s in stmts:
        execute(s, env)

def _execute_top(s, env):
    """Инструкция верхнего уровня: сигнал вне своего блока — понятная ошибка."""
    try:
        execute(s, env)
    except ReturnSignal:
        raise PutneyError("return работает только внутри функции", getattr(s, "line", None))
    except BreakSignal:
        raise PutneyError("break работает только внутри for, while или repeat", getattr(s, "line", None))
    except ContinueSignal:
        raise PutneyError("continue работает только внутри for, while или repeat", getattr(s, "line", None))

def assign_to(target, value, env, line):
    if isinstance(target, NameLit):
        if not env.has(target.name):
            raise PutneyError("переменная %r не объявлена (используй let)" % target.name, line)
        env.set(target.name, value, line)
    elif isinstance(target, Index):
        obj = evaluate(target.obj, env)
        idx = evaluate(target.index, env)
        if isinstance(obj, list):
            if not isinstance(idx, int) or isinstance(idx, bool):
                raise PutneyError("индекс списка должен быть целым числом", line)
            if idx < 0:
                idx += len(obj)
            if idx < 0 or idx >= len(obj):
                raise PutneyError("индекс списка вне диапазона", line)
            obj[idx] = value
        elif isinstance(obj, dict):
            if not isinstance(idx, str):
                raise PutneyError("ключ словаря должен быть строкой", line)
            obj[idx] = value
        else:
            raise PutneyError("присваивать по индексу можно только спискам и словарям", line)
    elif isinstance(target, Attribute):
        obj = evaluate(target.obj, env)
        if isinstance(obj, Instance):
            obj.fields[target.attr] = value
        else:
            raise PutneyError("присваивать поля можно только объектам", line)
    else:
        raise PutneyError("нельзя присвоить значение этому выражению", line)

def unpack_values(targets, exprs, env, line, what):
    """Общая логика множественного присваивания: возвращает список значений."""
    values = [evaluate(e, env) for e in exprs]
    if len(values) == 1:
        v = values[0]
        if not isinstance(v, (list, str)):
            raise PutneyError("%s: распаковывать можно списки и строки, получен %s" % (what, type_name(v)), line)
        if len(v) != len(targets):
            raise PutneyError("%s: в %s %d элементов, а переменных %d" % (what, type_name(v), len(v), len(targets)), line)
        return list(v)
    if len(values) != len(targets):
        raise PutneyError("%s: значений %d, а переменных %d" % (what, len(values), len(targets)), line)
    return values

def execute(s, env):
    if isinstance(s, LetStmt):
        if len(s.targets) == 1:
            tgt = s.targets[0]
            val = evaluate(s.exprs[0], env)
            if isinstance(tgt, Attribute):
                assign_to(tgt, val, env, s.line)
            else:
                env.set(tgt, val, s.line)
        else:
            for tgt, val in zip(s.targets, unpack_values(s.targets, s.exprs, env, s.line, "let")):
                if isinstance(tgt, Attribute):
                    assign_to(tgt, val, env, s.line)
                else:
                    env.set(tgt, val, s.line)
    elif isinstance(s, AssignStmt):
        if s.op == "=":
            if len(s.targets) == 1:
                assign_to(s.targets[0], evaluate(s.exprs[0], env), env, s.line)
            else:
                for tgt, val in zip(s.targets, unpack_values(s.targets, s.exprs, env, s.line, "присваивание")):
                    assign_to(tgt, val, env, s.line)
        else:
            # составное присваивание: += -= *= /= %=
            old = evaluate(s.targets[0], env)
            assign_to(s.targets[0], arith(s.op[0], old, evaluate(s.exprs[0], env), s.line), env, s.line)
    elif isinstance(s, Print):
        args = [evaluate(a, env) for a in s.expr.items]
        print(" ".join(display_value(a) for a in args))
    elif isinstance(s, ExprStmt):
        evaluate(s.expr, env)
    elif isinstance(s, IfStmt):
        if truthy(evaluate(s.cond, env)):
            exec_block(s.body, env)
        else:
            for c, b in s.elifs:
                if truthy(evaluate(c, env)):
                    exec_block(b, env)
                    return
            exec_block(s.els, env)
    elif isinstance(s, ForStmt):
        seq = evaluate(s.seq, env)
        if isinstance(seq, dict):
            seq = list(seq.keys())
        if not isinstance(seq, (list, str)):
            raise PutneyError("for работает со списками, строками и словарями, получен %s" % type_name(seq), s.line)
        for item in seq:
            env.set(s.var, item, s.line)
            try:
                exec_block(s.body, env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue
    elif isinstance(s, WhileStmt):
        guard = 0
        while truthy(evaluate(s.cond, env)):
            guard += 1
            if guard > 10_000_000:
                raise PutneyError("while выполняется слишком долго — похоже на бесконечный цикл", s.line)
            try:
                exec_block(s.body, env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue
    elif isinstance(s, RepeatStmt):
        count = evaluate(s.count, env)
        if isinstance(count, bool) or not isinstance(count, int):
            raise PutneyError("повторения repeat должны быть целым числом", s.line)
        if count < 0:
            raise PutneyError("число повторений repeat не может быть отрицательным", s.line)
        if count > 10_000_000:
            raise PutneyError("слишком много повторений repeat — не больше 10 000 000", s.line)
        for _ in range(count):
            try:
                exec_block(s.body, env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue
    elif isinstance(s, FnDef):
        env.set(s.name, UserFunction(s.params, s.body, env, s.name), s.line)
    elif isinstance(s, ReturnStmt):
        raise ReturnSignal(evaluate(s.expr, env) if s.expr is not None else None)
    elif isinstance(s, BreakStmt):
        raise BreakSignal()
    elif isinstance(s, ContinueStmt):
        raise ContinueSignal()
    elif isinstance(s, Switch):
        subj = evaluate(s.subject, env)
        for vals, body in s.cases:
            for vexpr in vals:
                if compare_eq(subj, evaluate(vexpr, env)):
                    exec_block(body, env)
                    return
        exec_block(s.els or [], env)
    elif isinstance(s, AssertStmt):
        if not truthy(evaluate(s.cond, env)):
            msg = evaluate(s.msg, env) if s.msg is not None else "assert не прошёл"
            raise PutneyError("assert: " + display_value(msg), s.line)
    elif isinstance(s, TryStmt):
        try:
            exec_block(s.body, env)
        except PutneyError as e:
            if s.ename:
                env.set(s.ename, e.msg, s.line)
            exec_block(s.handler, env)
    elif isinstance(s, ImportStmt):
        path_str = evaluate(s.path, env)
        if not isinstance(path_str, str):
            raise PutneyError('после "import" должна быть строка с именем файла', s.line)
        fields = do_import(path_str, s.line)
        if s.as_name is not None:
            env.vars[s.as_name] = Module(s.as_name, fields)
        else:
            # имена попадают в текущую область (внутри функции — локальную, не в глобальную)
            for k, v in fields.items():
                env.vars[k] = v
    elif isinstance(s, GlobalStmt):
        env.globals.add(s.name)
    elif isinstance(s, ClassDef):
        parent_cls = None
        if s.parent is not None:
            pv = env.get(s.parent, s.line)
            if not isinstance(pv, PutneyClass):
                raise PutneyError("%r не является классом" % s.parent, s.line)
            parent_cls = pv
        methods = {}
        if parent_cls is not None:
            methods.update(parent_cls.methods)
        for mname, flit in s.methods.items():
            methods[mname] = UserFunction(flit.params, flit.body, env, mname)
        cls = PutneyClass(s.name, methods, parent_cls)
        for mname in s.methods:
            methods[mname].cls = cls
        cls.fields = list(s.fields.items())
        cls.def_env = env
        env.set(s.name, cls, s.line)
    elif isinstance(s, PassStmt):
        pass
    else:
        raise PutneyError("неизвестная инструкция", getattr(s, "line", None))

def compare_eq(a, b):
    if isinstance(a, bool) and isinstance(b, bool):
        return a == b
    # логические значения сравниваются с числами как 1 и 0: true == 1, false == 0
    if isinstance(a, bool):
        a = 1 if a else 0
    if isinstance(b, bool):
        b = 1 if b else 0
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(compare_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a == b
    return a == b

def compare_lt(a, b, line):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return a < b
    if isinstance(a, str) and isinstance(b, str):
        return a < b
    raise PutneyError("нельзя сравнивать %s и %s" % (type_name(a), type_name(b)), line)

def _plural_args(n):
    if n % 100 in (11, 12, 13, 14):
        return "аргументов"
    if n % 10 == 1:
        return "аргумент"
    if n % 10 in (2, 3, 4):
        return "аргумента"
    return "аргументов"

def contains_value(a, b, line):
    if isinstance(b, str):
        if not isinstance(a, str):
            raise PutneyError("'in' для строк работает со строками, получен %s" % type_name(a), line)
        return a in b
    if isinstance(b, list):
        return any(compare_eq(a, x) for x in b)
    if isinstance(b, dict):
        if not isinstance(a, str):
            raise PutneyError("'in' для словаря проверяет строковые ключи", line)
        return a in b
    raise PutneyError("'in' работает со строками, списками и словарями, получен %s" % type_name(b), line)

def do_pow(a, b, line):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if a == 0 and b < 0:
            raise PutneyError("нельзя возвести ноль в отрицательную степень", line)
        if isinstance(b, int):
            if b > 10000:
                raise PutneyError("слишком большая степень — число получится огромным", line)
            if isinstance(a, int) and abs(a) > 1 and b * math.log10(abs(a)) > 1000:
                raise PutneyError("слишком большая степень — число получится огромным", line)
        elif a < 0:
            raise PutneyError("отрицательное число нельзя возвести в дробную степень", line)
        return a ** b
    raise PutneyError("возведение в степень работает с числами", line)

def arith(op, a, b, line):
    if op == "+":
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
            return a + b
        if isinstance(a, str) and isinstance(b, str):
            return a + b
        if isinstance(a, list) and isinstance(b, list):
            return a + b
        raise PutneyError("нельзя складывать %s и %s" % (type_name(a), type_name(b)), line)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if op == "-": return a - b
        if op == "*": return a * b
        if op == "**":
            return do_pow(a, b, line)
        if op == "/":
            if b == 0:
                raise PutneyError("деление на ноль", line)
            r = a / b
            if isinstance(a, int) and isinstance(b, int) and a % b == 0:
                return int(r)
            return r
        if op == "//":
            if b == 0:
                raise PutneyError("деление на ноль", line)
            return a // b
        if op == "%":
            if b == 0:
                raise PutneyError("деление на ноль", line)
            return a % b
    if op == "*" and isinstance(a, str) and isinstance(b, int):
        return a * b
    if op == "*" and isinstance(a, list) and isinstance(b, int):
        return a * b
    raise PutneyError("операция %r не работает с %s и %s" % (op, type_name(a), type_name(b)), line)

def evaluate(node, env):
    if isinstance(node, Num) or isinstance(node, Str):
        return node.value
    if isinstance(node, BoolLit):
        return node.value
    if isinstance(node, NoneLit):
        return None
    if isinstance(node, NameLit):
        if node.name == "super" and not env.has("super"):
            cur = None
            self_obj = None
            e = env
            while e is not None:
                if e.cls is not None:
                    cur = e.cls
                    self_obj = e.self
                    break
                e = e.parent
            if cur is not None:
                if cur.parent is None:
                    raise PutneyError("у класса %s нет родителя" % cur.name, node.line)
                return SuperProxy(cur, self_obj)
            raise PutneyError("super доступен только внутри методов класса", node.line)
        return env.get(node.name, node.line)
    if isinstance(node, ListLit):
        return [evaluate(x, env) for x in node.items]
    if isinstance(node, DictLit):
        d = {}
        for kx, vx in node.pairs:
            key = evaluate(kx, env)
            if not isinstance(key, str):
                raise PutneyError("ключ словаря должен быть строкой", node.line)
            d[key] = evaluate(vx, env)
        return d
    if isinstance(node, FnLit):
        return UserFunction(node.params, node.body, env, node.name or "<fn>")
    if isinstance(node, FStr):
        out = []
        for part in node.parts:
            if isinstance(part, str):
                out.append(part)
            else:
                out.append(display_value(evaluate(part, env)))
        return "".join(out)
    if isinstance(node, ChainCmp):
        prev = evaluate(node.first, env)
        for op, rhs in node.rest:
            cur = evaluate(rhs, env)
            if op == "==": ok = compare_eq(prev, cur)
            elif op == "!=": ok = not compare_eq(prev, cur)
            elif op == "<": ok = compare_lt(prev, cur, node.line)
            elif op == ">": ok = compare_lt(cur, prev, node.line)
            elif op == "<=": ok = not compare_lt(cur, prev, node.line)
            elif op == "in": ok = contains_value(prev, cur, node.line)
            elif op == "not in": ok = not contains_value(prev, cur, node.line)
            else: ok = not compare_lt(prev, cur, node.line)
            if not ok:
                return False
            prev = cur
        return True
    if isinstance(node, BinOp):
        if node.op == "and":
            left = evaluate(node.left, env)
            return evaluate(node.right, env) if truthy(left) else left
        if node.op == "or":
            left = evaluate(node.left, env)
            return left if truthy(left) else evaluate(node.right, env)
        a = evaluate(node.left, env)
        b = evaluate(node.right, env)
        op = node.op
        if op in ("+", "-", "*", "/", "//", "%", "**"):
            return arith(op, a, b, node.line)
        if op == "==": return compare_eq(a, b)
        if op == "!=": return not compare_eq(a, b)
        if op == "<":  return compare_lt(a, b, node.line)
        if op == ">":  return compare_lt(b, a, node.line)
        if op == "<=": return not compare_lt(b, a, node.line)
        if op == ">=": return not compare_lt(a, b, node.line)
        raise PutneyError("неизвестный оператор %r" % op, node.line)
    if isinstance(node, UnaryOp):
        v = evaluate(node.operand, env)
        if node.op == "-":
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return -v
            raise PutneyError("минус работает только с числами", node.line)
        if node.op == "not":
            return not truthy(v)
    if isinstance(node, Call):
        f = evaluate(node.func, env)
        # ленивый when: вычисляется только выбранная ветка (если when не затенён)
        if isinstance(f, Builtin) and f.lazy:
            if len(node.args) != 3:
                raise PutneyError("when принимает три аргумента: условие, значение если true, значение если false", node.line)
            cond = evaluate(node.args[0], env)
            return evaluate(node.args[1] if truthy(cond) else node.args[2], env)
        args = [evaluate(a, env) for a in node.args]
        return call_value(f, args, node.line)
    if isinstance(node, Index):
        obj = evaluate(node.obj, env)
        idx = evaluate(node.index, env)
        if isinstance(obj, list):
            if isinstance(idx, bool) or not isinstance(idx, int):
                raise PutneyError("индекс списка должен быть целым числом", node.line)
            j = idx + len(obj) if idx < 0 else idx
            if j < 0 or j >= len(obj):
                raise PutneyError("индекс списка вне диапазона (длина %d)" % len(obj), node.line)
            return obj[j]
        if isinstance(obj, str):
            if isinstance(idx, bool) or not isinstance(idx, int):
                raise PutneyError("индекс строки должен быть целым числом", node.line)
            j = idx + len(obj) if idx < 0 else idx
            if j < 0 or j >= len(obj):
                raise PutneyError("индекс строки вне диапазона (длина %d)" % len(obj), node.line)
            return obj[j]
        if isinstance(obj, dict):
            if not isinstance(idx, str):
                raise PutneyError("ключ словаря должен быть строкой", node.line)
            if idx not in obj:
                raise PutneyError("в словаре нет ключа %r" % idx, node.line)
            return obj[idx]
        if isinstance(obj, Module):
            if not isinstance(idx, str):
                raise PutneyError("имя модуля должно быть строкой", node.line)
            if idx not in obj.fields:
                raise PutneyError("у модуля %r нет имени %r" % (obj.name, idx), node.line)
            return obj.fields[idx]
        raise PutneyError("у типа %s нет индексации" % type_name(obj), node.line)
    if isinstance(node, Slice):
        obj = evaluate(node.obj, env)
        start = evaluate(node.start, env) if node.start is not None else None
        stop = evaluate(node.stop, env) if node.stop is not None else None
        step = evaluate(node.step, env) if node.step is not None else None
        if not isinstance(obj, (list, str)):
            raise PutneyError("срезы работают со списками и строками", node.line)
        for bound in (start, stop, step):
            if bound is not None and (isinstance(bound, bool) or not isinstance(bound, int)):
                raise PutneyError("границы среза должны быть целыми числами", node.line)
        if step == 0:
            raise PutneyError("шаг среза не может быть нулём", node.line)
        return obj[start:stop:step]
    if isinstance(node, Attribute):
        obj = evaluate(node.obj, env)
        if isinstance(obj, SuperProxy):
            c = obj.cls.parent
            while c is not None and node.attr not in c.methods:
                c = c.parent
            if c is None:
                raise PutneyError("у родителя класса %s нет метода %r" % (obj.cls.name, node.attr), node.line)
            return MethodRef(c.methods[node.attr], obj.self_obj)
        if isinstance(obj, Module):
            if node.attr in obj.fields:
                return obj.fields[node.attr]
            raise PutneyError("у модуля %r нет имени %r" % (obj.name, node.attr), node.line)
        if isinstance(obj, Instance):
            if node.attr in obj.methods:
                return MethodRef(obj.methods[node.attr], obj)
            if node.attr in obj.fields:
                return obj.fields[node.attr]
            raise PutneyError("у объекта %s нет поля %r" % (obj.cls_name, node.attr), node.line)
        if isinstance(obj, PutneyClass):
            # обращение по имени класса: метод отдаём как обычную функцию
            # (self нужно передать явно), поле — его значение по умолчанию
            if node.attr in obj.methods:
                return obj.methods[node.attr]
            for fname, fexpr in obj.fields:
                if fname == node.attr:
                    return evaluate(fexpr, Env(obj.def_env))
            raise PutneyError("у класса %s нет поля или метода %r" % (obj.name, node.attr), node.line)
        return BoundMethod(obj, node.attr, node.line)
    raise PutneyError("неизвестное выражение", getattr(node, "line", None))

class BoundMethod:
    __slots__ = ("obj", "name", "line")
    def __init__(self, obj, name, line):
        self.obj = obj
        self.name = name
        self.line = line


# ----------------------------------------------------------------------------
# Методы встроенных типов
# ----------------------------------------------------------------------------

def _method_str(name, obj, args, line):
    if name == "upper": return obj.upper()
    if name == "lower": return obj.lower()
    if name == "contains":
        if len(args) != 1 or not isinstance(args[0], str):
            raise PutneyError("contains для строк принимает одну строку", line)
        return args[0] in obj
    if name == "split":
        sep = args[0] if args else " "
        if not isinstance(sep, str):
            raise PutneyError("разделитель split должен быть строкой", line)
        if sep == "":
            raise PutneyError("разделитель split не может быть пустой строкой", line)
        return obj.split(sep)
    if name == "strip": return obj.strip()
    if name == "startswith":
        if len(args) != 1 or not isinstance(args[0], str):
            raise PutneyError("startswith принимает одну строку", line)
        return obj.startswith(args[0])
    if name == "endswith":
        if len(args) != 1 or not isinstance(args[0], str):
            raise PutneyError("endswith принимает одну строку", line)
        return obj.endswith(args[0])
    if name == "replace":
        if len(args) != 2 or not all(isinstance(x, str) for x in args):
            raise PutneyError("replace принимает две строки", line)
        return obj.replace(args[0], args[1])
    if name == "find":
        if len(args) != 1 or not isinstance(args[0], str):
            raise PutneyError("find принимает одну строку", line)
        return obj.find(args[0])
    if name == "count":
        if len(args) != 1 or not isinstance(args[0], str):
            raise PutneyError("count принимает одну строку", line)
        return obj.count(args[0])
    if name == "isdigit":
        if args:
            raise PutneyError("isdigit не принимает аргументов", line)
        return obj.isdigit()
    if name == "repeat":
        if len(args) != 1:
            raise PutneyError("repeat принимает один аргумент — сколько раз повторить", line)
        n = args[0]
        if isinstance(n, bool) or not isinstance(n, int):
            raise PutneyError("аргумент repeat должен быть целым числом", line)
        if n < 0:
            n = 0
        if len(obj) * n > 10_000_000:
            raise PutneyError("слишком длинная строка для repeat", line)
        return obj * n
    raise PutneyError("у типа 'строка' нет метода %r" % name, line)

def _method_list(name, obj, args, line):
    if name == "append":
        if len(args) != 1:
            raise PutneyError("append принимает один аргумент", line)
        obj.append(args[0]); return None
    if name == "pop":
        if not args:
            if not obj:
                raise PutneyError("нельзя pop из пустого списка", line)
            return obj.pop()
        idx = args[0]
        if isinstance(idx, bool) or not isinstance(idx, int):
            raise PutneyError("индекс pop должен быть целым числом", line)
        j = idx + len(obj) if idx < 0 else idx
        if j < 0 or j >= len(obj):
            raise PutneyError("индекс pop вне диапазона (длина %d)" % len(obj), line)
        return obj.pop(j)
    if name == "sort":
        if args:
            fn = args[0]
            if not callable_value(fn):
                raise PutneyError("аргумент sort должен быть функцией сравнения", line)
            def cmp(x, y):
                r = call_value(fn, [x, y], line)
                if isinstance(r, bool):
                    return -1 if r else 1
                if not isinstance(r, (int, float)):
                    raise PutneyError("функция сравнения должна возвращать число или true/false", line)
                return -1 if r < 0 else (1 if r > 0 else 0)
            try:
                obj.sort(key=functools.cmp_to_key(cmp))
            except TypeError:
                raise PutneyError("нельзя отсортировать список из смешанных типов", line)
            return None
        try:
            obj.sort()
        except TypeError:
            raise PutneyError("нельзя отсортировать список из смешанных типов", line)
        return None
    if name == "reverse": obj.reverse(); return None
    if name == "contains":
        if len(args) != 1:
            raise PutneyError("contains принимает один аргумент", line)
        return any(compare_eq(x, args[0]) for x in obj)
    if name == "insert":
        if len(args) != 2:
            raise PutneyError("insert принимает два аргумента: индекс и значение", line)
        idx = args[0]
        if isinstance(idx, bool) or not isinstance(idx, int):
            raise PutneyError("индекс insert должен быть целым числом", line)
        obj.insert(idx, args[1]); return None
    if name == "find":
        if len(args) != 1:
            raise PutneyError("find принимает один аргумент", line)
        for i, x in enumerate(obj):
            if compare_eq(x, args[0]):
                return i
        return -1
    if name == "count":
        if len(args) != 1:
            raise PutneyError("count принимает один аргумент", line)
        return sum(1 for x in obj if compare_eq(x, args[0]))
    if name == "clear": obj.clear(); return None
    raise PutneyError("у типа 'список' нет метода %r" % name, line)

def _method_dict(name, obj, args, line):
    if name == "keys": return list(obj.keys())
    if name == "values": return list(obj.values())
    if name == "remove":
        if len(args) != 1:
            raise PutneyError("remove принимает один аргумент", line)
        if not isinstance(args[0], str):
            raise PutneyError("ключ словаря должен быть строкой", line)
        if args[0] not in obj:
            raise PutneyError("в словаре нет ключа %r" % args[0], line)
        del obj[args[0]]
        return None
    if name == "has":
        if len(args) != 1 or not isinstance(args[0], str):
            raise PutneyError("has принимает один строковый ключ", line)
        return args[0] in obj
    if name == "get":
        if len(args) not in (1, 2):
            raise PutneyError("get принимает ключ и необязательное значение по умолчанию", line)
        if not isinstance(args[0], str):
            raise PutneyError("ключ словаря должен быть строкой", line)
        if args[0] in obj:
            return obj[args[0]]
        return args[1] if len(args) == 2 else None
    if name == "items": return [[k, v] for k, v in obj.items()]
    if name == "clear": obj.clear(); return None
    if name == "set":
        if len(args) != 2 or not isinstance(args[0], str):
            raise PutneyError("set принимает строковый ключ и значение", line)
        obj[args[0]] = args[1]
        return None
    if name == "contains":
        if len(args) != 1 or not isinstance(args[0], str):
            raise PutneyError("contains принимает один строковый ключ", line)
        return args[0] in obj
    raise PutneyError("у типа 'словарь' нет метода %r" % name, line)

def call_bound(bound, args, line):
    obj, name = bound.obj, bound.name
    if isinstance(obj, str): return _method_str(name, obj, args, line)
    if isinstance(obj, list): return _method_list(name, obj, args, line)
    if isinstance(obj, dict): return _method_dict(name, obj, args, line)
    raise PutneyError("у типа %s нет метода %r" % (type_name(obj), name), line)

class MethodRef:
    __slots__ = ("func", "self_obj")
    def __init__(self, func, self_obj):
        self.func = func
        self.self_obj = self_obj

class SuperProxy:
    __slots__ = ("cls", "self_obj")
    def __init__(self, cls, self_obj):
        self.cls = cls
        self.self_obj = self_obj

_call_depth = [0]

def call_value(f, args, line):
    if isinstance(f, PutneyClass):
        # конструктор: методы родителя уже влиты при объявлении класса,
        # а цепочка имён нужна для instanceof
        chain = []
        c = f
        while c is not None:
            chain.append(c.name)
            c = c.parent
        inst = Instance(f.name, dict(f.methods), chain)
        field_env = Env(f.def_env)
        for fname, fexpr in f.fields:
            inst.fields[fname] = evaluate(fexpr, field_env)
        if "init" in f.methods:
            r = call_value(MethodRef(f.methods["init"], inst), args, line)
            if r is not None:
                raise PutneyError("init не должен возвращать значение — используй return без значения", line)
        elif args:
            raise PutneyError("класс %s не имеет конструктора init, но ему передали %d %s"
                              % (f.name, len(args), _plural_args(len(args))), line)
        return inst
    if isinstance(f, MethodRef):
        return call_value(f.func, [f.self_obj] + args, line)
    if isinstance(f, SuperProxy):
        raise PutneyError("super нельзя вызвать напрямую — напиши super.метод(...)", line)
    if isinstance(f, BoundMethod):
        return call_bound(f, args, line)
    if isinstance(f, Builtin):
        if f.arities is not None and len(args) not in f.arities:
            variants = " или ".join("%d %s" % (a, _plural_args(a)) for a in f.arities)
            raise PutneyError("функция %s принимает %s, передано %d"
                              % (f.name, variants, len(args)), line)
        return f.fn(args, line)
    if isinstance(f, UserFunction):
        n = len(args)
        req = sum(1 for _, d in f.params if d is None)
        if n < req or n > len(f.params):
            fname = f.name if f.name != "<fn>" else "функция"
            extra = " (вместе с self)" if f.cls is not None else ""
            hint = ""
            # пользователь передал self явно — подсказываем, что он подставляется сам
            if f.cls is not None and args and isinstance(args[0], Instance) and f.cls.name in args[0].chain:
                hint = " (self указывать не нужно — он подставляется сам)"
            if req == len(f.params):
                raise PutneyError("%s принимает %d %s%s, передано %d%s"
                                  % (fname, req, _plural_args(req), extra, n, hint), line)
            raise PutneyError("%s принимает от %d до %d %s%s, передано %d%s"
                              % (fname, req, len(f.params), _plural_args(len(f.params)), extra, n, hint), line)
        local = Env(f.env)
        local.cls = f.cls
        local.self = args[0] if f.cls is not None else None
        for i, (p, d) in enumerate(f.params):
            if i < n:
                local.vars[p] = args[i]
            else:
                local.vars[p] = evaluate(d, local)
        _call_depth[0] += 1
        try:
            if _call_depth[0] > 400:
                raise PutneyError("слишком глубокая рекурсия (глубина вызовов %d)" % _call_depth[0], line)
            exec_block(f.body, local)
        except ReturnSignal as r:
            return r.value
        finally:
            _call_depth[0] -= 1
        return None
    raise PutneyError("у типа %s нельзя вызвать значение" % type_name(f), line)

# ----------------------------------------------------------------------------
# Встроенные функции
# ----------------------------------------------------------------------------

BUILTINS = {}

def builtin(arities):
    def deco(fn):
        name = fn.__name__[3:]
        BUILTINS[name] = Builtin(name, fn, tuple(arities) if arities else None)
        return fn
    return deco

def _intarg(v, line, what):
    if isinstance(v, bool) or not isinstance(v, int):
        raise PutneyError("%s должен быть целым числом" % what, line)
    return v

def _seqarg(v, line, what):
    if not isinstance(v, (list, str)):
        raise PutneyError("%s должен быть списком или строкой" % what, line)
    return v

@builtin((1,))
def bi_len(args, line):
    v = args[0]
    if isinstance(v, (str, list, dict)):
        return len(v)
    raise PutneyError("len работает со строками, списками и словарями", line)

@builtin((1,))
def bi_str(args, line):
    return display_value(args[0])

@builtin((1,))
def bi_num(args, line):
    v = args[0]
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        try:
            f = float(v.replace(",", "."))
            return int(f) if f == int(f) and "." not in v and "," not in v else f
        except ValueError:
            raise PutneyError("не могу превратить %r в число" % v, line)
    raise PutneyError("нельзя превратить %s в число" % type_name(v), line)

@builtin((0, 1))
def bi_input(args, line):
    try:
        return input(display_value(args[0]) if args else "")
    except EOFError:
        return ""

@builtin((1, 2, 3))
def bi_range(args, line):
    if len(args) == 1:
        a = _intarg(args[0], line, "граница range")
        seq = range(a)
    else:
        a = _intarg(args[0], line, "начало range")
        b = _intarg(args[1], line, "конец range")
        if len(args) == 2:
            seq = range(a, b)
        else:
            st = _intarg(args[2], line, "шаг range")
            if st == 0:
                raise PutneyError("шаг range не может быть нулём", line)
            seq = range(a, b, st)
    if len(seq) > 10_000_000:
        raise PutneyError("слишком большой range — не больше 10 000 000 элементов", line)
    return list(seq)

@builtin((1,))
def bi_abs(args, line):
    v = args[0]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return abs(v)
    raise PutneyError("abs работает с числами", line)

@builtin(None)
def bi_min(args, line):
    if not args:
        raise PutneyError("min нужен хотя бы один аргумент", line)
    seq = args if len(args) > 1 else _seqarg(args[0], line, "аргумент min")
    if not seq:
        raise PutneyError("min от пустой последовательности", line)
    r = seq[0]
    for x in seq[1:]:
        if compare_lt(x, r, line):
            r = x
    return r

@builtin(None)
def bi_max(args, line):
    if not args:
        raise PutneyError("max нужен хотя бы один аргумент", line)
    seq = args if len(args) > 1 else _seqarg(args[0], line, "аргумент max")
    if not seq:
        raise PutneyError("max от пустой последовательности", line)
    r = seq[0]
    for x in seq[1:]:
        if compare_lt(r, x, line):
            r = x
    return r

@builtin((2,))
def bi_pow(args, line):
    return do_pow(args[0], args[1], line)

@builtin((1,))
def bi_sqrt(args, line):
    v = args[0]
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
        return math.sqrt(v)
    raise PutneyError("sqrt работает с неотрицательными числами", line)

@builtin((1,))
def bi_floor(args, line):
    v = args[0]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return math.floor(v)
    raise PutneyError("floor работает с числами", line)

@builtin((1,))
def bi_ceil(args, line):
    v = args[0]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return math.ceil(v)
    raise PutneyError("ceil работает с числами", line)

@builtin((1, 2))
def bi_round(args, line):
    v = args[0]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if len(args) == 2:
            nd = args[1]
            if isinstance(nd, bool) or not isinstance(nd, int):
                raise PutneyError("второй аргумент round должен быть целым числом", line)
            return round(v, nd)
        return round(v)
    raise PutneyError("round работает с числами", line)

@builtin((0, 2))
def bi_rand(args, line):
    if len(args) == 0:
        return random.random()
    a, b = args
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return random.uniform(a, b)
    raise PutneyError("rand(a, b) работает с числами", line)

@builtin((2,))
def bi_randint(args, line):
    a = _intarg(args[0], line, "нижняя граница randint")
    b = _intarg(args[1], line, "верхняя граница randint")
    if a > b:
        a, b = b, a
    return random.randint(a, b)

@builtin((1,))
def bi_sum(args, line):
    seq = _seqarg(args[0], line, "аргумент sum")
    total = 0
    for x in seq:
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            total += x
        else:
            raise PutneyError("sum работает со списками чисел", line)
    return total

@builtin((1,))
def bi_sort(args, line):
    v = list(_seqarg(args[0], line, "аргумент sort"))
    try:
        return sorted(v)
    except TypeError:
        raise PutneyError("нельзя отсортировать список из смешанных типов", line)

@builtin((1,))
def bi_reverse(args, line):
    v = _seqarg(args[0], line, "аргумент reverse")
    return v[::-1]

@builtin((1, 2))
def bi_split(args, line):
    s = args[0]
    if not isinstance(s, str):
        raise PutneyError("split работает со строками", line)
    if len(args) == 2:
        sep = args[1]
        if not isinstance(sep, str):
            raise PutneyError("разделитель split должен быть строкой", line)
        if sep == "":
            raise PutneyError("разделитель split не может быть пустой строкой", line)
        return s.split(sep)
    return s.split()

@builtin((1, 2))
def bi_join(args, line):
    if len(args) == 1:
        seq = _seqarg(args[0], line, "аргумент join")
        return " ".join(display_value(x) for x in seq)
    sep, seq = args
    if not isinstance(sep, str):
        raise PutneyError("join: разделитель должен быть строкой", line)
    return sep.join(display_value(x) for x in _seqarg(seq, line, "второй аргумент join"))

@builtin((1,))
def bi_upper(args, line):
    if isinstance(args[0], str):
        return args[0].upper()
    raise PutneyError("upper работает со строками", line)

@builtin((1,))
def bi_lower(args, line):
    if isinstance(args[0], str):
        return args[0].lower()
    raise PutneyError("lower работает со строками", line)

@builtin((2,))
def bi_zip(args, line):
    a = _seqarg(args[0], line, "первый аргумент zip")
    b = _seqarg(args[1], line, "второй аргумент zip")
    return [[x, y] for x, y in zip(a, b)]

@builtin((1,))
def bi_reversed(args, line):
    return bi_reverse(args, line)

@builtin((1, 2))
def bi_sorted(args, line):
    v = _seqarg(args[0], line, "аргумент sorted")
    if len(args) == 1:
        try:
            return sorted(v)
        except TypeError:
            raise PutneyError("нельзя отсортировать список из смешанных типов", line)
    fn = args[1]
    if not callable_value(fn):
        raise PutneyError("второй аргумент sorted должен быть функцией", line)
    def cmp(x, y):
        r = call_value(fn, [x, y], line)
        if isinstance(r, bool):
            return -1 if r else 1
        if not isinstance(r, (int, float)):
            raise PutneyError("функция сравнения должна возвращать число или true/false", line)
        if r < 0: return -1
        if r > 0: return 1
        return 0
    return sorted(v, key=functools.cmp_to_key(cmp))

def callable_value(f):
    return isinstance(f, (UserFunction, Builtin, BoundMethod, PutneyClass))

@builtin((1,))
def bi_any(args, line):
    return any(truthy(x) for x in _seqarg(args[0], line, "аргумент any"))

@builtin((1,))
def bi_all(args, line):
    return all(truthy(x) for x in _seqarg(args[0], line, "аргумент all"))

@builtin((1,))
def bi_bool(args, line):
    return truthy(args[0])

@builtin((2,))
def bi_instanceof(args, line):
    v, cls = args
    if isinstance(cls, PutneyClass):
        return isinstance(v, Instance) and cls.name in v.chain
    raise PutneyError("второй аргумент instanceof должен быть классом", line)

@builtin((0,))
def bi_exit(args, line):
    raise SystemExit(0)

@builtin((3,))
def bi_when(args, line):
    # напрямую вызывается, только когда when затенён переменной;
    # обычно when обрабатывается лениво прямо в evaluate
    return args[1] if truthy(args[0]) else args[2]

BUILTINS["when"].lazy = True

@builtin((1,))
def bi_sleep(args, line):
    v = args[0]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise PutneyError("sleep принимает число секунд", line)
    if v < 0:
        raise PutneyError("sleep: секунды не могут быть отрицательными", line)
    if v > 60:
        raise PutneyError("sleep не дольше 60 секунд", line)
    time.sleep(v)
    return None

# --- файлы, типы, функции высшего порядка -------------------------------------------

@builtin((1,))
def bi_read(args, line):
    if not isinstance(args[0], str):
        raise PutneyError("read принимает имя файла (строку)", line)
    try:
        with open(args[0], "r", encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise PutneyError("не могу прочитать файл %r: %s" % (args[0], e), line)

@builtin((2,))
def bi_write(args, line):
    path, data = args
    if not isinstance(path, str) or not isinstance(data, str):
        raise PutneyError("write принимает имя файла и текст (строки)", line)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
    except OSError as e:
        raise PutneyError("не могу записать файл %r: %s" % (path, e), line)
    return len(data)

@builtin((2,))
def bi_append(args, line):
    path, data = args
    if not isinstance(path, str) or not isinstance(data, str):
        raise PutneyError("append принимает имя файла и текст (строки)", line)
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(data)
    except OSError as e:
        raise PutneyError("не могу дописать в файл %r: %s" % (path, e), line)
    return len(data)

@builtin((1,))
def bi_exists(args, line):
    if not isinstance(args[0], str):
        raise PutneyError("exists принимает имя файла (строку)", line)
    return os.path.exists(args[0])

@builtin((1,))
def bi_type(args, line):
    v = args[0]
    if isinstance(v, bool):
        return "логическое значение"
    if isinstance(v, int):
        return "целое число"
    if isinstance(v, float):
        return "дробное число"
    return type_name(v)

@builtin((2,))
def bi_map(args, line):
    fn, seq = args
    seq = _seqarg(seq, line, "второй аргумент map")
    if not callable_value(fn):
        raise PutneyError("первый аргумент map должен быть функцией", line)
    return [call_value(fn, [x], line) for x in seq]

@builtin((2,))
def bi_filter(args, line):
    fn, seq = args
    seq = _seqarg(seq, line, "второй аргумент filter")
    if not callable_value(fn):
        raise PutneyError("первый аргумент filter должен быть функцией", line)
    return [x for x in seq if truthy(call_value(fn, [x], line))]

@builtin((1,))
def bi_ord(args, line):
    v = args[0]
    if isinstance(v, str) and len(v) == 1:
        return ord(v)
    raise PutneyError("ord принимает строку из одного символа", line)

@builtin((1,))
def bi_chr(args, line):
    v = args[0]
    if isinstance(v, int) and not isinstance(v, bool):
        if not (0 <= v <= 0x10FFFF):
            raise PutneyError("chr: код символа должен быть от 0 до 1114111", line)
        return chr(v)
    raise PutneyError("chr принимает целое число — код символа", line)

@builtin((1,))
def bi_choice(args, line):
    seq = _seqarg(args[0], line, "аргумент choice")
    if not seq:
        raise PutneyError("choice от пустой последовательности", line)
    return random.choice(seq)

@builtin((1,))
def bi_copy(args, line):
    v = args[0]
    if isinstance(v, list):
        return list(v)
    if isinstance(v, dict):
        return dict(v)
    return v

# --- константы pi и e ---------------------------------------------------------------

CONSTANTS = {"pi": math.pi, "e": math.e}

# ----------------------------------------------------------------------------
# Модули
# ----------------------------------------------------------------------------

_BASE_DIR = ""
_LOADED_MODULES = {}
_LOADING = set()

def do_import(path_str, line):
    if not isinstance(path_str, str):
        raise PutneyError('после "import" должна быть строка с именем файла', line)
    fname = path_str if path_str.endswith(".pty") else path_str + ".pty"
    cand = fname
    if not os.path.exists(cand) and _BASE_DIR:
        cand = os.path.join(_BASE_DIR, fname)
    if not os.path.exists(cand):
        raise PutneyError("не могу найти файл %r для импорта" % fname, line)
    apath = os.path.abspath(cand)
    if apath in _LOADING:
        raise PutneyError("циклический импорт %r" % fname, line)
    if apath in _LOADED_MODULES:
        return _LOADED_MODULES[apath]
    try:
        with open(cand, "r", encoding="utf-8") as f:
            msrc = f.read()
    except OSError as e:
        raise PutneyError("не могу открыть %r: %s" % (fname, e), line)
    _LOADING.add(apath)
    try:
        mtokens = tokenize(msrc, apath)
        mprogram = Parser(mtokens).parse_program()
        menv = make_global_env()
        exec_block(mprogram, menv)
    finally:
        _LOADING.discard(apath)
    fields = {}
    for k, v in menv.vars.items():
        if k in BUILTINS or k in CONSTANTS:
            continue
        fields[k] = v
    _LOADED_MODULES[apath] = fields
    return fields

# ----------------------------------------------------------------------------
# Запуск
# ----------------------------------------------------------------------------

def make_global_env():
    env = Env()
    env.vars.update(BUILTINS)
    env.vars.update(CONSTANTS)
    return env

def run_source(src):
    tokens = tokenize(src)
    program = Parser(tokens).parse_program()
    env = make_global_env()
    for st in program:
        _execute_top(st, env)
    return env

HELP_LINES = [
    "Конструкции: let, if, elif/else (можно else if), for, while, repeat, switch/case/else,",
    "             try/catch, fn, return, break, continue, global, assert, pass,",
    "             import \"файл.pty\" [as имя], f\"...{выражение}...\", when(усл, а, б),",
    "             x += 1 (также -= *= /= %=), x ** y — возведение в степень,",
    "             let a, b = 1, 2 и распаковка let x, y = [10, 20], x in [1, 2] (и not in),",
    "             срезы сп[a:b:шаг], 'одинарные кавычки',",
    "             class Имя: Родитель: ... end — наследование, fn init(self, ...) — конструктор,",
    "             let поле = значение — поля класса, let self.поле = знач в методе,",
    "             super.метод(...), fn str(self)",
    "Встроенные: len, str, num, type, input, range (с шагом), abs, min, max, pow, sqrt,",
    "            floor, ceil, round, rand, randint, sum, sort, reverse, split, join, upper,",
    "            lower, zip, reversed, sorted, any, all, bool, instanceof, map, filter, ord,",
    "            chr, choice, copy, sleep, read, write, append, exists, exit, when",
    "Константы: pi, e",
    "Команды REPL: :help, :vars, exit, quit; многострочный блок можно завершить пустой строкой",
]

def repl():
    print("Putney 0.16 — интерактивный режим. :help — справка, :vars — переменные.")
    env = make_global_env()
    buffer = []
    while True:
        prompt = "... " if buffer else ">>> "
        try:
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if buffer:
            buffer.append(line)
            joined = "\n".join(buffer)
            # ждём завершения блока: end или пустая строка
            if joined.count("\n") and line.strip() not in ("end", ""):
                continue
            try:
                exec_source(joined, env, repl_mode=True)
            except PutneyError as e:
                print(e.format())
            except SystemExit:
                break
            except Exception:
                print("Ошибка Putney: внутренняя ошибка интерпретатора — это баг, сообщи автору")
            buffer = []
            continue
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(":"):
            cmd = stripped[1:].strip()
            if cmd == "help":
                for h in HELP_LINES:
                    print(h)
            elif cmd == "vars":
                shown = False
                for k, v in sorted(env.vars.items()):
                    if isinstance(v, Builtin) or k in CONSTANTS:
                        continue
                    shown = True
                    print(k, "=", display_value(v))
                if not shown:
                    print("(пока нет переменных)")
            else:
                print("неизвестная команда %r — попробуй :help" % cmd)
            continue
        if stripped in ("exit", "quit"):
            break
        try:
            exec_source(stripped, env, repl_mode=True)
        except PutneyError as e:
            if "нет завершающего" in e.msg or "ожидался" in e.msg or "незакрыт" in e.msg:
                buffer.append(line)  # возможно, многострочный ввод
            else:
                print(e.format())
        except SystemExit:
            break
        except Exception:
            print("Ошибка Putney: внутренняя ошибка интерпретатора — это баг, сообщи автору")

def exec_source(src, env, repl_mode=False):
    tokens = tokenize(src)
    program = Parser(tokens).parse_program()
    for s in program:
        _execute_top(s, env)

def run_file(path):
    global _BASE_DIR
    _BASE_DIR = os.path.dirname(os.path.abspath(path))
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
    except OSError as e:
        print("не могу открыть файл: %s" % e)
        return 1
    try:
        run_source(src)
    except PutneyError as e:
        print(e.format())
        return 1
    except RecursionError:
        print("Ошибка Putney: слишком глубокая рекурсия")
        return 1
    except Exception:
        print("Ошибка Putney: внутренняя ошибка интерпретатора — это баг, сообщи автору")
        return 1
    return 0

def main():
    if len(sys.argv) > 1:
        sys.exit(run_file(sys.argv[1]))
    repl()

if __name__ == "__main__":
    main()
