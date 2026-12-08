#!/usr/bin/env python3
"""computor v2 — a small bc-like interpreter.

Types (all implemented here; no native complex, no matrix library):
  * Scalar  — a complex number a+bi with rational (Fraction) components; a real
              is just b==0.
  * Matrix  — rows of Scalars.
Features: variable assignment with type inference, one-variable functions with
polynomial simplification, arithmetic (+ - * / % ^, matrix ** ), parentheses &
precedence, `expr = ?` evaluation, and degree<=2 equation solving.
Names are case insensitive: every input line is lowercased.
"""
import sys
import re
from math import isqrt, sqrt
from fractions import Fraction

MAX_POW = 10000     # largest exponent accepted by ^


# ------------------------------------------------------------------ values
def _fmt(q):
    """Format a Fraction as an integer or a trimmed decimal (9 places max)."""
    if q.denominator == 1:
        return str(q.numerator)
    return f'{float(q):.9f}'.rstrip('0').rstrip('.')


def _int_exp(n):
    """Check that n is a Scalar holding an integer in [0, MAX_POW]; return it."""
    if not (isinstance(n, Scalar) and n.is_real() and n.re.denominator == 1 and n.re >= 0):
        raise ValueError('power must be a non-negative integer')
    if n.re > MAX_POW:
        raise ValueError(f'exponent too large (max {MAX_POW})')
    return int(n.re)


def _pow(base, k, one, mul):
    """Square-and-multiply: base^k with the given identity and product."""
    result = one
    while k:
        if k & 1:
            result = mul(result, base)
        k >>= 1
        if k:
            base = mul(base, base)
    return result


def _sqrt_q(q):
    """Square root of a Fraction >= 0: exact when q is a perfect square."""
    n, d = q.numerator, q.denominator
    rn, rd = isqrt(n), isqrt(d)
    if rn * rn == n and rd * rd == d:
        return Fraction(rn, rd)
    return Fraction(sqrt(float(q)))


class Scalar:
    def __init__(self, re=0, im=0):
        self.re = Fraction(re)
        self.im = Fraction(im)

    def is_real(self):
        return self.im == 0

    def is_zero(self):
        return self.re == 0 and self.im == 0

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
        return _pow(s, _int_exp(n), Scalar(1), lambda a, b: a * b)

    def sqrt(s):
        """Principal square root, by the half-angle formula."""
        if s.is_real():
            return Scalar(_sqrt_q(s.re)) if s.re >= 0 else Scalar(0, _sqrt_q(-s.re))
        m = _sqrt_q(s.re * s.re + s.im * s.im)
        im = _sqrt_q((m - s.re) / 2)
        return Scalar(_sqrt_q((m + s.re) / 2), im if s.im > 0 else -im)

    def __eq__(s, o):
        return isinstance(o, Scalar) and s.re == o.re and s.im == o.im

    def __str__(s):
        if s.im == 0:
            return _fmt(s.re)
        im = 'i' if abs(s.im) == 1 else f'{_fmt(abs(s.im))}i'
        if s.re == 0:
            return im if s.im > 0 else f'-{im}'
        sign = '+' if s.im > 0 else '-'
        return f'{_fmt(s.re)} {sign} {im}'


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

    def power(s, n):
        m, p = s.shape()
        if m != p:
            raise ValueError('only a square matrix can be raised to a power')
        ident = Matrix([[Scalar(1 if i == j else 0) for j in range(m)] for i in range(m)])
        return _pow(s, _int_exp(n), ident, lambda a, b: a.matmul(b))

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
# Grammar:  expr  := term (('+'|'-') term)*
#           term  := unary (('*'|'/'|'%'|'**') unary | implicit power)*
#           unary := '-' unary | '+' unary | power
#           power := atom ['^' unary]          (right associative, -2^2 = -4)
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
        node = self.unary()
        while True:
            t = self.peek()
            if t[1] in ('*', '/', '%', '**'):
                op = self.eat()[1]
                node = Bin(op, node, self.unary())
            elif t[0] == 'id' or t[1] == '(':   # implicit multiplication: 4x, 2i, 2(..)
                node = Bin('*', node, self.power())
            else:
                break
        return node

    def unary(self):
        if self.peek()[1] == '-':
            self.eat()
            return Unary(self.unary())
        if self.peek()[1] == '+':
            self.eat()
            return self.unary()
        return self.power()

    def power(self):
        node = self.atom()
        if self.peek()[1] == '^':
            self.eat()
            node = Bin('^', node, self.unary())
        return node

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


