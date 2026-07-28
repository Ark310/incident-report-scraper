@echo off
REM One-folder v1.1.0 build into dist/ (fresh workpath; OneDrive lock workaround).
venv\Scripts\python.exe -m PyInstaller ContosoIncidentReportScraper-v1.1.0.spec --noconfirm --workpath build_v110 --distpath dist
echo Build complete: dist\ContosoIncidentReportScraper-v1.1.0\ContosoIncidentReportScraper.exe
