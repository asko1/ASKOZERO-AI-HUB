# ASKOZERO localization — current status

## Текущий статус источников — Development Build 84

Последний строгий source-level аудит Build 83/84 подтверждает **15 локалей**, **897 UI-ключей на локаль**, 0 пустых и 0 неиспользуемых мигрированных UI-ключей, 16 стабильных backend error codes и 41 worker-message keys. Каталог Model Manager содержит 19 ключей, Process Journal — 47 ключей. Сгенерированный `LOCALIZATION_INVENTORY.json` обновлён для текущего дерева исходников.

Это структурное покрытие, а не сертификация качества каждого перевода. Для релиза отдельно требуются native-speaker review и визуальная проверка `ar`, `ur`, `arz` в WebView на реальном Windows DPI/масштабировании.

Детальные записи Build 63 и более ранних версий ниже сохранены как история изменений; их числа и ограничения не следует трактовать как текущий статус.

---


## Историческая запись: состояние источников Build 67

Последний строгий аудит Build 66/67 подтверждает: 15 локалей, 836 структурных UI-ключей на локаль, 0 пустых и 0 неиспользуемых мигрированных UI-ключей; 16 backend error codes и 37 worker-message keys синхронизированы по 15 локалям. Это структурное покрытие, а не подтверждение качества перевода или визуальной проверки RTL.

Инвентарь 1 015 Rust/Python literal candidates — это список для смысловой классификации, а не число подтверждённых непереведённых надписей: в нём присутствуют внутренние значения, технические диагностики, legacy defaults и текст внешних инструментов. Для релиза отдельно требуются native-speaker review и визуальная проверка `ar`, `ur`, `arz` в WebView. Старые build-разделы ниже — исторические записи и не должны восприниматься как текущий статус.

---

# Локализация ASKOZERO AI Hub

## Историческая запись — Development Build 63 (20 декабря 2026)

На уровне исходников интерфейс ASKOZERO использует 15 локалей: `en`, `zh`, `hi`, `es`, `ar`, `fr`, `bn`, `pt`, `id`, `ur`, `ru`, `de`, `ja`, `pcm`, `arz`.

> Состояние Build 63 подтверждено source-level аудитами: 824 migrated UI keys на каждую из 15 локалей, 0 неиспользуемых ключей, 16 стабильных backend error codes и 37 worker-message keys. Добавлены статусы Chat и подписи универсальных STT/TTS argument templates. Структурные проверки не заменяют native-speaker review и визуальную проверку RTL.


### Build 63 — изменения локализации на тот момент

- Основной каталог содержит 824 migrated UI keys × 15 locale values. Строгий аудит проверяет непустые значения, key parity и placeholders.
- Новые статусы Chat («думаю», «генерирую», «выполнено за…») и строка скорости tokens/sec локализованы во всех 15 языках.
- Настройки аргументов STT/TTS и пояснения к заполнителям локализованы во всех 15 языках.
- В Build 61 удалена About-плашка о количестве языков; каталог и сам переключатель языков сохранены.
- Исходные ответы моделей и сообщения сторонних инструментов не переводятся автоматически: это содержимое пользователя/внешней системы, а не UI-копия ASKOZERO.


