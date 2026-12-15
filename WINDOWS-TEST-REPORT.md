# Validation report

Validated source commit: `f56366cad54aeab7f2899c071664f79e9068c3a7`.

| Environment | Tests | Result |
|---|---|---|
| Local Linux Python 3.12 | 51 | 50 passed, 0 failed, 1 skipped (yt-dlp absent) |
| Local Node | 9 | 9 passed, 0 failed |
| Windows hosted runner | 51 Python | 51 passed, 0 failed, 0 skipped |
| Windows hosted runner | 9 Node | 9 passed, 0 failed |

First Windows CI run 49515038065: 49 passed, 2 errors, 0 skipped; two test-only SQLite connections held Windows temp database files open. Fixed and rerun successfully.

[Successful Windows workflow 49515468739](https://github.com/ssboroo/Rainy-downloader/actions/runs/49515468739): PyInstaller Key Generator, Downloader and native helper built; packaged tools health, native host roundtrip and desktop GUI launch passed; Inno Setup compiled. [Validation-only artifact](https://github.com/ssboroo/Rainy-downloader/actions/runs/49515468739/artifacts/16867430077).

Windows 10 interactive: NOT TESTED. Windows 11 interactive: NOT TESTED. Key Generator packaged GUI interactive smoke, installer install/upgrade/uninstall, live website downloads, full manual activation/recovery and DPI scaling: NOT TESTED. Seller public PEM must be supplied for a production build. CI validation-only fallback key is not a customer signing key. Do not distribute CI artifact as final product. Unsigned binaries.
