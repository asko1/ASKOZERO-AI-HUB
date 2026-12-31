; ASKOZERO Windows installer hooks.
; Error reports are written to %TEMP%\ASKOZERO-Setup-Error.log.

; Define custom diagnostics for every language shipped in this single NSIS installer.
; EN/RU/SV receive localized messages; the other supported Windows UI languages use English.
LangString aziUnsafeInstallPath 1025 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1025 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1025 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1025 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1025 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1025 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1025 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1025 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1026 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1026 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1026 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1026 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1026 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1026 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1026 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1026 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1043 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1043 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1043 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1043 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1043 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1043 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1043 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1043 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1033 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1033 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1033 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1033 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1033 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1033 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1033 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1033 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1065 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1065 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1065 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1065 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1065 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1065 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1065 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1065 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1036 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1036 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1036 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1036 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1036 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1036 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1036 "AZI-SETUP-1206 — L’environnement Python intégré pour built-in training est absent. Le paquet d’installation est incomplet."
LangString aziDataPreserved 1036 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1031 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1031 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1031 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1031 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1031 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1031 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1031 "AZI-SETUP-1206 — Die gebündelte Python-Laufzeit für built-in training fehlt. Das Installationspaket ist unvollständig."
LangString aziDataPreserved 1031 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1037 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1037 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1037 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1037 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1037 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1037 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1037 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1037 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1040 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1040 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1040 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1040 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1040 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1040 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1040 "AZI-SETUP-1206 — Manca il runtime Python incluso per built-in training. Il pacchetto di installazione è incompleto."
LangString aziDataPreserved 1040 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1041 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1041 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1041 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1041 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1041 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1041 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1041 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1041 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1042 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1042 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1042 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1042 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1042 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1042 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1042 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1042 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1044 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1044 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1044 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1044 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1044 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1044 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1044 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1044 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1045 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1045 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1045 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1045 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1045 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1045 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1045 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1045 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 2070 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 2070 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 2070 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 2070 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 2070 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 2070 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 2070 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 2070 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1046 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1046 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1046 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1046 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1046 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1046 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1046 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1046 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1049 "AZI-SETUP-1301 — Эта папка зарезервирована для пользовательских данных ASKOZERO. Выберите отдельную папку для приложения. Существующие файлы не изменены."
LangString aziWorkerMissing 1049 "AZI-SETUP-1201 — В комплекте отсутствует локальный Runtime Worker. Без него приложение не сможет работать, поэтому установка отменена. Сохраните журнал установщика из временной папки Windows."
LangString aziTrainerMissing 1049 "AZI-SETUP-1202 — В комплекте отсутствует built-in training engine. Установочный пакет неполный."
LangString aziBackendMissing 1049 "AZI-SETUP-1203 — В Worker отсутствует реестр вычислительных backend-компонентов. Установочный пакет неполный."
LangString aziLoraMissing 1049 "AZI-SETUP-1204 — Не найден обязательный инструмент LoRA Adapter."
LangString aziIconMissing 1049 "AZI-SETUP-1205 — В установочном пакете отсутствует значок ASKOZERO."
LangString aziTrainingPythonMissing 1049 "AZI-SETUP-1206 — В пакете отсутствует встроенная среда Python для обучения LoRA. Установочный пакет неполный."
LangString aziDataPreserved 1049 "ASKOZERO сохраняет модели, проекты и выбранную папку данных. Удаляются только файлы приложения."
LangString aziUnsafeInstallPath 2052 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 2052 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 2052 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 2052 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 2052 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 2052 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 2052 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 2052 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1034 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1034 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1034 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1034 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1034 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1034 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1034 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1034 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 3082 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 3082 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 3082 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 3082 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 3082 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 3082 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 3082 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 3082 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1053 "AZI-SETUP-1301 — Den här mappen är reserverad för ASKOZEROs användardata. Välj en separat appmapp. Befintliga filer ändrades inte."
LangString aziWorkerMissing 1053 "AZI-SETUP-1201 — Den lokala Runtime Worker saknas i paketet. Installationen har stoppats. Spara installationsloggen från Windows TEMP-mappen."
LangString aziTrainerMissing 1053 "AZI-SETUP-1202 — built-in training engine saknas. Installationspaketet är ofullständigt."
LangString aziBackendMissing 1053 "AZI-SETUP-1203 — Registret för beräkningsbackend saknas i Worker-paketet."
LangString aziLoraMissing 1053 "AZI-SETUP-1204 — Det nödvändiga LoRA-verktyget saknas."
LangString aziIconMissing 1053 "AZI-SETUP-1205 — ASKOZERO-ikonen saknas i installationspaketet."
LangString aziTrainingPythonMissing 1053 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1053 "ASKOZERO behåller modeller, projekt och den valda datamappen. Endast appfiler tas bort."
LangString aziUnsafeInstallPath 1028 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1028 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1028 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1028 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1028 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1028 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1028 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1028 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1055 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1055 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1055 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1055 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1055 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1055 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1053 "AZI-SETUP-1206 — Den inbyggda Python-miljön för built-in training saknas. Installationspaketet är ofullständigt."
LangString aziTrainingPythonMissing 1055 "AZI-SETUP-1206 — built-in training için pakete eklenmiş Python çalışma ortamı eksik. Kurulum paketi tamamlanmamış."
LangString aziDataPreserved 1055 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1058 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1058 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1058 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1058 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1058 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1058 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1058 "AZI-SETUP-1206 — У пакеті відсутнє вбудоване середовище Python для built-in training. Інсталяційний пакет неповний."
LangString aziDataPreserved 1058 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."
LangString aziUnsafeInstallPath 1066 "AZI-SETUP-1301 — This folder is reserved for ASKOZERO user data. Choose a separate folder for the application. Existing files were not changed."
LangString aziWorkerMissing 1066 "AZI-SETUP-1201 — The local Runtime Worker is missing from this package. Installation was stopped. Save the installer log from your Windows TEMP folder."
LangString aziTrainerMissing 1066 "AZI-SETUP-1202 — The bundled built-in training engine is missing. This installation package is incomplete."
LangString aziBackendMissing 1066 "AZI-SETUP-1203 — The compute backend registry is missing from the bundled Worker."
LangString aziLoraMissing 1066 "AZI-SETUP-1204 — The required model-adapter utility is missing from the application resources."
LangString aziIconMissing 1066 "AZI-SETUP-1205 — The ASKOZERO icon is missing from this package."
LangString aziTrainingPythonMissing 1066 "AZI-SETUP-1206 — The bundled Python runtime for built-in training is missing. The installation package is incomplete."
LangString aziDataPreserved 1066 "ASKOZERO keeps your models, projects and selected data folder. Uninstall removes application files only."

