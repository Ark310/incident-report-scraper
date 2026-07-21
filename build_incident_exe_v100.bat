@echo off
REM One-folder v1.0.0 build into dist/ (fresh workpath; OneDrive lock workaround).
venv\Scripts\python.exe -m PyInstaller ContosoIncidentReportScraper-v1.0.0.spec --noconfirm --workpath build_v100 --distpath dist
echo Build complete: dist\ContosoIncidentReportScraper-v1.0.0\ContosoIncidentReportScraper.exe
