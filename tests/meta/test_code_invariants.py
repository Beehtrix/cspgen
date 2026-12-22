"""
AST-based structural invariants for the cspgen codebase.

Checks 1-3 and 5 apply to theories/*/spec_models.py (Pydantic validator patterns).
Check 4 and Check 6 apply to all project Python files.
Check 7 applies to theories/*/certifying_verifier.py (standalone verifier boundary).
Check 8 applies to core and test Python files (R12 theory-abbreviation ban).
Check 9 applies to theories/<name>/ and generators/<name>/ (cross-theory API parity).
Check 10 applies to schemas/, catalogs/, docs/theories/, and repo filenames (artifact naming contract).

Enforces:
1. R4 [internal-invariants]: Extracted _check_* helper methods must not carry
   @model_validator or @field_validator decorators.
2. R7 [boundary-validation]: No dead isinstance(..., bool) checks inside
   @model_validator(mode="after"), @field_validator(mode="after"), or their
   extracted helpers (coercion trap). mode="before" validators are excluded - they
   receive raw input where bool checks are live, necessary defensive code.
3. R4/R7 [internal-invariants/boundary-validation]: No bare assert statements in validation logic (compiled out under -O).
4. R1 [control-flow]: No dead 'else' blocks after unconditional return/raise.
5. R4 [internal-invariants]: Extracted _check_*(self) -> None: helpers must exit via
   bare return (implicit None); returning self misrepresents which method owns the
   validated model instance (-> None annotation is the dispatcher/helper discriminator).
6. R7 [boundary-validation]: No re-raising TypeError inside except TypeError handlers.
7. R9 [dependency-direction] / P5 [candidate-contract]: Certifying verifiers must not
   import pydantic or spec_models.
8. R12 [audit-searchability]: No theory-abbreviated function, class, module constant,
   or import-alias identifiers in core/test code.
9. R9 [dependency-direction] / API parity: Every Core Suite theory package exposes
   symmetric public entry points across theories/ and generators/.
10. R12 [audit-searchability] / File naming contract: Standardized schema/catalog/doc
    filenames (<theory>_spec.json, certified_puzzle_spec.json, canonical.json, <theory>.md)
    and no theory-abbreviated or non-snake_case filenames.
11. R9 [dependency-direction] / Prose template parity: Every Core Suite theory package
    implements extractor_schema() and diagnose() on its TheoryBase subclass and has
    matching prose/renderers/<theory>.py and prose/prompts/<theory>/extractor.txt.
"""
import ast
import functools
import pathlib
import re

import pytest

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
_THEORY_MODULES = sorted((_REPO_ROOT / "theories").glob("*/spec_models.py"))
_CERTIFYING_VERIFIER_MODULES = sorted((_REPO_ROOT / "theories").glob("*/certifying_verifier.py"))
_THEORY_PACKAGES = sorted(
    p for p in (_REPO_ROOT / "theories").iterdir() if p.is_dir() and (p / "solver.py").exists()
)

_EXCLUDED_PARTS = {
    "__pycache__", ".venv", "venv", "env", ".env", ".git", ".lake",
    "site-packages", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", "build", "dist",
}
_ALL_PYTHON_MODULES = sorted(
    p for p in _REPO_ROOT.rglob("*.py")
    if not any(part in _EXCLUDED_PARTS or part.endswith(".egg-info") for part in p.parts)
)
_CORE_AND_TEST_MODULES = sorted(
    p
    for base in ("theories", "generators", "verifiers", "cspgen", "tests")
    for p in (_REPO_ROOT / base).rglob("*.py")
    if not any(part in _EXCLUDED_PARTS or part.endswith(".egg-info") for part in p.parts)
)

@functools.cache
def _parse_file_cached(fpath: pathlib.Path) -> ast.AST:
    """Read and parse AST once per file across all parametrized tests."""
    return ast.parse(fpath.read_text(encoding="utf-8"), filename=str(fpath))


def _decorator_name(dec: ast.expr) -> str:
    """Extract decorator name from @name, @name(...), or @module.name(...)."""
    if isinstance(dec, ast.Name):
        return dec.id
    if isinstance(dec, ast.Attribute):
        return dec.attr
    if isinstance(dec, ast.Call):
        func = dec.func
        if isinstance(func, ast.Name):
            return func.id
        if isinstance(func, ast.Attribute):
            return func.attr
    return ""


