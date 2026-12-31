import json
import io
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import python.training_runtime as training


class TrainingManagerTests(unittest.TestCase):
    def _model(self, root: Path, model_type: str = "qwen2") -> Path:
        model = root / "Qwen-Test"
        model.mkdir(parents=True)
        (model / "config.json").write_text(json.dumps({
            "model_type": model_type,
            "architectures": ["Qwen2ForCausalLM" if model_type == "qwen2" else "OtherForCausalLM"],
        }), encoding="utf-8")
        (model / "model.safetensors").write_bytes(b"test-weights")
        (model / "tokenizer.json").write_text("{}", encoding="utf-8")
        return model

    def _dataset(self, root: Path, count: int = 4) -> Path:
        path = root / "train.jsonl"
        rows = [
            {"messages": [
                {"role": "user", "content": f"Question {index}?"},
                {"role": "assistant", "content": f"Answer {index}."},
            ]}
            for index in range(count)
        ]
        path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
        return path

    @staticmethod
    def _environment(path: str = "fake-python") -> dict:
        packages = {
            name: {"available": True, "version": "1.0"}
            for name in ("torch", "transformers", "peft", "safetensors", "accelerate")
        }
        return {"path": path, "available": True, "version": "3.11.9", "packages": packages, "cuda": False, "cpuThreads": 6, "error": ""}

    def test_dataset_inspection_accepts_chatml_and_counts_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self._dataset(Path(temp), 5)
            result = training.inspect_training_dataset(path)
        self.assertTrue(result["valid"])
        self.assertEqual(result["examples"], 5)
        self.assertEqual(result["invalid"], 0)
        self.assertEqual(result["format"], "chatml")

    def test_dataset_inspection_rejects_malformed_rows_before_training(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.jsonl"
            path.write_text(json.dumps({"prompt": "Q", "completion": "A"}) + "\nnot-json\n", encoding="utf-8")
            result = training.inspect_training_dataset(path)
        self.assertFalse(result["valid"])
        self.assertEqual(result["examples"], 1)
        self.assertEqual(result["invalid"], 1)
        self.assertIn("invalid", result["error"].lower())

    def test_dataset_inspection_accepts_json_array_of_chat_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "train.json"
            rows = [
                {"messages": [
                    {"role": "user", "content": "Question one?"},
                    {"role": "assistant", "content": "Answer one."},
                ]},
                {"messages": [
                    {"role": "user", "content": "Question two?"},
                    {"role": "assistant", "content": "Answer two."},
                ]},
            ]
            path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            result = training.inspect_training_dataset(path)
        self.assertTrue(result["valid"])
        self.assertEqual(result["examples"], 2)
        self.assertEqual(result["invalid"], 0)
        self.assertEqual(result["format"], "json-array+chatml")

    def test_dataset_inspection_accepts_json_object_and_wrapped_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            single = root / "single.json"
            single.write_text(json.dumps({"prompt": "Q", "completion": "A"}), encoding="utf-8")
            wrapped = root / "wrapped.json"
            wrapped.write_text(json.dumps({"examples": [{"prompt": "Q1", "completion": "A1"}, {"prompt": "Q2", "completion": "A2"}]}), encoding="utf-8")
            single_result = training.inspect_training_dataset(single)
            wrapped_result = training.inspect_training_dataset(wrapped)
        self.assertTrue(single_result["valid"])
        self.assertEqual(single_result["examples"], 1)
        self.assertEqual(wrapped_result["examples"], 2)
        self.assertTrue(wrapped_result["valid"])

    def test_json_dataset_is_normalized_to_jsonl_for_training_engines(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "train.json"
            rows = [{"prompt": "Q", "completion": "A"}, {"prompt": "Q2", "completion": "A2"}]
            path.write_text(json.dumps(rows), encoding="utf-8")
            normalized = Path(training.prepare_training_dataset_jsonl(path, root))
            self.assertTrue(normalized.is_file())
            self.assertEqual(normalized.suffix, ".jsonl")
            normalized_rows = [json.loads(line) for line in normalized.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(normalized_rows, rows)

    def test_dataset_inspection_rejects_invalid_json_document(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "broken.json"
            path.write_text("{not valid json", encoding="utf-8")
            result = training.inspect_training_dataset(path)
        self.assertFalse(result["valid"])
        self.assertEqual(result["examples"], 0)
        self.assertIn("parse", result["error"].lower())

    def test_dataset_inspection_accepts_alpaca_instruction_input_output(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "alpaca.json"
            path.write_text(json.dumps([
                {"instruction": "Define RAM", "input": "", "output": "Temporary working memory."},
                {"instruction": "Define SSD", "input": "One sentence", "output": "Persistent storage."},
            ]), encoding="utf-8")
            result = training.inspect_training_dataset(path)
        self.assertTrue(result["valid"])
        self.assertEqual(result["examples"], 2)
        self.assertEqual(result["format"], "json-array+alpaca-instruction")

    def test_native_trainer_normalizes_alpaca_rows_for_chat_training(self):
        from python.native_lora_trainer import normalize_messages
        messages = normalize_messages({"instruction": "Define RAM", "input": "In one sentence", "output": "Temporary working memory."})
        self.assertEqual(messages, [
            {"role": "user", "content": "Define RAM\n\nIn one sentence"},
            {"role": "assistant", "content": "Temporary working memory."},
        ])

    def test_training_python_is_discovered_next_to_model_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "main models"
            model.mkdir()
            python_exe = root / "training_env" / "Scripts" / "python.exe"
            python_exe.parent.mkdir(parents=True)
            python_exe.write_bytes(b"placeholder")
            self.assertEqual(training.resolve_training_python("", str(model)), str(python_exe.resolve()))

    def test_registry_selects_native_qwen_lora_when_external_script_is_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = self._model(root)
            dataset = self._dataset(root)
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=self._environment()):
                result = training.TrainingEngineRegistry.inspect_selected("", "", str(model), str(dataset), root)
        self.assertEqual(result["methodChoices"], ["LoRA"])
        self.assertEqual(result["optimizerChoices"], ["AdamW"])
        self.assertEqual(result["engine"]["kind"], "native")
        self.assertEqual(result["engine"]["id"], "asko-native-lora-v1")
        self.assertEqual(result["engine"]["name"], "ASKOZERO Built-in Training Engine")
        self.assertTrue(result["engine"]["ready"])
        self.assertEqual(result["engine"]["device"], "cpu")
        self.assertEqual(result["engine"]["dataset"]["examples"], 4)
        self.assertTrue(result["engine"]["model"]["valid"])
        self.assertTrue(result["engine"]["model"]["tokenizerAvailable"])
        self.assertEqual(result["engine"]["model"]["format"], "safetensors")

    def test_native_compatibility_requires_resolvable_trainer_entrypoint(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = self._model(root)
            dataset = self._dataset(root)
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=self._environment()), \
                 patch.object(training, "resolve_native_training_entrypoint", side_effect=FileNotFoundError("trainer missing")):
                result = training.TrainingEngineRegistry.inspect_selected("", "", str(model), str(dataset), root)
        engine = result["engine"]
        self.assertFalse(engine["ready"])
        self.assertFalse(engine["trainerAvailable"])
        self.assertIn("trainer missing", engine["details"])
        self.assertTrue(engine["model"]["valid"])
        self.assertTrue(engine["dataset"]["valid"])

    def test_native_registry_rejects_unsupported_model_architecture(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = self._model(root, model_type="llama")
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=self._environment()):
                result = training.TrainingEngineRegistry.inspect_selected("", "", str(model), "", root)
        self.assertFalse(result["engine"]["ready"])
        self.assertEqual(result["engine"]["model"]["modelType"], "llama")

    def test_external_manifest_is_inspected_without_executing_script(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = self._model(root)
            script = root / "train.py"
            script.write_text("raise RuntimeError('must not execute during inspection')\n", encoding="utf-8")
            (root / "ASKOZERO_TRAINER.json").write_text(json.dumps({
                "schemaVersion": 1,
                "protocol": "asko.training.v1",
                "id": "test-engine",
                "name": "Test Engine",
                "entrypoint": "train.py",
                "methods": ["LoRA", "QLoRA"],
                "architectures": ["Qwen2ForCausalLM"],
                "modelFormats": ["safetensors"],
                "pythonPackages": ["torch"],
                "optimizers": ["AdamW"],
                "capabilities": {"qlora": True, "resume": True},
            }), encoding="utf-8")
            env = self._environment()
            env["packages"]["torch"]["available"] = True
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=env):
                dataset = self._dataset(root, 4)
                result = training.TrainingEngineRegistry.inspect_selected(str(script), "", str(model), str(dataset), root)
        self.assertEqual(result["engine"]["name"], "Test Engine")
        self.assertTrue(result["engine"]["manifestVerified"])
        self.assertTrue(result["engine"]["ready"])
        self.assertTrue(result["qlora"])
        self.assertEqual(result["optimizerChoices"], ["AdamW"])

    def test_external_manifest_cannot_escape_selected_engine_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            engine_dir = root / "engine"
            engine_dir.mkdir()
            script = engine_dir / "train.py"
            script.write_text("pass\n", encoding="utf-8")
            (engine_dir / "ASKOZERO_TRAINER.json").write_text(json.dumps({
                "schemaVersion": 1,
                "protocol": "asko.training.v1",
                "entrypoint": "../train.py",
                "methods": ["LoRA"],
                "architectures": ["*"],
                "modelFormats": ["*"],
            }), encoding="utf-8")
            with self.assertRaises(ValueError):
                training.read_external_trainer_manifest(script)

    def test_model_training_launcher_routes_empty_pipeline_to_native_engine(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            launcher = training.ModelTrainingLauncher(root, object())
            finished = threading.Event()
            calls = []

            def native(settings, log_cb=None):
                calls.append(settings)
                return 0

            with patch.object(training.ModelTrainingLauncher, "_launch_native_training", side_effect=native):
                self.assertTrue(launcher.launch_async(settings={"pipeline_path": "", "method": "LoRA"}, done_cb=lambda code: (calls.append(code), finished.set())))
                self.assertTrue(finished.wait(3))
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[-1], 0)


    def test_external_script_source_is_bounded_and_utf8_safe(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "train.py"
            script.write_bytes("# Обучение\nparser.add_argument('--epochs')\n".encode("utf-8"))
            self.assertIn("--epochs", training.read_training_pipeline_source(script))
            script.write_bytes(b"x" * (training.MAX_TRAINING_PIPELINE_SOURCE_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "16 MiB"):
                training.read_training_pipeline_source(script)

    def test_manifest_engine_is_not_ready_when_selected_model_path_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / "train.py"
            script.write_text("pass\n", encoding="utf-8")
            (root / "ASKOZERO_TRAINER.json").write_text(json.dumps({
                "schemaVersion": 1, "protocol": "asko.training.v1", "entrypoint": "train.py",
                "methods": ["LoRA"], "architectures": ["*"], "modelFormats": ["*"],
            }), encoding="utf-8")
            invalid_model = root / "missing-model"
            invalid_model.mkdir()
            env = self._environment()
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=env):
                result = training.TrainingEngineRegistry.inspect_selected(str(script), "", str(invalid_model), "", root)
        self.assertFalse(result["engine"]["ready"])
        self.assertFalse(result["engine"]["model"]["compatible"])



    def test_native_registry_is_not_ready_until_a_valid_dataset_is_selected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = self._model(root)
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=self._environment()):
                result = training.TrainingEngineRegistry.inspect_selected("", "", str(model), "", root)
        self.assertFalse(result["engine"]["ready"])
        self.assertFalse(result["engine"]["dataset"]["valid"])

    def test_manifest_engine_accepts_declared_gguf_with_valid_dataset(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "model.gguf"
            model.write_bytes(b"not-loaded-by-inspector")
            dataset = self._dataset(root, 3)
            script = root / "train.py"
            script.write_text("pass\n", encoding="utf-8")
            (root / "ASKOZERO_TRAINER.json").write_text(json.dumps({
                "schemaVersion": 1, "protocol": "asko.training.v1", "entrypoint": "train.py",
                "methods": ["LoRA"], "architectures": ["*"], "modelFormats": ["gguf"],
            }), encoding="utf-8")
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=self._environment()):
                result = training.TrainingEngineRegistry.inspect_selected(str(script), "", str(model), str(dataset), root)
        self.assertTrue(result["engine"]["ready"])
        self.assertEqual(result["engine"]["model"]["format"], "gguf")
        self.assertEqual(result["engine"]["dataset"]["examples"], 3)

    def test_manifest_engine_requires_a_valid_dataset(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = self._model(root)
            script = root / "train.py"
            script.write_text("pass\n", encoding="utf-8")
            (root / "ASKOZERO_TRAINER.json").write_text(json.dumps({
                "schemaVersion": 1, "protocol": "asko.training.v1", "entrypoint": "train.py",
                "methods": ["LoRA"], "architectures": ["Qwen2ForCausalLM"], "modelFormats": ["safetensors"],
            }), encoding="utf-8")
            with patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value=self._environment()):
                result = training.TrainingEngineRegistry.inspect_selected(str(script), "", str(model), "", root)
        self.assertFalse(result["engine"]["ready"])
        self.assertFalse(result["engine"]["dataset"]["valid"])

    def test_native_engine_launch_log_uses_localizable_worker_message_key(self):
        class FakeProcess:
            stdout = io.StringIO("")

            @staticmethod
            def wait():
                return 0

        with tempfile.TemporaryDirectory() as temp:
            launcher = training.ModelTrainingLauncher(Path(temp), object())
            messages = []
            with patch.object(training.subprocess, "Popen", return_value=FakeProcess()):
                result = launcher._run_cmd_stream(["fake-command"], Path(temp), "ASKOZERO Native Trainer", log_cb=messages.append)

        self.assertEqual(result, 0)
        self.assertEqual(len(messages), 1)
        event = json.loads(messages[0])
        self.assertEqual(event["protocol"], "asko.training.v1")
        self.assertEqual(event["type"], "log")
        self.assertEqual(event["messageKey"], "trainingNativeEngineLaunching")
        self.assertNotIn("Запуск", messages[0])

    def test_native_adapter_name_is_sanitized_before_output_directory_creation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "Qwen model"
            model.mkdir()
            dataset = self._dataset(root, 12)
            trainer = root / "native_lora_trainer.py"
            trainer.write_text("# test trainer\n", encoding="utf-8")
            launcher = training.ModelTrainingLauncher(root, object())
            captured = {}

            settings = {
                "base_model": str(model),
                "dataset_path": str(dataset),
                "training_python": "fake-python",
                "display_name": "Qwen 2.5 / 0.5B",
                "epochs": 1,
                "max_seq_len": 256,
                "batch_size": 2,
                "grad_accum": 1,
                "lr": 0.0002,
                "min_samples": 12,
                "val_ratio": 0.1,
                "seed": 42,
                "cpu": True,
                "gradient_checkpointing": True,
                "method": "LoRA",
                "optimizer": "auto",
            }

            with patch.object(training, "prepare_training_dataset_jsonl", return_value=str(dataset)), \
                 patch.object(training, "resolve_training_python", return_value="fake-python"), \
                 patch.object(training, "inspect_training_python", return_value={"available": True, "version": "3.11.9"}), \
                 patch.object(training, "inspect_native_training_engine", return_value={"ready": True, "model": {"modelType": "qwen2"}}), \
                 patch.object(training, "resolve_native_training_entrypoint", return_value=trainer), \
                 patch.object(launcher, "_run_cmd_stream", side_effect=lambda cmd, *args, **kwargs: captured.update(cmd=cmd) or 0):
                result = launcher._launch_native_training(settings)

            self.assertEqual(result, 0)
            command = captured["cmd"]
            output_dir = Path(command[command.index("--output-dir") + 1])
            self.assertEqual(output_dir.parent.name, "Qwen_2.5_0.5B")
            self.assertTrue(output_dir.is_dir())

    def test_native_trainer_is_resolved_from_pyinstaller_resource_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundle = root / "bundle"
            expected = bundle / "python" / "native_lora_trainer.py"
            expected.parent.mkdir(parents=True)
            expected.write_text("# bundled trainer\n", encoding="utf-8")
            with patch.object(training, "__file__", str(root / "training_runtime.py")), \
                 patch.object(training.sys, "_MEIPASS", str(bundle), create=True):
                self.assertEqual(training.resolve_native_training_entrypoint(), expected.resolve())

    def test_native_trainer_left_truncates_prompt_to_preserve_answer_tokens(self):
        from python.native_lora_trainer import encode_row

        class FakeTokenizer:
            chat_template = None
            def __call__(self, value, **kwargs):
                if value.endswith("assistant:"):
                    return {"input_ids": list(range(1, 11))}
                return {"input_ids": list(range(1, 16))}

        encoded = encode_row(FakeTokenizer(), {"prompt": "Long question", "completion": "Target answer"}, 6)
        self.assertEqual(encoded["input_ids"], [10, 11, 12, 13, 14, 15])
        self.assertEqual(encoded["labels"], [-100, 11, 12, 13, 14, 15])

    def test_native_checkpoints_require_safetensors_and_never_load_optimizer_pickle(self):
        source = (Path(__file__).resolve().parents[1] / "python" / "native_lora_trainer.py").read_text(encoding="utf-8")
        self.assertIn("adapter_model.safetensors", source)
        self.assertNotIn("torch.load", source)
        self.assertNotIn("optimizer.pt", source)

    def test_native_trainer_contains_local_only_load_and_adapter_artifacts(self):
        source = (Path(__file__).resolve().parents[1] / "python" / "native_lora_trainer.py").read_text(encoding="utf-8")
        self.assertIn("local_files_only=True", source)
        self.assertIn("get_peft_model", source)
        self.assertIn("checkpoint-epoch-", source)
        self.assertIn("training_report.json", source)
        self.assertIn("model_type != \"qwen2\"", source)


if __name__ == "__main__":
    unittest.main()
