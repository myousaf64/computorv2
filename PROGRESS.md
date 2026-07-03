# computorv2 — progress

**Status: mandatory core DONE & verified.** Runs as an interactive `bc`-like REPL.

## Implemented (all from scratch — own Scalar/Matrix types, no native complex, no libs)
- **Types**: rationals (Fraction components), complex `a+bi`, matrices — unified as
  `Scalar` (complex with rational parts) and `Matrix` of Scalars.
- **Assignment** with type inference; reassignment to a different type; var = var;
  assigning a computation result.
- **Arithmetic**: `+ - * / %`, power `^` (int ≥0), matrix `**` (matmul) vs `*`
  (term-to-term / scalar), parentheses, precedence, unary minus, implicit
  multiplication (`4x`, `2i`, `2(…)`).
- **Functions** of one variable: definition (with constant folding for display) and
  image evaluation `funA(2) = ?`.
- **`expr = ?`** evaluation, and **degree ≤2 equation solving** (`x^2 + 2x + 1 = 0 ?`)
  with real or complex roots.
- REPL with `exit`/`quit`/EOF and graceful error messages.

## Verified
`python3 test_computorv2.py` — rationals, complex, matrices, precedence, matmul,
functions, and equation solving all match the subject examples.

## Known gaps (documented, not yet done)
- **Function-display simplification** only constant-folds; it does not combine like
  terms across a symbolic term, so `funC(x) = 4x + 5 - 2` prints `4 * x + 5 - 2`
  rather than `4 * x + 3`. Numeric evaluation is exact — only the pretty-printed
  form differs. Fix: collect the body as a linear/polynomial form (as the equation
  solver already does) before printing.
- Matrix power via `^`, and `= ?` to echo a stored variable/function's value, are TODO.

**Run:** `python3 computorv2.py` then type expressions (see the subject for syntax).
