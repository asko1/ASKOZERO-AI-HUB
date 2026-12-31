import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import az_worker  # noqa: E402


def test_ace_step_worker_builds_documented_generation_and_edit_forms():
    text = az_worker._build_ace_step_audio_form(SimpleNamespace(
        task_type="text2music", prompt="cinematic ambient", lyrics="", duration=45,
        audio_format="wav", inference_steps=8, thinking=False, model="acestep-v15-turbo",
        bpm=100, repainting_start=0, repainting_end=-1, cover_strength=1.0,
    ))
    assert text["task_type"] == "text2music"
    assert text["prompt"] == "cinematic ambient"
    assert text["thinking"] == "false"
    assert text["audio_duration"] == "45"
    assert text["model"] == "acestep-v15-turbo"

    repaint = az_worker._build_ace_step_audio_form(SimpleNamespace(
        task_type="repaint", prompt="replace the chorus with synths", lyrics="", duration=30,
        audio_format="flac", inference_steps=12, thinking=False, model="", bpm=0,
        repainting_start=15, repainting_end=32, cover_strength=1.0,
    ))
    assert repaint["task_type"] == "repaint"
    assert repaint["repainting_start"] == "15.0"
    assert repaint["repainting_end"] == "32.0"
    assert repaint["chunk_mask_mode"] == "explicit"


def test_ace_step_worker_supports_cover_and_rejects_invalid_ranges():
    cover = az_worker._build_ace_step_audio_form(SimpleNamespace(
        task_type="cover", prompt="keep the melody, change arrangement", lyrics="", duration=30,
        audio_format="mp3", inference_steps=8, thinking=False, model="", bpm=0,
        repainting_start=0, repainting_end=-1, cover_strength=0.35,
    ))
    assert cover["audio_cover_strength"] == "0.35"
    try:
        az_worker._build_ace_step_audio_form(SimpleNamespace(
            task_type="repaint", prompt="edit", lyrics="", duration=30, audio_format="wav",
            inference_steps=8, thinking=False, model="", bpm=0, repainting_start=20,
            repainting_end=10, cover_strength=1.0,
        ))
    except ValueError as exc:
        assert "позже начала" in str(exc)
    else:
        raise AssertionError("ACE-Step repaint accepted an inverted time range")


def test_ace_step_response_unwrap_and_result_parser_follow_api_shape():
    payload = {"data": [{"task_id": "task-1", "status": 1,
                        "result": '[{"file":"/v1/audio?path=%2Ftmp%2Fresult.wav"}]'}],
               "code": 200, "error": None}
    data = az_worker._ace_step_unwrap_response(payload, "test")
    assert data[0]["status"] == 1
    assert az_worker._ace_step_result_files(data[0]["result"]) == [
        "/v1/audio?path=%2Ftmp%2Fresult.wav"
    ]


def test_ace_step_audio_download_never_overwrites_existing_result(tmp_path):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size):
            assert chunk_size > 0
            yield b"x" * 512

    class FakeSession:
        def get(self, url, stream, timeout, allow_redirects):
            assert "/v1/audio?path=" in url
            assert stream is True
            assert allow_redirects is False
            return FakeResponse()

    first = az_worker._download_ace_step_audio(
        FakeSession(), "http://127.0.0.1:8001", "/v1/audio?path=%2Ftmp%2Fsample.wav",
        tmp_path, "task-123456", 1, "wav",
    )
    second = az_worker._download_ace_step_audio(
        FakeSession(), "http://127.0.0.1:8001", "/v1/audio?path=%2Ftmp%2Fsample.wav",
        tmp_path, "task-123456", 1, "wav",
    )
    assert first.name == "az_audio_task-123_1.wav"
    assert second.name == "az_audio_task-123_1_1.wav"
    assert first.read_bytes() == second.read_bytes() == b"x" * 512


def test_audio_studio_exposes_local_engine_management_and_keeps_workflow_adapter():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    assert 'value="ace_step_api"' in app
    assert 'value="workflow_api"' in app
    assert "audio.engineRoot" in app
    assert "audio.pythonExecutable" in app
    assert "audio.autoStart" in app
    assert "acestep.api_server" in tasks
    assert '"HF_HUB_OFFLINE", "1"' in tasks
    assert '"TRANSFORMERS_OFFLINE", "1"' in tasks
    assert '"MODELSCOPE_OFFLINE", "1"' in tasks
    assert "_handle_ace_step_audio" in worker
    assert '"/release_task"' in worker or 'f"{base_url}/release_task"' in worker
    assert '"/query_result"' in worker or 'f"{base_url}/query_result"' in worker