- Основной прикладной каталог: **824 используемых ключа × 15 языков**; строгий аудит Build 30/31/32/35/37/38 проверяет полноту строк, ссылки из `App.tsx`, неизвестные ключи и неиспользуемые ключи. Build 31 закрепил межслойную классификацию ошибок отсутствующих файлов/моделей/профилей/ресурсов; Build 32 исправил привязку `appliedToHub` к locale ID и добавил отдельную регрессионную проверку текста по каждой локали.
- Дополнительные каталоги: domain — 92 структурных ключа, application shell — 114, sidebar — 7, backend errors — 17 кодов, Model Manager — 19 ключей, Process Journal — 47, worker/native messages — 41 (срез Build 99; исторические записи ниже сохраняют значения своих сборок).
- Встроенные системные инструкции, тон ответа, Deep Synthesis и шаблоны суммаризации выбираются по локали. Пользовательские промпты, сообщения, пути, имена моделей и вывод сторонних инструментов не переводятся и не переписываются.
- Видимые JSX-тексты и основные accessibility-атрибуты проверяются TypeScript AST-аудитом. В Build 15/16 в JSX не осталось literal UI copy; единственное отдельное исключение в языковом селекторе — нативный эндоним `Русский`.
- Ошибки, статусы и известные этапы Python-worker/native задач используют версионированные коды/ключи и синхронизированные переводы. Необработанный вывод сторонних движков сохраняется для диагностики и не маскируется под перевод интерфейса.
- `getIntlLocale` сопоставляет app locale с валидными BCP-47 тегами (`pcm` → `en-NG`, `arz` → `ar-EG`). Числа, дата, время и единицы измерения форматируются по выбранному языку приложения, а не по настройкам ОС.
- Имена фильтров в native file picker передаются из локализованного `fileListLabel`; язык системной рамки диалога по-прежнему определяется ОС. Все прямые ошибки обновления каталога и открытия папок переводятся в безопасные локализованные категории backend-ошибок, а не выводятся через `String(error)`.
- Дополнительно проверено буквальное совпадение пользовательских значений с английским каталогом: исправлены ранее непереведённые подписи и формулировки в испанском, хинди, арабском, бенгальском, португальском, индонезийском, урду, русском, немецком, японском, Nigerian Pidgin и Egyptian Arabic. Оставшиеся 119 точных совпадений в каталоге UI и дополнительные 41 совпадение в каталоге shell/domain/sidebar (всего 160) явно allow-listed как технические аббревиатуры, названия форматов/движков/продуктов или корректные языковые когнаты.
- `tools/test_ui_locale_quality.cjs` проверяет все 824 × 15 значения UI, а также вложенные каталоги application shell, sidebar и domain: непустые переводы, точное соответствие placeholders и отсутствие нерассмотренных английских строк-копий. Этот тест включён в строгий аудит локализации.
- Корневой элемент получает `lang` и `dir` из активной локали. Пользовательский текст чата использует `dir="auto"`; пути и технические коды сохраняют LTR-направление в RTL-интерфейсе.
- В предыдущих сборках в разделе «О программе» была справочная подпись о поддержке 15 языков и языке ответов моделей. Она удалена из интерфейса в Build 61 по запросу пользователя; локализация и переключатель языков сохранены.

### Важные границы локализации

«Полная локализация» относится к собственным пользовательским строкам ASKOZERO. Она не должна изменять содержимое пользовательских данных, пользовательские системные инструкции, имена моделей, форматы, API-параметры, пути, protocol identifiers, команды, исходные логи сторонних движков или ответы модели. Оформление системных диалогов выбора файлов задаётся ОС и может использовать язык Windows, а не язык приложения; при этом имя фильтра файлов, которое передаёт ASKOZERO, локализуется по выбранному языку приложения.

Структурный аудит и тесты не заменяют проверку переводов носителями языка и визуальную проверку RTL при реальном запуске. Для `ar`, `ur`, `arz` необходима отдельная проверка верстки, смешанного текста, кнопок и таблиц на нескольких ширинах окна.
Точный английский текст, оставшийся в отдельных UI-значениях, проверяется отдельным allowlist-тестом; это не автоматический переводческий сертификат. Nigerian Pidgin и некоторые терминологические выражения требуют отдельной проверки носителями языка, даже если структурные проверки проходят.

### Build 16 — locale-aware formatting and RTL text handling

- Исправлено форматирование времени сообщений чата: оно больше не зависит от языка операционной системы.
- Добавлено центральное соответствие 15 внутренних language IDs валидным Intl locale tags; `arz` использует `ar-EG`, `pcm` — `en-NG`.
- Все динамические числа, счетчики загрузок/лайков и даты в Model Hub, инвентаризации моделей и журнале используют центральные форматтеры выбранной локали.
- Добавлена безопасная обработка некорректных дат/чисел и fallback неизвестного языка на английский.
- Переписана справочная заметка About на всех 15 языках: теперь она отражает текущую поддержку языков, но не обещает переводить ответы модели и сторонние логи; сама плашка была удалена из About в Build 61.
- Корневой контейнер получает корректный `lang`; текст сообщений и поле чата используют `dir="auto"`. Добавлены направленно-независимые CSS-правила для основных RTL-элементов, путей и технических данных.
- Новый исполняемый тест проверяет форматы чисел/дат/времени, направления текста и актуальность About copy для всех 15 локалей.

## Целевые языки

`ru`, `en`, `zh`, `hi`, `es`, `ar`, `fr`, `bn`, `pt`, `id`, `ur`, `de`, `ja`, `pcm`, `arz`.

Направление RTL включается для `ar`, `ur` и `arz`.

## Техническая структура

- `src/App.tsx` содержит выбор языка и локализацию навигации/экрана «О программе».
- `src/localization.ts` — типизированный каталог переводов для панели материалов обучения, поиска AI-объектов, типов и описаний найденных компонентов, открытия источников и стилей ответа.
- Технические имена моделей, форматы файлов, названия протоколов, API-параметры, команды и имена движков сохраняются в оригинальном виде, когда перевод ухудшил бы точность.
- Для найденных объектов Rust передаёт `detailsKey`; интерфейс выбирает локализованное описание. Не следует использовать русскоязычный `details` как постоянный UI fallback для поддерживаемого языка.

