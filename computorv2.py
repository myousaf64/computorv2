#!/usr/bin/env python3
"""computor v2 — a small bc-like interpreter.

Types (all implemented here; no native complex, no matrix library):
  * Scalar  — a complex number a+bi with rational (Fraction) components; a real
              is just b==0.
  * Matrix  — rows of Scalars.
Features: variable assignment with type inference, one-variable functions with
constant folding, arithmetic (+ - * / % ^, matrix ** ), parentheses & precedence,
`expr = ?` evaluation, and degree<=2 equation solving.
"""
import sys
import re
from fractions import Fraction


# ------------------------------------------------------------------ values
def _fmt(q):
    """Format a Fraction as an integer or a trimmed decimal."""
    if q.denominator == 1:
        return str(q.numerator)
    s = f'{float(q):.6f}'.rstrip('0').rstrip('.')
    return s


class Scalar:
    def __init__(self, re=0, im=0):
        self.re = Fraction(re)
        self.im = Fraction(im)

    def is_real(self):
        return self.im == 0

    def __add__(s, o):
        return Scalar(s.re + o.re, s.im + o.im)

    def __sub__(s, o):
        return Scalar(s.re - o.re, s.im - o.im)

    def __mul__(s, o):
        return Scalar(s.re * o.re - s.im * o.im, s.re * o.im + s.im * o.re)

    def __truediv__(s, o):
        d = o.re * o.re + o.im * o.im
        if d == 0:
            raise ValueError('division by zero')
        return Scalar((s.re * o.re + s.im * o.im) / d, (s.im * o.re - s.re * o.im) / d)

    def __mod__(s, o):
        if not (s.is_real() and o.is_real()):
            raise ValueError('modulo is defined on real numbers only')
        if o.re == 0:
            raise ValueError('modulo by zero')
        return Scalar(s.re % o.re)

    def __neg__(s):
        return Scalar(-s.re, -s.im)

    def power(s, n):
        if not (n.is_real() and n.re.denominator == 1 and n.re >= 0):
            raise ValueError('power must be a non-negative integer')
        result = Scalar(1)
        for _ in range(int(n.re)):
            result = result * s
        return result

    def __eq__(s, o):
        return isinstance(o, Scalar) and s.re == o.re and s.im == o.im

    def __str__(s):
        if s.im == 0:
            return _fmt(s.re)
        if s.re == 0:
            return f'{_fmt(s.im)}i'
        sign = '+' if s.im > 0 else '-'
        return f'{_fmt(s.re)} {sign} {_fmt(abs(s.im))}i'


class Matrix:
    def __init__(self, rows):
        self.rows = rows

    def shape(self):
        return len(self.rows), len(self.rows[0]) if self.rows else 0

    def _map2(s, o, op):
        if not isinstance(o, Matrix) or s.shape() != o.shape():
            raise ValueError('matrices must have the same shape')
        return Matrix([[op(a, b) for a, b in zip(r1, r2)] for r1, r2 in zip(s.rows, o.rows)])

    def __add__(s, o):
        return s._map2(o, lambda a, b: a + b)

    def __sub__(s, o):
        return s._map2(o, lambda a, b: a - b)

    def __mul__(s, o):
        if isinstance(o, Scalar):
            return Matrix([[a * o for a in row] for row in s.rows])
        return s._map2(o, lambda a, b: a * b)      # term-to-term

    def matmul(s, o):
        (m, n), (n2, p) = s.shape(), o.shape()
        if n != n2:
            raise ValueError('incompatible shapes for matrix multiplication')
        out = [[Scalar(0) for _ in range(p)] for _ in range(m)]
        for i in range(m):
            for k in range(n):
                for j in range(p):
                    out[i][j] = out[i][j] + s.rows[i][k] * o.rows[k][j]
        return Matrix(out)

    def __str__(s):
        return '\n'.join('[ ' + ' , '.join(str(x) for x in row) + ' ]' for row in s.rows)


def scalar_mul(a, b):
    if isinstance(a, Matrix) or isinstance(b, Matrix):
        m, s = (a, b) if isinstance(a, Matrix) else (b, a)
        return m * s
    return a * b


