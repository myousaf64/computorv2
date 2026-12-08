# computorv2

An interactive `bc`-style calculator with rationals, complex numbers, matrices,
user-defined functions and degree-2 equation solving. All numeric types are
written from scratch: no native complex, no external library. A 42 Abu Dhabi project.

## Run

```
python3 computorv2.py
```

Then type expressions. `exit`, `quit` or EOF ends the session.

## Test

```
python3 test_computorv2.py
```

## Notes

- Supports `+ - * / %`, integer power `^` (scalars and square matrices, max
  exponent 10000), matrix multiplication `**` against term-to-term `*`,
  parentheses, unary minus and implicit multiplication (`4x`, `2i`, `2(...)`).
- Names are case insensitive. `i` is reserved for the imaginary unit.
- Function display combines like terms and divides polynomials exactly, so
  `funC(x) = 4x + 5 - 2` shows as `4 * x + 3`. Terms print in first-appearance
  order. Non-polynomial bodies fall back to constant folding.
- `name = ?` and `f(x) = ?` echo a stored variable or function.
- Equations of degree <= 2 accept complex coefficients and function calls
  (`funA(x) = y ?`).

## TODO

- [x] Function display collects the body as a polynomial before printing.
- [x] Matrix power via `^`.
- [x] `= ?` echoes a stored variable or function.
