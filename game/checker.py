"""Check challenge results with a small, restricted AST interpreter.

Submitted Python is parsed but never passed to eval, exec, compile, or a
subprocess. Only a limited set of expressions and statements is interpreted.
"""

import ast
import copy
import operator

from game.challenge import CHECKS, HINT_STAGES, REFERENCE_CODE

_REFERENCE_TREE = ast.parse(REFERENCE_CODE)
_REFERENCE_FUNCTIONS = {
    node.name: node for node in _REFERENCE_TREE.body
    if isinstance(node, ast.FunctionDef)
}
_REQUIRED_FUNCTIONS = {name for name, _, _ in CHECKS} | {"main"}
_REFERENCE_GLOBALS = {}
for _node in _REFERENCE_TREE.body:
    if isinstance(_node, ast.Assign):
        _value = ast.literal_eval(_node.value)
        for _target in _node.targets:
            if isinstance(_target, ast.Name):
                _REFERENCE_GLOBALS[_target.id] = _value
_REFERENCE_NON_FUNCTIONS = [
    node for node in _REFERENCE_TREE.body
    if not isinstance(node, ast.FunctionDef)
]

_MAX_SOURCE_LENGTH = 12000
_MAX_STEPS = 10000
_MAX_ITERATIONS = 1000
_MAX_CALL_DEPTH = 12


class _Budget:
    def __init__(self):
        self.steps = 0

    def use(self, count=1):
        self.steps += count
        if self.steps > _MAX_STEPS:
            raise ValueError("Prüfung wegen zu vieler Rechenschritte abgebrochen.")


class _ReturnValue(Exception):
    def __init__(self, value):
        self.value = value


class _BreakLoop(Exception):
    pass


class _ContinueLoop(Exception):
    pass


class _SafeLambda:
    def __init__(self, node, closure):
        self.node = node
        self.closure = closure


def _syntax_diagnostic(source, error):
    if not isinstance(error, SyntaxError):
        return f"Python konnte den Code nicht lesen: {error}"

    line_number = error.lineno or 1
    lines = source.splitlines()
    source_line = lines[line_number - 1] if line_number <= len(lines) else ""
    column = max((error.offset or 1) - 1, 0)
    parts = [
        f"SyntaxError in Zeile {line_number}, Spalte {column + 1}: {error.msg}"
    ]
    if source_line:
        parts.extend((source_line, " " * column + "^"))
    return "\n".join(parts)


def _assign(target, value, scope):
    if isinstance(target, ast.Name):
        scope[target.id] = value
        return
    if isinstance(target, (ast.Tuple, ast.List)):
        if not isinstance(value, (tuple, list)) or len(target.elts) != len(value):
            raise ValueError("Werte können nicht auf diese Variablen verteilt werden.")
        for child_target, child_value in zip(target.elts, value):
            _assign(child_target, child_value, scope)
        return
    raise ValueError("Diese Form der Variablenzuweisung wird nicht unterstützt.")


def _iter_values(value):
    if not isinstance(value, (list, tuple, str, range)):
        raise ValueError("Diese Art von Schleifeingabe wird nicht unterstützt.")
    if len(value) > _MAX_ITERATIONS:
        raise ValueError("Die Schleife enthält zu viele Schritte.")
    return value


def _eval_comprehension(generators, index, scope, functions, globals_, budget, depth, output, element):
    budget.use()
    if index == len(generators):
        output.append(_eval_expr(element, scope, functions, globals_, budget, depth))
        if len(output) > _MAX_ITERATIONS:
            raise ValueError("Die Ergebnisliste ist zu lang.")
        return

    generator = generators[index]
    iterable = _iter_values(
        _eval_expr(generator.iter, scope, functions, globals_, budget, depth)
    )
    for value in iterable:
        budget.use()
        nested_scope = dict(scope)
        _assign(generator.target, value, nested_scope)
        if all(
            _eval_expr(condition, nested_scope, functions, globals_, budget, depth)
            for condition in generator.ifs
        ):
            _eval_comprehension(
                generators,
                index + 1,
                nested_scope,
                functions,
                globals_,
                budget,
                depth,
                output,
                element,
            )


