"""Regression contracts for the Rust system-monitor compile errors in Build 89."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIB_RS = ROOT / "src-tauri" / "src" / "lib.rs"


class Build90RustMonitorCompileRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = LIB_RS.read_text(encoding="utf-8")

    def test_tauri_emitter_trait_is_imported_for_app_handle_emit_calls(self):
        self.assertRegex(
            self.source,
            r"use tauri::\{[^}]*\bEmitter\b[^}]*\};",
            "AppHandle.emit requires tauri::Emitter in scope",
        )
        self.assertGreaterEqual(self.source.count("app_monitor.emit("), 4)

    def test_json_macro_is_imported_for_monitor_event_payloads(self):
        self.assertRegex(
            self.source,
            r"use serde_json::\{[^}]*\bjson\b[^}]*\};",
            "json! must be imported from serde_json",
        )
        self.assertGreaterEqual(self.source.count("json!({"), 3)

    def test_io_errors_are_converted_to_strings_before_detail_formatter(self):
        monitor, = re.findall(
            r"async fn start_system_monitor\([\s\S]*?async fn stop_system_monitor\(",
            self.source,
        )
        stop, = re.findall(
            r"async fn stop_system_monitor\([\s\S]*?async fn start_managed_llama_profile\(",
            self.source,
        )
        self.assertIn("command.spawn().map_err(|error| command_error_with_detail(AppErrorCode::ProcessFailed, &error.to_string()))?", monitor)
        self.assertIn("command_error_with_detail(AppErrorCode::ProcessFailed, &error.to_string())", stop)
        self.assertNotRegex(
            monitor + stop,
            r"command_error_with_detail\(AppErrorCode::ProcessFailed,\s*&error\)",
        )

    def test_string_error_from_worker_command_parts_remains_string_compatible(self):
        inspect = self.source.split("async fn inspect_training_pipeline(", 1)[1].split("#[tauri::command]", 1)[0]
        self.assertIn("command_error_with_detail(AppErrorCode::ProcessFailed, &error)", inspect)
        self.assertIn("tasks::worker_command_parts(&app, python)", inspect)
        self.assertNotIn("worker_command_parts(&app, python)\n        .map_err(|error| error::command_error_with_detail(AppErrorCode::ProcessFailed, &error.to_string()))", inspect)


if __name__ == "__main__":
    unittest.main()
