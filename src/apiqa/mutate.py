"""Deterministic, resumable AST mutation runner for src/sut (runs on temporary copies only)."""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

FAST_SUBSET_CMD = [
    sys.executable,
    "-m",
    "pytest",
    "-o",
    "pythonpath=",
    "-m",
    "not live and not slow",
    "-x",
    "-q",
    "--tb=no",
]

TARGET_FILES = ("app.py", "security.py", "db.py")


@dataclass(frozen=True, slots=True)
class MutantSpec:
    mutant_id: str
    file_name: str
    lineno: int
    operator: str
    description: str
    split: str = "dev"


def _is_defect_branch(node: ast.AST) -> bool:
    """Skip defect-injection branches (e.g. if 'D01' in cfg.defects) to mutate clean logic."""
    if isinstance(node, ast.Compare):
        src = ast.unparse(node)
        if "cfg.defects" in src:
            return True
    return False


def _is_docstring_or_logging(node: ast.AST) -> bool:
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(
        node.value.value, str
    ):
        return True
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        src = ast.unparse(node.value)
        if src.startswith(("logger.", "logging.")):
            return True
    return False


def _collect_mutants_for_file(file_path: Path) -> list[tuple[MutantSpec, str]]:
    source = file_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    candidates: list[tuple[MutantSpec, str]] = []
    fname = file_path.name

    # Identify line numbers inside defect-only branches or docstrings
    skip_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and _is_defect_branch(node.test):
            for sub in ast.walk(node):
                if hasattr(sub, "lineno"):
                    skip_lines.add(sub.lineno)
        if _is_docstring_or_logging(node) and hasattr(node, "lineno"):
            skip_lines.add(node.lineno)

    def add_mutant(lineno: int, op: str, desc: str, mutated_tree: ast.AST) -> None:
        ast.fix_missing_locations(mutated_tree)
        code = ast.unparse(mutated_tree)
        mid = hashlib.sha256(f"{fname}:{lineno}:{op}:{desc}:{code}".encode()).hexdigest()[:12]
        candidates.append((MutantSpec(mid, fname, lineno, op, desc), code))

    # Walk nodes with deterministic indices
    for idx, node in enumerate(ast.walk(tree)):
        lineno = getattr(node, "lineno", 0)
        if lineno == 0 or lineno in skip_lines:
            continue

        # 1. Relational operator swap & off-by-one comparison
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op_obj = node.ops[0]
            swap_map: dict[type[ast.cmpop], type[ast.cmpop]] = {
                ast.Eq: ast.NotEq,
                ast.NotEq: ast.Eq,
                ast.Lt: ast.LtE,
                ast.LtE: ast.Lt,
                ast.Gt: ast.GtE,
                ast.GtE: ast.Gt,
                ast.In: ast.NotIn,
                ast.NotIn: ast.In,
            }
            if type(op_obj) in swap_map:
                t_copy = copy.deepcopy(tree)
                target = list(ast.walk(t_copy))[idx]
                assert isinstance(target, ast.Compare)
                target.ops[0] = swap_map[type(op_obj)]()
                add_mutant(
                    lineno,
                    "relational_swap",
                    f"{type(op_obj).__name__} -> {swap_map[type(op_obj)].__name__}",
                    t_copy,
                )

        # 2. Arithmetic operator swap
        elif isinstance(node, ast.BinOp) and type(node.op) in (
            ast.Add,
            ast.Sub,
            ast.Mult,
            ast.FloorDiv,
        ):
            arith_map: dict[type[ast.operator], type[ast.operator]] = {
                ast.Add: ast.Sub,
                ast.Sub: ast.Add,
                ast.Mult: ast.FloorDiv,
                ast.FloorDiv: ast.Mult,
            }
            t_copy = copy.deepcopy(tree)
            target = list(ast.walk(t_copy))[idx]
            assert isinstance(target, ast.BinOp)
            target.op = arith_map[type(node.op)]()
            add_mutant(
                lineno,
                "arithmetic_swap",
                f"{type(node.op).__name__} -> {arith_map[type(node.op)].__name__}",
                t_copy,
            )

        # 3. Boolean/logical swap (And <-> Or)
        elif isinstance(node, ast.BoolOp):
            new_op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            t_copy = copy.deepcopy(tree)
            target = list(ast.walk(t_copy))[idx]
            assert isinstance(target, ast.BoolOp)
            target.op = new_op
            add_mutant(lineno, "boolean_swap", f"{type(node.op).__name__} -> {type(new_op).__name__}", t_copy)

        # 4. Constant change (+1, 0, True/False)
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            t_copy = copy.deepcopy(tree)
            target = list(ast.walk(t_copy))[idx]
            assert isinstance(target, ast.Constant)
            target.value = not node.value
            add_mutant(lineno, "const_bool", f"{node.value} -> {not node.value}", t_copy)
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, int)
            and not isinstance(node.value, bool)
        ):
            new_val = node.value + 1 if node.value != 0 else 1
            t_copy = copy.deepcopy(tree)
            target = list(ast.walk(t_copy))[idx]
            assert isinstance(target, ast.Constant)
            target.value = new_val
            add_mutant(lineno, "const_int", f"{node.value} -> {new_val}", t_copy)

        # 5. Statement removal (replace single Assign/Expr in multi-statement body with pass)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.If)):
            for b_idx, stmt in enumerate(node.body):
                s_line = getattr(stmt, "lineno", 0)
                if s_line in skip_lines or len(node.body) < 2:
                    continue
                if isinstance(stmt, ast.Assign):
                    t_copy = copy.deepcopy(tree)
                    target_blk = list(ast.walk(t_copy))[idx]
                    assert isinstance(target_blk, (ast.FunctionDef, ast.AsyncFunctionDef, ast.If))
                    target_blk.body[b_idx] = ast.Pass()
                    add_mutant(s_line, "remove_stmt", f"remove {ast.unparse(stmt)[:35]}", t_copy)

        # 5. Return value swap
        elif isinstance(node, ast.Return) and node.value is not None:
            src_ret = ast.unparse(node.value)
            if src_ret not in ("None", "app"):
                t_copy = copy.deepcopy(tree)
                target = list(ast.walk(t_copy))[idx]
                assert isinstance(target, ast.Return)
                target.value = ast.Constant(value=None)
                add_mutant(lineno, "return_none", f"return {src_ret[:30]} -> return None", t_copy)

    return candidates