def _call_function(function, arguments, functions, globals_, budget, depth):
    if depth >= _MAX_CALL_DEPTH:
        raise ValueError("Zu viele verschachtelte Funktionsaufrufe.")
    if not isinstance(function, ast.FunctionDef):
        raise ValueError("Die aufgerufene Funktion kann nicht geprüft werden.")
    if function.decorator_list or function.args.vararg or function.args.kwarg:
        raise ValueError("Dekoratoren und variable Argumente werden nicht unterstützt.")
    if function.args.kwonlyargs or function.args.defaults:
        raise ValueError("Die Funktion verwendet nicht unterstützte Standardargumente.")
    parameters = function.args.posonlyargs + function.args.args
    if len(parameters) != len(arguments):
        raise ValueError("Die Funktion wurde mit einer falschen Argumentzahl aufgerufen.")

    scope = {
        parameter.arg: value
        for parameter, value in zip(parameters, arguments)
    }
    try:
        _exec_block(function.body, scope, functions, globals_, budget, depth)
    except _ReturnValue as returned:
        return returned.value
    return None


def _call_value(function, arguments, functions, globals_, budget, depth, keywords=None):
    keywords = keywords or {}
    if isinstance(function, _SafeLambda):
        parameters = function.node.args.args
        if len(parameters) != len(arguments) or keywords:
            raise ValueError("Die Sortierfunktion hat unpassende Argumente.")
        scope = dict(function.closure)
        scope.update({
            parameter.arg: value
            for parameter, value in zip(parameters, arguments)
        })
        return _eval_expr(
            function.node.body, scope, functions, globals_, budget, depth
        )
    if not isinstance(function, ast.FunctionDef):
        raise ValueError("Nur vorgegebene Funktionen dürfen aufgerufen werden.")
    if keywords:
        raise ValueError("Benannte Argumente für diese Funktion werden nicht unterstützt.")
    return _call_function(function, arguments, functions, globals_, budget, depth + 1)


def _safe_builtin(name, arguments, keywords, functions, globals_, budget, depth):
    if name == "len" and len(arguments) == 1 and not keywords:
        return len(arguments[0])
    if name == "sorted" and len(arguments) == 1 and set(keywords) <= {"key", "reverse"}:
        values = list(_iter_values(arguments[0]))
        key = keywords.get("key")
        reverse = keywords.get("reverse", False)
        if key is not None:
            if not isinstance(key, _SafeLambda):
                raise ValueError("Der Sortierschlüssel muss eine einfache Funktion sein.")
            values = sorted(
                values,
                key=lambda value: _eval_expr(
                    key.node.body,
                    {**key.closure, key.node.args.args[0].arg: value},
                    functions,
                    globals_,
                    budget,
                    depth,
                ),
                reverse=bool(reverse),
            )
        else:
            values = sorted(values, reverse=bool(reverse))
        return values
    if name == "list" and len(arguments) <= 1 and not keywords:
        return list(arguments[0]) if arguments else []
    if name == "tuple" and len(arguments) <= 1 and not keywords:
        return tuple(arguments[0]) if arguments else ()
    if name == "sum" and len(arguments) in (1, 2) and not keywords:
        return sum(_iter_values(arguments[0]), arguments[1] if len(arguments) == 2 else 0)
    if name == "range" and 1 <= len(arguments) <= 3 and not keywords:
        values = range(*arguments)
        if len(values) > _MAX_ITERATIONS:
            raise ValueError("Der Zahlenbereich ist zu groß.")
        return values
    if name == "enumerate" and 1 <= len(arguments) <= 2 and not keywords:
        values = _iter_values(arguments[0])
        start = arguments[1] if len(arguments) == 2 else 0
        return list(enumerate(values, start))
    if name == "zip" and arguments and not keywords:
        values = [_iter_values(argument) for argument in arguments]
        return list(zip(*values))
    if name in {"min", "max"} and len(arguments) == 1 and not keywords:
        return (min if name == "min" else max)(_iter_values(arguments[0]))
    if name == "abs" and len(arguments) == 1 and not keywords:
        return abs(arguments[0])
    raise ValueError(f"Der Aufruf von {name} wird nicht unterstützt.")