# ------------------------------------------------------------------ tokenizer
TOKEN_RE = re.compile(r'''
    \s*(?:
      (?P<num>\d+\.\d+|\d+)
    | (?P<op>\*\*|[-+*/%^=()\[\];,?])
    | (?P<id>[A-Za-z]+)
    )''', re.VERBOSE)


def tokenize(text):
    tokens, pos = [], 0
    while pos < len(text):
        m = TOKEN_RE.match(text, pos)
        if not m or m.end() == pos:
            if text[pos:].strip() == '':
                break
            raise ValueError(f'unexpected character {text[pos]!r}')
        pos = m.end()
        if m.group('num'):
            tokens.append(('num', m.group('num')))
        elif m.group('op'):
            tokens.append(('op', m.group('op')))
        elif m.group('id'):
            tokens.append(('id', m.group('id')))
    tokens.append(('end', ''))
    return tokens


# ------------------------------------------------------------------ AST
class Num:
    def __init__(self, v): self.v = v            # Scalar
class Var:
    def __init__(self, name): self.name = name
class MatrixLit:
    def __init__(self, rows): self.rows = rows   # rows of AST
class Unary:
    def __init__(self, e): self.e = e
class Bin:
    def __init__(self, op, l, r): self.op, self.l, self.r = op, l, r
class Call:
    def __init__(self, name, arg): self.name, self.arg = name, arg


# ------------------------------------------------------------------ parser
class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.i = 0

    def peek(self):
        return self.toks[self.i]

    def eat(self, val=None):
        t = self.toks[self.i]
        if val is not None and t[1] != val:
            raise ValueError(f'expected {val!r}, got {t[1]!r}')
        self.i += 1
        return t

    def parse(self):
        node = self.expr()
        if self.peek()[0] != 'end':
            raise ValueError(f'unexpected token {self.peek()[1]!r}')
        return node

    def expr(self):
        node = self.term()
        while self.peek()[1] in ('+', '-'):
            op = self.eat()[1]
            node = Bin(op, node, self.term())
        return node

    def term(self):
        node = self.power()
        while True:
            t = self.peek()
            if t[1] in ('*', '/', '%', '**'):
                op = self.eat()[1]
                node = Bin(op, node, self.power())
            elif t[0] in ('num', 'id') or t[1] == '(':   # implicit multiplication: 4x, 2i, 2(..)
                node = Bin('*', node, self.power())
            else:
                break
        return node

    def power(self):
        node = self.unary()
        if self.peek()[1] == '^':
            self.eat()
            node = Bin('^', node, self.power())      # right associative
        return node

    def unary(self):
        if self.peek()[1] == '-':
            self.eat()
            return Unary(self.unary())
        if self.peek()[1] == '+':
            self.eat()
            return self.unary()
        return self.atom()

    def atom(self):
        kind, val = self.peek()
        if val == '(':
            self.eat('(')
            node = self.expr()
            self.eat(')')
            return node
        if val == '[':
            return self.matrix()
        if kind == 'num':
            self.eat()
            return Num(Scalar(Fraction(val)))
        if kind == 'id':
            self.eat()
            if val == 'i':
                return Num(Scalar(0, 1))
            if self.peek()[1] == '(':
                self.eat('(')
                arg = self.expr()
                self.eat(')')
                return Call(val, arg)
            return Var(val)
        raise ValueError(f'unexpected token {val!r}')

    def matrix(self):
        self.eat('[')
        rows = []
        while True:
            self.eat('[')
            row = [self.expr()]
            while self.peek()[1] == ',':
                self.eat(',')
                row.append(self.expr())
            self.eat(']')
            rows.append(row)
            if self.peek()[1] == ';':
                self.eat(';')
            else:
                break
        self.eat(']')
        return MatrixLit(rows)


# ------------------------------------------------------------------ evaluation
def _neg(v):
    if isinstance(v, Matrix):
        return v * Scalar(-1)
    return -v