Var ASKOZEROErrorHandled

LangString aziUnexpectedFailure 1033 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1049 "AZI-SETUP-1000 — Установку не удалось завершить из-за непредвиденной ошибки Windows. Сохраните %TEMP%\ASKOZERO-Setup-Error.log и приложите его к сообщению об ошибке. Выбранная папка данных не удалялась."
LangString aziUnexpectedFailure 1053 "AZI-SETUP-1000 — Installationen kunde inte slutföras på grund av ett oväntat Windows-fel. Spara %TEMP%\ASKOZERO-Setup-Error.log och skicka den till supporten. Din valda datamapp har inte tagits bort."
LangString aziUnexpectedFailure 1025 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1026 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1043 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1065 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1036 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1031 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1037 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1040 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1041 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1042 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1044 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1045 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 2070 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1046 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 2052 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1034 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 3082 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1028 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1055 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1058 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."
LangString aziUnexpectedFailure 1066 "AZI-SETUP-1000 — Setup could not finish because Windows reported an unexpected installation error. Save %TEMP%\ASKOZERO-Setup-Error.log and share it with support. Your selected data folder was not removed."

!macro ASKO_LOG_SETUP_ERROR CODE DETAILS
  StrCpy $ASKOZEROErrorHandled 1
  FileOpen $R8 "$TEMP\ASKOZERO-Setup-Error.log" "a"
  FileWrite $R8 "${CODE} | ${DETAILS} | InstallDir=$INSTDIR$\r$\n"
  FileClose $R8
!macroend

Function ASKOZERO_RollbackFailedInstall
  ; The Tauri template has already written uninstall.exe before POSTINSTALL.
  ; Run it silently so a rejected partial install does not remain registered.
  IfFileExists "$INSTDIR\uninstall.exe" 0 asko_rollback_no_uninstaller
  ExecWait '"$INSTDIR\uninstall.exe" /S' $R9
  FileOpen $R8 "$TEMP\ASKOZERO-Setup-Error.log" "a"
  FileWrite $R8 "ROLLBACK_EXIT=$R9 | InstallDir=$INSTDIR$\r$\n"
  FileClose $R8