def _eval_expr(node, scope, functions, globals_, budget, depth):
    budget.use()

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (str, int, float, bool, type(None))):
            if isinstance(node.value, int) and node.value.bit_length() > 4096:
                raise ValueError("Die Zahl ist zu groß für die Prüfung.")
            if isinstance(node.value, str) and len(node.value) > _MAX_SOURCE_LENGTH:
                raise ValueError("Der Text ist zu lang für die Prüfung.")
            return node.value
        raise ValueError("Dieser konstante Wert wird nicht unterstützt.")

    if isinstance(node, ast.Name):
        if node.id in scope:
            return scope[node.id]
        if node.id in globals_:
            return globals_[node.id]
        if node.id in functions:
            return functions[node.id]
        if node.id == "True":
            return True
        if node.id == "False":
            return False
        if node.id == "None":
            return None
        raise NameError(f"Der Name {node.id!r} ist nicht definiert.")

    if isinstance(node, ast.List):
        return [
            _eval_expr(item, scope, functions, globals_, budget, depth)
            for item in node.elts
        ]
    if isinstance(node, ast.Tuple):
        return tuple(
            _eval_expr(item, scope, functions, globals_, budget, depth)
            for item in node.elts
        )
    if isinstance(node, ast.Set):
        return {
            _eval_expr(item, scope, functions, globals_, budget, depth)
            for item in node.elts
        }
    if isinstance(node, ast.Dict):
        return {
            _eval_expr(key, scope, functions, globals_, budget, depth):
            _eval_expr(value, scope, functions, globals_, budget, depth)
            for key, value in zip(node.keys, node.values)
        }
    if isinstance(node, ast.Subscript):
        value = _eval_expr(node.value, scope, functions, globals_, budget, depth)
        if isinstance(node.slice, ast.Slice):
            lower = _eval_expr(node.slice.lower, scope, functions, globals_, budget, depth) if node.slice.lower else None
            upper = _eval_expr(node.slice.upper, scope, functions, globals_, budget, depth) if node.slice.upper else None
            step = _eval_expr(node.slice.step, scope, functions, globals_, budget, depth) if node.slice.step else None
            return value[slice(lower, upper, step)]
        index = _eval_expr(node.slice, scope, functions, globals_, budget, depth)
        return value[index]
    if isinstance(node, ast.BinOp):
        left = _eval_expr(node.left, scope, functions, globals_, budget, depth)
        right = _eval_expr(node.right, scope, functions, globals_, budget, depth)
        operations = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod,
        }
        operation = operations.get(type(node.op))
        if operation is None:
            raise ValueError("Dieser Rechenoperator wird nicht unterstützt.")
        if isinstance(node.op, ast.Mult):
            if isinstance(left, (str, list, tuple)) and isinstance(right, int):
                if len(left) * abs(right) > _MAX_ITERATIONS:
                    raise ValueError("Das Ergebnis ist zu groß.")
            if isinstance(right, (str, list, tuple)) and isinstance(left, int):
                if len(right) * abs(left) > _MAX_ITERATIONS:
                    raise ValueError("Das Ergebnis ist zu groß.")
            if isinstance(left, int) and isinstance(right, int):
                if left.bit_length() + right.bit_length() > 4096:
                    raise ValueError("Das Ergebnis ist zu groß.")
        result = operation(left, right)
        if isinstance(result, (str, list, tuple)) and len(result) > _MAX_ITERATIONS:
            raise ValueError("Das Ergebnis ist zu groß.")
        return result
    if isinstance(node, ast.UnaryOp):
        value = _eval_expr(node.operand, scope, functions, globals_, budget, depth)
        if isinstance(node.op, ast.Not):
            return not value
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
        raise ValueError("Dieser unäre Operator wird nicht unterstützt.")
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            result = True
            for value in node.values:
                result = _eval_expr(value, scope, functions, globals_, budget, depth)
                if not result:
                    return result
            return result
        if isinstance(node.op, ast.Or):
            result = False
            for value in node.values:
                result = _eval_expr(value, scope, functions, globals_, budget, depth)
                if result:
                    return result
            return result
        raise ValueError("Dieser boolesche Operator wird nicht unterstützt.")
    if isinstance(node, ast.Compare):
        left = _eval_expr(node.left, scope, functions, globals_, budget, depth)
        comparisons = {
            ast.Eq: operator.eq,
            ast.NotEq: operator.ne,
            ast.Lt: operator.lt,
            ast.LtE: operator.le,
            ast.Gt: operator.gt,
            ast.GtE: operator.ge,
            ast.In: lambda a, b: a in b,
            ast.NotIn: lambda a, b: a not in b,
        }
        for operation_node, comparator in zip(node.ops, node.comparators):
            right = _eval_expr(comparator, scope, functions, globals_, budget, depth)
            operation = comparisons.get(type(operation_node))
            if operation is None:
                raise ValueError("Dieser Vergleich wird nicht unterstützt.")
            if not operation(left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.IfExp):
        condition = _eval_expr(node.test, scope, functions, globals_, budget, depth)
        selected = node.body if condition else node.orelse
        return _eval_expr(selected, scope, functions, globals_, budget, depth)
    if isinstance(node, ast.ListComp):
        output = []
        _eval_comprehension(
            node.generators, 0, dict(scope), functions, globals_, budget,
            depth, output, node.elt,
        )
        return output
    if isinstance(node, ast.Lambda):
        if node.args.vararg or node.args.kwarg or node.args.kwonlyargs or node.args.defaults:
            raise ValueError("Diese Lambda-Argumente werden nicht unterstützt.")
        return _SafeLambda(node, dict(scope))
    if isinstance(node, ast.Call):
        arguments = [
            _eval_expr(argument, scope, functions, globals_, budget, depth)
            for argument in node.args
        ]
        keywords = {
            keyword.arg: _eval_expr(
                keyword.value, scope, functions, globals_, budget, depth
            )
            for keyword in node.keywords
            if keyword.arg is not None
        }
        if len(keywords) != len(node.keywords):
            raise ValueError("Entpackte benannte Argumente werden nicht unterstützt.")
        if isinstance(node.func, ast.Name):
            if node.func.id in {
                "len", "sorted", "list", "tuple", "sum", "range",
                "enumerate", "zip", "min", "max", "abs",
            }:
                return _safe_builtin(
                    node.func.id, arguments, keywords,
                    functions, globals_, budget, depth,
                )
            if node.func.id in functions:
                if keywords:
                    raise ValueError("Benannte Funktionsargumente werden nicht unterstützt.")
                return _call_function(
                    functions[node.func.id], arguments, functions, globals_,
                    budget, depth + 1,
                )
            raise ValueError(f"Der Aufruf von {node.func.id} wird nicht unterstützt.")
        callable_value = _eval_expr(node.func, scope, functions, globals_, budget, depth)
        return _call_value(
            callable_value, arguments, functions, globals_, budget, depth, keywords
        )
    if isinstance(node, ast.JoinedStr):
        pieces = []
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                pieces.append(value.value)
            elif isinstance(value, ast.FormattedValue):
                formatted = _eval_expr(value.value, scope, functions, globals_, budget, depth)
                if value.conversion == ord("r"):
                    formatted = repr(formatted)
                elif value.conversion == ord("a"):
                    formatted = ascii(formatted)
                else:
                    formatted = str(formatted)
                if value.format_spec:
                    spec = _eval_expr(
                        value.format_spec, scope, functions, globals_, budget, depth
                    )
                    formatted = format(
                        _eval_expr(value.value, scope, functions, globals_, budget, depth),
                        spec,
                    )
                pieces.append(formatted)
            else:
                raise ValueError("Dieser formatierte Text wird nicht unterstützt.")
        return "".join(pieces)
    raise ValueError(f"Der Ausdruck {type(node).__name__} wird nicht unterstützt.")


