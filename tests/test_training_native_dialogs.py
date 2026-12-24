from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_training_pickers_use_parented_native_tauri_dialogs():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "async fn pick_training_path(" in rust
    assert "window.dialog().file().set_parent(&window).set_title(title)" in rust
    assert '"model_folder" => dialog.blocking_pick_folder()' in rust
    assert '"training_script" => dialog.add_filter("Python training scripts", &["py", "pyw"]).blocking_pick_file()' in rust
    assert '"dataset" => dialog.add_filter("Training datasets (JSON / JSONL)", &["json", "jsonl"]).blocking_pick_file()' in rust
    assert "pick_training_path," in rust


def test_training_picker_returns_real_paths_and_checks_selected_file_types():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "selected.into_path()" in rust
    assert 'matches!(extension.as_str(), "py" | "pyw")' in rust
    assert 'matches!(extension.as_str(), "json" | "jsonl")' in rust
    assert "The selected model path is not a folder." in rust


def test_all_three_training_controls_call_the_same_native_picker_and_reinspect():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'pickTrainingPath("model_folder"' in app
    assert 'pickTrainingPath("training_script"' in app
    assert 'pickTrainingPath("dataset"' in app
    assert 'await inspectPipeline({ baseModel: path })' in app
    assert 'await inspectPipeline({ pipelinePath: path })' in app
    assert 'await inspectPipeline({ datasetPath: path })' in app
    assert app.count('type="button" className="secondary-button" disabled={Boolean(trainingPickerBusy)}') >= 2


def test_picker_dialog_failures_are_reported_and_cancellation_does_not_clear_paths():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'catch (error) {' in app
    assert 'notify(getBackendErrorMessage(error, configRef.current.language), "error")' in app
    assert 'if (!path) return;' in app
    assert 'trainingPickerLockRef.current = false;' in app
    assert 'setTrainingPickerBusy("");' in app


def test_training_resource_discovery_is_bounded_and_opt_in():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "async fn discover_training_resources(root_path: String)" in rust
    assert "const MAX_DIRS: usize = 80_000" in rust
    assert "const MAX_ITEMS: usize = 500" in rust
    assert "if ft.is_symlink() { continue; }" in rust
    assert '"discover_training_resources"' in app
    assert "applyTrainingDiscoveryItem" in app
    assert 'discover_training_resources,' in rust
    assert 'Duration::from_secs(20)' in rust
    assert '"json" | "jsonl"' in rust
    assert '"dataset", "train", "training", "data", "records", "examples", "conversation", "chat"' in rust
