# Validation report
Linux Python 3.12: 51 tests run, 50 passed, 0 failed, 1 skipped (platform/dependency).
Node: 9 passed, 0 failed.
Windows 10: NOT TESTED. Windows 11: NOT TESTED. Windows binaries and installer: NOT BUILT locally (Linux environment). Windows CI configured for validation, results must be checked before release. CI without seller public key produces only nonproduction artifacts.

Windows hosted CI run 49515038065: 49 passed, 2 errors, 0 skipped; both errors were Windows temporary DB file cleanup because two test-only sqlite connections stayed open. Corrected those tests and queued another build. This is Windows hosted runner validation, not Windows 10/11 interactive validation.
