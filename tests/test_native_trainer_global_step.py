"""Regression tests for Native Trainer progress-state initialization."""
from __future__ import annotations

import ast
from pathlib import Path
import unittest


class NativeTrainerGlobalStepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (Path(__file__).resolve().parents[1] / "python" / "native_lora_trainer.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(source)
        cls.run_node = next(
            node for node in cls.tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "run"
        )

    def test_global_step_is_initialized_before_fresh_or_resume_branch(self):
        assignments = [
            node for node in self.run_node.body
            if isinstance(node, (ast.Assign, ast.AnnAssign))
            and any(
                isinstance(target, ast.Name) and target.id == "global_step"
                for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
            )
        ]
        resume_branch = next(
            node for node in self.run_node.body
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Attribute)
            and isinstance(node.test.value, ast.Name)
            and node.test.value.id == "args"
            and node.test.attr == "resume_checkpoint"
        )
        self.assertTrue(assignments, "global_step must have a default initialization")
        self.assertLess(
            min(node.lineno for node in assignments),
            resume_branch.lineno,
            "global_step=0 must be outside and before the resume-only branch",
        )

    def test_resume_state_can_restore_global_step(self):
        source = (Path(__file__).resolve().parents[1] / "python" / "native_lora_trainer.py").read_text(encoding="utf-8")
        self.assertIn('global_step = max(0, int(saved_state.get("global_step", 0)))', source)


if __name__ == "__main__":
    unittest.main()