def _is_mode_after_model_validator(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Return True if node is @model_validator(mode="after") or default @model_validator.

    Restricted to @model_validator only - used to identify root dispatchers for the
    _check_* helper tree. field_validator methods are excluded because they validate
    individual fields and do not participate in decomposed model-level dispatching.
    """
    for dec in node.decorator_list:
        if _decorator_name(dec) != "model_validator":
            continue
        if isinstance(dec, ast.Call):
            for kw in dec.keywords:
                if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                    return kw.value.value == "after"
            return True  # In Pydantic v2, mode="after" is the default when unspecified
        return True  # Bare @model_validator without call parens defaults to mode="after"
    return False


def _is_post_coercion_validator(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Return True if node is any mode="after" validator (model or field).

    Both @model_validator(mode="after") and @field_validator(mode="after") execute after
    Pydantic's core type coercion, so isinstance(..., bool) inside either is dead code.
    mode="before" validators are explicitly excluded - they receive raw input where bool
    checks are live, necessary defensive code.
    """
    for dec in node.decorator_list:
        dec_name = _decorator_name(dec)
        if dec_name not in ("model_validator", "field_validator"):
            continue
        if isinstance(dec, ast.Call):
            for kw in dec.keywords:
                if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                    return kw.value.value == "after"
            return True  # Pydantic v2 defaults to mode="after" when mode is omitted
        return True  # Bare decorator without call parens defaults to mode="after"
    return False


def _is_mode_before_validator(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Return True if node carries @model_validator(mode="before") or @field_validator(mode="before").

    Used as an early guard in Check 2 to prevent misclassifying a mode="before" validator
    whose name starts with _check_ as an extracted helper. Such validators receive raw,
    pre-coercion input where isinstance(..., bool) is live code, not dead code.
    """
    for dec in node.decorator_list:
        dec_name = _decorator_name(dec)
        if dec_name not in ("model_validator", "field_validator"):
            continue
        if isinstance(dec, ast.Call):
            for kw in dec.keywords:
                if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                    return kw.value.value == "before"
    return False


def _contains_bool_type(node: ast.expr) -> bool:
    """Return True if node is 'bool', a tuple containing 'bool', or a PEP 604 union with 'bool'."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and sub.id == "bool":
            return True
        if isinstance(sub, ast.Attribute) and sub.attr == "bool":
            return True
    return False


class _CalleeVisitor(ast.NodeVisitor):
    """Collects direct self._check_* calls without traversing into inner scopes."""

    def __init__(self) -> None:
        self.callees: set[str] = set()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        pass  # Do not cross into nested sync functions

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        pass  # Do not cross into nested async functions

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        pass  # Do not cross into local classes

    def visit_Lambda(self, node: ast.Lambda) -> None:
        pass  # Do not cross into lambdas

    def visit_Call(self, node: ast.Call) -> None:
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "self"
            and node.func.attr.startswith("_check_")
        ):
            self.callees.add(node.func.attr)
        self.generic_visit(node)


def _find_dispatcher_callees(class_node: ast.ClassDef) -> set[str]:
    """Return transitive set of _check_* methods called from mode='after' @model_validator dispatchers.

    Root dispatchers are restricted to @model_validator(mode="after") - the post-coercion
    entry points that decompose into _check_* helpers. @field_validator methods validate
    individual fields and do not participate in this dispatching pattern. @model_validator
    methods with mode="before" are also excluded: their helpers receive raw pre-coercion
    input, so isinstance(..., bool) inside those helpers is live code, not dead code.

    Callee expansion is transitive: if _check_cycle calls _check_edge, both are included.
    """
    dispatchers: set[str] = set()
    method_map: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}

    for item in class_node.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        method_map[item.name] = item
        if _is_mode_after_model_validator(item):
            dispatchers.add(item.name)

    callees: set[str] = set()
    frontier = list(dispatchers)

    while frontier:
        current_name = frontier.pop()
        current_method = method_map.get(current_name)
        if not current_method:
            continue
        visitor = _CalleeVisitor()
        for stmt in current_method.body:
            visitor.visit(stmt)
        for called in visitor.callees:
            if called not in callees:
                callees.add(called)
                frontier.append(called)

    return callees


class _ScopeReturnVisitor(ast.NodeVisitor):
    """Finds return statements in the current function scope without crossing into inner scopes."""

    def __init__(self) -> None:
        self.returns: list[ast.Return] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        pass

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        pass

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        pass

    def visit_Return(self, node: ast.Return) -> None:
        self.returns.append(node)
        self.generic_visit(node)


def _get_scope_returns(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.Return]:
    visitor = _ScopeReturnVisitor()
    for stmt in func_node.body:
        visitor.visit(stmt)
    return visitor.returns


# ---------------------------------------------------------------------------
# Discovery guard: R4 non-emptiness - must fail as a test, not crash collection
# ---------------------------------------------------------------------------

def test_discovery_is_non_empty() -> None:
    assert len(_THEORY_MODULES) >= 3, (
        f"Expected at least 3 theories/*/spec_models.py files, found {len(_THEORY_MODULES)}"
    )
    assert len(_ALL_PYTHON_MODULES) >= 20, (
        f"Expected at least 20 project Python files, found {len(_ALL_PYTHON_MODULES)}"
    )
    assert len(_CORE_AND_TEST_MODULES) >= 20, (
        f"Expected at least 20 core/test Python files, found {len(_CORE_AND_TEST_MODULES)}"
    )
    assert len(_THEORY_PACKAGES) >= 8, (
        f"Expected at least 8 theories/<name>/ packages, found {len(_THEORY_PACKAGES)}"
    )


# ---------------------------------------------------------------------------
# Check 1: R4 [internal-invariants] - Extracted Helpers Must Not Carry Validator Decorators
# ---------------------------------------------------------------------------

def _audit_extracted_helper_decorators(tree: ast.AST) -> list[str]:
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        callees = _find_dispatcher_callees(node)
        for member in node.body:
            if not isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)) or member.name not in callees:
                continue
            for dec in member.decorator_list:
                dec_name = _decorator_name(dec)
                if "validator" in dec_name.lower():
                    violations.append(
                        f"line {member.lineno}: {node.name}.{member.name}: extracted helper "
                        f"carries @{dec_name} (R4 [internal-invariants])"
                    )
    return violations


