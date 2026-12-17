# IDA Windows installer engineering qualification

Owner requirement: complete Windows installation without manually merging files. This separate research branch integrates **Inno Setup 6**, a mature installer specialist, with the existing qualified PyInstaller frozen application. The project does not implement its own installer engine.

The installer uses `PrivilegesRequired=lowest` and defaults to `%LOCALAPPDATA%\\Programs\\IDA`; creates a Start Menu shortcut and optional desktop shortcut; launches the windowed `IDA.exe`, ships `IDA-Worker.exe` and the unchanged user-loaded Chrome connector. Python is not required on the owner's PC. It does not install Chrome or the official SingleFile Chrome extension and cannot grant Chrome remote-debugging/extension permissions on the owner's behalf. Those remain one-time owner actions.

CI builds and tests the native desktop and bundled worker, compiles the installer using Inno Setup's documented ISCC tool, performs a silent install into a new runner temp directory, checks SHA-256 of every installed file against BUILD-MANIFEST.json, launches GUI and worker smoke tests, and publishes the setup EXE along with source-run and installed-source evidence.

**No user data or acquired outputs are stored inside the application installation folder.** Existing downloaded files remain untouched on upgrade/uninstall. The installed startup and exact bytes can be independently verified, but normal signed-in owner Chrome acceptance is still needed.

This branch must not be promoted until both its full integrated Windows browser/SingleFile CI and installer-specific CI pass. Production main untouched.