def _exec_block(statements, scope, functions, globals_, budget, depth):
    for statement in statements:
        budget.use()
        if isinstance(statement, ast.Return):
            value = (
                _eval_expr(statement.value, scope, functions, globals_, budget, depth)
                if statement.value is not None else None
            )
            raise _ReturnValue(value)
        if isinstance(statement, ast.Assign):
            value = _eval_expr(statement.value, scope, functions, globals_, budget, depth)
            for target in statement.targets:
                _assign(target, value, scope)
            continue
        if isinstance(statement, ast.AnnAssign):
            if statement.value is not None:
                _assign(
                    statement.target,
                    _eval_expr(statement.value, scope, functions, globals_, budget, depth),
                    scope,
                )
            continue
        if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name):
            current = scope.get(statement.target.id)
            value = _eval_expr(statement.value, scope, functions, globals_, budget, depth)
            operations = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
            }
            operation = operations.get(type(statement.op))
            if operation is None:
                raise ValueError("Diese Kurzzuweisung wird nicht unterstützt.")
            scope[statement.target.id] = operation(current, value)
            continue
        if isinstance(statement, ast.If):
            condition = _eval_expr(statement.test, scope, functions, globals_, budget, depth)
            _exec_block(
                statement.body if condition else statement.orelse,
                scope, functions, globals_, budget, depth,
            )
            continue
        if isinstance(statement, (ast.For, ast.AsyncFor)):
            if isinstance(statement, ast.AsyncFor):
                raise ValueError("Asynchrone Schleifen werden nicht unterstützt.")
            values = _iter_values(
                _eval_expr(statement.iter, scope, functions, globals_, budget, depth)
            )
            for value in values:
                budget.use()
                _assign(statement.target, value, scope)
                try:
                    _exec_block(statement.body, scope, functions, globals_, budget, depth)
                except _ContinueLoop:
                    continue
                except _BreakLoop:
                    break
            if statement.orelse:
                _exec_block(statement.orelse, scope, functions, globals_, budget, depth)
            continue
        if isinstance(statement, ast.Break):
            raise _BreakLoop()
        if isinstance(statement, ast.Continue):
            raise _ContinueLoop()
        if isinstance(statement, ast.Pass):
            continue
        if isinstance(statement, ast.Expr):
            _eval_expr(statement.value, scope, functions, globals_, budget, depth)
            continue
        raise ValueError(f"Die Anweisung {type(statement).__name__} wird nicht unterstützt.")