def test_extracted_helper_decorator_canary() -> None:
    bad_source = """
class BadSpec(BaseModel):
    @model_validator(mode="after")
    def _check_certified_invariants(self):
        self._check_first()
        return self

    @model_validator(mode="after")
    def _check_first(self):
        pass
"""
    violations = _audit_extracted_helper_decorators(ast.parse(bad_source))
    assert len(violations) == 1
    assert "BadSpec._check_first: extracted helper carries @model_validator" in violations[0]


@pytest.mark.parametrize("fpath", _THEORY_MODULES, ids=lambda p: p.parent.name)
def test_extracted_check_helpers_have_no_validator_decorator(fpath: pathlib.Path) -> None:
    violations = _audit_extracted_helper_decorators(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.name}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 2: R7 [boundary-validation] - Dead isinstance(..., bool) in mode="after" or Extracted Helpers
# ---------------------------------------------------------------------------
# Note: Uses deep ast.walk across the entire helper scope (including inner closures),
# because boolean coercion has already occurred upstream in Pydantic before any
# mode="after" validator or helper is entered. An isinstance(x, bool) check inside a
# nested closure is just as dead and unreachable as one in the outer body. Scope-bounding
# here would create a trivial bypass. Compare Check 5, which uses scope-bounded traversal
# because `return self` in an inner closure has different semantics (it belongs to that
# closure's activation record, not the outer helper's exit contract).
#
# Covers both @model_validator(mode="after") and @field_validator(mode="after") - both
# execute after core type coercion. mode="before" validators are excluded because their
# isinstance(..., bool) checks are live defensive code operating on raw input.

def _audit_mode_after_bool_isinstance(tree: ast.AST) -> list[str]:
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        callees = _find_dispatcher_callees(node)
        for member in node.body:
            if not isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if _is_mode_before_validator(member):
                continue  # mode="before" validators receive raw input; isinstance(..., bool) is live code there
            is_post_coercion = _is_post_coercion_validator(member)
            is_callee = member.name in callees or (member.name.startswith("_check_") and not is_post_coercion)
            if not (is_post_coercion or is_callee):
                continue

            for sub in ast.walk(member):
                if (
                    isinstance(sub, ast.Call)
                    and isinstance(sub.func, ast.Name)
                    and sub.func.id == "isinstance"
                    and len(sub.args) == 2
                    and _contains_bool_type(sub.args[1])
                ):
                    role = "mode='after' validator" if is_post_coercion else "extracted helper"
                    violations.append(
                        f"line {sub.lineno}: {node.name}.{member.name}: dead isinstance(..., bool) in "
                        f"{role} (R7 [boundary-validation])"
                    )
    return violations


def test_mode_after_bool_isinstance_canary() -> None:
    """Canary: prove detection catches dead bool checks in dispatchers, callees, and field validators.

    Also proves mode="before" validators are never flagged, even when their name starts
    with _check_ - their isinstance(..., bool) checks are live defensive code, not dead code.
    """
    bad_source = """
class BadSpec(BaseModel):
    @model_validator(mode="after")
    def _check_certified_invariants(self):
        if isinstance(self.capacity, bool):
            raise ValueError()
        self._check_capacity()
        return self

    def _check_capacity(self):
        if isinstance(self.tau, (int, bool)):
            raise ValueError()

    @field_validator("deadline")
    @classmethod
    def _check_deadline(cls, v):
        if isinstance(v, bool):
            raise ValueError()
        return v

    @field_validator("capacity", mode="before")
    @classmethod
    def _reject_bool_capacity(cls, v):
        if isinstance(v, bool):
            raise ValueError()
        return v

    @model_validator(mode="before")
    @classmethod
    def _check_raw_input(cls, data):
        if isinstance(data, bool):
            raise ValueError()
        return data
"""
    violations = _audit_mode_after_bool_isinstance(ast.parse(bad_source))
    assert len(violations) == 3, f"Expected 3 canary violations, got: {violations}"
    assert "BadSpec._check_certified_invariants: dead isinstance(..., bool) in mode='after' validator" in violations[0]
    assert "BadSpec._check_capacity: dead isinstance(..., bool) in extracted helper" in violations[1]
    assert "BadSpec._check_deadline: dead isinstance(..., bool) in mode='after' validator" in violations[2]


@pytest.mark.parametrize("fpath", _THEORY_MODULES, ids=lambda p: p.parent.name)
def test_no_dead_bool_isinstance_in_mode_after(fpath: pathlib.Path) -> None:
    violations = _audit_mode_after_bool_isinstance(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.name}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 3: R4/R7 [internal-invariants/boundary-validation] - No Bare Assert Statements in Validation Logic
# ---------------------------------------------------------------------------

def _audit_no_bare_assert_in_validators(tree: ast.AST) -> list[str]:
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        callees = _find_dispatcher_callees(node)
        for member in node.body:
            if not isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            is_validator = any("validator" in _decorator_name(dec).lower() for dec in member.decorator_list)
            is_helper = member.name in callees or member.name.startswith("_check_")
            if not (is_validator or is_helper):
                continue

            for sub in ast.walk(member):
                if isinstance(sub, ast.Assert):
                    violations.append(
                        f"line {sub.lineno}: {node.name}.{member.name}: bare assert used in "
                        f"validation logic; must raise ValueError/TypeError (R4/R7 [internal-invariants/boundary-validation])"
                    )
    return violations