def parse(text):
    return Parser(tokenize(text)).parse()


# ------------------------------------------------------------------ evaluation
def _neg(v):
    if isinstance(v, Matrix):
        return v * Scalar(-1)
    return -v


def apply_op(op, l, r):
    lm, rm = isinstance(l, Matrix), isinstance(r, Matrix)
    if op in ('+', '-') and lm != rm:
        raise ValueError('cannot add or subtract a matrix and a scalar')
    if op == '+':
        return l + r
    if op == '-':
        return l - r
    if op == '*':
        return scalar_mul(l, r)
    if op == '**':
        if not (lm and rm):
            raise ValueError('** is matrix multiplication (both operands must be matrices)')
        return l.matmul(r)
    if op == '/':
        if rm:
            raise ValueError('cannot divide by a matrix')
        return l * (Scalar(1) / r) if lm else l / r
    if op == '%':
        if lm or rm:
            raise ValueError('modulo is not defined on matrices')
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
        rows = [[evaluate(e, env, bound) for e in row] for row in node.rows]
        if any(len(row) != len(rows[0]) for row in rows):
            raise ValueError('every matrix row must have the same length')
        if any(not isinstance(x, Scalar) for row in rows for x in row):
            raise ValueError('a matrix element must be a number')
        return Matrix(rows)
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


# ------------- AST helpers: walk, substitute, inline -------------------------
def _children(node):
    if isinstance(node, Unary):
        return [node.e]
    if isinstance(node, Bin):
        return [node.l, node.r]
    if isinstance(node, Call):
        return [node.arg]
    if isinstance(node, MatrixLit):
        return [e for row in node.rows for e in row]
    return []


def _walk(node):
    yield node
    for c in _children(node):
        yield from _walk(c)


def _calls_reach(target, node, env, seen=None):
    """True if node calls `target`, directly or through other functions."""
    seen = set() if seen is None else seen
    for n in _walk(node):
        if isinstance(n, Call):
            if n.name == target:
                return True
            if n.name in env['funcs'] and n.name not in seen:
                seen.add(n.name)
                if _calls_reach(target, env['funcs'][n.name][1], env, seen):
                    return True
    return False


def substitute(node, name, repl):
    """Replace every Var `name` in node with the AST `repl`."""
    if isinstance(node, Var):
        return repl if node.name == name else node
    if isinstance(node, Unary):
        return Unary(substitute(node.e, name, repl))
    if isinstance(node, Bin):
        return Bin(node.op, substitute(node.l, name, repl), substitute(node.r, name, repl))
    if isinstance(node, Call):
        return Call(node.name, substitute(node.arg, name, repl))
    if isinstance(node, MatrixLit):
        return MatrixLit([[substitute(e, name, repl) for e in row] for row in node.rows])
    return node


def inline(node, env):
    """Replace every user function call with its body, param bound to the arg."""
    if isinstance(node, Call):
        if node.name not in env['funcs']:
            raise ValueError(f"unknown function '{node.name}'")
        param, body = env['funcs'][node.name]
        return inline(substitute(body, param, inline(node.arg, env)), env)
    if isinstance(node, Unary):
        return Unary(inline(node.e, env))
    if isinstance(node, Bin):
        return Bin(node.op, inline(node.l, env), inline(node.r, env))
    if isinstance(node, MatrixLit):
        return MatrixLit([[inline(e, env) for e in row] for row in node.rows])
    return node