def apply_op(op, l, r):
    if op == '+':
        return l + r
    if op == '-':
        return l - r
    if op == '*':
        return scalar_mul(l, r)
    if op == '**':
        if not (isinstance(l, Matrix) and isinstance(r, Matrix)):
            raise ValueError('** is matrix multiplication (both operands must be matrices)')
        return l.matmul(r)
    if op == '/':
        return l / r
    if op == '%':
        return l % r
    if op == '^':
        return l.power(r)
    raise ValueError(f'unknown operator {op}')


def evaluate(node, env, bound=None):
    if isinstance(node, Num):
        return node.v
    if isinstance(node, Var):
        if bound and node.name in bound:
            return bound[node.name]
        if node.name in env['vars']:
            return env['vars'][node.name]
        raise ValueError(f"unknown variable '{node.name}'")
    if isinstance(node, MatrixLit):
        return Matrix([[evaluate(e, env, bound) for e in row] for row in node.rows])
    if isinstance(node, Unary):
        return _neg(evaluate(node.e, env, bound))
    if isinstance(node, Call):
        if node.name not in env['funcs']:
            raise ValueError(f"unknown function '{node.name}'")
        param, body = env['funcs'][node.name]
        return evaluate(body, env, {param: evaluate(node.arg, env, bound)})
    if isinstance(node, Bin):
        return apply_op(node.op, evaluate(node.l, env, bound), evaluate(node.r, env, bound))
    raise ValueError('bad AST node')


# ------------- constant folding + printing (for function definitions) --------
def fold(node, env):
    if isinstance(node, Num):
        return node
    if isinstance(node, Var):
        return Num(env['vars'][node.name]) if node.name in env['vars'] else node
    if isinstance(node, MatrixLit):
        return MatrixLit([[fold(e, env) for e in row] for row in node.rows])
    if isinstance(node, Unary):
        e = fold(node.e, env)
        return Num(_neg(e.v)) if isinstance(e, Num) else Unary(e)
    if isinstance(node, Call):
        return Call(node.name, fold(node.arg, env))
    if isinstance(node, Bin):
        l, r = fold(node.l, env), fold(node.r, env)
        if isinstance(l, Num) and isinstance(r, Num):
            try:
                return Num(apply_op(node.op, l.v, r.v))
            except ValueError:
                pass
        return Bin(node.op, l, r)
    return node


_PREC = {'+': 1, '-': 1, '*': 2, '/': 2, '%': 2, '**': 2, '^': 3}


def to_str(node, parent=0):
    if isinstance(node, Num):
        v = node.v
        return f'({v})' if isinstance(v, Scalar) and not v.is_real() and v.re != 0 else str(v)
    if isinstance(node, Var):
        return node.name
    if isinstance(node, Unary):
        return f'-{to_str(node.e, 3)}'
    if isinstance(node, Call):
        return f'{node.name}({to_str(node.arg)})'
    if isinstance(node, Bin):
        p = _PREC[node.op]
        s = f'{to_str(node.l, p)} {node.op} {to_str(node.r, p + 1)}'
        return f'({s})' if p < parent else s
    if isinstance(node, MatrixLit):
        return str(evaluate(node, {'vars': {}, 'funcs': {}}))
    return '?'


# ------------------------------------------------------------------ equations
def _collect_poly(node, env, var):
    """Reduce an expression in `var` to {degree: Scalar}; supports degree<=2."""
    if isinstance(node, Num):
        return {0: node.v}
    if isinstance(node, Var):
        return {1: Scalar(1)} if node.name == var else {0: evaluate(node, env)}
    if isinstance(node, Unary):
        return {d: _neg(c) for d, c in _collect_poly(node.e, env, var).items()}
    if isinstance(node, Call):
        return {0: evaluate(node, env)}
    if isinstance(node, Bin):
        a = _collect_poly(node.l, env, var)
        b = _collect_poly(node.r, env, var)
        if node.op in ('+', '-'):
            out = dict(a)
            for d, c in b.items():
                c = _neg(c) if node.op == '-' else c
                out[d] = out.get(d, Scalar(0)) + c
            return out
        if node.op == '*':
            out = {}
            for d1, c1 in a.items():
                for d2, c2 in b.items():
                    out[d1 + d2] = out.get(d1 + d2, Scalar(0)) + c1 * c2
            return out
        if node.op == '/':
            if any(d != 0 for d in b):
                raise ValueError('cannot divide by the unknown')
            inv = Scalar(1) / b[0]
            return {d: c * inv for d, c in a.items()}
        if node.op == '^':
            if any(d != 0 for d in b):
                raise ValueError('variable exponents are not supported')
            n = b[0]
            if not (n.is_real() and n.re.denominator == 1 and n.re >= 0):
                raise ValueError('power must be a non-negative integer')
            result = {0: Scalar(1)}
            for _ in range(int(n.re)):
                nxt = {}
                for d1, c1 in result.items():
                    for d2, c2 in a.items():
                        nxt[d1 + d2] = nxt.get(d1 + d2, Scalar(0)) + c1 * c2
                result = nxt
            return result
    raise ValueError('unsupported term in equation')