def test_no_bare_assert_canary() -> None:
    bad_source = """
class BadSpec(BaseModel):
    @model_validator(mode="after")
    def _check_certified_invariants(self):
        assert self.capacity >= 1
        return self
"""
    violations = _audit_no_bare_assert_in_validators(ast.parse(bad_source))
    assert len(violations) == 1
    assert "BadSpec._check_certified_invariants: bare assert used in validation logic" in violations[0]


@pytest.mark.parametrize("fpath", _THEORY_MODULES, ids=lambda p: p.parent.name)
def test_no_bare_assert_in_validators(fpath: pathlib.Path) -> None:
    violations = _audit_no_bare_assert_in_validators(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.name}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 4: R1 [control-flow] - Dead 'else' Blocks After Unconditional Return/Raise
# ---------------------------------------------------------------------------

def _collect_elif_nodes(tree: ast.AST) -> set[int]:
    """Return identity set of ast.If nodes that are elif branches (in another If's orelse)."""
    elif_ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
                elif_ids.add(id(node.orelse[0]))
    return elif_ids


def _audit_dead_else_after_terminal(tree: ast.AST) -> list[str]:
    violations: list[str] = []
    elif_nodes = _collect_elif_nodes(tree)

    def _walk_scope(scope_nodes: list[ast.stmt], scope_prefix: str) -> None:
        for stmt in scope_nodes:
            if isinstance(stmt, ast.ClassDef):
                _walk_scope(stmt.body, f"{scope_prefix}{stmt.name}.")
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _inspect_subnodes(stmt, f"{scope_prefix}{stmt.name}")
            else:
                _inspect_subnodes(stmt, scope_prefix)

    def _inspect_subnodes(node: ast.AST, scope: str) -> None:
        for sub_node in ast.walk(node):
            if isinstance(sub_node, ast.If):
                _check_if_node(sub_node, scope)

    def _check_if_node(if_node: ast.If, scope: str) -> None:
        if not if_node.orelse:
            return
        if id(if_node) in elif_nodes:
            return
        if len(if_node.orelse) == 1 and isinstance(if_node.orelse[0], ast.If):
            return
        if if_node.body and isinstance(if_node.body[-1], (ast.Return, ast.Raise)):
            loc = f"{scope}: " if scope else ""
            violations.append(
                f"line {if_node.orelse[0].lineno}: {loc}dead 'else' block after "
                f"unconditional return/raise (R1 [control-flow])"
            )

    _walk_scope(tree.body, "")  # type: ignore[attr-defined]
    return violations


def test_dead_else_after_terminal_canary() -> None:
    bad_source = """
class Validator:
    def check_val(self, x):
        if x < 0:
            raise ValueError("negative")
        else:
            return x * 2
"""
    violations_bad = _audit_dead_else_after_terminal(ast.parse(bad_source))
    assert len(violations_bad) == 1
    assert "Validator.check_val: dead 'else' block after unconditional return/raise" in violations_bad[0]

    good_source = """
class Dispatcher:
    def check_dispatch(self, x):
        if x == 0:
            raise ValueError("zero")
        elif x > 0:
            return x
        else:
            return -x
"""
    violations_good = _audit_dead_else_after_terminal(ast.parse(good_source))
    assert len(violations_good) == 0


@pytest.mark.parametrize("fpath", _ALL_PYTHON_MODULES, ids=lambda p: str(p.relative_to(_REPO_ROOT)))
def test_no_dead_else_after_terminal(fpath: pathlib.Path) -> None:
    violations = _audit_dead_else_after_terminal(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.relative_to(_REPO_ROOT)}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 5: R4 [internal-invariants] - No `return self` in Extracted Helper Methods
# ---------------------------------------------------------------------------
# Note: Uses lexical scope-bounded return inspection (_get_scope_returns), because
# `return self` inside an inner closure or nested function within a _check_* helper
# belongs to that closure's activation record - it does not dictate the exit behavior
# or instance ownership of the enclosing helper method. Using ast.walk here causes a
# false positive. Compare Check 2, which uses deep ast.walk because bool coercion
# traps are equally dead anywhere in the helper's execution tree.

def _audit_no_return_self_in_helpers(tree: ast.AST) -> list[str]:
    """Check 5: extracted _check_*(self) -> None: helpers must not return self."""
    violations: list[str] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue

        callees = _find_dispatcher_callees(node)

        for item in node.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            has_none_return = (
                (isinstance(item.returns, ast.Constant) and item.returns.value is None)
                or (isinstance(item.returns, ast.Name) and item.returns.id == "None")
                or (isinstance(item.returns, ast.Constant) and item.returns.value == "None")
            )
            is_helper = item.name in callees or (item.name.startswith("_check_") and has_none_return)
            if not is_helper:
                continue

            for sub in _get_scope_returns(item):
                if isinstance(sub.value, ast.Name) and sub.value.id == "self":
                    violations.append(
                        f"line {sub.lineno}: {node.name}.{item.name}: extracted helper "
                        f"must exit via bare `return` or implicit None, not `return self` "
                        f"(R4 [internal-invariants])"
                    )

    return violations


def test_no_return_self_in_helpers_canary() -> None:
    bad_source = """
class Spec(BaseModel):
    twin: dict | None = None

    def _check_twin(self) -> None:
        if self.twin is None:
            return self

    @model_validator(mode="after")
    def _check_certified_invariants(self) -> "Spec":
        self._check_twin()
        return self
"""
    tree = ast.parse(bad_source)
    violations = _audit_no_return_self_in_helpers(tree)
    assert len(violations) == 1
    assert "Spec._check_twin" in violations[0]
    assert "return self" in violations[0]


