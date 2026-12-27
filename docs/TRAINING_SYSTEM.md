# ASKOZERO Training System (Build 76)

## Design

The training feature stays inside one compact workflow:

- `ModelTrainingLauncher` is the Training Manager. It owns task lifecycle, process output and stop handling.
- `TrainingEngineRegistry` inspects the built-in trainer or one explicitly selected external Python trainer. It does not recursively scan drives or execute scripts during inspection.
- `native_lora_trainer.py` is the single built-in training engine in v1. It supports local Hugging Face `Qwen2ForCausalLM` / `model_type=qwen2` models and LoRA. It does not claim support for QLoRA, full fine-tuning, vision models, GGUF, or arbitrary architectures.
- Dataset inspection is bounded (256 MiB and 50,000 rows), validates JSON array/object and JSONL chat, prompt/completion, query/response, or Alpaca instruction/input/output records, and rejects malformed rows before launch. The existing chat/media collection controls are not yet automatically exported into the Native Trainer dataset; choose a `.json` or `.jsonl` file, or create the built-in demo set. JSON documents are normalized to a unique JSONL working copy under `Training/PreparedDatasets` before the trainer runs; the original file is not modified.

The native trainer uses the Python runtime bundled with ASKOZERO. The first explicit compatibility check with a local Qwen2 model and a dataset selected installs pinned ML packages into `<selected-workspace>/Training/Runtime/site-packages`. This managed environment does not require a separate `training_env`, system Python, or PATH changes. The first preparation needs internet access and at least 4 GB of free space in the selected data workspace.

## Native Training file selection (Build 76)

The model-folder, optional external-script, and dataset controls share one native selection path implemented by the Tauri Rust `pick_training_path` command. It uses `tauri_plugin_dialog::FileDialogBuilder`, attaches the picker to the ASKOZERO main window, shows a localized title, and reopens near the previous selection.

- Model: select the Hugging Face model folder itself (the folder containing `config.json`, weights and tokenizer). The picker selects a directory, not `model.safetensors` as a file.
- External trainer: select an existing `.py` or `.pyw` script. This is optional; leave it empty for the built-in Native Trainer.
- Dataset: select an existing `.json` or `.jsonl` file. JSON arrays/objects are normalized into a new workspace JSONL file before training; JSONL is used directly.
- Canceling any picker leaves its previous value unchanged. After each selection, the corresponding value is persisted and the compatibility inspection reruns with that new value.

## First native test

1. Use the native model-folder picker to select a local Hugging Face Qwen2 model folder.
2. Leave the external script path empty to select `ASKOZERO Native Trainer`.
3. Use **Create test dataset** to create a new, non-overwriting 12-row JSONL dataset in `Training/Datasets`, or select a `.json` / `.jsonl` file with the native dataset picker.
4. Check compatibility. The registry reports Python packages, model architecture, device and dataset validity.
5. Start training. The test preset uses one epoch, sequence length 256, batch size 1, CPU mode and LoRA.
6. The adapter and per-epoch checkpoint are written under `Training/Adapters/<model-name>/<run-id>/`. Resuming restores adapter weights and continues with a fresh AdamW optimizer in v1; optimizer state is deliberately not loaded from pickle files.
7. `training_report.json` records the base model path, method, device and run summary. The base model files are never modified.

Native Trainer v1 only trains LoRA adapters for local Qwen2-family Hugging Face models. Other architectures or methods require a compatible external engine. Unsupported capabilities are not presented as available.

## External engine protocol

A user selects a `.py`/`.pyw` entrypoint. Inspection reads the script and an optional sibling `ASKOZERO_TRAINER.json`; it does not execute the script. A manifest is recommended:

```json
{
  "schemaVersion": 1,
  "protocol": "asko.training.v1",
  "id": "example-trainer",
  "name": "Example Trainer",
  "entrypoint": "train.py",
  "methods": ["LoRA"],
  "architectures": ["Qwen2ForCausalLM", "qwen2"],
  "modelFormats": ["safetensors", "pytorch-bin"],
  "pythonPackages": ["torch", "transformers", "peft"],
  "optimizers": ["AdamW"],
  "capabilities": {"qlora": false, "resume": true}
}
```

