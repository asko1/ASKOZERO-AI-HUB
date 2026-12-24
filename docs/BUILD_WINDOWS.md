# Сборка ASKOZERO AI Hub 0.9.9 для Windows

## Поддерживаемая среда сборки

- Windows 10/11 x64.
- Node.js 22.12 или новее и npm 10.8 или новее.
- Rust stable 1.94 или новее, Cargo и target `x86_64-pc-windows-msvc`.
- Visual Studio Build Tools с workload **Desktop development with C++** и Windows SDK.
- Python 3.11–3.13 x64.
- WebView2 Runtime.
- NSIS 3.x для сборки установщика.

Rust 1.94 — минимальная версия, необходимая используемому Tauri Opener plugin. Сборочные сценарии проверяют этот порог до запуска Cargo.

## Проверочный запуск

1. Распакуйте весь исходный архив в отдельную папку. Не распаковывайте исходники поверх старой версии.
2. Установите Node.js/npm, Rust stable, Visual Studio Build Tools и совместимый Python.
3. Запустите `BUILD_TEST.bat`.
4. Сценарий проверит окружение, создаст `.venv`, подготовит Python-зависимости, запустит тесты, соберёт frontend и выполнит dev-запуск Tauri.
5. Для остановки тестового приложения используйте Ctrl+C в открытой консоли.

`BUILD_TEST.bat` предназначен разработчику. Пользователь готового приложения не должен запускать его.

## Release-сборка

1. Запустите `BUILD_RELEASE.bat` из корня проекта.
2. Сборщик проверит Node/npm, Rust/MSVC, Python и NSIS.
3. NSIS ищется через PATH, стандартные каталоги, реестр и известные каталоги установки. При отсутствии NSIS сборщик может предложить установку через winget, после чего повторно проверяет наличие `makensis.exe`.
4. Сценарий создаёт автономный Python worker через PyInstaller, запускает тесты, собирает Tauri приложение и NSIS bundle.
5. После успешной сборки ожидаются `ASKOZERO.exe`, папка `resources`, `ASKOZERO_Setup.exe`, `ASKOZERO_Portable.zip` и `SHA256SUMS.txt` в корне проекта.

EXE нельзя отделять от соседней папки `resources`. Для переноса используйте полный `ASKOZERO_Portable.zip`. Для обычной установки запускайте `ASKOZERO_Setup.exe`.

## Внешние компоненты

Исходный архив не содержит веса моделей, пользовательские endpoints, ComfyUI, whisper.cpp, Piper, image-generation бинарники, training pipeline или датасеты. Их пользователь устанавливает и настраивает отдельно.

## Tauri Opener

Открытие источников найденных объектов выполняется через `@tauri-apps/plugin-opener` и Rust plugin `tauri-plugin-opener`. Разрешены только HTTPS-ссылки на Hugging Face, GitHub, Python.org и FFmpeg, заданные в `src-tauri/capabilities/default.json`. Официальная документация: <https://v2.tauri.app/plugin/opener/>.

## Важные ограничения

Успешные Python-тесты не заменяют полноценную Windows-проверку. Перед распространением обязательны frontend build, Cargo tests, PyInstaller, NSIS, установка на чистую Windows, обновление поверх существующей установки и проверка ключевых пользовательских сценариев.
