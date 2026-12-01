@echo off
setlocal EnableExtensions DisableDelayedExpansion
title SmartStudy AI
set "SMARTSTUDY_PYTHON="
set "SMARTSTUDY_NEW_ENV="

rem Always work in this extracted project folder, including paths with spaces.
cd /d "%~dp0"
if not "%ERRORLEVEL%"=="0" goto folder_error
if not exist "app.py" goto missing_files
if not exist "requirements.txt" goto missing_files

if exist ".venv\Scripts\python.exe" goto check_environment
if exist ".venv\" goto environment_error

rem Prefer the tested Python 3.12 launcher. Otherwise accept Python 3.11-3.13.
where py >nul 2>nul
if not "%ERRORLEVEL%"=="0" goto try_python
for /f "delims=" %%R in ('py -3.12 -c "import sys; print('SMARTSTUDY_PYTHON_OK' if sys.version_info[:2] in ((3,11),(3,12),(3,13)) else 'UNSUPPORTED')" 2^>nul') do if "%%R"=="SMARTSTUDY_PYTHON_OK" set "SMARTSTUDY_PYTHON=py -3.12"
if not defined SMARTSTUDY_PYTHON goto try_python
goto create_environment

:try_python
where python >nul 2>nul
if not "%ERRORLEVEL%"=="0" goto python_error
for /f "delims=" %%R in ('python -c "import sys; print('SMARTSTUDY_PYTHON_OK' if sys.version_info[:2] in ((3,11),(3,12),(3,13)) else 'UNSUPPORTED')" 2^>nul') do if "%%R"=="SMARTSTUDY_PYTHON_OK" set "SMARTSTUDY_PYTHON=python"
if not defined SMARTSTUDY_PYTHON goto python_error

:create_environment
set "SMARTSTUDY_NEW_ENV=1"
echo Creating the project Python environment...
%SMARTSTUDY_PYTHON% -m venv ".venv"
if not "%ERRORLEVEL%"=="0" goto setup_error
if not exist ".venv\Scripts\python.exe" goto setup_error

:check_environment
set "SMARTSTUDY_RUNTIME_OK="
for /f "delims=" %%R in ('.venv\Scripts\python.exe -c "import sys; print('SMARTSTUDY_PYTHON_OK' if sys.version_info[:2] in ((3,11),(3,12),(3,13)) else 'UNSUPPORTED')" 2^>nul') do if "%%R"=="SMARTSTUDY_PYTHON_OK" set "SMARTSTUDY_RUNTIME_OK=1"
if defined SMARTSTUDY_RUNTIME_OK goto environment_ready
if defined SMARTSTUDY_NEW_ENV goto setup_error
goto environment_error

:environment_ready

rem The copied requirements file is a successful-install marker.
rem Reinstall only on first setup or when requirements.txt changes.
if not exist ".venv\smartstudy-requirements-installed.txt" goto install_dependencies
fc /b "requirements.txt" ".venv\smartstudy-requirements-installed.txt" >nul 2>nul
if not "%ERRORLEVEL%"=="0" goto install_dependencies
goto launch_app

:install_dependencies
echo Installing the required packages. This setup step needs internet.
echo Later launches reuse these packages unless requirements.txt changes.
".venv\Scripts\python.exe" -m pip --disable-pip-version-check install -r "requirements.txt"
if not "%ERRORLEVEL%"=="0" goto dependency_error
copy /y "requirements.txt" ".venv\smartstudy-requirements-installed.txt" >nul
if not "%ERRORLEVEL%"=="0" goto marker_error

:launch_app
echo.
echo Starting SmartStudy AI at http://localhost:8501
echo Keep this window open while using the app. Press Ctrl+C to stop it.
echo If the browser does not open, enter http://localhost:8501 yourself.
echo If Streamlit asks for an optional email address, press Enter to skip it.
echo.
".venv\Scripts\python.exe" -m streamlit run "app.py" --server.address 127.0.0.1 --server.port 8501 --server.headless false --browser.serverAddress localhost --browser.serverPort 8501 --browser.gatherUsageStats false
if not "%ERRORLEVEL%"=="0" goto launch_error
echo SmartStudy AI has stopped.
pause
exit /b 0

:python_error
echo.
echo A supported Python installation was not found.
echo If Python install manager is installed, open Command Prompt and run:
echo     py install 3.12
echo Then verify with: py -3.12 --version
echo Otherwise install Python 3.12 from https://www.python.org/downloads/windows/
echo Enable the Python launcher or Add Python to PATH during setup.
echo Python 3.11-3.13 is accepted; this project was tested with Python 3.12.
goto failed

:folder_error
echo Could not open the project folder. Extract the ZIP to a local writable folder.
goto failed

:missing_files
echo Project files are missing. Extract the whole ZIP before opening this launcher.
goto failed

:environment_error
echo The existing .venv is incomplete or cannot run supported Python 3.11-3.13.
echo Use the manual setup in README.md, or extract a fresh project copy.
echo Your existing files have not been deleted.
goto failed

:setup_error
echo Python could not create a usable project environment.
echo First run: py install 3.12
echo Then verify: py -3.12 --version
echo Use a writable project folder and retry the launcher.
goto failed

:dependency_error
echo Package installation failed. Check the error above and your internet connection.
echo Double-click this launcher again after fixing the problem.
goto failed

:marker_error
echo Packages were installed, but the setup marker could not be saved.
echo Check that the project folder is writable, then try again.
goto failed

:launch_error
echo SmartStudy could not start or exited with an error. Check the message above.
echo If port 8501 is already in use, stop the earlier app before trying again.
goto failed

:failed
echo.
echo Manual setup instructions are in README.md.
pause
exit /b 1
