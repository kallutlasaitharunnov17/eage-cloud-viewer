@echo off
:: Face & Object Distance Demo App Launcher
:: This script sets up a Python virtual environment, installs dependencies, and runs the application.

echo ======================================================================
echo           Starting Face ^& Object Distance Demo Application
echo ======================================================================
echo.

    :: Skipping Python PATH check – assuming Python is available in the environment

:: 2. Setup Virtual Environment
if not exist ".venv" (
    echo [INFO] No virtual environment found. Creating a new one in '.venv'...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

:: 3. Activate Virtual Environment
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate.bat
if %errorlevel% neq 0 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)

:: 4. Install/Upgrade requirements
echo [INFO] Installing/upgrading package dependencies from requirements.txt...
python -m pip install --upgrade pip
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

:: 5. Run Streamlit Application
echo [INFO] Launching Streamlit dashboard...
streamlit run app.py
if %errorlevel% neq 0 (
    echo [ERROR] Streamlit failed to start.
    pause
    exit /b 1
)

echo [INFO] Application closed.
pause
