"""Headless dataset and training runtime used by ASKOZERO's Python worker.

The legacy desktop UI and its model-hub implementation are not loaded here.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
from datetime import datetime
from pathlib import Path

from training_environment import (
    ensure_managed_training_runtime,
    resolve_bundled_training_python,
    training_python_environment,
    training_site_packages,
)

TRUSTED_DOMAINS = (
    "python.org", "docs.python.org", "developer.mozilla.org", "github.com",
    "huggingface.co", "pytorch.org", "wikipedia.org", "ru.wikipedia.org",
    "en.wikipedia.org", "habr.com", "stackoverflow.com", "learn.microsoft.com",
    "archlinux.org", "kernel.org",
)
TRACKING_QUERY_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "yclid", "_openstat", "ref", "referer", "referrer",
}
DEFAULT_AZ_DIR = Path.home() / "ASKOZERO"
LEGACY_PGM_DIR = Path.home() / "ASKOZERO" / "PGM"


def safe_name(value: str) -> str:
    """Normalize a model display name for use as an adapter directory."""
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value or "").strip()).strip("._-")
    return (normalized or "trained_adapter")[:64]


def get_current_date_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _candidate_dirs(subpath: str = "") -> list[Path]:
    out: list[Path] = []
    seen: set[str] = set()
    for root in (DEFAULT_AZ_DIR, LEGACY_PGM_DIR):
        target = (root / subpath) if subpath else root
        key = str(target).lower()
        if key not in seen:
            seen.add(key)
            out.append(target)
    return out



MAX_TRAINING_PIPELINE_SOURCE_BYTES = 16 * 1024 * 1024

def resolve_native_training_entrypoint() -> Path:
    """Find the single bundled Native Trainer in source and PyInstaller layouts."""
    candidates = [Path(__file__).with_name("native_lora_trainer.py")]
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        candidates.append(Path(bundle_root) / "python" / "native_lora_trainer.py")
    executable_dir = Path(sys.executable).resolve().parent if sys.executable else None
    if executable_dir:
        candidates.extend([
            executable_dir / "python" / "native_lora_trainer.py",
            executable_dir / "_internal" / "python" / "native_lora_trainer.py",
        ])
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate.resolve()
        except OSError:
            continue
    raise FileNotFoundError("ASKOZERO Native Trainer module is missing from source or bundled resources.")


def read_training_pipeline_source(path: str | Path) -> str:
    """Read a selected external trainer script with a strict size bound."""
    script = Path(path).expanduser().resolve()
    if script.suffix.lower() not in {".py", ".pyw"}:
        raise ValueError("External training entrypoint must be a .py or .pyw file.")
    with script.open("rb") as stream:
        payload = stream.read(MAX_TRAINING_PIPELINE_SOURCE_BYTES + 1)
    if len(payload) > MAX_TRAINING_PIPELINE_SOURCE_BYTES:
        raise ValueError("Training script exceeds the 16 MiB safety limit.")
    return payload.decode("utf-8-sig", errors="replace")

def declared_cli_flags(source: str) -> set[str]:
    """Return literal argparse option names, ignoring comments/help prose."""
    if not source:
        return set()
    try:
        tree = ast.parse(source)
    except (SyntaxError, TypeError, ValueError):
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        for arg in node.args:
            try:
                value = ast.literal_eval(arg)
            except (ValueError, TypeError, SyntaxError):
                continue
            if isinstance(value, str) and value.startswith("-"):
                found.add(value)
    return found


def cli_flag_choices(source: str, flag: str) -> list[str]:
    """Return literal argparse choices; dynamic choices remain unknown."""
    if not source or not flag:
        return []
    try:
        tree = ast.parse(source)
    except (SyntaxError, TypeError, ValueError):
        return []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        names = set()
        for arg in node.args:
            try:
                value = ast.literal_eval(arg)
            except (ValueError, TypeError, SyntaxError):
                continue
            if isinstance(value, str): names.add(value)
        if flag not in names: continue
        for keyword in node.keywords:
            if keyword.arg == "choices":
                try:
                    value = ast.literal_eval(keyword.value)
                    if isinstance(value, (list, tuple, set)):
                        return [str(item) for item in value]
                except (ValueError, TypeError, SyntaxError):
                    return []
    return []


def cli_flag_takes_value(source: str, flag: str) -> bool | None:
    """Return whether argparse declares a value argument; None means absent."""
    if not source or not flag:
        return None
    try:
        tree = ast.parse(source)
    except (SyntaxError, TypeError, ValueError):
        return None
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        option_names = set()
        for arg in node.args:
            try:
                value = ast.literal_eval(arg)
            except (ValueError, TypeError, SyntaxError):
                continue
            if isinstance(value, str): option_names.add(value)
        if flag not in option_names:
            continue
        action = None
        nargs = None
        for keyword in node.keywords:
            if keyword.arg == "action":
                try: action = ast.literal_eval(keyword.value)
                except (ValueError, TypeError, SyntaxError): action = None
            elif keyword.arg == "nargs":
                try: nargs = ast.literal_eval(keyword.value)
                except (ValueError, TypeError, SyntaxError): nargs = None
        if action in {"store_true", "store_false", "count", "help", "version"} or nargs == 0:
            return False
        return True
    return None


class SecurityGuard:
    """Базовые проверки безопасности ввода, URL и файловых путей."""

    INJECTION_PATTERNS = [
        r"ignore\s+(all\s+)?previous\s+instructions",
        r"system\s+prompt",
        r"developer\s+message",
        r"jailbreak",
        r"<\s*/?\s*script[^>]*>",
        r"javascript\s*:",
        r"vbscript\s*:",
    ]
    BLOCKED_DOMAINS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}

    @classmethod
    def check_user_query(cls, query: str, is_edit_mode: bool = False) -> tuple[bool, str]:
        q = query.strip()
        if not q:
            if is_edit_mode:
                return False, "Опишите правку по исходнику (например: «убери лишние объекты с фона»)."
            return False, "Введите запрос или нажмите «Идея» (Ctrl+G / F5)."
        if len(q) > 600:
            return False, "Слишком длинный запрос (максимум 600 символов)."
        lower_q = q.lower()
        for pat in cls.INJECTION_PATTERNS:
            if re.search(pat, lower_q, flags=re.IGNORECASE):
                return False, "Запрос содержит недопустимые управляющие инструкции или код."
        return True, "OK"

    @classmethod
    def clean_url(cls, raw_url: str) -> str:
        if not raw_url:
            return ""
        candidate = urllib.parse.unquote(raw_url.strip().strip("<>\"'()[].,;"))
        if candidate.startswith("//"):
            candidate = "https:" + candidate
        try:
            parsed = urllib.parse.urlparse(candidate)
            if parsed.scheme not in ("http", "https"):
                return ""
            host = (parsed.hostname or "").lower().rstrip(".")
            if not host or host in cls.BLOCKED_DOMAINS or host.endswith((".local", ".internal")):
                return ""

            q_pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
            for k, v in q_pairs:
                if k.lower() in ("uddg", "url", "target", "redirect", "dest") and v.startswith(("http://", "https://")):
                    return cls.clean_url(v)

            filtered_q = [
                (k, v)
                for k, v in q_pairs
                if k.lower() not in TRACKING_QUERY_PARAMS and not k.lower().startswith("utm_")
            ]
            rebuilt = parsed._replace(
                scheme=parsed.scheme.lower(),
                netloc=host if parsed.port is None else f"{host}:{parsed.port}",
                query=urllib.parse.urlencode(filtered_q),
                fragment="",
            )
            return urllib.parse.urlunparse(rebuilt)
        except Exception:
            return ""

    @classmethod
    def is_safe_url(cls, url: str) -> bool:
        return bool(cls.clean_url(url))

    @classmethod
    def is_trusted_url(cls, url: str, trusted_domains: tuple[str, ...] = TRUSTED_DOMAINS) -> bool:
        cleaned = cls.clean_url(url)
        if not cleaned:
            return False
        try:
            host = (urllib.parse.urlparse(cleaned).hostname or "").lower()
            return any(host == dom or host.endswith(f".{dom}") for dom in trusted_domains)
        except Exception:
            return False

    @classmethod
    def sanitize_web_text(cls, raw_text: str, max_chars: int = 420) -> str:
        if not raw_text:
            return ""
        text = raw_text
        for pat in cls.INJECTION_PATTERNS:
            text = re.sub(pat, " ", text, flags=re.IGNORECASE)
        text = re.sub(r"[^a-zA-Zа-яА-ЯёЁ0-9\s.,:;%$€₽/+\-–—()№'\"!?]", " ", text)
        return re.sub(r"\s+", " ", text).strip()[:max_chars].strip()

    @classmethod
    def safe_path_inside(cls, base_dir: Path, filename: str) -> Path:
        safe_base = base_dir.resolve()
        safe_base.mkdir(parents=True, exist_ok=True)
        clean_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(filename).stem).strip("_") or "image"
        candidate = (safe_base / f"{clean_name}.png").resolve()
        if safe_base not in candidate.parents:
            raise ValueError("Выход за пределы целевой папки.")
        return candidate

class SafeLinkEnforcer:
    """Фильтрация реальных ссылок из поиска с приоритетом доверенных доменов."""

    URL_PATTERN = re.compile(r"https?://[^\s<>\"')\]}]+", flags=re.IGNORECASE)

    @classmethod
    def prepare_sources(cls, sources: list[dict], max_results: int = 5) -> list[dict]:
        trusted: list[dict] = []
        other: list[dict] = []
        seen_urls: set[str] = set()
        for src in sources or []:
            if not isinstance(src, dict):
                continue
            cleaned_url = SecurityGuard.clean_url(str(src.get("url") or src.get("href") or ""))
            if not cleaned_url or cleaned_url in seen_urls:
                continue
            seen_urls.add(cleaned_url)
            host = (urllib.parse.urlparse(cleaned_url).hostname or "").lower()
            is_tr = SecurityGuard.is_trusted_url(cleaned_url)
            entry = {
                "title": SecurityGuard.sanitize_web_text(str(src.get("title") or host), max_chars=90) or host,
                "url": cleaned_url,
                "domain": host,
                "trusted": is_tr,
                "snippet": SecurityGuard.sanitize_web_text(str(src.get("snippet") or src.get("body") or ""), max_chars=360),
            }
            (trusted if is_tr else other).append(entry)
        return (trusted + other)[:max_results]

    @classmethod
    def sanitize_model_output(cls, text: str, allowed_sources: list[dict]) -> str:
        if not text:
            return ""
        allowed_set = {str(s.get("url") or "").strip() for s in (allowed_sources or []) if s.get("url")}

        def _replace_url(match: re.Match) -> str:
            token = match.group(0).rstrip(".,);:!?]>\"'")
            cleaned = SecurityGuard.clean_url(token)
            return cleaned if (cleaned and cleaned in allowed_set) else ""

        out = cls.URL_PATTERN.sub(_replace_url, text)
        out = re.sub(r"\[\s*\]|\(\s*\)", "", out)
        out = re.sub(r"[ \t]{2,}", " ", out)
        out = re.sub(r"\n{3,}", "\n\n", out).strip()
        return cls._strip_empty_source_cards(out)

    @classmethod
    def _strip_empty_source_cards(cls, text: str) -> str:
        if not text:
            return ""
        cleaned = re.sub(
            r"(?im)(?:^|\n)\*{0,2}карточки?\s+источников:?\*{0,2}\s*(?:\n\s*[-*•]?\s*)*$",
            "",
            text.rstrip(),
        )
        return re.sub(r"\n{3,}", "\n\n", cleaned).strip()

class DatasetLogger:
    """Сохраняет ответы чата в az_training_dataset.jsonl и готовит чистый SFT-датасет."""

    ERROR_PREFIXES = (
        "не удалось получить ответ",
        "ошибка",
        "http ",
        "connectionerror",
        "timeout",
    )

    def __init__(self, dataset_file: Path):
        self.dataset_file = dataset_file
        self.dataset_file.parent.mkdir(parents=True, exist_ok=True)
        self.clean_sft_file = dataset_file.with_name("az_sft_clean.jsonl")
        self._lock = threading.Lock()

    @classmethod
    def _clean_response_for_training(cls, response: str, allowed_sources: list[dict] | None = None) -> str:
        cleaned = SafeLinkEnforcer.sanitize_model_output(response or "", allowed_sources or [])
        cleaned = re.sub(r"<think>.*?</think>", " ", cleaned, flags=re.DOTALL | re.IGNORECASE)
        cleaned = re.sub(r"<think>.*$", " ", cleaned, flags=re.DOTALL | re.IGNORECASE)
        return re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    @classmethod
    def is_valid_pair(cls, query: str, response: str) -> bool:
        q = (query or "").strip()
        r = (response or "").strip()
        if len(q) < 2 or len(r) < 12:
            return False
        low_r = r.lower()
        return not any(low_r.startswith(pref) for pref in cls.ERROR_PREFIXES)

    def append_record(
        self,
        query: str,
        response: str,
        style_name: str,
        style_prompt: str,
        style_strength: int,
        sources: list[dict],
        model_url: str = "",
        extra: dict | None = None,
    ) -> dict | None:
        q_clean = self._clean_query_for_storage(query)
        r_clean = self._clean_response_for_training(response, sources)
        if not q_clean or not r_clean:
            return None

        record = {
            "record_id": uuid.uuid4().hex,
            "ts": int(time.time()),
            "date": get_current_date_str(),
            "query": q_clean,
            "response": r_clean,
            "style": style_name,
            "style_prompt": style_prompt,
            "style_strength": max(0, min(100, int(style_strength))),
            "sources": SafeLinkEnforcer.prepare_sources(sources, max_results=5),
            "model_url": model_url,
            "training_eligible": False,
            "training_status": "unreviewed",
        }
        if extra:
            record["meta"] = extra

        line = json.dumps(record, ensure_ascii=False) + "\n"
        with self._lock:
            self.dataset_file.parent.mkdir(parents=True, exist_ok=True)
            with self.dataset_file.open("a", encoding="utf-8") as fh:
                fh.write(line)
                fh.flush()
        return record

    @staticmethod
    def _clean_query_for_storage(query: str) -> str:
        value = str(query or "")
        value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", value)
        return value.replace("\r\n", "\n").replace("\r", "\n").strip()[:6000]

    def mark_training_eligible(self, record_id: str, eligible: bool = True) -> bool:
        target_id = str(record_id or "").strip()
        if not target_id:
            return False
        with self._lock:
            if not self.dataset_file.is_file():
                return False
            raw_lines = self.dataset_file.read_text(encoding="utf-8").splitlines()
            found = False
            for index, line in enumerate(raw_lines):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(record, dict) or str(record.get("record_id") or "") != target_id:
                    continue
                record["training_eligible"] = bool(eligible)
                record["training_status"] = "approved" if eligible else "excluded"
                record["reviewed_at"] = int(time.time())
                raw_lines[index] = json.dumps(record, ensure_ascii=False)
                found = True
                break
            if not found:
                return False
            tmp = self.dataset_file.with_name(
                f"{self.dataset_file.name}.{os.getpid()}.{threading.get_ident()}.tmp"
            )
            try:
                tmp.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
                os.replace(tmp, self.dataset_file)
            finally:
                try:
                    if tmp.exists():
                        tmp.unlink()
                except OSError:
                    pass
            return True

    def _iter_deduped_pairs(self):
        seen_pairs: set[tuple[str, str]] = set()
        raw_count = 0
        if not self.dataset_file.is_file():
            return raw_count, []
        pairs: list[tuple[str, str, dict]] = []
        with self._lock:
            try:
                raw_lines = self.dataset_file.read_text(encoding="utf-8").splitlines()
            except OSError:
                return raw_count, pairs
        for line in raw_lines:
                line = line.strip()
                if not line:
                    continue
                raw_count += 1
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if not isinstance(rec, dict):
                    continue
                if rec.get("training_eligible") is not True:
                    continue
                q = str(rec.get("query") or "").strip()
                r = self._clean_response_for_training(str(rec.get("response") or ""), rec.get("sources") or [])
                if not self.is_valid_pair(q, r):
                    continue
                key = (q.lower(), r.lower())
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                pairs.append((q, r, rec))
        return raw_count, pairs

    def get_stats(self) -> tuple[int, int]:
        try:
            raw_count, pairs = self._iter_deduped_pairs()
            return raw_count, len(pairs)
        except Exception:
            return 0, 0

    def export_clean_sft(self, synthesis_manager: SynthesisDatasetManager | None = None) -> tuple[int, Path]:
        out_lines: list[str] = []
        seen_messages_keys: set[str] = set()

        def _add_sft_item(item: dict):
            msgs = item.get("messages")
            if not isinstance(msgs, list) or not msgs:
                return
            canonical = json.dumps(msgs, ensure_ascii=False, sort_keys=True)
            if canonical in seen_messages_keys:
                return
            seen_messages_keys.add(canonical)
            out_lines.append(json.dumps(item, ensure_ascii=False))

        if self.dataset_file.is_file():
            _, pairs = self._iter_deduped_pairs()
            for q, r, rec in pairs:
                style_name = str(rec.get("style") or "Концепт-арт")
                strength = max(0, min(100, int(rec.get("style_strength", 75))))
                sys_content = (
                    f"Ты локальный ассистент ASKOZERO (AZ). Стиль: {style_name} ({strength}%). Отвечай точно, безопасно и по существу. Используй уместные цветные эмодзи умеренно; структурируй ответ заголовками и списками; выделяй действительно важные предупреждения, подтверждённые результаты и ограничения."
                    if strength > 0
                    else "Ты локальный ассистент ASKOZERO (AZ). Отвечай прямо, точно и безопасно, без навязанного стиля. Используй уместные цветные эмодзи умеренно; структурируй ответ заголовками и списками; выделяй действительно важные предупреждения, подтверждённые результаты и ограничения."
                )
                _add_sft_item({
                    "messages": [
                        {"role": "system", "content": sys_content},
                        {"role": "user", "content": q},
                        {"role": "assistant", "content": r},
                    ]
                })

        synth_added = 0
        if synthesis_manager is not None:
            before_cnt = len(out_lines)
            for synth_item in synthesis_manager.build_sft_messages_list():
                _add_sft_item(synth_item)
            synth_added = len(out_lines) - before_cnt

        with self._lock:
            self.clean_sft_file.parent.mkdir(parents=True, exist_ok=True)
            self.clean_sft_file.write_text("\n".join(out_lines) + ("\n" if out_lines else ""), encoding="utf-8")

        self._last_export_breakdown = {
            "total": len(out_lines),
            "synth_added": synth_added,
        }
        return len(out_lines), self.clean_sft_file

class SynthesisDatasetManager:
    """Архив синтезов с адресной верификацией и безопасной выборкой проверенных кейсов."""

    CASE_TYPES = (
        "standard",
        "novel_synthesis",
        "minority_right",
        "consensus_error",
        "weak_opinions",
    )
    VERIFICATION_STATUSES = ("unverified", "reviewed", "verified", "rejected")

    def __init__(self, synthesis_file: Path):
        self.synthesis_file = synthesis_file
        self.synthesis_file.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    @staticmethod
    def _normalize_case_type(case_type: str, verification: str) -> str:
        ct = (case_type or "").strip().lower()
        if ct in SynthesisDatasetManager.CASE_TYPES:
            return ct
        v_low = (verification or "").lower()
        if any(token in v_low for token in ("ошиб", "опроверг", "false", "fail", "rejected")):
            return "consensus_error"
        return "standard"

    @staticmethod
    def _clean_record_text(value: object, max_chars: int = 2400) -> str:
        """Удаляет управляющие символы, но сохраняет код, формулы и пунктуацию."""
        text = str(value or "")
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{4,}", "\n\n\n", text)
        return text.strip()[:max_chars]

    @classmethod
    def _record_status(cls, record: dict) -> str:
        status = str(record.get("verification_status") or "").strip().lower()
        if status in cls.VERIFICATION_STATUSES:
            return status

        # Совместимость со старыми JSONL-записями без verification_status.
        verification = str(record.get("verification") or "").lower()
        if any(token in verification for token in (
            "подтверждено на практике",
            "проверено на практике",
            "подтверждено экспериментом",
            "успешно проверено",
            "verified",
        )):
            return "verified"
        if any(token in verification for token in (
            "выявлена ошибка",
            "опровергнуто",
            "rejected",
            "ошибка подтверждена",
        )):
            return "rejected"
        return "unverified"

    def _read_records_unlocked(self) -> list[dict]:
        if not self.synthesis_file.is_file():
            return []
        records: list[dict] = []
        try:
            with self.synthesis_file.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        item = json.loads(line)
                    except (json.JSONDecodeError, TypeError):
                        continue
                    if isinstance(item, dict):
                        records.append(item)
        except OSError:
            return []
        return records

    def append_synthesis(
        self,
        question: str,
        opinions: list[dict],
        agreements: list[str],
        disagreements: list[str],
        analysis: str,
        final_answer: str,
        verification: str = "не проверено: требуется независимая проверка",
        case_type: str = "standard",
        verification_status: str = "unverified",
        synthesis_ok: bool = True,
        sources: list[dict] | None = None,
    ) -> dict | None:
        q_clean = self._clean_record_text(question, max_chars=4000)
        ans_clean = self._clean_record_text(final_answer, max_chars=6000)
        ana_clean = self._clean_record_text(analysis, max_chars=6000)
        if not q_clean or not ans_clean or not synthesis_ok:
            return None

        status = str(verification_status or "unverified").strip().lower()
        if status not in self.VERIFICATION_STATUSES:
            status = "unverified"

        norm_case = self._normalize_case_type(case_type, verification)
        clean_opinions = []
        for idx, op in enumerate(opinions or [], start=1):
            if not isinstance(op, dict):
                continue
            src_name = self._clean_record_text(op.get("source") or f"ИИ #{idx}", 120)
            op_text = self._clean_record_text(op.get("answer") or op.get("text") or "", 3000)
            if op_text:
                clean_opinions.append({
                    "source": src_name,
                    "answer": op_text,
                    "source_type": str(op.get("source_type") or "unknown")[:48],
                    "independence": str(op.get("independence") or "not_verified")[:48],
                })

        clean_sources = SafeLinkEnforcer.prepare_sources(sources or [], max_results=8)
        record = {
            "synthesis_id": uuid.uuid4().hex,
            "ts": int(time.time()),
            "date": get_current_date_str(),
            "case_type": norm_case,
            "synthesis_status": "completed",
            "verification_status": status,
            "question": q_clean,
            "opinions": clean_opinions,
            "agreements": [
                self._clean_record_text(x, 500)
                for x in (agreements or []) if str(x).strip()
            ][:20],
            "disagreements": [
                self._clean_record_text(x, 500)
                for x in (disagreements or []) if str(x).strip()
            ][:20],
            "analysis": ana_clean,
            "final_answer": ans_clean,
            "verification": self._clean_record_text(
                verification or "не проверено: требуется независимая проверка", 500
            ),
            "sources": clean_sources,
        }

        with self._lock:
            self.synthesis_file.parent.mkdir(parents=True, exist_ok=True)
            with self.synthesis_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                fh.flush()
        return record

    def update_verification(
        self,
        synthesis_id: str,
        verification_text: str,
        status: str,
        case_type: str | None = None,
    ) -> bool:
        """Обновляет строго указанный кейс, не затрагивая более новые записи."""
        target_id = str(synthesis_id or "").strip()
        new_status = str(status or "unverified").strip().lower()
        if not target_id or new_status not in self.VERIFICATION_STATUSES:
            return False

        with self._lock:
            if not self.synthesis_file.is_file():
                return False
            raw_lines = self.synthesis_file.read_text(encoding="utf-8").splitlines()
            found = False
            for index, line in enumerate(raw_lines):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(record, dict) or str(record.get("synthesis_id") or "") != target_id:
                    continue
                record["verification_status"] = new_status
                record["verification"] = self._clean_record_text(verification_text, 500)
                record["verification_method"] = "user_marked_in_studio"
                record["verified_at"] = int(time.time()) if new_status == "verified" else None
                if case_type:
                    record["case_type"] = self._normalize_case_type(case_type, verification_text)
                raw_lines[index] = json.dumps(record, ensure_ascii=False)
                found = True
                break

            if not found:
                return False
            tmp = self.synthesis_file.with_name(
                f"{self.synthesis_file.name}.{os.getpid()}.{threading.get_ident()}.tmp"
            )
            try:
                tmp.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
                os.replace(tmp, self.synthesis_file)
            finally:
                try:
                    if tmp.exists():
                        tmp.unlink()
                except OSError:
                    pass
            return True

    def update_last_verification(self, verification_text: str, case_type: str | None = None) -> bool:
        """Совместимость со старым интерфейсом; новый интерфейс должен передавать ID."""
        with self._lock:
            if not self.synthesis_file.is_file():
                return False
            raw_lines = self.synthesis_file.read_text(encoding="utf-8").splitlines()
            target_id = ""
            for index in range(len(raw_lines) - 1, -1, -1):
                if not raw_lines[index].strip():
                    continue
                try:
                    record = json.loads(raw_lines[index])
                except json.JSONDecodeError:
                    continue
                if not isinstance(record, dict):
                    continue
                target_id = str(record.get("synthesis_id") or "")
                if not target_id:
                    target_id = uuid.uuid4().hex
                    record["synthesis_id"] = target_id
                    raw_lines[index] = json.dumps(record, ensure_ascii=False)
                    tmp = self.synthesis_file.with_name(
                        f"{self.synthesis_file.name}.{os.getpid()}.{threading.get_ident()}.tmp"
                    )
                    try:
                        tmp.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
                        os.replace(tmp, self.synthesis_file)
                    finally:
                        try:
                            if tmp.exists():
                                tmp.unlink()
                        except OSError:
                            pass
                break
        if not target_id:
            return False
        text_low = (verification_text or "").lower()
        status = (
            "verified" if any(k in text_low for k in ("подтвержден", "проверено", "verified"))
            else "rejected" if any(k in text_low for k in ("ошиб", "опроверг", "rejected"))
            else "unverified"
        )
        return self.update_verification(target_id, verification_text, status, case_type)

    def get_stats(self) -> tuple[int, dict[str, int]]:
        counts = {key: 0 for key in self.CASE_TYPES}
        with self._lock:
            records = self._read_records_unlocked()
        for rec in records:
            ct = self._normalize_case_type(
                str(rec.get("case_type") or "standard"),
                str(rec.get("verification") or ""),
            )
            counts[ct] = counts.get(ct, 0) + 1
        return len(records), counts

    @staticmethod
    def _query_tokens(text: str) -> set[str]:
        stop_words = {
            "это", "как", "что", "для", "или", "при", "над", "под", "его", "её",
            "они", "она", "оно", "быть", "есть", "так", "если", "тогда", "когда",
            "где", "какой", "какая", "какие", "можно", "нужно", "ли", "the", "and",
            "for", "with", "from", "that", "this", "are", "was", "were", "you",
        }
        suffixes = (
            "иями", "ями", "ами", "иях", "ция", "ции", "ого", "его", "ому", "ему",
            "ыми", "ими", "ее", "ие", "ые", "ое", "ей", "ий", "ый", "ая", "яя",
            "ую", "юю", "ия", "ии", "ам", "ям", "ах", "ях", "ом", "ем",
            "а", "я", "ы", "и", "у", "ю", "е", "о",
        )
        result = set()
        for token in re.findall(r"[a-zа-яё0-9]{3,}", (text or "").lower()):
            if token in stop_words:
                continue
            if re.search(r"[а-яё]", token):
                for suffix in suffixes:
                    if token.endswith(suffix) and len(token) - len(suffix) >= 4:
                        token = token[:-len(suffix)]
                        break
            elif token.endswith("s") and len(token) > 5:
                token = token[:-1]
            if len(token) >= 3:
                result.add(token)
        return result

    def get_relevant_verified_records(self, query: str, limit: int = 3) -> list[dict]:
        """Простой лексический поиск по архиву; это не семантический поиск."""
        query_tokens = self._query_tokens(query)
        if not query_tokens:
            return []
        with self._lock:
            records = self._read_records_unlocked()

        ranked: list[tuple[float, int, dict]] = []
        for rec in records:
            if self._record_status(rec) != "verified":
                continue
            q_tokens = self._query_tokens(str(rec.get("question") or ""))
            a_tokens = self._query_tokens(str(rec.get("final_answer") or ""))
            if not q_tokens:
                continue
            q_overlap = len(query_tokens & q_tokens) / max(1, len(query_tokens))
            a_overlap = len(query_tokens & a_tokens) / max(1, len(query_tokens))
            score = q_overlap * 0.8 + a_overlap * 0.2
            if score >= 0.12:
                ranked.append((score, int(rec.get("ts") or 0), rec))
        ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in ranked[:max(1, min(10, int(limit)))]]

    def format_relevant_verified_context(self, query: str, limit: int = 3) -> str:
        records = self.get_relevant_verified_records(query, limit=limit)
        if not records:
            return ""
        chunks = []
        for idx, rec in enumerate(records, start=1):
            chunks.append(
                f"[Архивный кейс #{idx}, отмеченный пользователем как проверенный]\n"
                f"Вопрос: {self._clean_record_text(rec.get('question'), 700)}\n"
                f"Результат: {self._clean_record_text(rec.get('final_answer'), 1200)}\n"
                f"Статус (пометка пользователя): {self._clean_record_text(rec.get('verification'), 300)}"
            )
        return "\n\n".join(chunks)

    def build_sft_messages_list(self) -> list[dict]:
        """В SFT попадают только проверенные кейсы; непроверенные не считаются истиной."""
        with self._lock:
            records = self._read_records_unlocked()

        sft_items: list[dict] = []
        seen: set[str] = set()
        for rec in records:
            if self._record_status(rec) != "verified":
                continue
            q = self._clean_record_text(rec.get("question"), 4000)
            final_ans = self._clean_record_text(rec.get("final_answer"), 6000)
            if not q or not final_ans:
                continue

            dedup_key = f"{q.lower()}:{final_ans.lower()[:200]}"
            if dedup_key in seen:
                continue
            seen.add(dedup_key)

            opinions_block = "\n".join(
                f"- {self._clean_record_text(op.get('source') or 'Модель', 100)}: "
                f"{self._clean_record_text(op.get('answer'), 1200)}"
                for op in (rec.get("opinions") or [])
                if isinstance(op, dict) and str(op.get("answer") or "").strip()
            ) or "- Мнения не зафиксированы"
            agreements = rec.get("agreements") if isinstance(rec.get("agreements"), list) else []
            disagreements = rec.get("disagreements") if isinstance(rec.get("disagreements"), list) else []
            user_content = (
                f"Вопрос: {q}\n\n"
                f"Позиции для анализа:\n{opinions_block}\n\n"
                "Сравни аргументы, найди ограничения и объясни, почему проверенный вывод обоснован."
            )
            assistant_content = (
                f"Совпадающие моменты: {'; '.join(map(str, agreements)) or 'не установлены'}.\n"
                f"Противоречия и риски: {'; '.join(map(str, disagreements)) or 'не установлены'}.\n"
                f"Анализ: {self._clean_record_text(rec.get('analysis'), 3000)}\n\n"
                f"Проверенный итоговый вывод: {final_ans}\n"
                f"Результат независимой проверки: {self._clean_record_text(rec.get('verification'), 500)}"
            )
            sft_items.append({
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Ты ASKOZERO. Сравнивай аргументы, выявляй противоречия и ограничения. "
                            "Не считай согласие моделей доказательством истинности. Отделяй проверенные "
                            "факты от предположений и указывай границы применимости вывода."
                        ),
                    },
                    {"role": "user", "content": user_content},
                    {"role": "assistant", "content": assistant_content},
                ]
            })
        return sft_items

MAX_TRAINING_DATASET_BYTES = 256 * 1024 * 1024
MAX_TRAINING_DATASET_ROWS = 50_000


def _training_record_is_valid(record: dict) -> bool:
    messages = record.get("messages")
    if isinstance(messages, list):
        roles = [str(item.get("role") or "").lower() for item in messages if isinstance(item, dict)]
        contents = [str(item.get("content") or "").strip() for item in messages if isinstance(item, dict)]
        return len(messages) >= 2 and roles[-1:] == ["assistant"] and bool(contents[-1]) and "user" in roles[:-1]
    sample = record.get("sample") if isinstance(record.get("sample"), dict) else record
    prompt = sample.get("prompt") or sample.get("query") or sample.get("user")
    completion = sample.get("completion") or sample.get("response") or sample.get("assistant")
    if not isinstance(prompt, str) or not prompt.strip():
        instruction = sample.get("instruction")
        extra_input = sample.get("input", "")
        prompt = "\n\n".join(part.strip() for part in (instruction, extra_input) if isinstance(part, str) and part.strip())
        completion = sample.get("output")
    return isinstance(prompt, str) and bool(prompt.strip()) and isinstance(completion, str) and bool(completion.strip())


def _load_training_dataset_rows(path: Path) -> tuple[list[object], int, str]:
    """Load supported JSON or JSONL containers without executing or coercing data."""
    suffix = path.suffix.casefold()
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        source_format = "json"
        if isinstance(payload, list):
            rows = payload
            source_format = "json-array"
        elif isinstance(payload, dict):
            rows = None
            for key in ("data", "examples", "records", "train", "training_data"):
                candidate = payload.get(key)
                if isinstance(candidate, list):
                    rows = candidate
                    source_format = f"json-{key}"
                    break
            if rows is None:
                rows = [payload]
                source_format = "json-object"
        else:
            raise ValueError("A JSON dataset must contain an object, an array of objects, or an array under data/examples/records/train.")
        if len(rows) > MAX_TRAINING_DATASET_ROWS:
            raise ValueError(f"Dataset exceeds the {MAX_TRAINING_DATASET_ROWS} row safety limit.")
        return list(rows), 0, source_format

    rows: list[object] = []
    invalid = 0
    with path.open("r", encoding="utf-8-sig") as stream:
        for raw in stream:
            if not raw.strip():
                continue
            if len(rows) + invalid >= MAX_TRAINING_DATASET_ROWS:
                raise ValueError(f"Dataset exceeds the {MAX_TRAINING_DATASET_ROWS} row safety limit.")
            try:
                rows.append(json.loads(raw))
            except json.JSONDecodeError:
                invalid += 1
    return rows, invalid, "jsonl"


def inspect_training_dataset(dataset_path: str | Path) -> dict:
    """Bounded JSON/JSONL validation for chat/messages and prompt-completion SFT rows."""
    path = Path(dataset_path).expanduser()
    result = {"path": str(path), "exists": False, "valid": False, "examples": 0, "invalid": 0, "bytes": 0, "format": "unknown", "error": ""}
    try:
        if not path.is_file():
            result["error"] = "Dataset file was not found."
            return result
        size = path.stat().st_size
        result["exists"] = True
        result["bytes"] = size
        if size > MAX_TRAINING_DATASET_BYTES:
            result["error"] = f"Dataset exceeds the {MAX_TRAINING_DATASET_BYTES // (1024 * 1024)} MiB safety limit."
            return result
        try:
            rows, parse_invalid, source_format = _load_training_dataset_rows(path)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            result["invalid"] = 1
            result["error"] = f"Could not parse dataset: {exc}"
            return result
        result["invalid"] = parse_invalid
        formats: set[str] = set()
        for item in rows:
            if not isinstance(item, dict) or not _training_record_is_valid(item):
                result["invalid"] += 1
                continue
            result["examples"] += 1
            if isinstance(item.get("messages"), list):
                formats.add("chatml")
            elif isinstance(item.get("sample"), dict):
                formats.add("askozero-chat")
            elif item.get("instruction") and item.get("output"):
                formats.add("alpaca-instruction")
            else:
                formats.add("prompt-completion")
        detected_format = ",".join(sorted(formats)) if formats else "unknown"
        result["format"] = f"{source_format}+{detected_format}" if source_format != "jsonl" and detected_format != "unknown" else detected_format if detected_format != "unknown" else source_format
        result["valid"] = result["examples"] > 0 and result["invalid"] == 0 and not result["error"]
        if result["invalid"] and not result["error"]:
            result["error"] = "Dataset contains invalid JSON or unsupported rows; fix them before training."
        elif result["examples"] == 0 and not result["error"]:
            result["error"] = "Dataset contains no valid instruction/answer examples."
        return result
    except OSError as exc:
        result["error"] = f"Could not read dataset: {exc}"
        return result


def prepare_training_dataset_jsonl(dataset_path: str | Path, workspace: str | Path) -> str:
    """Convert a validated .json document to a canonical JSONL file for engines."""
    source = Path(dataset_path).expanduser().resolve()
    if source.suffix.casefold() != ".json":
        return str(source)
    inspection = inspect_training_dataset(source)
    if not inspection.get("valid"):
        raise ValueError(inspection.get("error") or "The selected JSON dataset is invalid.")
    rows, invalid, _source_format = _load_training_dataset_rows(source)
    if invalid:
        raise ValueError("The selected JSON dataset contains invalid entries.")
    target_dir = Path(workspace).expanduser().resolve() / "Training" / "PreparedDatasets"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{source.stem}_{uuid.uuid4().hex}.jsonl"
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")
    return str(target)


def _is_legacy_training_env_path(value: str) -> bool:
    normalized = str(value or "").replace("\\", "/").lower()
    return "training_env" in [part for part in normalized.split("/") if part]


def resolve_training_python(
    requested: str = "", base_model: str = "", workspace: str | Path | None = None,
    *, allow_system: bool = True,
) -> str:
    """Resolve an explicitly selected interpreter or ASKOZERO's bundled runtime.

    Installed/frozen builds require the bundled interpreter for the Native Trainer.
    Source/developer runs may fall back to a model-adjacent training_env for legacy
    workflows, but this path is never required or searched by an installed release.
    """
    if requested.strip() and not _is_legacy_training_env_path(requested):
        candidate = Path(requested.strip()).expanduser()
        return str(candidate.resolve()) if candidate.is_file() else ""

    bundled = resolve_bundled_training_python()
    if bundled:
        return bundled

    # Legacy developer-only fallback. A frozen/installed app must never depend on
    # an arbitrary Python environment beside a model folder or in the source tree.
    if not getattr(sys, "frozen", False):
        candidates: list[Path] = []
        if base_model.strip():
            model_path = Path(base_model).expanduser()
            try:
                model_root = model_path.resolve().parent
                candidates.extend((
                    model_root / "training_env" / "Scripts" / "python.exe",
                    model_root.parent / "training_env" / "Scripts" / "python.exe",
                ))
            except OSError:
                pass
        if workspace:
            work = Path(workspace).expanduser()
            candidates.extend((
                work / "training_env" / "Scripts" / "python.exe",
                work.parent / "training_env" / "Scripts" / "python.exe",
            ))
        for candidate in candidates:
            try:
                if candidate.is_file():
                    return str(candidate.resolve())
            except OSError:
                continue
        if sys.executable and Path(sys.executable).is_file() and "WindowsApps" not in sys.executable:
            return sys.executable

    if allow_system:
        return shutil.which("python") or shutil.which("python3") or ""
    return ""


def inspect_training_python(
    python_executable: str, extra_required: tuple[str, ...] = (), *, native_requirements: bool = True,
    extra_paths: tuple[str | Path, ...] = (),
) -> dict:
    """Inspect package metadata in the selected environment; never installs or mutates packages."""
    native = ("torch", "transformers", "peft", "safetensors", "accelerate") if native_requirements else ()
    required = tuple(dict.fromkeys((*native, *extra_required)))
    result: dict = {"path": python_executable, "available": False, "version": "", "packages": {}, "cuda": False, "cudaDevices": [], "acceleratorDevices": [], "defaultDevice": "cpu", "torchBackend": "cpu", "acceleratorAvailable": False, "computeBackends": [{"id": "cpu", "available": True, "selectable": True, "deviceApi": "cpu", "devices": []}], "cpuThreads": 0, "error": ""}
    if not python_executable:
        result["error"] = "No Python interpreter was found for model training."
        return result
    probe_lines = [
        "import importlib.util, importlib.metadata, json, sys",
        "sys.path.insert(0, " + json.dumps(str(Path(__file__).resolve().parent)) + ")",
        "from compute_backends import probe_torch_runtime",
        "extra = json.loads(" + json.dumps(json.dumps(list(extra_required))) + ")",
        "names = tuple(dict.fromkeys(('torch', 'transformers', 'peft', 'safetensors', 'accelerate', *extra)))",
        "packages = {}",
        "for name in names:",
        "    try: present = importlib.util.find_spec(name) is not None",
        "    except Exception: present = False",
        "    try: version = importlib.metadata.version(name) if present else ''",
        "    except Exception: version = 'present'",
        "    packages[name] = {'available': present, 'version': version}",
        "torch_report = {'torchBackend':'cpu','acceleratorAvailable':False,'computeBackends':[{'id':'cpu','available':True,'selectable':True,'deviceApi':'cpu','devices':[]}],'cuda':False,'cudaDevices':[],'acceleratorDevices':[],'defaultDevice':'cpu'}; threads = 0",
    ]
    if native_requirements:
        probe_lines.extend([
            "if packages['torch']['available']:",
            "    try:",
            "        import torch; torch_report = probe_torch_runtime(torch); threads = int(torch.get_num_threads())",
            "    except Exception:",
            "        packages['torch']['available'] = False",
        ])
    probe_lines.append("print(json.dumps({'version': sys.version.split()[0], 'packages': packages, **torch_report, 'cpuThreads': threads}))")
    probe = "\n".join(probe_lines)
    try:
        probe_options = {
            "capture_output": True, "text": True, "encoding": "utf-8",
            "errors": "replace", "timeout": 40, "check": False,
        }
        probe_env = os.environ.copy()
        paths = [str(Path(item).expanduser()) for item in extra_paths if str(item).strip()]
        if paths:
            existing_pythonpath = probe_env.get("PYTHONPATH", "")
            probe_env["PYTHONPATH"] = os.pathsep.join(paths + ([existing_pythonpath] if existing_pythonpath else []))
            existing_managed = probe_env.get("ASKOZERO_TRAINING_SITE_PACKAGES", "")
            probe_env["ASKOZERO_TRAINING_SITE_PACKAGES"] = os.pathsep.join(
                paths + ([existing_managed] if existing_managed else [])
            )
        probe_options["env"] = probe_env
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            probe_options["creationflags"] = subprocess.CREATE_NO_WINDOW
        completed = subprocess.run([python_executable, "-c", probe], **probe_options)
        if completed.returncode != 0:
            result["error"] = (completed.stderr or completed.stdout or "Python environment probe failed.")[-4000:]
            return result
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
        result.update(payload)
        result["available"] = all(result.get("packages", {}).get(name, {}).get("available") for name in required)
        missing = [name for name in required if not result.get("packages", {}).get(name, {}).get("available")]
        if missing:
            result["error"] = "Missing required packages: " + ", ".join(missing)
        return result
    except subprocess.TimeoutExpired:
        result["error"] = "Python environment inspection timed out after 40 seconds."
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        result["error"] = f"Could not inspect Python environment: {exc}"
    return result


def read_external_trainer_manifest(script_path: str | Path) -> dict | None:
    """Read the optional, non-executing ASKOZERO external-engine manifest."""
    script = Path(script_path).expanduser().resolve()
    manifest_path = script.parent / "ASKOZERO_TRAINER.json"
    if not manifest_path.is_file():
        return None
    if manifest_path.stat().st_size > 64 * 1024:
        raise ValueError("ASKOZERO_TRAINER.json exceeds 64 KiB.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if not isinstance(manifest, dict) or manifest.get("schemaVersion") != 1 or manifest.get("protocol") != "asko.training.v1":
        raise ValueError("External trainer manifest must declare schemaVersion=1 and protocol='asko.training.v1'.")
    entrypoint = str(manifest.get("entrypoint") or "").strip()
    resolved_entrypoint = (manifest_path.parent / entrypoint).resolve()
    if resolved_entrypoint != script or manifest_path.parent.resolve() not in resolved_entrypoint.parents:
        raise ValueError("External trainer manifest entrypoint must point to the selected script in the same folder.")
    for field in ("methods", "architectures", "modelFormats"):
        value = manifest.get(field)
        if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
            raise ValueError(f"External trainer manifest field '{field}' must be a non-empty string array.")
    capabilities = manifest.get("capabilities", {})
    if not isinstance(capabilities, dict) or any(not isinstance(value, bool) for value in capabilities.values()):
        raise ValueError("External trainer manifest 'capabilities' must contain boolean values.")
    packages = manifest.get("pythonPackages", [])
    if not isinstance(packages, list) or len(packages) > 64 or not all(isinstance(item, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", item.strip()) for item in packages):
        raise ValueError("External trainer manifest 'pythonPackages' must be an array of valid package names (maximum 64).")
    optimizers = manifest.get("optimizers", ["AdamW"])
    if not isinstance(optimizers, list) or len(optimizers) > 32 or not all(isinstance(item, str) and item.strip() for item in optimizers):
        raise ValueError("External trainer manifest 'optimizers' must be an array of optimizer names (maximum 32).")
    return {
        "id": str(manifest.get("id") or script.stem)[:100], "name": str(manifest.get("name") or script.stem)[:120],
        "script": str(script), "manifest": str(manifest_path), "protocol": "asko.training.v1",
        "methods": manifest["methods"], "architectures": manifest["architectures"],
        "modelFormats": manifest["modelFormats"], "pythonPackages": packages, "optimizers": optimizers, "capabilities": capabilities,
    }


def inspect_native_training_engine(
    training_python: str, base_model: str, dataset_path: str,
    workspace: str | Path | None = None, environment: dict | None = None,
) -> dict:
    use_managed_runtime = not training_python.strip() or _is_legacy_training_env_path(training_python)
    python_path = resolve_training_python("" if use_managed_runtime else training_python, base_model, workspace, allow_system=False)
    managed_site = (training_site_packages(workspace),) if workspace and use_managed_runtime else ()
    environment = environment or inspect_training_python(python_path, extra_paths=managed_site)
    model = {"exists": False, "valid": False, "modelType": "", "architectures": [], "error": ""}
    model_path = Path(base_model).expanduser() if base_model else None
    if model_path and model_path.is_dir():
        config_path = model_path / "config.json"
        if config_path.is_file():
            try:
                config = json.loads(config_path.read_text(encoding="utf-8"))
                weights = list(model_path.glob("*.safetensors")) + list(model_path.glob("*.safetensors.index.json")) + list(model_path.glob("pytorch_model*.bin"))
                tokenizer_files = any((model_path / name).is_file() for name in ("tokenizer.json", "tokenizer.model", "spiece.model")) or ((model_path / "vocab.json").is_file() and (model_path / "merges.txt").is_file())
                model.update({"exists": True, "modelType": str(config.get("model_type") or ""), "architectures": config.get("architectures", []) if isinstance(config.get("architectures"), list) else [], "valid": bool(weights and tokenizer_files), "tokenizerAvailable": tokenizer_files, "format": "safetensors" if any(path.name.endswith(".safetensors") for path in weights) else "pytorch-bin" if weights else "unknown"})
                if not weights: model["error"] = "No supported local model weight files were found."
                elif not tokenizer_files: model["error"] = "The local model folder is missing tokenizer files."
            except (OSError, json.JSONDecodeError) as exc:
                model["error"] = f"Could not read model config: {exc}"
        else:
            model["error"] = "Local model folder does not contain config.json."
    elif base_model:
        model["error"] = "The built-in trainer requires a supported local model folder."
    else:
        model["error"] = "Select a local model folder."
    dataset = inspect_training_dataset(dataset_path) if dataset_path.strip() else {"exists": False, "valid": False, "examples": 0, "invalid": 0, "format": "unknown", "error": "Choose a JSON or JSONL dataset, or create a test dataset."}
    model_supported = model.get("modelType", "").lower() == "qwen2"
    trainer_available = False
    trainer_error = ""
    try:
        trainer_available = resolve_native_training_entrypoint().is_file()
        if not trainer_available:
            trainer_error = "ASKOZERO built-in training entrypoint is not a file."
    except (OSError, RuntimeError) as exc:
        trainer_error = str(exc)
    ready = bool(
        environment.get("available")
        and model.get("valid")
        and model_supported
        and dataset.get("valid")
        and trainer_available
    )
    device = str(environment.get("defaultDevice") or ("cuda:0" if environment.get("acceleratorAvailable", environment.get("cuda")) else "cpu"))
    details = (
        "Ready for built-in adapter-based text-model training."
        if ready else
        f"Native Trainer runtime is unavailable: {trainer_error}"
        if not trainer_available else
        "Check the selected Python environment, local model and required packages."
    )
    return {
        "id": "asko-native-lora-v1", "name": "ASKOZERO Built-in Training Engine", "kind": "native", "protocol": "internal.v1",
        "ready": ready, "methods": ["LoRA"], "qlora": False, "resume": True,
        "environment": environment, "model": model, "dataset": dataset, "device": device,
        "trainerAvailable": trainer_available,
        "status": "ready" if ready else "needs_attention",
        "details": details,
    }


class TrainingEngineRegistry:
    """Small registry for the built-in trainer and one explicitly selected external engine.

    External scripts are never executed during discovery. Only their bounded source and
    optional ASKOZERO_TRAINER.json manifest are inspected.
    """

    @staticmethod
    def inspect_selected(pipeline_path: str, training_python: str, base_model: str,
                         dataset_path: str, workspace: str | Path | None = None) -> dict:
        pipeline_text = str(pipeline_path or "").strip()
        if not pipeline_text:
            use_managed_runtime = not training_python.strip() or _is_legacy_training_env_path(training_python)
            python_path = resolve_training_python("" if use_managed_runtime else training_python, base_model, workspace, allow_system=False)
            managed_site = (training_site_packages(workspace),) if workspace and use_managed_runtime else ()
            model_selected = bool(base_model.strip() and Path(base_model).expanduser().is_dir())
            dataset_selected = bool(dataset_path.strip() and Path(dataset_path).expanduser().is_file())
            # Prepare only when the bundled interpreter and both user inputs exist.
            # This avoids side effects in source-only inspection/mocked environments,
            # while the installed app can prepare its managed packages on first check.
            if (
                use_managed_runtime and workspace and model_selected and dataset_selected
                and python_path and Path(python_path).is_file()
            ):
                python_path = ensure_managed_training_runtime(workspace, python_path, callback=None)
            environment = inspect_training_python(python_path, extra_paths=managed_site)
            engine = inspect_native_training_engine(python_path, base_model, dataset_path, workspace, environment=environment)
            return {
                "qlora": False, "resume": True, "flags": [],
                "methodChoices": ["LoRA"], "optimizerChoices": ["AdamW"], "engine": engine,
            }

        python_path = resolve_training_python(training_python, base_model, workspace, allow_system=True)

        pipeline = Path(pipeline_text).expanduser().resolve()
        if not pipeline.is_file() or pipeline.suffix.lower() not in {".py", ".pyw"}:
            raise FileNotFoundError(f"Select an existing Python training script (.py/.pyw): {pipeline}")
        source = read_training_pipeline_source(pipeline)
        flags = sorted(declared_cli_flags(source))
        manifest = read_external_trainer_manifest(pipeline)
        environment = inspect_training_python(
            python_path, tuple(manifest["pythonPackages"]) if manifest else (), native_requirements=False,
        )
        model_info = {"valid": False, "architectures": [], "modelType": "", "format": "unknown", "compatible": False if base_model else None}
        if base_model:
            model_path = Path(base_model).expanduser()
            if model_path.is_file():
                suffix = model_path.suffix.casefold()
                known_formats = {".gguf": "gguf", ".safetensors": "safetensors", ".bin": "pytorch-bin"}
                if suffix in known_formats:
                    model_info.update({"valid": True, "format": known_formats[suffix]})
            elif model_path.is_dir():
                config_path = model_path / "config.json"
                if config_path.is_file():
                    try:
                        model_config = json.loads(config_path.read_text(encoding="utf-8"))
                        weights = list(model_path.glob("*.safetensors")) + list(model_path.glob("*.safetensors.index.json")) + list(model_path.glob("pytorch_model*.bin"))
                        model_info.update({
                            "valid": bool(weights),
                            "architectures": model_config.get("architectures", []) if isinstance(model_config.get("architectures"), list) else [],
                            "modelType": str(model_config.get("model_type") or ""),
                            "format": "safetensors" if any(path.name.endswith(".safetensors") for path in weights) else "pytorch-bin" if weights else "unknown",
                        })
                    except (OSError, json.JSONDecodeError):
                        pass
                elif list(model_path.glob("*.gguf")):
                    model_info.update({"valid": True, "format": "gguf"})
        dataset_info = inspect_training_dataset(dataset_path) if dataset_path else {
            "path": "", "exists": False, "valid": False, "examples": 0, "invalid": 0,
            "bytes": 0, "format": "unknown", "error": "Choose a JSON or JSONL dataset for this training engine.",
        }
        if manifest:
            declared_architectures = {item.casefold() for item in manifest["architectures"]}
            actual_architectures = {str(item).casefold() for item in model_info["architectures"]}
            if model_info["modelType"]:
                actual_architectures.add(model_info["modelType"].casefold())
            architecture_ok = bool(base_model and ("*" in declared_architectures or declared_architectures & actual_architectures))
            declared_formats = {item.casefold() for item in manifest["modelFormats"]}
            format_ok = bool(base_model and ("*" in declared_formats or model_info["format"].casefold() in declared_formats or "huggingface" in declared_formats or "hf" in declared_formats))
            model_info["compatible"] = bool(model_info["valid"] and architecture_ok and format_ok) if base_model else False
            method_choices = manifest["methods"]
            engine_ready = bool(environment.get("available") and model_info["compatible"] and dataset_info.get("valid"))
            details = "Manifest verified; Python packages, model architecture/format and dataset checked."
        else:
            method_choices = cli_flag_choices(source, "--method")
            # Legacy scripts are explicitly user-selected and may support formats
            # whose metadata ASKOZERO cannot inspect. Do not invent compatibility.
            # Keep their readiness tied to the selected Python environment and, when
            # supplied, the common JSONL dataset contract.
            dataset_ok = not dataset_path or bool(dataset_info.get("valid"))
            engine_ready = bool(environment.get("available") and dataset_ok)
            details = "Legacy CLI script detected. Static argument inspection is not proof of runtime compatibility."
        required_packages = [name for name, info in environment.get("packages", {}).items() if name in (manifest or {}).get("pythonPackages", []) and not info.get("available")]
        if required_packages:
            engine_ready = False
        engine = {
            "id": manifest.get("id") if manifest else pipeline.stem,
            "name": manifest.get("name") if manifest else pipeline.name,
            "kind": "external", "protocol": manifest.get("protocol") if manifest else "legacy-cli",
            "ready": engine_ready, "manifestVerified": bool(manifest),
            "environment": environment, "model": model_info, "dataset": dataset_info,
            "methods": method_choices, "missingPackages": required_packages, "details": details,
        }
        return {
            "pipeline": str(pipeline), "flags": flags,
            "qlora": bool(manifest["capabilities"].get("qlora", False)) if manifest else any(cli_flag_takes_value(source, flag) is False for flag in ("--qlora", "--use-qlora", "--load-in-4bit")),
            "resume": bool(manifest["capabilities"].get("resume", False)) if manifest else any(cli_flag_takes_value(source, flag) is True for flag in ("--resume-from-checkpoint", "--resume")),
            "methodChoices": method_choices, "optimizerChoices": manifest["optimizers"] if manifest else cli_flag_choices(source, "--optimizer"),
            "engine": engine,
        }

class ModelTrainingLauncher:
    """Запускает выбранный скрипт обучения и проверяет объявленные им параметры."""

    def __init__(
        self,
        base_dir: Path,
        dataset_logger: DatasetLogger,
        synthesis_manager: SynthesisDatasetManager | None = None,
    ):
        self.base_dir = base_dir
        self.dataset_logger = dataset_logger
        self.synthesis_manager = synthesis_manager
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
    def resolve_python_bin(self) -> str:
        venv_py = self.base_dir / ".venv_build" / "Scripts" / "python.exe"
        if venv_py.is_file():
            return str(venv_py)
        # A PyInstaller worker executable is not a general-purpose Python
        # interpreter and must never be used to execute a training script.
        if not getattr(sys, "frozen", False) and sys.executable and "WindowsApps" not in sys.executable:
            return sys.executable
        return shutil.which("python") or shutil.which("python3") or ""

    @staticmethod
    def pipeline_declares_flag(source: str, flag: str) -> bool:
        """Return True only when a flag is explicitly declared by argparse."""
        return str(flag) in declared_cli_flags(source)

    def find_pipeline_script(self) -> Path | None:
        for cand in (
            self.base_dir / "run_az_pipeline.py",
            self.base_dir / "run_az_pipeline_2.py",
            *[d / "run_az_pipeline.py" for d in _candidate_dirs()],
        ):
            if cand.is_file():
                return cand
        return None

    def find_prepare_models_script(self) -> Path | None:
        for cand in (
            self.base_dir / "prepare_models.py",
            *[d / "prepare_models.py" for d in _candidate_dirs()],
        ):
            if cand.is_file():
                return cand
        return None

    def find_training_entry(self) -> Path | None:
        candidates = [
            self.base_dir / "train_lora.py",
            self.base_dir / "train_lora_az.py",
            self.base_dir / "train_lora_az_2.py",
            self.base_dir / "train_lora_az_3.py",
            self.base_dir / "train_model.py",
            self.base_dir / "train.py",
            self.base_dir / "training" / "train.py",
            self.base_dir / "scripts" / "train_az.py",
            *[d / "train_lora.py" for d in _candidate_dirs()],
            *[d / "train_lora_az.py" for d in _candidate_dirs()],
            *[d / "train_model.py" for d in _candidate_dirs()],
            *[d / "train.py" for d in _candidate_dirs()],
        ]
        for cand in candidates:
            if cand.is_file():
                return cand
        return None

    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def _run_cmd_stream(self, cmd: list[str], work_dir: Path, label: str, log_cb=None, env: dict[str, str] | None = None) -> int:
        run_kwargs: dict = {
            "cwd": str(work_dir),
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "errors": "replace",
        }
        if env is not None:
            run_kwargs["env"] = env
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            run_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        if log_cb:
            if label == "ASKOZERO Native Trainer":
                # Emit a stable message key; the UI renders it in the active locale.
                log_cb(json.dumps({"protocol": "asko.training.v1", "type": "log", "messageKey": "trainingNativeEngineLaunching"}, ensure_ascii=True, separators=(",", ":")))
            else:
                log_cb(f"[TRAIN-LLM] Launching {label}...")

        proc = subprocess.Popen(cmd, **run_kwargs)
        with self._lock:
            self._proc = proc
        try:
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    line = raw_line.strip()
                    if line and log_cb:
                        log_cb(f"[TRAIN-LLM-LOG] {line[:8192]}")
            return proc.wait()
        finally:
            with self._lock:
                if self._proc is proc:
                    self._proc = None

    def stop(self):
        """Останавливает активный процесс обучения по запросу пользователя."""
        with self._lock:
            proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                if sys.platform == "win32":
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        timeout=6, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                else:
                    proc.terminate()
                    proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            return True
        return False

    def _launch_native_training(self, settings: dict, log_cb=None) -> int:
        model_path = str(settings.get("base_model", "")).strip()
        if not model_path:
            raise ValueError("Select a local model folder before training.")
        epochs = int(settings.get("epochs", 1))
        max_seq_len = int(settings.get("max_seq_len", 256))
        batch_size = int(settings.get("batch_size", 1))
        grad_accum = int(settings.get("grad_accum", 1))
        learning_rate = float(settings.get("lr", 0.0002))
        min_samples = max(1, int(settings.get("min_samples", 1)))
        val_ratio = float(settings.get("val_ratio", 0.1))
        if not 1 <= epochs <= 50: raise ValueError("Native Trainer supports 1–50 epochs per run.")
        if not 32 <= max_seq_len <= 8192: raise ValueError("Native Trainer sequence length must be between 32 and 8192 tokens.")
        if not 1 <= batch_size <= 8: raise ValueError("Native Trainer batch size must be between 1 and 8.")
        if not 1 <= grad_accum <= 128: raise ValueError("Gradient accumulation must be between 1 and 128.")
        if not 0 < learning_rate <= 0.01: raise ValueError("Learning rate must be greater than zero and at most 0.01.")
        if not 0 <= val_ratio <= 0.5: raise ValueError("Validation ratio must be between 0 and 0.5.")
        if min_samples > MAX_TRAINING_DATASET_ROWS: raise ValueError("Minimum example count exceeds the dataset safety limit.")
        dataset_path = str(settings.get("dataset_path", "")).strip()
        if not dataset_path:
            raise ValueError("Choose a validated JSON or JSONL dataset or create the built-in test dataset before starting the Native Trainer.")
        dataset = inspect_training_dataset(dataset_path)
        if not dataset.get("valid") or int(dataset.get("examples", 0)) < min_samples:
            raise ValueError(dataset.get("error") or f"Dataset has {dataset.get('examples', 0)} valid examples; {min_samples} are required.")
        dataset_runtime_path = prepare_training_dataset_jsonl(dataset_path, self.base_dir)
        configured_training_python = str(settings.get("training_python", "")).strip()
        use_managed_runtime = not configured_training_python or _is_legacy_training_env_path(configured_training_python)
        python_bin = resolve_training_python("" if use_managed_runtime else configured_training_python, model_path, self.base_dir, allow_system=False)
        if use_managed_runtime:
            python_bin = ensure_managed_training_runtime(self.base_dir, python_bin or None, callback=log_cb)
            managed_site = (training_site_packages(self.base_dir),)
            process_environment = training_python_environment(self.base_dir)
        else:
            managed_site = ()
            process_environment = os.environ.copy()
        environment = inspect_training_python(python_bin, extra_paths=managed_site)
        if not environment.get("available"):
            raise RuntimeError(environment.get("error") or "The ASKOZERO-managed Python environment is missing required ML libraries.")
        model_info = inspect_native_training_engine(python_bin, model_path, dataset_runtime_path, self.base_dir, environment=environment)
        if not model_info.get("ready"):
            raise RuntimeError(model_info.get("model", {}).get("error") or model_info.get("details") or "Native Trainer cannot use this model.")
        if str(settings.get("method", "LoRA")).casefold() != "lora":
            raise ValueError("The built-in trainer supports only its declared adapter-based method. Select an engine that declares support for other methods.")
        optimizer = str(settings.get("optimizer", "auto")).strip().lower()
        if optimizer not in {"", "auto", "adamw", "adamw_torch"}:
            raise ValueError("The built-in trainer supports its configured optimizer only; select Auto or use an engine that declares another optimizer.")
        requested_device = str(settings.get("device") or "").strip().lower()
        if not requested_device:
            requested_device = "cpu" if settings.get("cpu", False) else "auto"
        accelerator_devices = environment.get("acceleratorDevices") if isinstance(environment.get("acceleratorDevices"), list) else []
        if not accelerator_devices:
            accelerator_devices = environment.get("cudaDevices") if isinstance(environment.get("cudaDevices"), list) else []
        torch_backend = str(environment.get("torchBackend") or "cpu")
        if requested_device in ("", "auto", "default"):
            requested_device = str(environment.get("defaultDevice") or ("cuda:0" if environment.get("acceleratorAvailable", environment.get("cuda")) and accelerator_devices else "cpu"))
        if requested_device == "cuda":
            requested_device = str(environment.get("defaultDevice") or "cuda:0")
        if requested_device == "cpu":
            pass
        elif requested_device.startswith(("cuda:", "rocm_hip:", "hip:", "rocm:", "xpu:")):
            try:
                selected_index = int(requested_device.split(":", 1)[1])
            except ValueError as exc:
                raise ValueError(f"Invalid accelerator device selection: {requested_device}.") from exc
            requested_prefix = requested_device.split(":", 1)[0]
            requested_backend = "rocm_hip" if requested_prefix in ("rocm_hip", "hip", "rocm") else "xpu" if requested_prefix == "xpu" else None
            def device_matches(item: dict) -> bool:
                if not isinstance(item, dict) or int(item.get("index", -1)) != selected_index:
                    return False
                item_backend = str(item.get("backendId") or torch_backend)
                item_api = str(item.get("deviceApi") or ("cuda" if item_backend in ("cuda", "rocm_hip", "unknown_accelerator") else item_backend))
                if requested_backend == "rocm_hip":
                    return item_backend == "rocm_hip" and item_api == "cuda"
                if requested_backend == "xpu":
                    return item_backend == "xpu" and item_api == "xpu"
                return item_api == "cuda" and item_backend in ("cuda", "rocm_hip", "unknown_accelerator")
            selected = next((item for item in accelerator_devices if device_matches(item)), None)
            if not environment.get("acceleratorAvailable", environment.get("cuda")) or selected is None:
                raise RuntimeError(f"Selected accelerator device {requested_device} is not available in the chosen Python environment.")
            if requested_backend == "xpu":
                requested_device = f"xpu:{selected_index}"
            elif requested_backend == "rocm_hip":
                requested_device = f"cuda:{selected_index}"
            else:
                requested_device = f"cuda:{selected_index}"
        else:
            raise ValueError(f"Unsupported Native Trainer device selection: {requested_device}. This trainer supports Auto, CPU and the detected PyTorch CUDA/ROCm or XPU APIs.")
        cpu_threads = int(settings.get("cpu_threads", 0) or 0)
        if not 0 <= cpu_threads <= 256:
            raise ValueError("CPU thread count must be between 0 (automatic) and 256.")
        gpu_memory_fraction = float(settings.get("gpu_memory_fraction", 0.8))
        if not 0.1 <= gpu_memory_fraction <= 1.0:
            raise ValueError("GPU memory limit must be between 10% and 100%.")
        trainer = resolve_native_training_entrypoint()
        display_name = safe_name(str(settings.get("display_name") or Path(model_path).name))
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_dir = self.base_dir / "Training" / "Adapters" / display_name / stamp
        output_dir.mkdir(parents=True, exist_ok=False)
        cmd = [
            python_bin, "-u", str(trainer),
            "--base-model", model_path,
            "--dataset", dataset_runtime_path,
            "--output-dir", str(output_dir),
            "--epochs", str(epochs),
            "--max-seq-len", str(max_seq_len),
            "--batch-size", str(batch_size),
            "--grad-accum", str(grad_accum),
            "--learning-rate", str(learning_rate),
            "--min-samples", str(min_samples),
            "--val-ratio", str(val_ratio),
            "--seed", str(max(0, int(settings.get("seed", 42)))),
            "--device", requested_device,
            "--cpu-threads", str(cpu_threads),
            "--gpu-memory-fraction", str(gpu_memory_fraction),
        ]
        resume = str(settings.get("resume_checkpoint", "")).strip()
        if resume:
            cmd.extend(["--resume-checkpoint", resume])
        if not settings.get("gradient_checkpointing", True):
            cmd.append("--no-gradient-checkpointing")
        if log_cb:
            log_cb(f"[TRAIN] Engine: ASKOZERO Native Trainer v1 · Python {environment.get('version', 'unknown')}")
            log_cb(f"[TRAIN] Model: {model_path} · {model_info.get('model', {}).get('modelType', 'unknown')}")
            log_cb(f"[TRAIN] Dataset: {dataset.get('examples')} valid examples · {dataset.get('format')}")
            log_cb(f"[TRAIN] Output: {output_dir}")
        return self._run_cmd_stream(cmd, self.base_dir, "ASKOZERO Native Trainer", log_cb=log_cb, env=process_environment)

    def _launch_external_training(self, settings: dict, pipeline: Path, log_cb=None) -> int:
        source = read_training_pipeline_source(pipeline)
        python_bin = resolve_training_python(
            str(settings.get("training_python", "")), str(settings.get("base_model", "")), self.base_dir,
            allow_system=True,
        )
        if not python_bin:
            raise RuntimeError("No valid Python interpreter was found for the external training engine.")
        manifest = read_external_trainer_manifest(pipeline)
        resume_path = str(settings.get("resume_checkpoint", "")).strip()
        method_value = str(settings.get("method", "LoRA")).strip()
        optimizer_value = str(settings.get("optimizer", "auto")).strip()
        if manifest:
            dataset_path = str(settings.get("dataset_path", "")).strip()
            dataset_info = inspect_training_dataset(dataset_path) if dataset_path else {"valid": False, "examples": 0, "format": "unknown", "error": "Choose a JSON or JSONL dataset for this training engine."}
            minimum_examples = max(1, int(settings.get("min_samples", 1)))
            if not dataset_info.get("valid") or int(dataset_info.get("examples", 0)) < minimum_examples:
                raise ValueError(dataset_info.get("error") or f"Dataset has fewer than {minimum_examples} valid examples.")
            dataset_runtime_path = prepare_training_dataset_jsonl(dataset_path, self.base_dir)
            environment = inspect_training_python(
                python_bin, tuple(manifest["pythonPackages"]), native_requirements=False,
            )
            if not environment.get("available"):
                raise RuntimeError(environment.get("error") or "External engine Python requirements are not satisfied.")
            inspected = TrainingEngineRegistry.inspect_selected(str(pipeline), python_bin, str(settings.get("base_model", "")), dataset_runtime_path, self.base_dir)
            if not inspected.get("engine", {}).get("ready"):
                raise ValueError(inspected.get("engine", {}).get("details") or "External engine is not compatible with the selected model and Python environment.")
            if method_value.casefold() not in {value.casefold() for value in manifest["methods"]}:
                raise ValueError(f"External trainer manifest does not declare method {method_value}.")
            if optimizer_value.casefold() not in {"", "auto"} and optimizer_value.casefold() not in {value.casefold() for value in manifest["optimizers"]}:
                raise ValueError(f"External trainer manifest does not declare optimizer {optimizer_value}.")
            job_dir = self.base_dir / "Training" / "Jobs"
            job_dir.mkdir(parents=True, exist_ok=True)
            job_path = job_dir / f"{uuid.uuid4().hex}.json"
            output_dir = self.base_dir / "Training" / "ExternalResults" / uuid.uuid4().hex
            output_dir.mkdir(parents=True, exist_ok=False)
            job = {
                "schemaVersion": 1,
                "protocol": "asko.training.v1",
                "operation": "train",
                "model": {"path": str(settings.get("base_model", "")), "displayName": str(settings.get("display_name", ""))},
                "dataset": {"path": dataset_runtime_path, "format": "jsonl", "sourcePath": dataset_path, "sourceFormat": str(dataset_info.get("format") or "unknown"), "examples": int(dataset_info.get("examples", 0))},
                "method": method_value,
                "optimizer": optimizer_value,
                "parameters": {
                    "epochs": int(settings.get("epochs", 1)), "minSamples": minimum_examples, "maxSeqLen": int(settings.get("max_seq_len", 256)),
                    "batchSize": int(settings.get("batch_size", 1)), "gradAccum": int(settings.get("grad_accum", 1)),
                    "learningRate": float(settings.get("lr", 0.0002)), "validationRatio": float(settings.get("val_ratio", 0.1)),
                    "seed": int(settings.get("seed", 42)), "cpu": requested_device == "cpu",
                    "device": requested_device, "computeBackend": torch_backend, "cpuThreads": cpu_threads,
                    "gpuMemoryFraction": gpu_memory_fraction,
                    "gradientCheckpointing": bool(settings.get("gradient_checkpointing", True)),
                },
                "resumeCheckpoint": resume_path or None,
                "outputDirectory": str(output_dir),
            }
            job_path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
            cmd = [python_bin, "-u", str(pipeline), "--askozero-job", str(job_path)]
            if log_cb:
                log_cb(f"[TRAIN] Engine: {manifest['name']} · protocol asko.training.v1")
                log_cb(f"[TRAIN] Job manifest: {job_path}")
        else:
            # Backward-compatible legacy CLI support. Declared flags are checked
            # before launch; unknown flags are never injected into the script.
            declared = declared_cli_flags(source)
            value_args = {
                "--base-dir": str(self.base_dir), "--base-model": str(settings.get("base_model", "")),
                "--min-samples": str(settings.get("min_samples", 1)), "--val-ratio": str(settings.get("val_ratio", 0.1)),
                "--seed": str(settings.get("seed", 42)), "--epochs": str(settings.get("epochs", 1)),
                "--max-seq-len": str(settings.get("max_seq_len", 256)), "--batch-size": str(settings.get("batch_size", 1)),
                "--grad-accum": str(settings.get("grad_accum", 1)), "--lr": str(settings.get("lr", 0.0002)),
            }
            required = ("--base-model", "--epochs", "--batch-size", "--lr")
            missing = [flag for flag in required if flag not in declared]
            if missing:
                raise ValueError("Legacy external script is missing required CLI parameters: " + ", ".join(missing) + ". Add ASKOZERO_TRAINER.json to use the stable protocol.")
            cmd = [python_bin, "-u", str(pipeline)]
            for flag, value in value_args.items():
                if flag in declared:
                    cmd.extend([flag, value])
            if method_value.casefold() not in {"lora", "qlora"}:
                choices = cli_flag_choices(source, "--method")
                choice = next((item for item in choices if item.casefold() == method_value.casefold()), None)
                if not choice:
                    raise ValueError(f"External script does not declare training method {method_value}.")
                cmd.extend(["--method", choice])
            elif "--method" in declared:
                choices = cli_flag_choices(source, "--method")
                choice = next((item for item in choices if item.casefold() == method_value.casefold()), None)
                if choice:
                    cmd.extend(["--method", choice])
            if method_value.casefold() == "qlora":
                qlora_flag = next((flag for flag in ("--qlora", "--use-qlora", "--load-in-4bit") if cli_flag_takes_value(source, flag) is False), None)
                if not qlora_flag:
                    raise ValueError("The selected external script does not declare a compatible quantized-mode flag.")
                cmd.append(qlora_flag)
            if optimizer_value.casefold() != "auto":
                choices = cli_flag_choices(source, "--optimizer")
                choice = next((item for item in choices if item.casefold() == optimizer_value.casefold()), None)
                if not choice:
                    raise ValueError(f"External script does not declare optimizer {optimizer_value}.")
                cmd.extend(["--optimizer", choice])
            if resume_path:
                resume_flag = next((flag for flag in ("--resume-from-checkpoint", "--resume") if cli_flag_takes_value(source, flag) is True), None)
                if not resume_flag:
                    raise ValueError("Legacy external script does not declare a checkpoint path argument.")
                cmd.extend([resume_flag, resume_path])
            if "--cpu" in declared and cli_flag_takes_value(source, "--cpu") is False and settings.get("cpu", True):
                cmd.append("--cpu")
            if "--gradient-checkpointing" in declared and cli_flag_takes_value(source, "--gradient-checkpointing") is False and settings.get("gradient_checkpointing", True):
                cmd.append("--gradient-checkpointing")
            if log_cb:
                log_cb(f"[TRAIN] Engine: legacy CLI script · runtime support is not cryptographically verified")
        if log_cb:
            log_cb(f"[TRAIN] Launching external engine: {pipeline.name}")
        return self._run_cmd_stream(cmd, pipeline.parent, pipeline.name, log_cb=log_cb)

    def launch_async(self, settings=None, log_cb=None, done_cb=None):
        settings = dict(settings or {})
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                if log_cb:
                    log_cb("[TRAIN] Training is already running.")
                return False

        def _worker():
            exit_code = 1
            try:
                pipeline_value = str(settings.get("pipeline_path", "")).strip()
                if pipeline_value:
                    pipeline = Path(pipeline_value).expanduser().resolve()
                    if not pipeline.is_file() or pipeline.suffix.lower() not in {".py", ".pyw"}:
                        raise FileNotFoundError(f"Selected training script was not found or is not Python: {pipeline}")
                    exit_code = self._launch_external_training(settings, pipeline, log_cb)
                else:
                    exit_code = self._launch_native_training(settings, log_cb)
                if log_cb:
                    log_cb(f"[TRAIN] Training process finished with exit code {exit_code}.")
                    if exit_code == 0:
                        log_cb("[TRAIN] Adapter and training report were saved. Check compatibility with the same base model before use.")
            except Exception as exc:
                if log_cb:
                    log_cb(f"[TRAIN ERROR] {exc}\n{traceback.format_exc(limit=3)}")
                exit_code = 2
            finally:
                with self._lock:
                    self._proc = None
                if done_cb:
                    done_cb(exit_code)

        threading.Thread(target=_worker, name="ASKOZERO-Training-Manager", daemon=True).start()
        return True

