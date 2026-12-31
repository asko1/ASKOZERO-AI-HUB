#!/usr/bin/env python
"""ASKOZERO built-in text-model trainer with an adapter-based update method.

This module is launched by the Training Manager with the user's selected ML
interpreter. It intentionally keeps ML dependencies out of the desktop worker.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

try:  # package import in test tooling; direct sibling import in selected Python
    from .compute_backends import probe_torch_runtime, resolve_torch_training_device
except ImportError:
    from compute_backends import probe_torch_runtime, resolve_torch_training_device

MAX_DATASET_BYTES = 256 * 1024 * 1024
MAX_DATASET_ROWS = 50_000


def log(message: str) -> None:
    print(str(message), flush=True)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Training dataset was not found: {path}")
    size = path.stat().st_size
    if size > MAX_DATASET_BYTES:
        raise ValueError(f"Dataset exceeds the {MAX_DATASET_BYTES // (1024 * 1024)} MiB safety limit.")
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            if len(rows) >= MAX_DATASET_ROWS:
                raise ValueError(f"Dataset exceeds the {MAX_DATASET_ROWS} example safety limit.")
            try:
                value = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc.msg}") from exc
            if not isinstance(value, dict):
                continue
            rows.append(value)
    return rows


def normalize_messages(row: dict[str, Any]) -> list[dict[str, str]] | None:
    value = row.get("messages")
    if not isinstance(value, list):
        sample = row.get("sample") if isinstance(row.get("sample"), dict) else row
        prompt = sample.get("prompt") or sample.get("query") or sample.get("user")
        answer = sample.get("completion") or sample.get("response") or sample.get("assistant")
        if not isinstance(prompt, str) or not prompt.strip():
            instruction = sample.get("instruction")
            extra_input = sample.get("input", "")
            prompt = "\n\n".join(part.strip() for part in (instruction, extra_input) if isinstance(part, str) and part.strip())
            answer = sample.get("output")
        if isinstance(prompt, str) and isinstance(answer, str) and prompt.strip() and answer.strip():
            return [
                {"role": "user", "content": prompt.strip()},
                {"role": "assistant", "content": answer.strip()},
            ]
        return None

    messages: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        content = item.get("content")
        if role not in {"system", "user", "assistant"} or not isinstance(content, str) or not content.strip():
            continue
        messages.append({"role": role, "content": content.strip()})
    if len(messages) < 2 or messages[-1]["role"] != "assistant":
        return None
    if not any(item["role"] == "user" for item in messages[:-1]):
        return None
    return messages


def encode_row(tokenizer: Any, row: dict[str, Any], max_seq_len: int) -> dict[str, list[int]] | None:
    messages = normalize_messages(row)
    if not messages:
        return None
    try:
        if getattr(tokenizer, "chat_template", None):
            prompt_text = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
            full_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
        else:
            prompt_text = "\n".join(f"{item['role']}: {item['content']}" for item in messages[:-1]) + "\nassistant:"
            full_text = prompt_text + " " + messages[-1]["content"]
        prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
        full_ids = tokenizer(full_text, add_special_tokens=False)["input_ids"]
    except Exception as exc:
        raise ValueError(f"Tokenizer could not encode a dataset example: {exc}") from exc
    if len(full_ids) < 2:
        return None
    # Truncate from the left so the assistant answer remains available for loss.
    removed_prefix = max(0, len(full_ids) - max_seq_len)
    if removed_prefix:
        full_ids = full_ids[removed_prefix:]
    answer_start = max(0, len(prompt_ids) - removed_prefix)
    if answer_start >= len(full_ids):
        return None
    labels = list(full_ids)
    labels[:answer_start] = [-100] * answer_start
    if not any(token != -100 for token in labels):
        return None
    return {"input_ids": list(full_ids), "labels": labels}


def collate_batch(items: list[dict[str, list[int]]], pad_token_id: int, torch: Any) -> dict[str, Any]:
    width = max(len(item["input_ids"]) for item in items)
    ids, masks, labels = [], [], []
    for item in items:
        pad = width - len(item["input_ids"])
        ids.append(item["input_ids"] + [pad_token_id] * pad)
        masks.append([1] * len(item["input_ids"]) + [0] * pad)
        labels.append(item["labels"] + [-100] * pad)
    return {
        "input_ids": torch.tensor(ids, dtype=torch.long),
        "attention_mask": torch.tensor(masks, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
    }


def safe_name(value: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip()).strip("._-")
    return (name or "trained_adapter")[:64]


def resolve_training_device(
    requested_device: str, force_cpu: bool, cuda_available: bool, cuda_device_count: int,
    torch_backend: str = "cuda",
) -> str:
    """Compatibility wrapper around the vendor-neutral PyTorch device resolver."""
    device_api = "xpu" if torch_backend == "xpu" else "cuda"
    accelerator_devices = [
        {"index": index, "backendId": torch_backend, "deviceApi": device_api}
        for index in range(max(0, cuda_device_count))
    ]
    report = {
        "torchBackend": torch_backend,
        "acceleratorAvailable": bool(cuda_available and cuda_device_count > 0),
        "cuda": bool(cuda_available and device_api == "cuda"),
        "cudaDevices": accelerator_devices if device_api == "cuda" else [],
        "acceleratorDevices": accelerator_devices,
        "defaultDevice": f"{device_api}:0" if accelerator_devices else "cpu",
    }
    torch_device, _backend_id = resolve_torch_training_device(requested_device, force_cpu, report)
    return torch_device


def save_json(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from peft import LoraConfig, PeftModel, TaskType, get_peft_model
    except Exception as exc:
        raise RuntimeError(f"Built-in training dependencies are incomplete in the selected Python environment: {exc}") from exc

    if not 1 <= args.epochs <= 50:
        raise ValueError("Epochs must be between 1 and 50.")
    if not 32 <= args.max_seq_len <= 8192:
        raise ValueError("Maximum sequence length must be between 32 and 8192 tokens.")
    if not 1 <= args.batch_size <= 8 or not 1 <= args.grad_accum <= 128:
        raise ValueError("Batch size or gradient accumulation is outside the safe limits.")
    if not 0 < args.learning_rate <= 0.01 or not 0 <= args.val_ratio <= 0.5:
        raise ValueError("Learning rate or validation ratio is outside the safe limits.")
    if not 0 <= args.cpu_threads <= 256:
        raise ValueError("CPU thread count must be between 0 (automatic) and 256.")
    if not 0.1 <= args.gpu_memory_fraction <= 1.0:
        raise ValueError("GPU memory limit must be between 10% and 100%.")
    torch_backend_report = probe_torch_runtime(torch)
    resolved_device, resolved_backend_id = resolve_torch_training_device(args.device, args.cpu, torch_backend_report)
    base_model = Path(args.base_model).expanduser().resolve()
    if not base_model.is_dir() or not (base_model / "config.json").is_file():
        raise ValueError("The built-in trainer requires a local model folder containing a supported config.json manifest.")
    model_config = json.loads((base_model / "config.json").read_text(encoding="utf-8"))
    model_type = str(model_config.get("model_type") or "").lower()
    if model_type != "qwen2":
        raise ValueError(f"The built-in trainer does not support this model architecture; detected model_type={model_type or 'unknown'}.")

    raw_rows = read_jsonl(Path(args.dataset).expanduser().resolve())
    tokenizer = AutoTokenizer.from_pretrained(str(base_model), local_files_only=True, use_fast=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    examples = [encoded for row in raw_rows if (encoded := encode_row(tokenizer, row, max(32, args.max_seq_len))) is not None]
    if len(examples) < max(1, args.min_samples):
        raise ValueError(f"Only {len(examples)} valid training examples were found; at least {args.min_samples} are required.")
    if len(examples) < 2 and args.val_ratio > 0:
        log("Validation split skipped: at least two examples are required.")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    accelerator_api = getattr(torch, device.type, None) if device.type in ("cuda", "xpu") else None
    if accelerator_api is not None:
        seed_all = getattr(accelerator_api, "manual_seed_all", None)
        if callable(seed_all):
            seed_all(args.seed)
    random.shuffle(examples)
    validation_count = min(len(examples) - 1, max(1, int(round(len(examples) * args.val_ratio)))) if args.val_ratio > 0 and len(examples) > 1 else 0
    validation_rows = examples[:validation_count]
    train_rows = examples[validation_count:]

    device = torch.device(resolved_device)
    dtype = torch.float32 if device.type == "cpu" else torch.float16
    try:
        requested_threads = args.cpu_threads if args.cpu_threads > 0 else torch.get_num_threads()
        torch.set_num_threads(max(1, min(requested_threads, os.cpu_count() or 1)))
    except Exception:
        pass
    if device.type in ("cuda", "xpu"):
        if accelerator_api is None:
            raise RuntimeError(f"The selected PyTorch device API '{device.type}' is not available in this runtime.")
        set_device = getattr(accelerator_api, "set_device", None)
        if callable(set_device):
            set_device(device)
        if args.gpu_memory_fraction < 1.0:
            memory_api = getattr(accelerator_api, "memory", accelerator_api) if device.type == "xpu" else accelerator_api
            memory_limiter = getattr(memory_api, "set_per_process_memory_fraction", None)
            if callable(memory_limiter):
                try:
                    memory_limiter(args.gpu_memory_fraction, device=device)
                except Exception as exc:
                    log(f"[RESOURCE] Accelerator memory fraction is not enforceable by this PyTorch runtime: {type(exc).__name__}: {exc}")
            else:
                log("[RESOURCE] This PyTorch runtime does not expose a per-process accelerator memory limiter; no hard memory cap is applied.")
        get_device_name = getattr(accelerator_api, "get_device_name", None)
        if callable(get_device_name):
            try:
                gpu_name = get_device_name(device)
            except Exception:
                gpu_name = str(device)
        else:
            gpu_name = str(device)
        backend_label = "ROCm / HIP" if resolved_backend_id == "rocm_hip" else "CUDA" if resolved_backend_id == "cuda" else "Intel XPU" if resolved_backend_id == "xpu" else "PyTorch accelerator"
        log(f"{backend_label} device: {gpu_name} · requested memory fraction: {args.gpu_memory_fraction:.0%}")
    log(f"Native Trainer v1 · model_type={model_type} · backend={resolved_backend_id} · device={device} · CPU threads={torch.get_num_threads()} · dtype={dtype}")
    log(f"Dataset validated: {len(train_rows)} train / {len(validation_rows)} validation examples.")

    model = AutoModelForCausalLM.from_pretrained(
        str(base_model), local_files_only=True, dtype=dtype, low_cpu_mem_usage=True,
    )
    model.to(device)
    linear_names = {name.rsplit(".", 1)[-1] for name, module in model.named_modules() if isinstance(module, torch.nn.Linear)}
    target_modules = [name for name in ("q_proj", "k_proj", "v_proj", "o_proj") if name in linear_names]
    if not target_modules:
        raise ValueError("The selected model does not expose the attention modules required by the built-in adapter method.")

    # Always initialize progress for a fresh run. Resume may overwrite it
    # from the saved training state, but a new run must still have a valid
    # global_step before the first optimizer update/checkpoint/report.
    global_step = 0
    if args.resume_checkpoint:
        checkpoint = Path(args.resume_checkpoint).expanduser().resolve()
        adapter_config_path = checkpoint / "adapter_config.json"
        if not adapter_config_path.is_file() or not (checkpoint / "adapter_model.safetensors").is_file():
            raise ValueError("Resume checkpoint must contain adapter_config.json and adapter_model.safetensors.")
        try:
            adapter_config = json.loads(adapter_config_path.read_text(encoding="utf-8"))
            recorded_base = str(adapter_config.get("base_model_name_or_path") or "").strip()
            if recorded_base and Path(recorded_base).exists() and Path(recorded_base).resolve() != base_model:
                raise ValueError("Resume checkpoint belongs to a different local base model.")
        except json.JSONDecodeError as exc:
            raise ValueError("Resume checkpoint adapter_config.json is invalid.") from exc
        model = PeftModel.from_pretrained(model, str(checkpoint), is_trainable=True)
        state_file = checkpoint / "training_state.json"
        start_epoch = 0
        if state_file.is_file():
            saved_state = json.loads(state_file.read_text(encoding="utf-8"))
            start_epoch = max(0, int(saved_state.get("completed_epoch", 0)))
            global_step = max(0, int(saved_state.get("global_step", 0)))
        log(f"Resuming model adapter from {checkpoint}; completed epochs={start_epoch}. AdamW state restarts for this run.")
    else:
        config = LoraConfig(
            r=8,
            lora_alpha=16,
            lora_dropout=0.05,
            target_modules=target_modules,
            bias="none",
            task_type=TaskType.CAUSAL_LM,
        )
        model = get_peft_model(model, config)
        start_epoch = 0
    if args.gradient_checkpointing:
        model.gradient_checkpointing_enable()
        if hasattr(model, "enable_input_require_grads"):
            model.enable_input_require_grads()
        model.config.use_cache = False
    model.train()
    trainable = sum(parameter.numel() for parameter in model.parameters() if parameter.requires_grad)
    total = sum(parameter.numel() for parameter in model.parameters())
    log(f"Adapter target modules: {', '.join(target_modules)} · trainable parameters: {trainable:,}/{total:,}")

    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=args.learning_rate)

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    pad_id = int(tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id)
    effective_batch = max(1, args.batch_size)

    def evaluate() -> float | None:
        if not validation_rows:
            return None
        model.eval()
        losses: list[float] = []
        with torch.no_grad():
            for offset in range(0, len(validation_rows), effective_batch):
                batch_rows = validation_rows[offset:offset + effective_batch]
                batch = collate_batch(batch_rows, pad_id, torch)
                batch = {key: value.to(device) for key, value in batch.items()}
                result = model(**batch)
                losses.append(float(result.loss.detach().cpu().item()))
        model.train()
        return sum(losses) / len(losses) if losses else None

    total_epochs = start_epoch + args.epochs
    final_training_loss: float | None = None
    final_validation_loss: float | None = None
    for epoch_index in range(start_epoch, total_epochs):
        epoch_number = epoch_index + 1
        optimizer.zero_grad(set_to_none=True)
        accumulated = 0
        step_losses: list[float] = []
        batch_count = math.ceil(len(train_rows) / effective_batch)
        for batch_index, offset in enumerate(range(0, len(train_rows), effective_batch), start=1):
            batch_rows = train_rows[offset:offset + effective_batch]
            batch = collate_batch(batch_rows, pad_id, torch)
            batch = {key: value.to(device) for key, value in batch.items()}
            output = model(**batch)
            loss = output.loss
            if not torch.isfinite(loss):
                raise RuntimeError("Training loss became non-finite; stopping to avoid saving a corrupted adapter.")
            accumulation_group_start = ((batch_index - 1) // max(1, args.grad_accum)) * max(1, args.grad_accum)
            accumulation_group_size = min(max(1, args.grad_accum), batch_count - accumulation_group_start)
            (loss / accumulation_group_size).backward()
            step_losses.append(float(loss.detach().cpu().item()))
            accumulated += 1
            should_step = accumulated >= max(1, args.grad_accum) or batch_index == batch_count
            if should_step:
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                accumulated = 0
                global_step += 1
            mean_loss = sum(step_losses) / len(step_losses)
            progress = ((epoch_index - start_epoch) * batch_count + batch_index) / max(1, batch_count * args.epochs) * 100.0
            log(f"epoch {epoch_number}/{total_epochs} step {batch_index}/{batch_count} loss: {mean_loss:.6f} progress: {progress:.1f}%")
        final_training_loss = sum(step_losses) / len(step_losses) if step_losses else None
        validation_loss = evaluate()
        final_validation_loss = validation_loss
        if validation_loss is not None:
            log(f"validation loss: {validation_loss:.6f}")
        checkpoint_dir = output_dir / f"checkpoint-epoch-{epoch_number:03d}"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(str(checkpoint_dir), safe_serialization=True)
        save_json(checkpoint_dir / "training_state.json", {
            "completed_epoch": epoch_number,
            "global_step": global_step,
            "train_examples": len(train_rows),
            "validation_examples": len(validation_rows),
            "validation_loss": validation_loss,
            "model_type": model_type,
            "method": "LoRA",
            "optimizer_state_restored": False,
        })
        log(f"checkpoint saved: {checkpoint_dir}")

    model.save_pretrained(str(output_dir), safe_serialization=True)
    tokenizer.save_pretrained(str(output_dir))
    report = {
        "engine": "ASKOZERO Native Trainer v1",
        "model_path": str(base_model),
        "model_type": model_type,
        "method": "LoRA",
        "device": str(device),
        "epochs": total_epochs,
        "epochs_this_run": args.epochs,
        "train_examples": len(train_rows),
        "validation_examples": len(validation_rows),
        "global_step": global_step,
        "final_training_loss": final_training_loss,
        "final_validation_loss": final_validation_loss,
        "output_dir": str(output_dir),
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    save_json(output_dir / "training_report.json", report)
    save_json(output_dir / "training_state.json", {
        "completed_epoch": total_epochs, "global_step": global_step,
        "train_examples": len(train_rows), "validation_examples": len(validation_rows),
        "model_type": model_type, "method": "LoRA", "optimizer_state_restored": False,
        "final_training_loss": final_training_loss, "final_validation_loss": final_validation_loss,
    })
    log(f"adapter saved: {output_dir}")
    log("TRAINING_RESULT: SUCCESS")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="ASKOZERO Native Trainer")
    parser.add_argument("--base-model", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--max-seq-len", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=1)
    parser.add_argument("--learning-rate", type=float, default=0.0002)
    parser.add_argument("--min-samples", type=int, default=1)
    parser.add_argument("--val-ratio", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume-checkpoint", default="")
    parser.add_argument("--device", default="auto", help="auto, cpu, cuda:N, or rocm_hip:N for a detected PyTorch accelerator device")
    parser.add_argument("--cpu-threads", type=int, default=0)
    parser.add_argument("--gpu-memory-fraction", type=float, default=0.8)
    parser.add_argument("--cpu", action="store_true", help="Legacy flag; forces CPU when used")
    parser.add_argument("--no-gradient-checkpointing", action="store_true")
    args = parser.parse_args()
    args.gradient_checkpointing = not args.no_gradient_checkpointing
    try:
        return run(args)
    except Exception as exc:
        log(f"TRAINING_ERROR: {type(exc).__name__}: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