asko_rollback_no_uninstaller:
FunctionEnd

!macro NSIS_HOOK_PREINSTALL
  ; Never install into the selected data root or a folder already marked as one.
  IfFileExists "$INSTDIR\.explicit_storage_migration_v1_complete" asko_reject_data_target 0
  ${GetFileName} "$INSTDIR" $R0
  ${StrCase} $R0 $R0 "L"
  StrCmp $R0 "askozero_data" asko_reject_data_target
  ReadRegStr $R1 HKCU "Software\ASKOZERO\AIHub" "DataRoot"
  StrCmp $R1 "" asko_preinstall_path_ok

  ; Normalize case and trailing separators. Compare path-component boundaries,
  ; not a raw prefix: D:\ASKOZERO and D:\ASKOZERO_DATA are sibling folders.
  ${StrCase} $R2 "$INSTDIR" "L"
  ${StrCase} $R3 "$R1" "L"
  StrLen $R4 $R2
  StrCmp $R4 3 asko_keep_install_root
  StrCpy $R5 $R2 1 -1
  StrCmp $R5 "\" 0 asko_trim_data_root
  StrCpy $R2 $R2 -1
asko_trim_data_root:
  StrLen $R4 $R3
  StrCmp $R4 3 asko_compare_roots
  StrCpy $R5 $R3 1 -1
  StrCmp $R5 "\" 0 asko_compare_roots
  StrCpy $R3 $R3 -1
  Goto asko_compare_roots
asko_keep_install_root:
  ; Volume-root installs are not a safe application target when user data is
  ; also located on that volume; reject rather than risk overlap.
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1301" "Volume root is not a valid application installation folder"
  MessageBox MB_ICONSTOP|MB_OK "$(aziUnsafeInstallPath)"
  Abort
asko_compare_roots:
  StrCmp $R2 $R3 asko_reject_data_target
  StrLen $R4 $R2
  StrCpy $R5 $R3 $R4
  StrCmp $R5 $R2 0 asko_check_data_parent
  StrCpy $R5 $R3 1 $R4
  StrCmp $R5 "\" asko_reject_data_target
asko_check_data_parent:
  StrLen $R4 $R3
  StrCpy $R5 $R2 $R4
  StrCmp $R5 $R3 0 asko_preinstall_path_ok
  StrCpy $R5 $R2 1 $R4
  StrCmp $R5 "\" asko_reject_data_target
  Goto asko_preinstall_path_ok

asko_reject_data_target:
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1301" "Refused installation directory that overlaps the selected user data root"
  MessageBox MB_ICONSTOP|MB_OK "$(aziUnsafeInstallPath)"
  Abort
asko_preinstall_path_ok:
!macroend

!macro NSIS_HOOK_POSTINSTALL
  StrCpy $1 "$INSTDIR\python-runtime\az_worker"
  IfFileExists "$1\az_worker.exe" asko_worker_resource_ok 0
  StrCpy $1 "$INSTDIR\python-runtime"
  IfFileExists "$1\az_worker.exe" asko_worker_resource_ok 0
  Goto asko_worker_resource_missing

asko_worker_resource_ok:
  IfFileExists "$INSTDIR\python\lora_adapter_tools.py" 0 asko_lora_resource_missing
  IfFileExists "$1\_internal\python\native_lora_trainer.py" asko_trainer_resource_ok 0
  IfFileExists "$1\python\native_lora_trainer.py" asko_trainer_resource_ok 0
  IfFileExists "$1\_internal\native_lora_trainer.py" asko_trainer_resource_ok 0
  Goto asko_trainer_resource_missing
asko_trainer_resource_ok:
  IfFileExists "$1\_internal\python\compute_backends.py" asko_backend_resource_ok 0
  IfFileExists "$1\python\compute_backends.py" asko_backend_resource_ok 0
  IfFileExists "$1\_internal\compute_backends.py" asko_backend_resource_ok 0
  Goto asko_backend_resource_missing
asko_backend_resource_ok:
  IfFileExists "$INSTDIR\${MAINBINARYNAME}.exe" 0 asko_icon_resource_missing
  IfFileExists "$INSTDIR\training-runtime\python\python.exe" asko_training_python_runtime_ok 0
  Goto asko_training_python_runtime_missing