# ------------- constant folding + printing (fallback display) ----------------
def fold(node, env, skip=()):
    """Fold constants. Names in `skip` (a function parameter) stay symbolic."""
    if isinstance(node, Num):
        return node
    if isinstance(node, Var):
        if node.name in skip or node.name not in env['vars']:
            return node
        return Num(env['vars'][node.name])
    if isinstance(node, MatrixLit):
        return MatrixLit([[fold(e, env, skip) for e in row] for row in node.rows])
    if isinstance(node, Unary):
        e = fold(node.e, env, skip)
        return Num(_neg(e.v)) if isinstance(e, Num) else Unary(e)
    if isinstance(node, Call):
        return Call(node.name, fold(node.arg, env, skip))
    if isinstance(node, Bin):
        l, r = fold(node.l, env, skip), fold(node.r, env, skip)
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


# ------------------------------------------------------------------ polynomials
# A polynomial is a dict {degree: Scalar}. Dict order = first appearance in the
# source, so `2 * 4 + x` prints as `8 + x` and `4x + 5 - 2` as `4 * x + 3`.
def _nonzero(p):
    return {d: c for d, c in p.items() if not c.is_zero()}


def _poly_mul(a, b):
    out = {}
    for d1, c1 in a.items():
        for d2, c2 in b.items():
            out[d1 + d2] = out.get(d1 + d2, Scalar(0)) + c1 * c2
    return out


def _poly_div(a, b):
    """Exact long division a / b. Raise if b is zero or the remainder is not 0."""
    a, b = _nonzero(a), _nonzero(b)
    if not b:
        raise ValueError('division by zero')
    db = max(b)
    q = {}
    while a and max(a) >= db:
        da = max(a)
        coef = a[da] / b[db]
        q[da - db] = q.get(da - db, Scalar(0)) + coef
        for d, c in b.items():
            a[d + da - db] = a.get(d + da - db, Scalar(0)) - coef * c
        a = _nonzero(a)
    if a:
        raise ValueError('cannot divide by the unknown')
    return q


def _collect_poly(node, env, var):
    """Reduce an inlined expression in `var` to {degree: Scalar}."""
    if isinstance(node, Num):
        if not isinstance(node.v, Scalar):
            raise ValueError('matrices are not allowed in a polynomial')
        return {0: node.v}
    if isinstance(node, Var):
        if node.name == var:
            return {1: Scalar(1)}
        v = evaluate(node, env)
        if not isinstance(v, Scalar):
            raise ValueError('matrices are not allowed in a polynomial')
        return {0: v}
    if isinstance(node, Unary):
        return {d: -c for d, c in _collect_poly(node.e, env, var).items()}
    if isinstance(node, Bin):
        a = _collect_poly(node.l, env, var)
        b = _collect_poly(node.r, env, var)
        if node.op in ('+', '-'):
            out = dict(a)
            for d, c in b.items():
                c = -c if node.op == '-' else c
                out[d] = out.get(d, Scalar(0)) + c
            return out
        if node.op == '*':
            return _poly_mul(a, b)
        if node.op == '/':
            return _poly_div(a, b)
        if node.op == '%':
            a, b = _nonzero(a), _nonzero(b)
            if any(d != 0 for d in a) or any(d != 0 for d in b):
                raise ValueError('modulo of the unknown is not supported')
            return {0: a.get(0, Scalar(0)) % b.get(0, Scalar(0))}
        if node.op == '^':
            b = _nonzero(b)
            if any(d != 0 for d in b):
                raise ValueError('variable exponents are not supported')
            return _pow(a, _int_exp(b.get(0, Scalar(0))), {0: Scalar(1)}, _poly_mul)
    raise ValueError('unsupported term in a polynomial')


def _coef_str(c):
    return f'({c})' if not c.is_real() and c.re != 0 else str(c)


def poly_str(poly, var):
    """Print a polynomial in dict order, without zero terms or `1 *`."""
    parts = []
    for d, c in _nonzero(poly).items():
        if d == 0:
            term = _coef_str(c)
        else:
            mono = var if d == 1 else f'{var} ^ {d}'
            if c == Scalar(1):
                term = mono
            elif c == Scalar(-1):
                term = f'-{mono}'
            else:
                term = f'{_coef_str(c)} * {mono}'
        if parts and term.startswith('-'):
            parts.append(f'- {term[1:]}')
        elif parts:
            parts.append(f'+ {term}')
        else:
            parts.append(term)
    return ' '.join(parts) if parts else '0'


