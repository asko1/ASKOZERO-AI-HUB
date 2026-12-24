# Публикация ASKOZERO AI Hub на GitHub

## 1. Создание репозитория

1. Создайте на GitHub пустой репозиторий `ASKOZERO-AI-Hub`.
2. Для первого push не добавляйте автоматически README, LICENSE или `.gitignore`: они уже подготовлены в исходном проекте.
3. Распакуйте исходный архив и откройте CMD/PowerShell в корне проекта.

```powershell
git init
git add .
git status
git commit -m "Initial ASKOZERO AI Hub source"
git branch -M main
git remote add origin https://github.com/USERNAME/ASKOZERO-AI-Hub.git
git push -u origin main
```

Перед `git commit` внимательно проверьте `git status`: не должны попасть `.env`, API keys, личные логи, веса моделей, `.venv`, `node_modules`, `release/`, `src-tauri/target/` или сгенерированный `python/runtime_bundle/az_worker/`.

## 2. Описание и темы репозитория

Suggested description:

> ASKOZERO AI Hub — Windows desktop workspace for local and remote AI models, runtime configuration, and AI tools.

Topics: `local-ai`, `llm`, `model-management`, `tauri`, `rust`, `react`, `windows`, `desktop-app`.

## 3. Проверка и публикация EXE

1. Откройте вкладку **Actions**.
2. Запустите **ASKOZERO Windows release** через **Run workflow**.
3. Дождитесь успешного завершения job `build-windows-x64`.
4. Скачайте artifact `ASKOZERO-Windows-x64` и проверьте `SHA256SUMS.txt`.
5. Для создания GitHub Release создайте и отправьте тег `v0.9.9`. Workflow соберёт Windows x64 и прикрепит EXE-файлы и контрольные суммы к Release.

Альтернатива: на Windows x64 с установленными инструментами сборки запустите `BUILD_RELEASE.bat`. Результаты появятся в корне проекта: `ASKOZERO.exe`, `ASKOZERO_Setup.exe`, `ASKOZERO_Portable.zip` и `SHA256SUMS.txt`.

## 4. Лицензия

До публичного распространения выберите лицензию и добавьте соответствующий `LICENSE`. Не называйте проект open source, пока лицензия не выбрана. Если пока не хотите разрешать повторное использование, явно укажите собственные условия распространения.

## 5. Перед каждым релизом

- Проверьте README и скриншоты на отсутствие личных путей и токенов.
- Запустите Python и compatibility tests.
- Убедитесь, что GitHub Windows workflow прошёл до конца.
- Проверьте установщик на чистой Windows VM/учётной записи, где не установлены Python и Node.js.
- Проверьте первый запуск, Model Hub online/offline, оценку модели и запуск worker.
- Прикрепите SHA-256 и заметки о известных ограничениях.