def test_managed_ace_step_requires_local_dit_vae_and_optional_lm_checkpoint_directories():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "resolve_ace_step_checkpoint" in tasks
    assert 'Some("acestep-v15-turbo")' in tasks
    assert '"VAE"' in tasks
    assert '"5Hz LM"' in tasks
    assert '"ACESTEP_NO_INIT", "1"' in tasks
    assert "initialize_lm" in tasks
    assert "directory_has_entries" in tasks
    assert "должна находиться внутри" in tasks


def test_audio_localhost_subdomains_are_considered_loopback_without_broad_suffix_matching():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert 'normalized.to_ascii_lowercase().ends_with(".localhost")' in tasks
    assert 'assert!(is_loopback_host("audio.localhost"))' in tasks
    assert 'assert!(!is_loopback_host("localhost.example.invalid"))' in tasks


def test_light_theme_controls_have_explicit_checkbox_tooltip_and_card_edges():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    light_rules = css[css.index("/* Build 115 R25 — Light Blue control clarity"):]
    assert '.app-shell[data-theme="light-blue"] input[type="checkbox"]' in light_rules
    assert '.app-shell[data-theme="light-blue"] input[type="checkbox"]:checked' in light_rules
    assert "background-image: url(\"data:image/svg+xml" in light_rules
    assert '.app-shell[data-theme="light-blue"] .help-dot' in light_rules
    assert "border: 1px solid #7996b2" in light_rules
    assert "border: 1px solid #b7c8d8" in light_rules
    assert "box-shadow: 0 2px 8px" in light_rules


def test_audio_python_picker_accepts_non_exe_interpreters():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'choosePaths(undefined, false); if (paths[0]) updateConfig({audio:{...config.audio,pythonExecutable:paths[0]}})' in app


def test_ace_step_worker_sends_track_classes_as_api_text_field_not_json_blob():
    complete = az_worker._build_ace_step_audio_form(SimpleNamespace(
        task_type="complete", prompt="complete the rhythm section", lyrics="", duration=30,
        audio_format="wav", inference_steps=8, thinking=False, model="acestep-v15-base", bpm=0,
        repainting_start=0, repainting_end=-1, cover_strength=1.0,
        track_classes="drums, bass, guitar",
    ))
    assert complete["track_classes"] == "drums, bass, guitar"
    assert not complete["track_classes"].startswith("[")

    for task_type in ("extract", "lego"):
        form = az_worker._build_ace_step_audio_form(SimpleNamespace(
            task_type=task_type, prompt="separate the selected track", lyrics="", duration=30,
            audio_format="wav", inference_steps=8, thinking=False, model="acestep-v15-base", bpm=0,
            repainting_start=0, repainting_end=-1, cover_strength=1.0, track_name="vocals",
        ))
        assert form["track_name"] == "vocals"

def test_audio_studio_exposes_track_controls_and_base_model_guidance():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    locale = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "audioTrackName" in app and "trackName:" in app
    assert "audioTrackClasses" in app and "trackClasses:" in app
    assert "audioBaseModelTaskNote" in app and "audioBaseModelTaskNote" in locale
    assert "--track-name" in tasks and "--track-classes" in tasks

def test_managed_audio_server_remembers_selected_lm_path_not_only_loaded_boolean():
    state = (ROOT / "src-tauri" / "src" / "state.rs").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "managed_audio_lm_models: Arc<Mutex<HashMap<String, String>>>" in state
    assert "resolve_ace_step_lm_path(settings)" in tasks
    assert "loaded_lm_path.as_deref() != desired_lm_path.as_deref()" in tasks
    assert "managed_audio_lm_initialized" not in tasks


def test_ace_step_audio_download_rejects_cross_origin_links_before_sending_api_credentials(tmp_path):
    class FakeSession:
        called = False

        def get(self, *args, **kwargs):
            self.called = True
            raise AssertionError("cross-origin download must be rejected before the request")

    session = FakeSession()
    try:
        az_worker._download_ace_step_audio(
            session, "https://audio.example.invalid", "https://attacker.example.invalid/steal.wav",
            tmp_path, "task-123456", 1, "wav",
        )
    except RuntimeError as exc:
        assert "вне исходного API-сервера" in str(exc)
    else:
        raise AssertionError("ACE-Step cross-origin result URL was accepted")
    assert session.called is False


def test_ace_step_audio_download_rejects_redirects(tmp_path):
    class RedirectResponse:
        status_code = 302

        def raise_for_status(self):
            return None

    class FakeSession:
        def get(self, url, stream, timeout, allow_redirects):
            assert allow_redirects is False
            return RedirectResponse()

    try:
        az_worker._download_ace_step_audio(
            FakeSession(), "http://127.0.0.1:8001", "/v1/audio?path=%2Ftmp%2Fsample.wav",
            tmp_path, "task-123456", 1, "wav",
        )
    except RuntimeError as exc:
        assert "перенаправить" in str(exc)
    else:
        raise AssertionError("ACE-Step redirect was followed")