## Обязательный критерий полноты

Локализация не считается завершённой, пока пользовательские строки остаются на другом языке хотя бы на одном экране. Проверке подлежат не только кнопки и меню, но и динамические уведомления, ошибки Rust/Python worker, диалоги подтверждения, настройки, подсказки, результаты поиска, статусы задач, empty states и сообщения первого запуска.

Для завершения локализации требуется:

1. Извлечь все пользовательские строки из React, Rust и Python worker.
2. Перевести каждую строку для всех 15 языков и поместить её в общий каталог с устойчивым ключом.
3. Обеспечить корректные placeholders, plurals, форматы чисел/дат и RTL layouts.
4. Запретить незаметный fallback на другой язык для пользовательского текста.
5. Добавить проверку полноты каталога и визуально проверить каждый экран на каждом языке.

В текущем исходном пакете централизованно локализованы области, перечисленные выше, но весь интерфейс ещё не прошёл полный аудит. Это остаётся блокирующим требованием предрелиза.


## Localization infrastructure update — Development Build 5

- RTL direction is resolved centrally by `getAppDirection` for Arabic (`ar`), Urdu (`ur`) and Egyptian Arabic (`arz`). The root application shell consumes this helper; directional sidebar alignment has explicit RTL overrides.
- `formatAppMessage` provides safe named-placeholder interpolation for dynamic localized messages. It leaves unknown placeholders intact rather than silently deleting them.
- The localization audit now checks placeholder parity across the 15 catalogs in addition to key parity and explicitly reports remaining hardcoded Cyrillic-bearing lines in `App.tsx` as a blocker.
- A passing catalog audit is **not** a claim of full application localization. Remaining work includes extracting every visible string from React, Rust and Python, translating them in all 15 languages, and checking each screen at runtime in LTR and RTL.

## Development Build 6 — gate and inventory

- The application-shell catalog now contains 113 structural keys, including profile endpoint/model probing labels and common actions; all 15 locale objects are checked for matching keys and placeholder sets.
- `tools/inventory_tsx_strings.cjs` uses the TypeScript compiler API to inventory JSX text, JSX attributes, ordinary literals and template segments with source locations. `docs/LOCALIZATION_INVENTORY.json` also includes Cyrillic literals from active Rust/Python sources. This is a source inventory, not a semantic guarantee that every candidate is user-visible; protocol names, defaults, comments and repeated contexts need review.
- `BUILD_TEST.bat` runs the non-blocking audit and prints the unresolved localization blocker. `BUILD_RELEASE.bat` runs `--strict-ui` and stops before packaging while any Cyrillic UI candidates remain.
- The current strict audit still fails. This build does **not** certify full UI localization or visual RTL correctness.


## Development Build 6 — shared actions and connection feedback

- The application-shell catalog now includes 113 structural keys across all 15 locales. Common action labels are centralized instead of repeated as Russian JSX text.
- Model connection refresh feedback is localized, including empty enabled-connection state and a three-way result summary: applied, failed, and skipped because profile settings changed during an in-flight request.
- A stale endpoint response is discarded and counted as skipped; it cannot overwrite the result for a newly edited profile or inflate the successful-update count.
- Current audit snapshot: 433 unique Cyrillic-bearing static candidates across 417 lines in `App.tsx`. This is a conservative lexical inventory, not a fully semantic JSX parser. The strict release gate remains intentionally blocked until the remaining visible strings are reviewed, externalized and translated.


## Development Build 6 — expanded source inventory

- Sidebar actions and empty-state labels are now translated in all 15 locales and are read from a dedicated typed catalog. The navigation icon table no longer duplicates hard-coded labels or unused hints.
- Domain (92 keys), shell (113 keys) and sidebar (7 keys) catalogs are structurally identical across all 15 locales; placeholder parity is checked. This does not certify translation quality or coverage of every screen.
- `tools/inventory_tsx_strings.cjs` uses the TypeScript compiler API to find JSX text nodes, JSX attributes, ordinary string literals and template literal segments. It reports TypeScript parse errors rather than silently treating a parse failure as a clean audit.
- `tools/audit_localization.py --write-inventory` now records frontend candidates and Cyrillic literals in active Rust/Python worker sources. These are review inventories, not automatic claims that every literal is rendered to the user.
- The strict release localization gate includes backend literals as well as frontend candidates. It remains blocked until user-facing backend messages are changed to stable codes/parameters and rendered through complete locale catalogs. The latest source inventory reports 883 frontend string-candidate entries (547 JSX text/attribute candidates) and 661 Rust/Python literal candidates across 8 files. This is intentionally a broad source inventory: technical strings, defaults, and repeated contexts are included and need review before being counted as user-visible translations.