@pytest.mark.parametrize("fpath", _THEORY_MODULES, ids=lambda p: p.parent.name)
def test_no_return_self_in_extracted_helpers(fpath: pathlib.Path) -> None:
    violations = _audit_no_return_self_in_helpers(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.name}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 6: R7 [boundary-validation] - No Re-raising TypeError in Exception Handlers
# ---------------------------------------------------------------------------
# Catching TypeError at an ingress boundary translates internal Python runtime
# crashes (unhashable elements, malformed sequences) into spec domain errors
# (ValueError). Re-raising TypeError defeats this translation and leaks internal
# runtime exception semantics (R7 [boundary-validation] / §2.2.2).

def _audit_no_type_error_reraise(tree: ast.AST) -> list[str]:
    violations: list[str] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.ExceptHandler):
            continue

        catches_type_error = False
        if isinstance(node.type, ast.Name) and node.type.id == "TypeError":
            catches_type_error = True
        elif isinstance(node.type, ast.Tuple):
            catches_type_error = any(
                isinstance(elt, ast.Name) and elt.id == "TypeError" for elt in node.type.elts
            )

        if not catches_type_error:
            continue

        for stmt in node.body:
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Raise) and sub.exc is not None:
                    is_type_error = False
                    if isinstance(sub.exc, ast.Call) and isinstance(sub.exc.func, ast.Name):
                        is_type_error = sub.exc.func.id == "TypeError"
                    elif isinstance(sub.exc, ast.Name):
                        is_type_error = sub.exc.id == "TypeError"

                    if is_type_error:
                        violations.append(
                            f"line {sub.lineno}: except TypeError block re-raises TypeError "
                            f"instead of ValueError (R7 [boundary-validation] / §2.2.2)"
                        )

    return violations


def test_no_type_error_reraise_canary() -> None:
    bad_source = """
def validate(entities):
    try:
        s = set(entities)
    except TypeError as err:
        raise TypeError(f"unhashable: {err}") from err
"""
    violations = _audit_no_type_error_reraise(ast.parse(bad_source))
    assert len(violations) == 1
    assert "re-raises TypeError instead of ValueError" in violations[0]

    good_source = """
def validate(entities):
    try:
        s = set(entities)
    except TypeError as err:
        raise ValueError(f"unhashable: {err}") from err
"""
    assert len(_audit_no_type_error_reraise(ast.parse(good_source))) == 0


@pytest.mark.parametrize("fpath", _ALL_PYTHON_MODULES, ids=lambda p: str(p.relative_to(_REPO_ROOT)))
def test_no_type_error_reraise(fpath: pathlib.Path) -> None:
    violations = _audit_no_type_error_reraise(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.relative_to(_REPO_ROOT)}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 7: R9 [dependency-direction] / P5 [candidate-contract] - No pydantic or spec_models imports in certifying_verifier.py
# ---------------------------------------------------------------------------


def test_certifying_verifier_discovery_is_non_empty() -> None:
    assert len(_CERTIFYING_VERIFIER_MODULES) >= 5, (
        f"Expected at least 5 theories/*/certifying_verifier.py files, "
        f"found {len(_CERTIFYING_VERIFIER_MODULES)}"
    )


def _is_banned_certifying_verifier_module(mod_name: str) -> bool:
    return (
        mod_name == "pydantic"
        or mod_name.startswith("pydantic.")
        or mod_name == "spec_models"
        or mod_name.endswith(".spec_models")
    )


def _audit_no_pydantic_or_spec_models_import(tree: ast.AST) -> list[str]:
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _is_banned_certifying_verifier_module(alias.name):
                    violations.append(
                        f"line {node.lineno}: forbidden import '{alias.name}' in certifying_verifier "
                        f"(must not import pydantic or spec_models)"
                    )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod and _is_banned_certifying_verifier_module(mod):
                violations.append(
                    f"line {node.lineno}: forbidden import from '{mod}' in certifying_verifier "
                    f"(must not import pydantic or spec_models)"
                )
                continue
            for alias in node.names:
                if alias.name in ("pydantic", "spec_models"):
                    violations.append(
                        f"line {node.lineno}: forbidden import '{alias.name}' from '{mod}' in "
                        f"certifying_verifier (must not import pydantic or spec_models)"
                    )

    return violations


def test_no_pydantic_or_spec_models_in_certifying_verifier_canary() -> None:
    bad_source = """
from pydantic import ValidationError
from theories.foo.spec_models import Bar
"""
    violations = _audit_no_pydantic_or_spec_models_import(ast.parse(bad_source))
    assert len(violations) == 2
    assert "pydantic" in violations[0]
    assert "theories.foo.spec_models" in violations[1]

    good_source = """
import networkx as nx
from collections import deque
"""
    assert _audit_no_pydantic_or_spec_models_import(ast.parse(good_source)) == []


@pytest.mark.parametrize(
    "fpath",
    _CERTIFYING_VERIFIER_MODULES,
    ids=lambda p: p.parent.name,
)
def test_certifying_verifiers_do_not_import_pydantic_or_spec_models(
    fpath: pathlib.Path,
) -> None:
    violations = _audit_no_pydantic_or_spec_models_import(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.relative_to(_REPO_ROOT)}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 8: R12 [audit-searchability] - No Theory-Abbreviated Identifiers
# ---------------------------------------------------------------------------