def _gift_cases():
    gifts = copy.deepcopy(_REFERENCE_GLOBALS["GESCHENKE"])
    mixed = [
        {"kind": "Zoe", "geschenk": "Ball"},
        {"kind": "Anna", "geschenk": "Buch"},
        {"kind": "Mia", "geschenk": "Schal"},
    ]
    return [[], gifts, mixed]


def _sorted_gifts(gifts):
    return sorted(gifts, key=lambda entry: entry["kind"])


def _gifts_for(gifts, child):
    return [entry for entry in gifts if entry["kind"] == child]


_FUNCTION_TESTS = {
    "sortiere_geschenke": [
        ((case,), _sorted_gifts(copy.deepcopy(case)))
        for case in _gift_cases()
    ],
    "anzahl_geschenke": [
        ((case,), len(case))
        for case in ([], _gift_cases()[1], _gift_cases()[2])
    ],
    "geschenke_fuer": [
        ((copy.deepcopy(_gift_cases()[1]), child),
         _gifts_for(_gift_cases()[1], child))
        for child in ("Mia", "Noah", "Niemand")
    ],
    "rentier_liste": [
        ((), list(_REFERENCE_GLOBALS["RENNTIERE"])),
    ],
    "flugroute": [
        (([],), ["Nordpol"]),
        ((["Berlin", "Wien"],), ["Nordpol", "Berlin", "Wien"]),
    ],
    "nachricht": [
        (("Kinder",), "Frohe Weihnachten, Kinder!"),
        (("Mia",), "Frohe Weihnachten, Mia!"),
    ],
}