asko_training_python_runtime_ok:
  !if "${STARTMENUFOLDER}" != ""
    StrCpy $0 "$SMPROGRAMS\$AppStartMenuFolder\${PRODUCTNAME}.lnk"
  !else
    StrCpy $0 "$SMPROGRAMS\${PRODUCTNAME}.lnk"
  !endif
  IfFileExists "$0" 0 asko_no_start_menu_shortcut
  CreateShortcut "$0" "$INSTDIR\${MAINBINARYNAME}.exe" "" "$INSTDIR\${MAINBINARYNAME}.exe" 0
  !insertmacro SetLnkAppUserModelId "$0"

asko_no_start_menu_shortcut:
  IfFileExists "$DESKTOP\${PRODUCTNAME}.lnk" 0 asko_refresh_pinned_taskbar_shortcut
  CreateShortcut "$DESKTOP\${PRODUCTNAME}.lnk" "$INSTDIR\${MAINBINARYNAME}.exe" "" "$INSTDIR\${MAINBINARYNAME}.exe" 0
  !insertmacro SetLnkAppUserModelId "$DESKTOP\${PRODUCTNAME}.lnk"

asko_refresh_pinned_taskbar_shortcut:
  ; Refresh only the existing ASKOZERO pin. Do not enumerate or modify unrelated
  ; user-pinned applications. A stale pinned link can otherwise keep an old file-type icon.
  StrCpy $2 "$APPDATA\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar\${PRODUCTNAME}.lnk"
  IfFileExists "$2" 0 asko_installer_hook_done
  CreateShortcut "$2" "$INSTDIR\${MAINBINARYNAME}.exe" "" "$INSTDIR\${MAINBINARYNAME}.exe" 0
  !insertmacro SetLnkAppUserModelId "$2"
  System::Call 'shell32::SHChangeNotify(i 0x00002000, i 0x0005, t "$2", p 0)'
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0x0000, p 0, p 0)'
  Goto asko_installer_hook_done

asko_trainer_resource_missing:
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1202" "built-in training engine entrypoint missing from frozen Worker"
  MessageBox MB_ICONSTOP|MB_OK "$(aziTrainerMissing)"
  Call ASKOZERO_RollbackFailedInstall
  Abort
asko_backend_resource_missing:
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1203" "Compute backend registry missing from frozen Worker"
  MessageBox MB_ICONSTOP|MB_OK "$(aziBackendMissing)"
  Call ASKOZERO_RollbackFailedInstall
  Abort
asko_worker_resource_missing:
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1201" "Frozen local Runtime Worker executable missing from installed resources"
  MessageBox MB_ICONSTOP|MB_OK "$(aziWorkerMissing)"
  Call ASKOZERO_RollbackFailedInstall
  Abort
asko_lora_resource_missing:
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1204" "Required LoRA adapter helper missing from installed resources"
  MessageBox MB_ICONSTOP|MB_OK "$(aziLoraMissing)"
  Call ASKOZERO_RollbackFailedInstall
  Abort
asko_icon_resource_missing:
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1205" "Main application EXE containing the embedded ASKOZERO icon is missing"
  MessageBox MB_ICONSTOP|MB_OK "$(aziIconMissing)"
  Call ASKOZERO_RollbackFailedInstall
  Abort
asko_training_python_runtime_missing:
  !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1206" "Bundled application-local Python runtime for built-in training is missing"
  MessageBox MB_ICONSTOP|MB_OK "$(aziTrainingPythonMissing)"
  Call ASKOZERO_RollbackFailedInstall
  Abort
asko_installer_hook_done:
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  ; Do not remove any AppData or user-selected ASKOZERO_DATA tree on uninstall.
  ${If} $DeleteAppDataCheckboxState = 1
    ${IfNot} ${Silent}
      MessageBox MB_ICONINFORMATION|MB_OK "$(aziDataPreserved)"
    ${EndIf}
  ${EndIf}
  StrCpy $DeleteAppDataCheckboxState 0
!macroend


; Generic fallback shown after the user acknowledges an otherwise unhandled
; NSIS installation failure. Explicit AZI errors set ASKOZEROErrorHandled and
; are not duplicated by this callback.
Function .onInstFailed
  ${If} $ASKOZEROErrorHandled != 1
    !insertmacro ASKO_LOG_SETUP_ERROR "AZI-SETUP-1000" "Unexpected NSIS installation failure; inspect the native installer error above"
    MessageBox MB_ICONSTOP|MB_OK "$(aziUnexpectedFailure)"
  ${EndIf}
FunctionEnd