def sample_mutants(
    sut_dir: Path,
    *,
    sample_size: int = 160,
    seed: int = 42,
) -> tuple[list[tuple[MutantSpec, str]], str]:
    """Deterministically sample mutants across TARGET_FILES and split 50/50 into dev/heldout."""
    all_mutants: list[tuple[MutantSpec, str]] = []
    for fname in TARGET_FILES:
        all_mutants.extend(_collect_mutants_for_file(sut_dir / fname))

    rng = random.Random(seed)
    indices = list(range(len(all_mutants)))
    rng.shuffle(indices)
    chosen = [all_mutants[i] for i in indices[: min(sample_size, len(all_mutants))]]
    half = len(chosen) // 2

    split_mutants: list[tuple[MutantSpec, str]] = []
    for idx, (spec, code) in enumerate(chosen):
        split = "dev" if idx < half else "heldout"
        split_mutants.append(
            (
                MutantSpec(
                    mutant_id=spec.mutant_id,
                    file_name=spec.file_name,
                    lineno=spec.lineno,
                    operator=spec.operator,
                    description=spec.description,
                    split=split,
                ),
                code,
            )
        )

    manifest = [asdict(m) for m, _ in split_mutants]
    sha256 = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode("utf-8")).hexdigest()
    return split_mutants, sha256


def _run_one_mutant(
    repo_root: Path,
    spec: MutantSpec,
    mutated_code: str,
    timeout_s: float = 90.0,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_src = Path(tmp) / "src"
        shutil.copytree(repo_root / "src" / "sut", tmp_src / "sut")
        (tmp_src / "sut" / spec.file_name).write_text(mutated_code, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{tmp_src}{os.pathsep}{repo_root / 'src'}"
        env["SUT_DEFECTS"] = ""
        try:
            proc = subprocess.run(
                FAST_SUBSET_CMD,
                cwd=repo_root,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            status = "killed" if proc.returncode != 0 else "survived"
        except subprocess.TimeoutExpired:
            status = "timeout"
        return {**asdict(spec), "status": status}


def run_mutation_split(
    repo_root: Path,
    *,
    split: str = "dev",
    sample_size: int = 160,
    seed: int = 42,
    out_path: Path | None = None,
    max_workers: int = 4,
    chunk_limit: int | None = None,
) -> dict[str, Any]:
    """Run resumable AST mutation testing on a split ('dev' or 'heldout') in temp copies."""
    mutants, sha256 = sample_mutants(repo_root / "src" / "sut", sample_size=sample_size, seed=seed)
    target_mutants = [(m, code) for m, code in mutants if m.split == split]

    results_file = out_path or (repo_root / "reports" / f"mutation_{split}.json")
    results_file.parent.mkdir(parents=True, exist_ok=True)

    done_map: dict[str, dict[str, Any]] = {}
    if results_file.exists():
        saved = json.loads(results_file.read_text(encoding="utf-8"))
        for r in saved.get("results", []):
            done_map[r["mutant_id"]] = r

    pending = [(m, code) for m, code in target_mutants if m.mutant_id not in done_map]
    if chunk_limit is not None:
        pending = pending[:chunk_limit]

    def _flush() -> dict[str, Any]:
        ordered = [done_map[m.mutant_id] for m, _ in target_mutants if m.mutant_id in done_map]
        killed = sum(1 for r in ordered if r["status"] == "killed")
        survived = sum(1 for r in ordered if r["status"] == "survived")
        timeout = sum(1 for r in ordered if r["status"] == "timeout")
        denom = killed + survived
        score = round(killed / denom, 4) if denom else 0.0
        payload = {
            "split": split,
            "manifest_sha256": sha256,
            "total_in_split": len(target_mutants),
            "completed": len(ordered),
            "killed": killed,
            "survived": survived,
            "timeout": timeout,
            "mutation_score": score,
            "results": ordered,
        }
        results_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    if pending:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            for idx_done, res in enumerate(
                pool.map(lambda mc: _run_one_mutant(repo_root, mc[0], mc[1]), pending), 1
            ):
                done_map[res["mutant_id"]] = res
                if idx_done % 5 == 0:
                    _flush()

    return _flush()