When launched, the script receives `--askozero-job <absolute-json-path>`. The job contains `model`, `dataset`, `method`, `optimizer`, `parameters`, `resumeCheckpoint`, and `outputDirectory`. Package names in `pythonPackages` are checked in the selected Python environment. `methods`, architecture names, model formats and the normalized JSONL dataset are checked before launch.

An external engine can emit one JSON object per stdout line:

```json
{"protocol":"asko.training.v1","type":"log","message":"Preparing model"}
{"protocol":"asko.training.v1","type":"progress","progress":25,"message":"Epoch 1"}
{"protocol":"asko.training.v1","type":"metric","name":"loss","value":1.23}
{"protocol":"asko.training.v1","type":"checkpoint","path":"C:/output/checkpoint-1"}
```

Supported event types are `log`, `warning`, `error`, `progress`, `metric` and `checkpoint`. Metric names are allow-listed (`loss`, `eval_loss`, `learning_rate`, `grad_norm`). A successful engine must also exit with code 0; process exit status remains authoritative. Scripts without a manifest remain available through the restricted legacy argparse path and are marked as not runtime-verified.

## Safety and scope

- Inspection never executes an external script and never installs dependencies.
- External discovery is opt-in: only the selected entrypoint is inspected, avoiding unbounded drive scans.
- Native training accepts validated `.json` and `.jsonl` datasets, normalizes JSON documents to a working JSONL copy, bounds input size/row count and checks numeric training limits. JSON array/object and JSONL records can use `messages`, `prompt`/`completion`, `query`/`response`, `user`/`assistant`, or Alpaca `instruction`/`input`/`output` fields.
- Training writes a new adapter/checkpoint directory. It does not overwrite the base model.
- Native v1 uses LoRA and AdamW; unsupported methods are rejected before process launch.
- Cancellation stops the training worker process tree through the existing task lifecycle.

## Smart Training Resource Discovery (Build 77)

The Training page now offers an explicit, opt-in resource search. The user chooses a root folder through the native Windows folder picker; ASKOZERO searches only that folder and its descendants. It does not silently crawl every drive or scan on startup.

The lightweight Rust scanner identifies candidate model directories when `config.json` and at least one recognized weight file are present, and candidate `.jsonl` files and `.json` files with dataset-like names (the existing dataset inspector validates their actual structure when applied). It skips common system, cache, build and dependency directories, never follows symlinks/junctions, caps traversal at 80,000 directories, 20 seconds and 500 results, and reports whether a safety limit was reached. It does not read or copy dataset contents during discovery, execute scripts, install packages, modify files, or claim compatibility. Selecting a result fills the existing model/dataset field and invokes the existing compatibility inspector; this remains the authoritative validation step.

This is intentionally a small native implementation: no new crate, Python package, background service, database, bundled model or persistent file index is added. Search scope is selected by the user, and the result list is transient. Future iterations can add incremental indexing only if measurements show that it is needed.


The Windows Release stages private CPython 3.13.17 at `training-runtime/python`. Package installation is staged and verified before replacing an older managed package set, so a failed update does not remove a working environment or touch models, datasets, checkpoints, or other workspace files.

The native trainer currently supports Qwen2 LoRA with the built-in AdamW optimizer. QLoRA, full fine-tuning, DoRA, GaLore, prompt tuning and other methods are not claimed as native capabilities unless the selected external engine manifest declares and passes runtime checks for them. External custom engines remain optional advanced integrations and may have their own package requirements; they are not prerequisites for the built-in Qwen2 LoRA workflow.


### Windows GPU support boundary

The built-in trainer selects an NVIDIA CUDA wheel when `nvidia-smi` identifies an NVIDIA GPU. AMD and unknown Windows GPUs use the CPU PyTorch wheel in this build; the RX 580 can still be used by supported inference/media backends, but this Native LoRA path does not currently promise AMD GPU training. A compatible CUDA driver is still required for NVIDIA acceleration; if CUDA is unavailable, the trainer can fall back to CPU.
