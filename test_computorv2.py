"""Self-check for computorv2 against subject examples. Run: python3 test_computorv2.py"""
from computorv2 import run_line


def session(lines):
    """Run a sequence of inputs, return the list of (non-None) outputs."""
    env = {'vars': {}, 'funcs': {}}
    out = []
    for line in lines:
        r = run_line(line, env)
        out.append(r)
    return out, env


def one(line):
    return run_line(line, {'vars': {}, 'funcs': {}})


def main():
    # rationals
    assert one('varB = 4.242') == '4.242'
    assert one('varC = -4.3') == '-4.3'
    # complex
    assert one('varA = 2*i + 3') == '3 + 2i', one('varA = 2*i + 3')
    assert one('varB = -4i - 4') == '-4 - 4i', one('varB = -4i - 4')
    # matrices
    assert one('varA = [[2,3];[4,3]]') == '[ 2 , 3 ]\n[ 4 , 3 ]'
    # precedence: 2 + 8 - 1 + 18 = 27
    assert one('2 + 4 *2 - 5 %4 + 2 * (4 + 5) = ?') == '27', one('2 + 4 *2 - 5 %4 + 2 * (4 + 5) = ?')
    # matrix ops
    assert one('2 * [[1,2];[3,4]] = ?') == '[ 2 , 4 ]\n[ 6 , 8 ]'
    assert one('[[1,0];[0,1]] ** [[2,1];[4,2]] = ?') == '[ 2 , 1 ]\n[ 4 , 2 ]'
    # power and implicit multiplication
    assert one('3 ^ 3 = ?') == '27'
    assert one('2i ^ 2 = ?') == '-2'          # ^ binds tighter than *: 2*(i^2) = -2
    assert one('(2i) ^ 2 = ?') == '-4'        # (2i)^2 = -4

    # variable reassignment with type change
    outs, _ = session(['x = 2', 'y = x', 'y = 7', 'y = 2 * i - 4'])
    assert outs[-1] == '-4 + 2i', outs

    # functions: definition (constant folding) + image evaluation
    outs, env = session(['funA(x) = 2 * 4 + x', 'funA(2) = ?'])
    assert outs[0] == '8 + x', outs[0]
    assert outs[1] == '10', outs[1]

    # chained variables/functions (spec example): varA=27, varB=2*27-1=53, funA(x)=27+53*4-0.5+x
    outs, env = session([
        'varA = 2 + 4 *2 - 5 %4 + 2 * (4 + 5)',
        'varB = 2 * varA - 5 %4',
        'funA(x) = varA + varB * 4 - 1 / 2 + x',
    ])
    assert env['vars']['varA'] == __import__('computorv2').Scalar(27)
    assert outs[2].endswith('+ x') and outs[2].startswith('238.5'), outs[2]

    # equation solving (degree <= 2)
    assert one('x^2 + 2x + 1 = 0 ?') == '-1', one('x^2 + 2x + 1 = 0 ?')
    assert one('x^2 + 1 = 0 ?') == '0 + 1i, 0 - 1i', one('x^2 + 1 = 0 ?')
    assert one('2 * x + 4 = 0 ?') == '-2', one('2 * x + 4 = 0 ?')

    print('OK: computorv2 checks pass')


if __name__ == '__main__':
    main()