_THEORY_ABBREVIATION_RE = re.compile(
    r"(^|_)(pe|sp|cps|we|bvc|pwc|bcl|tcl)(_|$)",
    re.IGNORECASE,
)


def _audit_no_theory_abbreviations(tree: ast.AST) -> list[str]:
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if _THEORY_ABBREVIATION_RE.search(node.name):
                violations.append(
                    f"line {node.lineno}: abbreviated identifier '{node.name}' "
                    f"(R12 [audit-searchability])"
                )
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.asname and _THEORY_ABBREVIATION_RE.search(alias.asname):
                    violations.append(
                        f"line {node.lineno}: abbreviated import alias '{alias.asname}' "
                        f"(R12 [audit-searchability])"
                    )

    for stmt in getattr(tree, "body", []):
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name) and _THEORY_ABBREVIATION_RE.search(target.id):
                    violations.append(
                        f"line {stmt.lineno}: abbreviated module constant '{target.id}' "
                        f"(R12 [audit-searchability])"
                    )
        elif (
            isinstance(stmt, ast.AnnAssign)
            and isinstance(stmt.target, ast.Name)
            and _THEORY_ABBREVIATION_RE.search(stmt.target.id)
        ):
            violations.append(
                f"line {stmt.lineno}: abbreviated module constant '{stmt.target.id}' "
                f"(R12 [audit-searchability])"
            )

    return violations


def test_no_theory_abbreviations_canary() -> None:
    bad_source = """
from theories.pair_exclusion import solver as pe_mod

_WE_BASE = {}

def test_cps_foo():
    pass
"""
    violations = _audit_no_theory_abbreviations(ast.parse(bad_source))
    assert len(violations) == 3, f"Expected 3 canary violations, got: {violations}"
    assert "pe_mod" in violations[1] or "pe_mod" in violations[0]
    assert any("test_cps_foo" in v for v in violations)
    assert any("_WE_BASE" in v for v in violations)

    good_source = """
from theories.pair_exclusion import solver as pair_exclusion_solver

_WEIGHTED_EXCLUSION_BASE = {}

def test_critical_path_scheduling_foo():
    pass
"""
    assert _audit_no_theory_abbreviations(ast.parse(good_source)) == []


