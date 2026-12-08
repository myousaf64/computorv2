"""Self-check for computorv2 against subject examples. Run: python3 test_computorv2.py"""
from computorv2 import run_line, Scalar


def session(lines):
    """Run a sequence of inputs, return the list of outputs and the env."""
    env = {'vars': {}, 'funcs': {}}
    out = []
    for line in lines:
        out.append(run_line(line, env))
    return out, env


def one(line):
    return run_line(line, {'vars': {}, 'funcs': {}})


def fails(lines, msg):
    """The last line of the session must raise ValueError containing msg."""
    env = {'vars': {}, 'funcs': {}}
    for line in lines[:-1]:
        run_line(line, env)
    try:
        run_line(lines[-1], env)
    except ValueError as e:
        assert msg in str(e), (lines, str(e))
        return
    raise AssertionError(f'no error for {lines}')


def check(lines, expected):
    outs, _ = session(lines)
    assert outs == expected, (lines, outs)


def main():
    # ---- subject p7: rationals, complex, matrices, functions
    check(['varA = 2', 'varB = 4.242', 'varC = -4.3'], ['2', '4.242', '-4.3'])
    check(['varA = 2*i + 3', 'varB = -4i - 4'], ['3 + 2i', '-4 - 4i'])
    check(['varA = [[2,3];[4,3]]', 'varB = [[3,4]]'], ['[ 2 , 3 ]\n[ 4 , 3 ]', '[ 3 , 4 ]'])
    check(['funA(x) = 2*x^5 + 4x^2 - 5*x + 4', 'funC(z) = -2 * z - 5'],
          ['2 * x ^ 5 + 4 * x ^ 2 - 5 * x + 4', '-2 * z - 5'])
    # ---- subject p8: reassignment with type change, chained computation
    check(['x = 2', 'y = x', 'y = 7', 'y = 2 * i - 4'], ['2', '2', '7', '-4 + 2i'])
    check(['varA = 2 + 4 *2 - 5 %4 + 2 * (4 + 5)', 'varB = 2 * varA - 5 %4',
           'funA(x) = varA + varB * 4 - 1 / 2 + x', 'varC = 2 * varA - varB',
           'varD = funA(varC)'],
          ['27', '53', '238.5 + x', '1', '239.5'])
    # ---- subject p9: computation, image computation, equation
    check(['a = 2 * 4 + 4', 'a + 2 = ?'], ['12', '14'])
    check(['funA(x) = 2 * 4 + x', 'funB(x) = 4 -5 + (x + 2)^2 - 4',
           'funC(x) = 4x + 5 - 2', 'funA(2) + funB(4) = ?', 'funC(3) = ?'],
          ['8 + x', '-1 + x ^ 2 + 4 * x', '4 * x + 3', '41', '15'])
    check(['funA(x) = x^2 + 2x + 1', 'y = 0', 'funA(x) = y ?'],
          ['x ^ 2 + 2 * x + 1', '0', 'x ^ 2 + 2 * x + 1 = 0\nOne solution in R:\n-1'])
    # ---- subject p10: syntax, xx is a variable, matrices
    check(['varA = 2', 'varB= 2 * (4 + varA + 3)', 'varC =2 * varB',
           'varD    =     2 *(2 + 4 *varC -4 /3)'], ['2', '18', '36', '289.333333333'])
    check(['xx = 3', '2*xx = ?'], ['3', '6'])
    assert one('matA = [[1,2];[3,2];[3,4]]') == '[ 1 , 2 ]\n[ 3 , 2 ]\n[ 3 , 4 ]'
    # ---- subject p11: functions
    check(['funA(b) = 2*b+b', 'funB(a)   =2 * a', 'funD(x)    =    2 *x'],
          ['3 * b', '2 * a', '2 * x'])
    # simplification by exact polynomial division (subject p10)
    assert one('f(x) = (x^2 + 3x + 2) / (x + 1)') == 'x + 2'

    # ---- audit gaps
    check(['varA = 2', 'vara = ?'], ['2', '2'])                      # 1 case insensitive
    fails(['i = 2'], 'imaginary')                                    # 2 no var i
    fails(['f(i) = i'], 'imaginary')
    check(['x = 5', 'f(x) = x + 1', 'f(2) = ?'], ['5', 'x + 1', '3'])  # 6 param shadowing
    assert one('x^2 + i = 0 ?').startswith('x ^ 2 + i = 0\nTwo solutions in C:')  # 7
    assert one('i*x + 1 = 0 ?') == 'i * x + 1 = 0\nOne solution in C:\ni'
    m = ['m = [[1,2];[3,4]]']
    check(m + ['m ^ 2 = ?', 'm ^ 0 = ?', 'm / 2 = ?'],               # 8 matrix ops
          ['[ 1 , 2 ]\n[ 3 , 4 ]','[ 7 , 10 ]\n[ 15 , 22 ]',
           '[ 1 , 0 ]\n[ 0 , 1 ]', '[ 0.5 , 1 ]\n[ 1.5 , 2 ]'])
    fails(m + ['2 / m = ?'], 'divide by a matrix')
    fails(m + ['m % 2 = ?'], 'modulo')
    fails(m + ['m - 1 = ?'], 'matrix and a scalar')                  # 9
    fails(['[[1,2];[3]] = ?'], 'same length')                         # 10
    fails(['fun(x) = fun(x)'], 'recursive')                          # 11
    fails(['f(x) = g(x)', 'g(x) = f(x)'], 'recursive')
    fails(['2^1000000 = ?'], 'too large')                            # 12
    assert one('2^100 = ?') == str(2 ** 100)
    check(['f(x) = 2x', 'f = ?', 'f(x) = ?'], ['2 * x', '2 * x', '2 * x'])  # 13
    check(['a = 2', 'a(x) = x', 'a = ?'], ['2', 'x', 'x'])           # 14 name clash
    assert one('-2^2 = ?') == '-4'                                   # 15
    fails(['3 3 = ?'], 'unexpected token')                           # 16

    # ---- precedence and powers kept from before
    assert one('2 + 4 *2 - 5 %4 + 2 * (4 + 5) = ?') == '27'
    assert one('2i ^ 2 = ?') == '-2'
    assert one('(2i) ^ 2 = ?') == '-4'
    assert one('[[1,0];[0,1]] ** [[2,1];[4,2]] = ?') == '[ 2 , 1 ]\n[ 4 , 2 ]'

    # ---- equations
    assert one('x^2 + 1 = 0 ?') == 'x ^ 2 + 1 = 0\nTwo solutions in C:\n-i\ni'
    assert one('2 * x + 4 = 0 ?') == '2 * x + 4 = 0\nOne solution in R:\n-2'
    assert one('x^2 - 4 = 0 ?') == 'x ^ 2 - 4 = 0\nTwo solutions in R:\n-2\n2'
    assert one('x^3 = 0 ?').endswith("I can't solve.")
    assert one('x + 1 = x + 1 ?').endswith('Each value is a solution.')
    assert one('x = x + 1 ?').endswith('No solution.')
    fails(['x + y = 0 ?'], 'too many unknowns')

    assert session(['a = 1'])[1]['vars']['a'] == Scalar(1)
    print('OK: computorv2 checks pass')


if __name__ == '__main__':
    main()