## Development Build 7 — expanded application UI catalog and operational copy

- `src/ui_localization.ts` now contains **150 typed UI keys** with explicit values in all 15 supported locales: English, Chinese, Hindi, Spanish, Arabic, French, Bengali, Portuguese, Indonesian, Urdu, Russian, German, Japanese, Nigerian Pidgin and Egyptian Arabic.
- The catalog is used by actual Chat, Model Hub, image/video creation, Voice Studio, training, hardware, monitoring, storage, connection settings and startup/diagnostics controls. This pass additionally migrates Voice Studio navigation/actions, privacy disclosures, audio-training limitations, ComfyUI music-adapter disclosures, remote-HTTP security warning, top-bar resource tooltips, startup and diagnostics messages, chat file-drop copy and media prompt field labels.
- `tools/audit_localization.py` verifies all values, exact 15-locale ordering, unknown references and unused catalog entries. Current migrated subset: **150 keys, 150 references, 0 unknown references, 0 unused keys**.
- Current source inventory: **357** Cyrillic-bearing `App.tsx` lines, **728** frontend string candidates (**413** JSX text/attribute candidates), and **632** Rust/Python backend literal candidates across **7** active files. These counts include candidates requiring semantic review; they are not a count of confirmed untranslated UI labels.
- The strict release localization gate remains blocked until remaining user-facing frontend and backend messages are classified, externalized and translated. Backend error/status conversion to stable codes and localized parameters remains incomplete.
- Structural coverage does not certify translation quality or visual layout. All 15 languages still require native-speaker review, including Arabic/Urdu/Egyptian Arabic RTL checks at realistic window sizes.


## Development Build 11 — backend command errors

- Added `src/backend_errors.ts`: explicit error messages for 11 stable error codes in all 15 supported locales. Unknown or legacy unclassified error text is not echoed into UI notifications, which avoids leaking raw paths, credentials or remote response bodies.
- `App.tsx` now routes Tauri command rejections through one invocation boundary and resolves the message using the currently selected application language.
- Rust commands retain the existing `Result<T, String>` wire type but can return a versioned `ASKOZERO_ERROR:` JSON envelope. Migrated paths cover invalid chat-history payloads, corrupt chat history, unsupported media preview formats, restricted media paths, missing profiles and duplicate request IDs.
- `tools/test_backend_errors.cjs` executes the real TypeScript catalog through the TypeScript compiler API and checks all 165 locale/code combinations, legacy pattern classification, envelope versioning, unknown locale fallback and secret-safe fallback.
- This is a migration foundation, not complete backend localization: remaining Rust/Python user-facing messages still need classification and stable codes.

## Model Manager catalog

The local model inventory UI uses `src/model_manager_localization.ts`. Its
13 visible labels are typed against the complete `AppLocale` union and checked
for every supported locale by `tools/test_model_manager_localization.cjs`.
The Python worker and native task stderr use versioned error-code envelopes;
the UI localizes the headline while retaining the sanitized technical detail
in the diagnostic journal.


## Development Build 12 — backend, runtime and Model Manager

- `src/backend_errors.ts` carries 16 stable categories translated for all 15 locales. HTTP 429/quota failures use a dedicated `rate_limited` category, separate from memory/resource exhaustion, plus `scan_limit_exceeded` for bounded local model discovery. Versioned Rust command errors, Python worker errors, error-level worker logs and native task stderr are normalized before their user-facing headline is displayed. Sanitized technical details remain available only in the diagnostic details area.
- The explicit runtime-generation command returns a safe `askozero.command-error` envelope on failure; it does not expose endpoint response bodies to the UI. Legacy failures pass through conservative classification and unknown errors use a generic localized message.
- The Journal screen now has 42 translated labels and messages for all 15 locales, including filters, statistics, task/status labels, confirmation dialog, clear/refresh feedback and date formatting. `tools/test_journal_localization.cjs` checks row completeness and placeholder parity.
- The Model Manager panel contains 19 translated labels in all 15 locales. The centralized audit executes both catalog contracts and the strict TypeScript catalog check.
- These additions do not claim that every Rust/Python diagnostic or worker progress message is localized. Broad literal inventories remain and must be semantically reviewed; technical commands, paths and third-party logs are retained as diagnostics rather than translated blindly. RTL layout and translation quality still require visual/native-speaker review.


