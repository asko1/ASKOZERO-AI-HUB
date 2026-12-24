# Build 93 engineering status — five accepted priorities

Build 93 is a narrow Monitoring graph presentation correction; it does not change the five accepted engineering workstreams.

1. **Resource monitoring:** CPU/RAM/GPU/VRAM sampling is unchanged. The VRAM history chart now uses true percentages when total capacity is known, or a visibly relative auto-scale when it is not. All four history charts share a bottom-aligned slot. Unknown values remain unknown; no capacity is inferred.
2. **Model memory planning:** preserved from Build 86+; no changes in this build.
3. **LoRA lifecycle:** preserved from Build 85+; no changes in this build.
4. **Process reliability:** existing monitoring lifecycle and process watchers are unchanged.
5. **Windows reproducible builds:** existing Build 87+ lock generation and Test-before-Release gates are unchanged.

Build 93 remains a source candidate until target-Windows BUILD_TEST and Release acceptance complete.