def _function_passes(function, cases, functions):
    try:
        for arguments, expected in cases:
            actual = _call_function(
                function,
                list(copy.deepcopy(arguments)),
                functions,
                copy.deepcopy(_REFERENCE_GLOBALS),
                _Budget(),
                0,
            )
            if actual != expected:
                return False
        return True
    except (ArithmeticError, IndexError, KeyError, NameError, TypeError, ValueError):
        return False


def _hint_stages_for_checks(checks):
    failed_checks = [
        check for check in checks if not check["passed"]
    ]
    stage_count = max(
        (len(HINT_STAGES[check["name"]]) for check in failed_checks),
        default=0,
    )
    return [
        [
            f'{check["title"]}: {HINT_STAGES[check["name"]][stage]}'
            for check in failed_checks
            if stage < len(HINT_STAGES[check["name"]])
        ]
        for stage in range(stage_count)
    ]


def check_code(source):
    if len(source) > _MAX_SOURCE_LENGTH:
        message = "Der Code ist zu lang (maximal 12.000 Zeichen)."
        return {
            "syntax_ok": False,
            "repairs": 0,
            "total": len(CHECKS),
            "checks": [],
            "error": message,
            "diagnostics": [message],
            "syntax_error": None,
            "tips": [],
            "hint_stages": [],
            "integrity_error": False,
        }

    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as error:
        message = _syntax_diagnostic(source, error)
        return {
            "syntax_ok": False,
            "repairs": 0,
            "total": len(CHECKS),
            "checks": [],
            "error": message,
            "diagnostics": [message],
            "syntax_error": message,
            "tips": [
                "Prüfe diese Zeile und die Zeile davor. In einer Bedingung wird "
                "verglichen (==); ein einzelnes = weist einen Wert zu. Kontrolliere "
                "auch Klammern, Anführungszeichen und Doppelpunkte."
            ],
            "hint_stages": [
                ["Prüfe die markierte Zeile und die Zeile davor."],
                ["In einer Bedingung wird mit == verglichen; ein einzelnes = weist zu."],
                ["Ersetze das einzelne = in der Filterbedingung durch ==."],
            ],
            "integrity_error": False,
        }

    functions = {}
    duplicate_functions = set()
    non_functions = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            if node.name in functions:
                duplicate_functions.add(node.name)
            functions[node.name] = node
        else:
            non_functions.append(node)

    scaffold_matches = (
        not duplicate_functions
        and _REQUIRED_FUNCTIONS.issubset(functions)
        and len(non_functions) == len(_REFERENCE_NON_FUNCTIONS)
        and all(
            ast.dump(actual, include_attributes=False)
            == ast.dump(expected, include_attributes=False)
            for actual, expected in zip(non_functions, _REFERENCE_NON_FUNCTIONS)
        )
    )
    checks = []
    for name, title, hint in CHECKS:
        passed = (
            scaffold_matches
            and _function_passes(
                functions[name], _FUNCTION_TESTS[name], functions
            )
        )
        checks.append({
            "name": name,
            "title": title,
            "passed": passed,
            "message": "Prüfung bestanden." if passed else hint,
        })

    repairs = sum(check["passed"] for check in checks)
    scaffold_error = None if scaffold_matches else (
        "Der Programmrahmen wurde verändert. Stelle die vorgegebenen Daten, "
        "Funktionsnamen und den Hauptteil des Programms wieder her."
    )
    tips = [
        f'{check["title"]}: {check["message"]}'
        for check in checks
        if not check["passed"]
    ]
    if scaffold_error:
        tips.insert(0, scaffold_error)
    hint_stages = _hint_stages_for_checks(checks)
    if scaffold_error:
        hint_stages = [
            [scaffold_error] + stage
            for stage in hint_stages
        ]
    return {
        "syntax_ok": True,
        "repairs": repairs,
        "total": len(CHECKS),
        "checks": checks,
        "error": scaffold_error,
        "diagnostics": [],
        "syntax_error": None,
        "tips": tips,
        "hint_stages": hint_stages,
        "integrity_error": not scaffold_matches,
    }
