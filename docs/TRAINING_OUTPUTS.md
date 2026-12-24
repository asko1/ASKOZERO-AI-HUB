# Native Trainer output layout

The Native Trainer writes each run to:

`<workspace>\Training\Adapters\<display-name>\<run-timestamp>\`

For the previously reported run, the output directory was:

`D:\ASKOZERO_DATA\workspace\Training\Adapters\asko_daun\20261222_062125_892619`

The directory contains a PEFT LoRA adapter (normally `adapter_model.safetensors` and `adapter_config.json`), tokenizer assets copied from the base model, `training_report.json`, and `training_state.json`. Epoch checkpoint folders are also retained.

This is not a merged full model. The adapter contains only the trained low-rank weights and must be loaded with its compatible base Hugging Face model. The base model files are not modified. Native Trainer currently uses PEFT to resume training, but ASKOZERO does not yet expose a complete one-click workflow to attach this Hugging Face adapter to an existing chat endpoint or convert/merge it for llama.cpp.
