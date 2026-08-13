@echo off
echo Running AQAR CRM Test Suite...
set PYTHONPATH=.
venv\Scripts\python.exe -m pytest --cov=apps --cov-report=html --cov-report=term
echo.
echo Tests completed! You can view the full HTML coverage report by opening htmlcov\index.html
pause