def solve_equation(left, right, var, env):
    poly = _collect_poly(Parser(tokenize(left)).parse(), env, var)
    for d, c in _collect_poly(Parser(tokenize(right)).parse(), env, var).items():
        poly[d] = poly.get(d, Scalar(0)) - c
    poly = {d: c for d, c in poly.items() if c.re != 0 or c.im != 0}
    degree = max(poly, default=0)
    if degree > 2:
        return 'The polynomial degree is strictly greater than 2, I can\'t solve.'
    a = poly.get(2, Scalar(0)).re
    b = poly.get(1, Scalar(0)).re
    c = poly.get(0, Scalar(0)).re
    if degree <= 0:
        return 'Each value is a solution.' if c == 0 else 'No solution.'
    if degree == 1:
        return f'{_fmt(-c / b)}'
    disc = b * b - 4 * a * c
    if disc > 0:
        root = Fraction(float(disc) ** 0.5).limit_denominator(10 ** 6)
        return f'{_fmt((-b - root) / (2 * a))}, {_fmt((-b + root) / (2 * a))}'
    if disc == 0:
        return f'{_fmt(-b / (2 * a))}'
    root = Fraction(float(-disc) ** 0.5).limit_denominator(10 ** 6)
    re_ = _fmt(-b / (2 * a))
    im_ = _fmt(abs(root / (2 * a)))
    return f'{re_} + {im_}i, {re_} - {im_}i'


# ------------------------------------------------------------------ REPL
import re as _re

FUNC_DEF = _re.compile(r'^([A-Za-z]+)\(([A-Za-z]+)\)$')
NAME = _re.compile(r'^[A-Za-z]+$')


def run_line(line, env):
    line = line.strip()
    if not line:
        return None
    if line.lower() in ('exit', 'quit'):
        raise SystemExit
    if line.endswith('?'):
        left = line[:-1].rstrip().rstrip('=').rstrip()
        if '=' in left:                                  # equation: L = R ?
            lhs, rhs = left.split('=', 1)
            var = next((n for n in _re.findall(r'[A-Za-z]+', left)
                        if n != 'i' and n not in env['funcs'] and n not in env['vars']), 'x')
            return solve_equation(lhs, rhs, var, env)
        return str(evaluate(Parser(tokenize(left)).parse(), env))
    if '=' in line:
        left, right = line.split('=', 1)
        left, right = left.strip(), right.strip()
        m = FUNC_DEF.match(left)
        if m:
            name, param = m.groups()
            env['funcs'][name] = (param, Parser(tokenize(right)).parse())
            return to_str(fold(env['funcs'][name][1], env))
        if NAME.match(left):
            val = evaluate(Parser(tokenize(right)).parse(), env)
            env['vars'][left] = val
            return str(val)
        raise ValueError('invalid assignment target')
    return str(evaluate(Parser(tokenize(line)).parse(), env))


def main():
    env = {'vars': {}, 'funcs': {}}
    while True:
        try:
            line = input('> ')
        except (EOFError, KeyboardInterrupt):
            break
        try:
            out = run_line(line, env)
            if out is not None:
                print(out)
        except SystemExit:
            break
        except (ValueError, ZeroDivisionError) as e:
            print(f'  error: {e}')


if __name__ == '__main__':
    main()
