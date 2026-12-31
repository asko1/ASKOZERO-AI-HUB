# Audio Studio — local engine integration

## Supported execution adapters

Audio Studio keeps two adapter modes:

- **ACE-Step 1.5** for local or remote audio generation/editing through the ACE-Step HTTP API.
- **ComfyUI / Workflow API** for user-supplied audio workflows. This keeps audio support extensible without hard-wiring one model family.

The ASKOZERO installer does not bundle ACE-Step, its Python environment, model weights, VAE, or optional 5Hz language model.

## Local ACE-Step setup

1. Install ACE-Step 1.5 separately, including its Python environment and required local model files.
2. In Audio Studio, select the ACE-Step repository/installation root.
3. Select the Python interpreter from that installation's `.venv`/`venv` when it is not auto-detected.
4. Install the selected DiT model and the `vae` folder under `<ACE-Step root>/checkpoints/`.
5. If the **Thinking** option is used for `text2music`, `lego`, or `complete`, also install and select the 5Hz LM folder under the same `checkpoints` directory. When Thinking is first enabled after a managed server has already been started without the LM, ASKOZERO safely restarts its own server with the selected LM; external servers are never restarted.
6. Enable automatic local-engine start to let ASKOZERO launch `python -m acestep.api_server` on the configured loopback endpoint.

For managed local launches, ASKOZERO checks the selected DiT folder and the mandatory `checkpoints/vae` folder before starting. The optional 5Hz LM is checked only when the requested task needs Thinking. The paths must resolve inside the selected installation's `checkpoints` directory because ACE-Step's API resolves these model names there and otherwise invokes its model downloader. Missing folders are reported before the server starts.

The managed server is launched with Hugging Face, Transformers, and ModelScope offline flags and with eager model initialization disabled. A missing checkpoint is a local setup error; it is not silently downloaded. The server process uses the selected ACE-Step Python interpreter and its own dependencies, not ASKOZERO's packaged Worker Python.

## Audio tasks

ACE-Step task types exposed by Audio Studio:

- `text2music`: generate audio from a text description and optional lyrics.
- `cover`: create a cover/re-arrangement from source audio; an optional reference audio can guide style.
- `repaint`: replace a selected time range in source audio.
- `lego`: continue/extend audio from an existing source.
- `extract`: extract separated audio stems where supported by the installed ACE-Step version.
- `complete`: complete/continue an audio segment from source material.

Audio files are sent as multipart `src_audio` / `reference_audio` fields to the selected API. Generation is asynchronous: ASKOZERO submits a task, polls its status, then downloads the returned `/v1/audio` result into the configured workspace output folder. Output filenames are collision-safe and never overwrite an earlier result.

## Process ownership and resource coordination

ASKOZERO starts and stops only the ACE-Step process it created itself. A healthy API started manually by the user or another application is treated as externally owned and is never terminated. Before another local GPU task needs memory, ASKOZERO may stop its own managed ACE-Step process; the next audio task starts it again. Remote ACE-Step and remote ComfyUI endpoints are not stopped or treated as local GPU consumers. Local GPU chat, deep synthesis, model verification, and summaries release the managed ACE-Step process before loading another ASKOZERO-owned GPU workload; the next audio task starts it again with the same model/LM configuration.

Logs from a managed ACE-Step process are written to the application log directory as `ace-step-api.log` and use the existing bounded log rotation.


## Track extraction and completion controls

ACE-Step exposes additional Base DiT operations beyond text-to-audio: `extract` and `lego` require a `track_name`; `complete` requires `track_classes`. ASKOZERO sends these as explicit request fields. `track_classes` is submitted as a comma-separated form string because the API request builder wraps a scalar form value into a one-item list; JSON-encoding an array inside the field would make it literal prompt text. These extended operations require a Base DiT checkpoint; Turbo models expose only the supported subset. The UI shows this compatibility note before launch.

The optional 5Hz LM lifecycle is keyed by its resolved checkpoint path, not a boolean. If the selected local LM path changes, or Thinking is enabled after a server was started without that LM, ASKOZERO restarts only its own managed ACE-Step process with the new checkpoint. Externally managed API servers are never restarted.