def func_display(name, env):
    """Simplified body of a stored function, in the current context."""
    param, body = env['funcs'][name]
    try:
        return poly_str(_collect_poly(inline(body, env), env, param), param)
    except (ValueError, ZeroDivisionError):
        return to_str(fold(body, env, {param}))


# ------------------------------------------------------------------ equations
def _free_vars(node, env):
    names = []
    for n in _walk(node):
        if isinstance(n, Var) and n.name not in env['vars'] and n.name not in names:
            names.append(n.name)
    return names


def solve_equation(lhs, rhs, env):
    left, right = inline(parse(lhs), env), inline(parse(rhs), env)
    free = _free_vars(left, env) + [n for n in _free_vars(right, env)
                                    if n not in _free_vars(left, env)]
    if len(free) > 1:
        raise ValueError(f'too many unknowns: {", ".join(free)}')
    var = free[0] if free else 'x'
    poly = _collect_poly(left, env, var)
    for d, c in _collect_poly(right, env, var).items():
        poly[d] = poly.get(d, Scalar(0)) - c
    poly = _nonzero(poly)
    degree = max(poly, default=0)
    out = [f'{poly_str(dict(sorted(poly.items(), reverse=True)), var)} = 0']
    if degree > 2:
        return '\n'.join(out + ["The polynomial degree is strictly greater than 2, I can't solve."])
    a, b, c = (poly.get(d, Scalar(0)) for d in (2, 1, 0))
    if degree == 0:
        return '\n'.join(out + ['Each value is a solution.' if c.is_zero() else 'No solution.'])
    if degree == 1:
        root = -c / b
        field = 'R' if root.is_real() else 'C'
        return '\n'.join(out + [f'One solution in {field}:', str(root)])
    disc = b * b - Scalar(4) * a * c
    two_a = Scalar(2) * a
    if disc.is_zero():
        root = -b / two_a
        field = 'R' if root.is_real() else 'C'
        return '\n'.join(out + [f'One solution in {field}:', str(root)])
    sq = disc.sqrt()
    r1, r2 = (-b - sq) / two_a, (-b + sq) / two_a
    field = 'R' if r1.is_real() and r2.is_real() else 'C'
    return '\n'.join(out + [f'Two solutions in {field}:', str(r1), str(r2)])


# ------------------------------------------------------------------ REPL
FUNC_DEF = re.compile(r'^([a-z]+)\(([a-z]+)\)$')
NAME = re.compile(r'^[a-z]+$')


def _check_name(name):
    if name == 'i':
        raise ValueError("'i' is the imaginary unit and cannot be a name")


def run_line(line, env):
    line = line.strip().lower()
    if not line:
        return None
    if line in ('exit', 'quit'):
        raise SystemExit
    if line.endswith('?'):
        left = line[:-1].rstrip().rstrip('=').rstrip()
        if '=' in left:                                  # equation: L = R ?
            lhs, rhs = left.split('=', 1)
            return solve_equation(lhs, rhs, env)
        m = FUNC_DEF.match(left)
        if m and m.group(1) in env['funcs'] and m.group(2) not in env['vars']:
            return func_display(m.group(1), env)         # f(x) = ?
        if NAME.match(left) and left in env['funcs']:
            return func_display(left, env)               # f = ?
        return str(evaluate(parse(left), env))
    if '=' in line:
        left, right = line.split('=', 1)
        left, right = left.strip(), right.strip()
        m = FUNC_DEF.match(left)
        if m:
            name, param = m.groups()
            _check_name(name)
            _check_name(param)
            body = parse(right)
            if _calls_reach(name, body, env):
                raise ValueError(f"recursive definition of '{name}'")
            env['vars'].pop(name, None)
            env['funcs'][name] = (param, body)
            return func_display(name, env)
        if NAME.match(left):
            _check_name(left)
            val = evaluate(parse(right), env)
            env['funcs'].pop(left, None)
            env['vars'][left] = val
            return str(val)
        raise ValueError('invalid assignment target')
    return str(evaluate(parse(line), env))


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
                print('\n'.join('  ' + s for s in out.split('\n')))
        except SystemExit:
            break
        except Exception as e:          # keep the REPL alive on any bad input
            print(f'  error: {e}')


if __name__ == '__main__':
    main()
