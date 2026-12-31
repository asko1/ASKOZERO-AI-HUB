# Install ASKOZERO AI Hub 0.9.9

1. Download `ASKOZEROAIHub_Setup.exe` from the ASKOZERO download page.
2. Double-click the Setup file. The installer language is selected from the Windows display language; no separate language selector is shown.
3. Read the short agreement, choose the application folder with Browse, and select Install.
4. Setup installs the application and its local Runtime Worker, checks the required files, and creates the Start menu/desktop shortcuts.
5. Start ASKOZERO. On first launch, choose a separate folder for ASKOZERO data. Do not select the application installation folder or a folder inside it.
6. Models, datasets, trained adapters/checkpoints and generated files stay in the data folder you choose. Uninstall removes program files only and does not delete that folder.

Rust, Cargo, Rustup, Node.js, Python, Visual Studio, NSIS and command-line steps are not required on an end-user PC. The installer is built and validated by the Windows GitHub Actions workflow. If WebView2 is missing or outdated, Setup silently repairs it using the embedded Microsoft bootstrapper; that uncommon repair path requires internet access.

If Setup reports an AZI-SETUP error code, save `%TEMP%\ASKOZERO-Setup-Error.log` and include it when reporting the issue. Do not send model files, credentials or private data with diagnostics.
