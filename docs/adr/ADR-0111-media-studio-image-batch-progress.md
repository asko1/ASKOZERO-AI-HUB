# ADR-0111: Media Studio image-batch progress

## Status
Accepted — implemented in Development Build 108.

## Context
The progress display must describe the entire batch, not add one full 100% per generated image. A request for multiple images is processed sequentially. Counting each completed image as a percentage produced values such as 200% or 700% instead of progress through the requested batch.

## Decision
The Media Studio progress card displays a localized successful-output count (`Generated N of X`). N is updated from successful image events and Worker `created` counters; X is captured from the submitted request. The percentage and bar width come from normalized Worker batch progress and are clamped to 0–100%; they are not computed by multiplying the number of images by 100.

The Worker reports attempted completions, successful files and requested total independently. A completed image advances the overall batch by its share; progress inside the currently generating image contributes a fractional share. Failed images advance the attempt-progress percentage but do not inflate the successful-output count.

## Consequences
- Two successful outputs in a request for seven show `Сгенерировано 2 из 7`; the bar can never exceed 100%.
- The count remains accurate if an image attempt fails.
- Before the first output the UI shows `Сгенерировано 0 из X` while the Worker percentage can still advance through model loading and diffusion.
- All 15 UI locales reuse the `mediaImageBatchProgress` translation key.
