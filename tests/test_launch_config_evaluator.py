import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import struct
from python.launch_config_evaluator import evaluate_launch_config, _estimate_llama_gpu_layer_split

class LaunchConfigEvaluatorTests(unittest.TestCase):
    def make_model(self, root):
        model = root / 'model-Q4_K_M.gguf'
        model.write_bytes(b'G' * (32 * 1024 * 1024))
        return model

    def test_evaluates_full_launch_config_without_legacy_planner(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            cfg = {'contextLength': 8192, 'engine': 'llama.cpp', 'flashAttention': 'on', 'fitMode': 'on', 'loadMode': 'mmap+mlock', 'kvCacheTypeK': 'q8_0', 'kvCacheTypeV': 'q4_0'}
            result = evaluate_launch_config(str(path), cfg, {'ramAvailableBytes': 8*1024**3, 'ramTotalBytes': 16*1024**3, 'vramTotalBytes': 8*1024**3, 'vramUsedBytes': 2*1024**3})
            self.assertEqual(result['evaluationEngine'], 'ASKOZERO Launch Config Evaluator')
            self.assertEqual(result['recommendedConfig']['kvCacheTypeK'], 'q8_0')
            self.assertIn('Flash Attention — on', result['explanation'])
            self.assertIn('warnings', result)

    def test_missing_vram_and_ram_are_reported_not_crashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            with patch('python.launch_config_evaluator._memory_bytes', return_value=(0, 0)):
                result = evaluate_launch_config(str(path), {}, {})
            self.assertIsNone(result['availableVramGb'])
            self.assertIsNone(result['availableRamGb'])
            self.assertEqual(result['recommendedRoute'], 'Ресурсы не определены')
            self.assertTrue(any('VRAM' in item for item in result['warnings']))

    def test_reads_safetensors_directory_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'model.safetensors').write_bytes(b'x'*(8*1024*1024))
            (root/'config.json').write_text(json.dumps({'architectures':['LlamaForCausalLM'],'hidden_size':4096,'num_hidden_layers':32,'num_attention_heads':32,'num_key_value_heads':8}))
            result=evaluate_launch_config(str(root), {'contextLength':4096,'kvCacheTypeK':'f16','kvCacheTypeV':'q8_0'}, {'ramAvailableBytes':16*1024**3,'ramTotalBytes':32*1024**3})
            self.assertEqual(result['format'],'SafeTensors')
            self.assertIsNotNone(result['estimatedKvCacheGb'])
            self.assertEqual(result['architecture'],'LlamaForCausalLM')


    @staticmethod
    def write_gguf(path, metadata):
        """Write a minimal GGUF v3 header for focused metadata regression tests."""
        def string(value):
            encoded = value.encode("utf-8")
            return struct.pack("<Q", len(encoded)) + encoded

        encoded_entries = []
        for key, value_type, value in metadata:
            entry = string(key) + struct.pack("<I", value_type)
            if value_type == 8:
                entry += string(value)
            elif value_type == 4:
                entry += struct.pack("<I", value)
            elif value_type == 12:
                entry += struct.pack("<d", value)
            else:
                raise AssertionError(f"Unsupported test GGUF type: {value_type}")
            encoded_entries.append(entry)
        header = b"GGUF" + struct.pack("<IQQ", 3, 0, len(encoded_entries))
        path.write_bytes(header + b"".join(encoded_entries))

    def test_gguf_gqa_kv_cache_uses_query_head_dimension_and_reads_float64(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Llama-8B-Q5_K_M.gguf"
            self.write_gguf(path, [
                ("general.architecture", 8, "llama"),
                ("general.name", 8, "Test Llama 8B"),
                ("llama.test.float64", 12, 1.25),
                ("llama.block_count", 4, 32),
                ("llama.attention.head_count", 4, 32),
                ("llama.attention.head_count_kv", 4, 8),
                ("llama.embedding_length", 4, 4096),
            ])
            result = evaluate_launch_config(
                str(path), {"contextLength": 4096, "kvCacheTypeK": "f16", "kvCacheTypeV": "f16"},
                {"ramAvailableBytes": 16 * 1024**3, "ramTotalBytes": 32 * 1024**3},
            )
            # 32 layers * 8 KV heads * 128 dims * 4096 tokens * 4 bytes = 512 MiB.
            self.assertEqual(result["estimatedKvCacheGb"], 0.5)
            self.assertEqual(result["architecture"], "llama")
            self.assertEqual(result["architectureType"], "Dense (MoE не обнаружена в metadata)")
            self.assertEqual(result["modelName"], "Test Llama 8B")
            self.assertEqual(result["metadataSource"], "GGUF metadata")

    def test_gguf_moe_architecture_is_not_mislabeled_dense(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "Qwen-MoE-Q4_K_M.gguf"
            self.write_gguf(path, [
                ("general.architecture", 8, "qwen3moe"),
                ("qwen3moe.block_count", 4, 48),
                ("qwen3moe.attention.head_count", 4, 32),
                ("qwen3moe.attention.head_count_kv", 4, 8),
                ("qwen3moe.embedding_length", 4, 4096),
                ("qwen3moe.expert_count", 4, 128),
            ])
            result = evaluate_launch_config(str(path), {}, {"ramAvailableBytes": 8 * 1024**3})
            self.assertEqual(result["architectureType"], "MoE")
            self.assertEqual(result["expertCount"], 128)

    def test_reported_windows_vram_is_not_falsely_treated_as_free_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(str(path), {}, {
                "ramAvailableBytes": 16 * 1024**3,
                "reportedVramTotalBytes": 4095 * 1024**2,
                "reportedVramMayBeTruncated": True,
                "gpuName": "AMD Radeon RX 580 Series",
                "gpuMemoryNote": "Windows CIM value may be truncated.",
                "cpuPhysicalCores": 6,
                "cpuLogicalCores": 12,
                "cpuLoadPercent": 23.5,
            })
            self.assertEqual(result["gpuName"], "AMD Radeon RX 580 Series")
            self.assertEqual(result["reportedVramTotalGb"], 4.0)
            self.assertIsNone(result["availableVramGb"])
            self.assertTrue(result["reportedVramMayBeTruncated"])
            self.assertEqual(result["cpuPhysicalCores"], 6)
            self.assertEqual(result["cpuLoadPercent"], 23.5)
            self.assertEqual(result["recommendedRoute"], "CPU — предварительно")

    def test_unknown_kv_cache_is_not_silently_counted_as_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path), {"contextLength": 4096},
                {"ramAvailableBytes": 16 * 1024**3, "ramTotalBytes": 32 * 1024**3},
            )
            self.assertIsNone(result["estimatedKvCacheGb"])
            self.assertIsNone(result["estimatedRamGb"])
            self.assertIsNone(result["estimatedVramGb"])
            self.assertGreater(result["estimatedRamBaseGb"], 0)
            self.assertEqual(result["recommendedRoute"], "CPU — предварительно")
            self.assertEqual(result["status"], "slow")

    def test_cpu_only_profile_does_not_recommend_gpu_when_vram_is_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path), {"gpuLayers": 0, "kvOffload": True},
                {"ramAvailableBytes": 16 * 1024**3, "vramAvailableBytes": 8 * 1024**3,
                 "vramTotalBytes": 8 * 1024**3, "vramUsedBytes": 0},
            )
            self.assertIn("CPU", result["recommendedRoute"])
            self.assertNotIn("GPU", result["recommendedRoute"])
            self.assertFalse(result["recommendedConfig"]["kvOffload"])
            self.assertTrue(any("GPU Layers = 0" in item for item in result["warnings"]))

    def test_requested_gpu_offload_is_not_hidden_by_available_cpu_ram(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path), {"gpuLayers": -1, "computeDevice": "Vulkan0"},
                {"ramAvailableBytes": 16 * 1024**3},
            )
            self.assertEqual(result["recommendedRoute"], "GPU offload — VRAM неизвестна")
            self.assertTrue(any("Vulkan0" in item for item in result["warnings"]))
            self.assertEqual(result["recommendedConfig"]["gpuLayers"], -1)

    def test_kv_offload_changes_which_memory_estimate_includes_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.safetensors").write_bytes(b"x" * (8 * 1024 * 1024))
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"], "hidden_size": 4096,
                "num_hidden_layers": 32, "num_attention_heads": 32,
                "num_key_value_heads": 8,
            }), encoding="utf-8")
            telemetry = {"ramAvailableBytes": 16 * 1024**3, "vramAvailableBytes": 8 * 1024**3,
                         "vramTotalBytes": 8 * 1024**3, "vramUsedBytes": 0}
            gpu_cache = evaluate_launch_config(str(root), {"gpuLayers": -1, "kvOffload": True}, telemetry)
            cpu_cache = evaluate_launch_config(str(root), {"gpuLayers": -1, "kvOffload": False}, telemetry)
            self.assertEqual(gpu_cache["estimatedRamGb"], gpu_cache["estimatedRamBaseGb"])
            self.assertGreater(gpu_cache["estimatedVramGb"], gpu_cache["estimatedVramBaseGb"])
            self.assertGreater(cpu_cache["estimatedRamGb"], cpu_cache["estimatedRamBaseGb"])
            self.assertEqual(cpu_cache["estimatedVramGb"], cpu_cache["estimatedVramBaseGb"])

    def test_moe_gpu_cache_is_included_in_vram_estimate_only_for_moe_gpu_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.safetensors").write_bytes(b"x" * (8 * 1024 * 1024))
            (root / "config.json").write_text(json.dumps({
                "architectures": ["Qwen3MoeForCausalLM"],
                "model_type": "qwen3_moe",
                "hidden_size": 4096,
                "num_hidden_layers": 32,
                "num_attention_heads": 32,
                "num_key_value_heads": 8,
                "num_local_experts": 128,
            }), encoding="utf-8")
            telemetry = {"ramAvailableBytes": 16 * 1024**3, "vramAvailableBytes": 16 * 1024**3,
                         "vramTotalBytes": 16 * 1024**3, "vramUsedBytes": 0}
            no_cache = evaluate_launch_config(
                str(root), {"gpuLayers": -1, "moeCacheMiB": 0}, telemetry
            )
            gpu_cache = evaluate_launch_config(
                str(root), {"gpuLayers": -1, "moeCacheMiB": 512}, telemetry
            )
            cpu_only = evaluate_launch_config(
                str(root), {"gpuLayers": 0, "moeCacheMiB": 512}, telemetry
            )
            self.assertEqual(no_cache["architectureType"], "MoE")
            self.assertAlmostEqual(gpu_cache["estimatedVramGb"] - no_cache["estimatedVramGb"], 0.5, places=2)
            self.assertAlmostEqual(gpu_cache["estimatedVramBaseGb"] - no_cache["estimatedVramBaseGb"], 0.5, places=2)
            self.assertEqual(cpu_only["estimatedVramGb"], cpu_only["estimatedVramBaseGb"])
            self.assertTrue(any("GPU Layers = 0" in item for item in cpu_only["warnings"]))

    def test_auto_device_name_does_not_claim_a_specific_gpu_was_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path), {"gpuLayers": -1, "computeDevice": "auto"},
                {"ramAvailableBytes": 16 * 1024**3},
            )
            self.assertFalse(any("Запрошено устройство GPU" in item for item in result["warnings"]))

    def test_conflicting_cpu_moe_modes_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.safetensors").write_bytes(b"x" * (8 * 1024 * 1024))
            (root / "config.json").write_text(json.dumps({
                "architectures": ["Qwen3MoeForCausalLM"], "num_local_experts": 64,
            }), encoding="utf-8")
            result = evaluate_launch_config(
                str(root), {"cpuMoe": True, "cpuMoeLayers": 4},
                {"ramAvailableBytes": 16 * 1024**3},
            )
            self.assertTrue(any("взаимоисключающие" in item for item in result["warnings"]))

    def test_non_moe_profile_does_not_count_moe_gpu_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            telemetry = {"ramAvailableBytes": 16 * 1024**3, "vramAvailableBytes": 16 * 1024**3,
                         "vramTotalBytes": 16 * 1024**3, "vramUsedBytes": 0}
            baseline = evaluate_launch_config(str(path), {"gpuLayers": -1}, telemetry)
            with_cache = evaluate_launch_config(str(path), {"gpuLayers": -1, "moeCacheMiB": 512}, telemetry)
            self.assertEqual(with_cache["estimatedVramGb"], baseline["estimatedVramGb"])
            self.assertTrue(any("не распознана как MoE" in item for item in with_cache["warnings"]))

    def test_context_limit_warning_and_invalid_context_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.safetensors").write_bytes(b"x" * (8 * 1024 * 1024))
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"],
                "hidden_size": 4096,
                "num_hidden_layers": 32,
                "num_attention_heads": 32,
                "num_key_value_heads": 8,
                "max_position_embeddings": 8192,
            }), encoding="utf-8")
            result = evaluate_launch_config(
                str(root), {"contextLength": "invalid"},
                {"ramAvailableBytes": 16 * 1024**3},
            )
            self.assertEqual(result["contextLength"], 4096)
            self.assertEqual(result["modelContextLimit"], 8192)
            result = evaluate_launch_config(
                str(root), {"contextLength": 16384},
                {"ramAvailableBytes": 16 * 1024**3},
            )
            self.assertTrue(any("выше заявленного моделью" in item for item in result["warnings"]))

    def test_invalid_path_has_actionable_error(self):
        with self.assertRaises(FileNotFoundError):
            evaluate_launch_config('/path/that/does/not/exist', {}, {})



    def test_multiple_gguf_quantizations_in_one_folder_are_not_summed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model-Q4_K_M.gguf").write_bytes(b"A" * 1024)
            (root / "model-Q8_0.gguf").write_bytes(b"B" * 2048)
            with self.assertRaisesRegex(ValueError, "несколько отдельных файлов моделей"):
                evaluate_launch_config(str(root), {}, {"ramAvailableBytes": 8 * 1024**3})

    def test_complete_sharded_model_is_counted_but_missing_shards_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "model-00001-of-00002.safetensors"
            first.write_bytes(b"A" * 1024)
            with self.assertRaisesRegex(ValueError, "неполный"):
                evaluate_launch_config(str(root), {}, {"ramAvailableBytes": 8 * 1024**3})
            second = root / "model-00002-of-00002.safetensors"
            second.write_bytes(b"B" * 2048)
            result = evaluate_launch_config(
                str(root), {"gpuLayers": 0}, {"ramAvailableBytes": 8 * 1024**3}
            )
            self.assertEqual(result["modelSizeGb"], round(3072 / 1024**3, 2))
            self.assertEqual(result["format"], "SafeTensors")

    def test_directory_evaluation_ignores_nested_unrelated_model_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            primary = root / "model-Q4_K_M.gguf"
            primary.write_bytes(b"A" * (8 * 1024 * 1024))
            nested = root / "other-model"
            nested.mkdir()
            (nested / "model.safetensors").write_bytes(b"B" * (32 * 1024 * 1024))
            result = evaluate_launch_config(
                str(root), {"gpuLayers": 0}, {"ramAvailableBytes": 16 * 1024**3}
            )
            self.assertEqual(result["modelSizeGb"], round((8 * 1024 * 1024) / 1024**3, 2))
            self.assertEqual(result["format"], "GGUF")

    def test_ambiguous_nested_model_directories_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("model-a", "model-b"):
                folder = root / name
                folder.mkdir()
                (folder / "model.safetensors").write_bytes(b"weights")
            with self.assertRaisesRegex(ValueError, "нескольких отдельных каталогах"):
                evaluate_launch_config(str(root), {}, {"ramAvailableBytes": 8 * 1024**3})

    def test_nested_symlink_weight_is_never_followed(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            external = Path(outside) / "external.safetensors"
            external.write_bytes(b"external weights")
            nested = root / "model"
            nested.mkdir()
            try:
                (nested / "linked.safetensors").symlink_to(external)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation is not available on this platform")
            with self.assertRaises(ValueError):
                evaluate_launch_config(str(root), {}, {"ramAvailableBytes": 8 * 1024**3})

    def test_gguf_metadata_reader_obeys_total_read_budget_and_keeps_safe_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "oversized-metadata.gguf"
            def string(value):
                encoded = value.encode("utf-8")
                return struct.pack("<Q", len(encoded)) + encoded

            entries = []
            entries.append(string("general.architecture") + struct.pack("<I", 8) + string("llama"))
            # Each individual string stays below the per-value limit, while the
            # cumulative declared metadata exceeds the total 16 MiB read budget.
            large_value = "x" * (1024 * 1024)
            for index in range(20):
                entries.append(
                    string(f"llama.extra_{index:02d}")
                    + struct.pack("<I", 8)
                    + string(large_value)
                )
            path.write_bytes(b"GGUF" + struct.pack("<IQQ", 3, 0, len(entries)) + b"".join(entries))
            result = evaluate_launch_config(
                str(path), {"gpuLayers": 0}, {"ramAvailableBytes": 8 * 1024**3}
            )
            self.assertEqual(result["architecture"], "llama")
            self.assertEqual(result["metadataSource"], "GGUF metadata")
            self.assertEqual(result["modelName"], None)


    def test_invalid_engine_settings_are_normalized_and_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path),
                {
                    "gpuLayers": 0,
                    "kvCacheTypeK": "not-a-cache-type",
                    "kvCacheTypeV": "unknown",
                    "fitMode": "surprise",
                    "loadMode": "invalid-mode",
                    "flashAttention": "maybe",
                },
                {"ramAvailableBytes": 8 * 1024**3},
            )
            recommended = result["recommendedConfig"]
            self.assertEqual(recommended["kvCacheTypeK"], "f16")
            self.assertEqual(recommended["kvCacheTypeV"], "f16")
            self.assertEqual(recommended["fitMode"], "auto")
            self.assertEqual(recommended["loadMode"], "auto")
            self.assertEqual(recommended["flashAttention"], "auto")
            self.assertIn("settings", result["warningCodes"])
            invalid_setting_warnings = [
                warning for warning in result["warnings"]
                if any(marker in warning for marker in (
                    "KV-cache K содержит", "KV-cache V содержит",
                    "Режим подгонки содержит", "Режим загрузки содержит",
                    "Flash Attention содержит",
                ))
            ]
            self.assertEqual(len(invalid_setting_warnings), 5)

    def test_malformed_numeric_and_boolean_settings_are_not_coerced_truthily(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path),
                {
                    "contextLength": 1024.5,
                    "gpuLayers": True,
                    "kvOffload": "false",
                    "cpuMoe": "false",
                },
                {"ramAvailableBytes": 8 * 1024**3},
            )
            recommended = result["recommendedConfig"]
            self.assertEqual(result["contextLength"], 4096)
            self.assertEqual(recommended["gpuLayers"], 0)
            self.assertFalse(recommended["kvOffload"])
            self.assertFalse(recommended["cpuMoe"])
            self.assertIn("settings", result["warningCodes"])
            self.assertTrue(any("Длина контекста содержит некорректное значение" in item for item in result["warnings"]))
            self.assertTrue(any("GPU Layers содержит некорректное значение" in item for item in result["warnings"]))
            self.assertTrue(any("KV-cache offload содержит некорректное значение" in item for item in result["warnings"]))
            self.assertTrue(any("Режим CPU MoE содержит некорректное значение" in item for item in result["warnings"]))

    def test_untrusted_model_dimensions_and_nonfinite_telemetry_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.safetensors").write_bytes(b"x" * (8 * 1024 * 1024))
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"],
                "hidden_size": 10**100,
                "num_hidden_layers": 32,
                "num_attention_heads": 32,
                "num_key_value_heads": 8,
            }), encoding="utf-8")
            result = evaluate_launch_config(
                str(root), {"gpuLayers": 0}, {
                    "ramAvailableBytes": 8 * 1024**3,
                    "cpuLoadPercent": float("nan"),
                    "cpuFrequencyGhz": float("inf"),
                }
            )
            self.assertIsNone(result["estimatedKvCacheGb"])
            self.assertIsNone(result["cpuLoadPercent"])
            self.assertIsNone(result["cpuFrequencyGhz"])
            self.assertTrue(any("KV-cache не рассчитан" in warning for warning in result["warnings"]))

    def test_oversized_model_config_is_not_loaded_into_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.safetensors").write_bytes(b"x" * 1024)
            config = root / "config.json"
            config.write_text('{"architectures":["LlamaForCausalLM"],"padding":"' + ('x' * (4 * 1024 * 1024)) + '"}', encoding="utf-8")
            result = evaluate_launch_config(
                str(root), {"gpuLayers": 0}, {"ramAvailableBytes": 8 * 1024**3}
            )
            self.assertEqual(result["architectureTypeCode"], "unknown")
            self.assertEqual(result["metadataSource"], "Размер файлов")

    def test_runtime_contract_exposes_language_neutral_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path),
                {'contextLength': 4096, 'engine': 'llama.cpp', 'gpuLayers': 0},
                {'ramAvailableBytes': 16 * 1024**3, 'ramTotalBytes': 32 * 1024**3},
            )
            self.assertIn(result['routeCode'], {'cpu', 'gpu', 'hybrid', 'unknown'})
            self.assertIn(result['statusCode'], {'acceptable', 'slow', 'not_fit'})
            self.assertEqual(result['explanationCode'], 'resource_estimate_v1')
            self.assertIn(result['metadataSourceCode'], {'gguf', 'config_json', 'file_size'})
            self.assertIn(result['architectureTypeCode'], {'dense', 'moe', 'unknown'})
            self.assertIsInstance(result['warningCodes'], list)
            self.assertTrue(set(result['warningCodes']).issubset({'settings', 'memory', 'backend', 'moe', 'context', 'metadata', 'format'}))



    def test_gguf_header_file_type_overrides_stale_filename_quantization(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mislabelled-Q8_0.gguf"
            self.write_gguf(path, [
                ("general.architecture", 8, "llama"),
                ("general.file_type", 4, 15),
                ("llama.block_count", 4, 32),
                ("llama.attention.head_count", 4, 32),
                ("llama.attention.head_count_kv", 4, 8),
                ("llama.embedding_length", 4, 4096),
            ])
            result = evaluate_launch_config(str(path), {"engine": "llama_cpp"}, {"ramAvailableBytes": 16 * 1024**3})
            self.assertEqual(result["quantization"], "Q4_K_M")


    def test_recommendations_are_hardware_derived_and_not_copied_from_current_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path),
                {"contextLength": 8192, "threads": 2, "threadsBatch": 1, "batchSize": 64, "ubatchSize": 32, "gpuLayers": 0, "engine": "llama_cpp"},
                {"ramAvailableBytes": 24 * 1024**3, "ramTotalBytes": 32 * 1024**3,
                 "cpuLogicalCores": 12, "cpuPhysicalCores": 6, "gpuName": "Test GPU"},
            )
            preset = result["recommendedConfig"]
            self.assertEqual(preset["threads"], 5)
            self.assertEqual(preset["threadsBatch"], 12)
            self.assertEqual(preset["batchSize"], 512)
            self.assertEqual(preset["ubatchSize"], 128)
            self.assertEqual(preset["gpuLayers"], -1)
            self.assertEqual(preset["contextLength"], 8192)
            self.assertFalse(preset["benchmarked"])
            self.assertEqual(preset["flashAttention"], "auto")
            self.assertEqual(preset["loadMode"], "auto")

    def test_recommendation_scales_batch_for_large_context_and_high_cpu_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(path),
                {"contextLength": 32768, "engine": "llama_cpp", "gpuLayers": 0},
                {"ramAvailableBytes": 24 * 1024**3, "cpuLogicalCores": 16,
                 "cpuPhysicalCores": 8, "cpuLoadPercent": 92.0},
            )
            preset = result["recommendedConfig"]
            self.assertEqual(preset["threads"], 5)
            self.assertEqual(preset["threadsBatch"], 15)
            self.assertEqual(preset["batchSize"], 128)
            self.assertEqual(preset["ubatchSize"], 32)
            self.assertFalse(preset["benchmarked"])

    def test_recommendation_respects_model_context_limit_and_uses_cpu_when_gpu_is_known_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.safetensors").write_bytes(b"x" * (8 * 1024 * 1024))
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"], "max_position_embeddings": 4096
            }), encoding="utf-8")
            result = evaluate_launch_config(
                str(root), {"contextLength": 8192, "engine": "llama_cpp", "gpuLayers": 0},
                {"ramAvailableBytes": 8 * 1024**3, "ramTotalBytes": 16 * 1024**3, "cpuPhysicalCores": 4},
            )
            preset = result["recommendedConfig"]
            self.assertEqual(preset["contextLength"], 4096)
            self.assertEqual(preset["gpuLayers"], 0)
            self.assertFalse(preset["kvOffload"])
            self.assertEqual(preset["batchSize"], 256)
            self.assertEqual(preset["ubatchSize"], 64)



    def test_partial_gpu_offload_recommends_a_bounded_layer_split_when_ram_and_vram_are_known(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "Llama-35B-Q4_K_M.gguf"
            # Sparse file keeps the test fast while exercising real file-size estimates.
            with model.open("wb") as handle:
                handle.truncate(12 * 1024**3)
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"],
                "hidden_size": 4096,
                "num_hidden_layers": 32,
                "num_attention_heads": 32,
                "num_key_value_heads": 8,
                "max_position_embeddings": 32768,
            }), encoding="utf-8")
            result = evaluate_launch_config(
                str(model),
                {"engine": "llama.cpp", "contextLength": 4096, "gpuLayers": -1, "kvOffload": True},
                {
                    "ramAvailableBytes": 64 * 1024**3,
                    "ramTotalBytes": 64 * 1024**3,
                    "vramTotalBytes": 12 * 1024**3,
                    "vramUsedBytes": 3 * 1024**3,
                    "gpuName": "Test CUDA GPU",
                },
            )
            split = result["memorySplitEstimate"]
            self.assertIsNotNone(split)
            self.assertGreater(split["gpuLayers"], 0)
            self.assertLess(split["gpuLayers"], 32)
            self.assertEqual(split["gpuLayers"] + split["cpuLayers"], 32)
            self.assertTrue(split["canFit"])
            self.assertEqual(result["recommendedConfig"]["gpuLayers"], split["gpuLayers"])
            self.assertEqual(result["recommendedRoute"], "GPU + CPU offload — предварительно")

    def test_partial_gpu_offload_does_not_invent_layers_without_free_vram_or_ram(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "Llama-Q4_K_M.gguf"
            model.write_bytes(b"G" * (8 * 1024 * 1024))
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"], "num_hidden_layers": 32,
                "hidden_size": 4096, "num_attention_heads": 32, "num_key_value_heads": 8,
            }), encoding="utf-8")
            result = evaluate_launch_config(str(model), {"engine": "llama.cpp"}, {"gpuName": "Unknown GPU"})
            self.assertIsNone(result["memorySplitEstimate"])
            self.assertEqual(result["recommendedConfig"]["gpuLayers"], -1)


    def test_partial_gpu_offload_uses_the_configured_kv_cache_location(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "Llama-Q4_K_M.gguf"
            with model.open("wb") as handle:
                handle.truncate(8 * 1024**3)
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"], "num_hidden_layers": 32,
                "hidden_size": 4096, "num_attention_heads": 32, "num_key_value_heads": 8,
            }), encoding="utf-8")
            telemetry = {
                "ramAvailableBytes": 32 * 1024**3, "ramTotalBytes": 64 * 1024**3,
                "vramTotalBytes": 8 * 1024**3, "vramUsedBytes": 1 * 1024**3,
                "gpuName": "Test CUDA GPU",
            }
            gpu_cache = evaluate_launch_config(str(model), {"engine": "llama.cpp", "kvOffload": True}, telemetry)
            cpu_cache = evaluate_launch_config(str(model), {"engine": "llama.cpp", "kvOffload": False}, telemetry)
            self.assertIsNotNone(gpu_cache["memorySplitEstimate"])
            self.assertIsNotNone(cpu_cache["memorySplitEstimate"])
            gpu_split = gpu_cache["memorySplitEstimate"]
            cpu_split = cpu_cache["memorySplitEstimate"]
            self.assertGreater(gpu_split["estimatedVramGb"], 0)
            # With partial offload, the cache follows per-layer device placement:
            # some KV belongs to GPU layers and the rest remains in host RAM.
            self.assertGreater(gpu_split["gpuLayers"], 0)
            self.assertGreater(gpu_split["cpuLayers"], 0)
            self.assertGreater(gpu_split["kvCacheGpuMb"], 0)
            self.assertGreater(gpu_split["kvCacheCpuMb"], 0)
            self.assertEqual(cpu_split["kvCacheGpuMb"], 0)
            self.assertGreater(cpu_split["kvCacheCpuMb"], 0)
            self.assertAlmostEqual(
                gpu_split["kvCacheGpuMb"] + gpu_split["kvCacheCpuMb"],
                cpu_split["kvCacheCpuMb"],
                delta=0.2,
            )

    def test_partial_gpu_offload_splits_kv_cache_proportionally_to_layer_devices(self):
        gib = 1024 ** 3
        split = _estimate_llama_gpu_layer_split(
            weights_working_set_bytes=10 * gib,
            layer_count=10,
            vram_available_bytes=4 * gib,
            ram_available_bytes=32 * gib,
            kv_cache_bytes=1 * gib,
            kv_offload=True,
        )
        self.assertIsNotNone(split)
        self.assertGreater(split["gpuLayers"], 0)
        self.assertLess(split["gpuLayers"], 10)
        self.assertAlmostEqual(
            split["kvCacheGpuBytes"] / gib,
            split["gpuLayers"] / 10,
            delta=1 / 10**6,
        )
        self.assertAlmostEqual(
            split["kvCacheCpuBytes"] / gib,
            split["cpuLayers"] / 10,
            delta=1 / 10**6,
        )

    def test_partial_gpu_offload_with_kv_offload_disabled_keeps_all_cache_on_cpu(self):
        gib = 1024 ** 3
        split = _estimate_llama_gpu_layer_split(
            weights_working_set_bytes=10 * gib,
            layer_count=10,
            vram_available_bytes=4 * gib,
            ram_available_bytes=32 * gib,
            kv_cache_bytes=1 * gib,
            kv_offload=False,
        )
        self.assertIsNotNone(split)
        self.assertEqual(split["kvCacheGpuBytes"], 0)
        self.assertEqual(split["kvCacheCpuBytes"], gib)

    def test_partial_gpu_offload_marks_model_not_fit_when_cpu_ram_is_insufficient(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "Llama-35B-Q4_K_M.gguf"
            with model.open("wb") as handle:
                handle.truncate(12 * 1024**3)
            (root / "config.json").write_text(json.dumps({
                "architectures": ["LlamaForCausalLM"], "hidden_size": 4096,
                "num_hidden_layers": 32, "num_attention_heads": 32,
                "num_key_value_heads": 8, "max_position_embeddings": 32768,
            }), encoding="utf-8")
            result = evaluate_launch_config(
                str(model), {"engine": "llama.cpp", "contextLength": 4096, "gpuLayers": -1},
                {"ramAvailableBytes": 2 * 1024**3, "ramTotalBytes": 8 * 1024**3,
                 "vramTotalBytes": 12 * 1024**3, "vramUsedBytes": 0, "gpuName": "Test GPU"},
            )
            self.assertIsNotNone(result["memorySplitEstimate"])
            self.assertFalse(result["memorySplitEstimate"]["canFit"])
            self.assertEqual(result["status"], "not_fit")
            self.assertEqual(result["routeCode"], "not_fit")
            self.assertEqual(result["recommendedConfig"]["recommendedRoute"], "not_fit")

    def test_explicit_gpu_device_is_not_silently_replaced_by_cpu_when_vram_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = self.make_model(Path(tmp))
            result = evaluate_launch_config(
                str(model), {"engine": "unknown", "gpuLayers": -1, "computeDevice": "Vulkan0"},
                {"ramAvailableBytes": 16 * 1024**3},
            )
            self.assertEqual(result["recommendedConfig"]["gpuLayers"], -1)
            self.assertEqual(result["recommendedRoute"], "GPU offload — VRAM неизвестна")


if __name__ == '__main__': unittest.main()