### Development Build 12 follow-up — worker progress/status messages

- Added `src/worker_messages.ts` with 15 explicit locale rows for 15 stable worker/status message identifiers and the task-progress UI labels.
- Python-worker emits known progress stages with the `askozero.worker-message` v1 namespace and bounded numeric placeholders. The frontend checks namespace/version/key before rendering translations.
- Rust journal entries persist only an allow-listed key and bounded numeric placeholders. These fields are optional, so older journal files still load without rewriting or migration. Unknown historical keys and invalid placeholder values are dropped at read time.
- Native worker task completion states also receive localized labels. Original sanitized log text remains available for troubleshooting; arbitrary third-party engine output is intentionally not passed off as translated text.
- The new executable catalog test covers all 15 locales, key coverage, numeric placeholder rendering, unknown namespace/version rejection, and fallback behavior.
- This narrows user-visible progress/status strings; the full AST and backend literal inventory still contains untranslated candidates and continues to block release.


## Development Build 13 — training guidance localization

- Migrated ten high-value Russian-only training tooltips into the shared typed UI catalog: dataset/script roles, validation split, base model, training method, epochs, batch size, learning rate, gradient accumulation, maximum sequence length, and checkpoint resume.
- Each message has an explicit translation for all 15 supported locales; the Russian wording remains the Russian locale value, not a fallback.
- The UI now reads these messages from `getAppUiCopy(config.language)`. Catalog parity and reference checks ensure all 160 UI keys are used and have 15 non-empty values.
- This is a focused migration, not a declaration of full localization. The source inventory still reports remaining JSX-visible and Rust/Python candidates; those must be classified and migrated in subsequent passes.


## Development Build 15 localization coverage

- The built-in assistant system prompt is selected by the active application locale. Both the current built-in Russian default and the legacy default are recognized; user-authored custom prompts are preserved byte-for-byte and are never translated or rewritten.
- Assistant identity/tone instructions, deep-synthesis role prompts and perspective labels, final synthesis instructions, model-unavailable messages, and conversation-summary instructions/headings/role labels are localized for all 15 supported locales.
- GPU telemetry copy is selected from stable capability codes rather than rendering a Python/Russian message. The underlying diagnostic field remains available for troubleshooting.
- Migration warnings use structured warning codes and optional file names. Legacy warning arrays remain readable; existing destination files are not overwritten.
- Worker cleanup warnings use versioned localized message keys while preserving sanitized technical detail.
- Journal rows use localized event/category fallbacks for legacy or unknown records. Technical detail is available through a localized disclosure rather than being presented as the main UI headline.
- Output produced by external tools, scripts, providers, and model servers is not rewritten or machine-translated: it is marked as external output and retained for accurate diagnostics. Technical identifiers, model names, protocol fields, paths and user-authored prompt text are not UI copy and remain unchanged.
- The migrated UI catalog contains 839 keys at this checkpoint, with all 15 locale values present and no unused keys. The strict UI gate now verifies the surfaced backend contracts across TypeScript, Python and Rust rather than treating every source literal as visible UI. A separate inventory still lists 720 Rust/Python source-literal candidates; they include legacy defaults, internal matching phrases, technical diagnostics and external tool output. This inventory is not a count of untranslated UI strings. Native-speaker review and visual RTL verification remain release tasks.

- A TypeScript-AST JSX copy audit now examines literal visible JSX text and accessibility-facing string attributes (`title`, `placeholder`, `aria-label`, `aria-description`, and `alt`) across all TSX/JSX files. App-owned headings, workspace labels, role labels, workflow terminology, and settings labels must use locale catalogs. A small explicit allow-list protects stable brand names, model/training method identifiers, protocol values, language endonyms, standard units and example file/path tokens.


## Development Build 15 — Native task lifecycle localization

- Extended the versioned worker/journal message catalog to **37 stable keys × 15 locales**.
- Added localized journal headlines for task lifecycle, voice operations, model-server lifecycle/catalog states, verified generation, server-monitor failure, and worker-output read failure. ComfyUI queue acknowledgements now use structured localized keys instead of hard-coded Russian text.
- Native Rust journal records now attach allow-listed message keys while retaining sanitized diagnostic text for troubleshooting. The UI prefers the localized headline and avoids exposing app-authored Russian source copy in the details disclosure when a stable localized key is available.
- Historical entries remain compatible: absent/unknown message keys are ignored, and existing message text is retained for legacy diagnostics.
- Corrected the Russian About stack line and localized the Russian endpoint label.
- This does not translate raw third-party engine output, model names, protocol identifiers, file paths, or user-authored prompts; such values must remain intact and are labeled as technical/external information.
