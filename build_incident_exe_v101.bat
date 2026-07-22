@echo off
REM One-folder v1.0.1 build into dist/ (fresh workpath; OneDrive lock workaround).
venv\Scripts\python.exe -m PyInstaller ContosoIncidentReportScraper-v1.0.1.spec --noconfirm --workpath build_v101 --distpath dist
echo Build complete: dist\ContosoIncidentReportScraper-v1.0.1\ContosoIncidentReportScraper.exe