@pytest.mark.parametrize(
    "fpath",
    _CORE_AND_TEST_MODULES,
    ids=lambda p: str(p.relative_to(_REPO_ROOT)),
)
def test_no_theory_abbreviations(fpath: pathlib.Path) -> None:
    violations = _audit_no_theory_abbreviations(_parse_file_cached(fpath))
    if violations:
        pytest.fail(f"{fpath.relative_to(_REPO_ROOT)}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 9: Cross-Theory Public Entry-Point Parity
# ---------------------------------------------------------------------------


def _top_level_function_names(tree: ast.AST) -> set[str]:
    return {
        node.name
        for node in getattr(tree, "body", [])
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def _audit_theory_package_api(
    theory_dir: pathlib.Path,
    repo_root: pathlib.Path,
    use_cache: bool = True,
) -> list[str]:
    violations: list[str] = []
    theory_name = theory_dir.name

    def _funcs(fpath: pathlib.Path) -> set[str]:
        tree = (
            _parse_file_cached(fpath)
            if use_cache
            else ast.parse(fpath.read_text(encoding="utf-8"), filename=str(fpath))
        )
        return _top_level_function_names(tree)

    def _check_expected_modules(
        base_dir: pathlib.Path,
        label_prefix: str,
        specs: list[tuple[str, tuple[str, ...]]],
    ) -> None:
        for filename, expected_funcs in specs:
            fpath = base_dir / filename
            if not fpath.exists():
                violations.append(f"{label_prefix}/{filename}: missing required module")
                continue
            funcs = _funcs(fpath)
            for fn in expected_funcs:
                if fn not in funcs:
                    violations.append(
                        f"{label_prefix}/{filename}: missing public function '{fn}()'"
                    )

    _check_expected_modules(
        theory_dir,
        theory_name,
        [
            ("verifier.py", ("verify",)),
            ("prefilter.py", ("prefilter",)),
            ("valid_state.py", ("valid_state",)),
        ],
    )

    cert_verifier = theory_dir / "certifying_verifier.py"
    if cert_verifier.exists() and "verify_candidate" not in _funcs(cert_verifier):
        violations.append(
            f"{theory_name}/certifying_verifier.py: missing public function 'verify_candidate()'"
        )

    for secondary_solver in sorted(theory_dir.glob("solver_*.py")):
        engine = secondary_solver.stem.removeprefix("solver_")
        expected_fn = f"solve_{engine}"
        if expected_fn not in _funcs(secondary_solver):
            violations.append(
                f"{theory_name}/{secondary_solver.name}: missing public function '{expected_fn}()'"
            )

    _check_expected_modules(
        repo_root / "generators" / theory_name,
        f"generators/{theory_name}",
        [
            ("backward_synthesizer.py", ("synthesize", "synthesize_pair")),
            ("build_annotated_catalog.py", ("build",)),
        ],
    )

    return violations


def test_theory_package_api_canary(tmp_path: pathlib.Path) -> None:
    theory_dir = tmp_path / "theories" / "sample_theory"
    gen_dir = tmp_path / "generators" / "sample_theory"
    theory_dir.mkdir(parents=True)
    gen_dir.mkdir(parents=True)

    (theory_dir / "verifier.py").write_text("def verify_wrong(): pass\n", encoding="utf-8")
    (theory_dir / "prefilter.py").write_text("def prefilter(): pass\n", encoding="utf-8")
    (theory_dir / "valid_state.py").write_text("def valid_state(): pass\n", encoding="utf-8")
    (theory_dir / "certifying_verifier.py").write_text("def check(): pass\n", encoding="utf-8")
    (theory_dir / "solver_bf.py").write_text("def bf_run(): pass\n", encoding="utf-8")
    (gen_dir / "backward_synthesizer.py").write_text("def synthesize(): pass\n", encoding="utf-8")
    (gen_dir / "build_annotated_catalog.py").write_text("def build(): pass\n", encoding="utf-8")

    violations = _audit_theory_package_api(theory_dir, tmp_path, use_cache=False)
    assert len(violations) == 4, f"Expected 4 canary violations, got: {violations}"
    assert any("verify()" in v for v in violations)
    assert any("verify_candidate()" in v for v in violations)
    assert any("solve_bf()" in v for v in violations)
    assert any("synthesize_pair()" in v for v in violations)


@pytest.mark.parametrize(
    "theory_dir",
    _THEORY_PACKAGES,
    ids=lambda p: p.name,
)
def test_theory_package_public_api_parity(theory_dir: pathlib.Path) -> None:
    violations = _audit_theory_package_api(theory_dir, _REPO_ROOT)
    if violations:
        pytest.fail(f"{theory_dir.name}:\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 10: R12 [audit-searchability] - File-Naming & Artifact Contract
# ---------------------------------------------------------------------------

_PYTHON_SNAKE_STEM_RE = re.compile(r"^[a-z0-9_]+$")
_FILENAME_SCAN_ROOTS = (
    "theories",
    "generators",
    "verifiers",
    "cspgen",
    "schemas",
    "catalogs",
    "specs",
    "tests",
    "docs/theories",
    "docs/guides",
)


def _audit_theory_artifact_filenames(
    theory_dir: pathlib.Path,
    repo_root: pathlib.Path,
) -> list[str]:
    violations: list[str] = []
    name = theory_dir.name

    schema_dir = repo_root / "schemas" / name
    expected_schemas = {f"{name}_spec.json", "certified_puzzle_spec.json"}
    if not schema_dir.is_dir():
        violations.append(f"schemas/{name}: missing schema directory")
    else:
        actual_schemas = {p.name for p in schema_dir.glob("*.json")}
        if actual_schemas != expected_schemas:
            violations.append(
                f"schemas/{name}: expected {sorted(expected_schemas)}, got {sorted(actual_schemas)}"
            )

    catalog_dir = repo_root / "catalogs" / name
    if not catalog_dir.is_dir():
        violations.append(f"catalogs/{name}: missing catalog directory")
    else:
        has_canonical = (catalog_dir / "canonical.json").is_file()
        has_annotated = any(catalog_dir.glob("annotated_n*.json"))
        if not (has_canonical or has_annotated):
            violations.append(
                f"catalogs/{name}: expected canonical.json or annotated_n*.json"
            )

    theory_doc = repo_root / "docs" / "theories" / f"{name}.md"
    if not theory_doc.is_file():
        violations.append(f"docs/theories/{name}.md: missing theory doc")

    return violations


def _audit_macro_dag_schema_filenames(repo_root: pathlib.Path) -> list[str]:
    schema_dir = repo_root / "schemas" / "macro_dag"
    if not schema_dir.is_dir():
        return ["schemas/macro_dag: missing schema directory"]
    actual_schemas = {p.name for p in schema_dir.glob("*.json")}
    expected = {"certified_puzzle_spec.json"}
    if actual_schemas != expected:
        return [
            f"schemas/macro_dag: expected {sorted(expected)}, got {sorted(actual_schemas)}"
        ]
    return []


def _audit_repo_filenames(repo_root: pathlib.Path) -> list[str]:
    violations: list[str] = []
    for base in _FILENAME_SCAN_ROOTS:
        base_dir = repo_root / base
        if not base_dir.exists():
            continue
        for fpath in sorted(base_dir.rglob("*")):
            if not fpath.is_file():
                continue
            if any(part in _EXCLUDED_PARTS or part.endswith(".egg-info") for part in fpath.parts):
                continue
            if fpath.suffix not in (".py", ".json", ".md"):
                continue
            rel = fpath.relative_to(repo_root)
            stem = fpath.stem
            if _THEORY_ABBREVIATION_RE.search(stem):
                violations.append(
                    f"{rel}: theory-abbreviated filename stem '{stem}' (R12 [audit-searchability])"
                )
            if fpath.suffix == ".py" and not _PYTHON_SNAKE_STEM_RE.match(stem):
                violations.append(
                    f"{rel}: Python filename stem '{stem}' must be lowercase snake_case"
                )
    return violations


def test_file_naming_contract_canary(tmp_path: pathlib.Path) -> None:
    theory_dir = tmp_path / "theories" / "sample_theory"
    theory_dir.mkdir(parents=True)
    (tmp_path / "schemas" / "sample_theory").mkdir(parents=True)
    (tmp_path / "schemas" / "sample_theory" / "certified_sample_spec.json").write_text("{}", encoding="utf-8")
    (tmp_path / "schemas" / "macro_dag").mkdir(parents=True)
    (tmp_path / "schemas" / "macro_dag" / "spec.json").write_text("{}", encoding="utf-8")
    (tmp_path / "specs" / "sample_theory").mkdir(parents=True)
    (tmp_path / "specs" / "sample_theory" / "pwc_bad.json").write_text("{}", encoding="utf-8")
    (theory_dir / "BadName.py").write_text("", encoding="utf-8")

    artifact_violations = _audit_theory_artifact_filenames(theory_dir, tmp_path)
    assert len(artifact_violations) == 3
    assert any("certified_puzzle_spec.json" in v for v in artifact_violations)
    assert any("catalogs/sample_theory" in v for v in artifact_violations)
    assert any("docs/theories/sample_theory.md" in v for v in artifact_violations)

    macro_violations = _audit_macro_dag_schema_filenames(tmp_path)
    assert len(macro_violations) == 1
    assert "spec.json" in macro_violations[0]

    filename_violations = _audit_repo_filenames(tmp_path)
    assert any("pwc_bad" in v for v in filename_violations)
    assert any("BadName.py" in v for v in filename_violations)


@pytest.mark.parametrize(
    "theory_dir",
    _THEORY_PACKAGES,
    ids=lambda p: p.name,
)
def test_theory_artifact_filenames(theory_dir: pathlib.Path) -> None:
    violations = _audit_theory_artifact_filenames(theory_dir, _REPO_ROOT)
    if violations:
        pytest.fail("\n".join(violations))


def test_macro_dag_schema_filenames() -> None:
    violations = _audit_macro_dag_schema_filenames(_REPO_ROOT)
    if violations:
        pytest.fail("\n".join(violations))


def test_repo_filename_hygiene() -> None:
    violations = _audit_repo_filenames(_REPO_ROOT)
    if violations:
        pytest.fail(f"{len(violations)} filename violation(s):\n" + "\n".join(violations))


# ---------------------------------------------------------------------------
# Check 11: Prose Template Parity Across Core Suite Theories
# ---------------------------------------------------------------------------


def _is_theory_base_subclass(node: ast.ClassDef) -> bool:
    return any(
        (isinstance(base, ast.Name) and base.id == "TheoryBase")
        or (isinstance(base, ast.Attribute) and base.attr == "TheoryBase")
        for base in node.bases
    )


def _audit_theory_prose_parity(
    theory_dir: pathlib.Path,
    repo_root: pathlib.Path,
    use_cache: bool = True,
) -> list[str]:
    violations: list[str] = []
    name = theory_dir.name
    solver_path = theory_dir / "solver.py"
    if not solver_path.is_file():
        return [f"{name}/solver.py: missing solver module"]

    tree = (
        _parse_file_cached(solver_path)
        if use_cache
        else ast.parse(solver_path.read_text(encoding="utf-8"), filename=str(solver_path))
    )
    subclasses = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef) and _is_theory_base_subclass(node)
    ]
    if not subclasses:
        violations.append(f"{name}/solver.py: no TheoryBase subclass found")
    else:
        for cls in subclasses:
            methods = {
                item.name
                for item in cls.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            for required_method in ("extractor_schema", "diagnose"):
                if required_method not in methods:
                    violations.append(
                        f"{name}/solver.py: {cls.name} missing '{required_method}()'"
                    )

    renderer_path = repo_root / "prose" / "renderers" / f"{name}.py"
    if not renderer_path.is_file():
        violations.append(f"prose/renderers/{name}.py: missing deterministic renderer")

    prompt_path = repo_root / "prose" / "prompts" / name / "extractor.txt"
    if not prompt_path.is_file():
        violations.append(f"prose/prompts/{name}/extractor.txt: missing extractor prompt")

    return violations


def test_theory_prose_parity_canary(tmp_path: pathlib.Path) -> None:
    theory_dir = tmp_path / "theories" / "sample_theory"
    theory_dir.mkdir(parents=True)
    (theory_dir / "solver.py").write_text(
        "class SampleTheory(TheoryBase):\n    pass\n",
        encoding="utf-8",
    )
    violations = _audit_theory_prose_parity(theory_dir, tmp_path, use_cache=False)
    assert len(violations) == 4, f"Expected 4 canary violations, got: {violations}"
    assert any("extractor_schema()" in v for v in violations)
    assert any("diagnose()" in v for v in violations)
    assert any("prose/renderers/sample_theory.py" in v for v in violations)
    assert any("prose/prompts/sample_theory/extractor.txt" in v for v in violations)

    (theory_dir / "solver.py").write_text(
        "class SampleTheory(TheoryBase):\n"
        "    def extractor_schema(self): pass\n"
        "    def diagnose(self, spec_orig, spec_extr): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "prose" / "renderers").mkdir(parents=True)
    (tmp_path / "prose" / "renderers" / "sample_theory.py").write_text("", encoding="utf-8")
    (tmp_path / "prose" / "prompts" / "sample_theory").mkdir(parents=True)
    (tmp_path / "prose" / "prompts" / "sample_theory" / "extractor.txt").write_text(
        "", encoding="utf-8"
    )
    assert _audit_theory_prose_parity(theory_dir, tmp_path, use_cache=False) == []


@pytest.mark.parametrize(
    "theory_dir",
    _THEORY_PACKAGES,
    ids=lambda p: p.name,
)
def test_theory_prose_parity(theory_dir: pathlib.Path) -> None:
    violations = _audit_theory_prose_parity(theory_dir, _REPO_ROOT)
    if violations:
        pytest.fail("\n".join(violations))
