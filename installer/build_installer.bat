@echo off
rem Builds EatLead.exe (launcher + installer) from eatlead_launcher.py and the project files.
rem Run from this folder (installer\) in any terminal with Python on PATH.
rem
rem   build_installer.bat [SDK folder]
rem
rem The SDK folder is a ReXGlue SDK install made by ..\tools\build_native.bat (our SDK patches and
rem Skullburglar's native Vulkan renderer with this project's patches, native-plugin\patches). It's
rem zipped into the exe, so the installer needs no SDK download. Default:
rem C:\rexglue-src-eatlead\rexglue-sdk\out\install\win-amd64 if it exists. Build it with Eat Lead's
rem tools\build_native.bat last (the Bourne port's puts its own renderer patches back). SDK_ZIP (environment)
rem names a ready-made bundle zip to use instead (GitHub's build, ..\.github\workflows\launcher.yml, takes it
rem from the "sdk" release).
setlocal
cd /d "%~dp0"

set "SDK_FOLDER=%~1"
if "%SDK_FOLDER%"=="" if exist "C:\rexglue-src-eatlead\rexglue-sdk\out\install\win-amd64\lib\cmake\rexglue" set "SDK_FOLDER=C:\rexglue-src-eatlead\rexglue-sdk\out\install\win-amd64"
rem Name of the bundled SDK: bump the suffix whenever the SDK or the native renderer's patches change,
rem so existing installs replace their SDK on the next install.
set "SDK_BUNDLE=rexglue-sdk-0.10.1-el8-win-amd64.zip"

if not defined SDK_ZIP if not exist "%SDK_FOLDER%\bin\rexgpu-native*.dll" if not exist "%SDK_FOLDER%\lib\rexgpu-native*.dll" (
  echo Note: no rexgpu-native DLL found in "%SDK_FOLDER%". Eat Lead needs the native renderer:
  echo build the SDK with ..\tools\build_native.bat first.
)

echo Collecting project files into payload\project ...
if exist payload rmdir /s /q payload
mkdir payload\project\src payload\project\generated
for %%F in (eatlead_manifest.toml default_functions.toml default_functions_scan.toml CMakeLists.txt CMakePresets.json) do copy /y "..\%%F" payload\project\ >nul || goto :missing
copy /y ..\src\*.* payload\project\src\ >nul || goto :missing
copy /y ..\generated\rexglue.cmake payload\project\generated\ >nul || goto :missing
rem The native renderer's images (the game's build copies them beside eatlead.exe).
mkdir payload\project\assets\hints payload\project\assets\prompts
copy /y ..\assets\hints\*.* payload\project\assets\hints\ >nul || goto :missing
copy /y ..\assets\prompts\*.* payload\project\assets\prompts\ >nul || goto :missing
mkdir payload\licenses
copy /y ..\licenses\*.txt payload\licenses\ >nul || goto :missing

rem A ready-made SDK bundle (SDK_ZIP: the path of a zip named like SDK_BUNDLE, as GitHub's build downloads
rem from the "sdk" release) is used as it is instead of zipping an SDK folder.
if defined SDK_ZIP (
  if not exist "%SDK_ZIP%" (
    echo SDK_ZIP "%SDK_ZIP%" doesn't exist.
    exit /b 1
  )
  echo Using the SDK bundle %SDK_ZIP%
  mkdir payload\sdk
  copy /y "%SDK_ZIP%" "payload\sdk\%SDK_BUNDLE%" >nul || goto :fail
  goto :pyinstaller
)
if "%SDK_FOLDER%"=="" (
  echo No SDK folder: the installer would download the stock ReXGlue SDK, which has no native renderer.
  echo Build the SDK with ..\tools\build_native.bat first.
  exit /b 1
)
if not exist "%SDK_FOLDER%\lib\cmake\rexglue" (
  echo "%SDK_FOLDER%" doesn't look like a ReXGlue SDK install.
  exit /b 1
)
echo Packing the SDK from %SDK_FOLDER% ...
mkdir payload\sdk
rem Without share\vulkan (the Vulkan registry: reference data nothing reads at build or run time).
python -c "import os,sys,zipfile; src=sys.argv[1]; z=zipfile.ZipFile(sys.argv[2],'w',zipfile.ZIP_DEFLATED); [z.write(os.path.join(d,f), os.path.relpath(os.path.join(d,f),src)) for d,_,fs in os.walk(src) if not os.path.relpath(d,src).replace(os.sep,'/').startswith('share/vulkan') for f in fs]; z.close()" "%SDK_FOLDER%" "payload\sdk\%SDK_BUNDLE%" || goto :fail

:pyinstaller
echo Installing PyInstaller (first time only) ...
python -m pip install --upgrade pyinstaller || goto :fail

echo Building the installer ...
python -m PyInstaller --noconfirm --onefile --windowed --name EatLead --icon icon.ico --add-data "payload;payload" --add-data "icon.ico;." --add-data "art;art" eatlead_launcher.py || goto :fail

echo.
echo Done: %~dp0dist\EatLead.exe
exit /b 0

:missing
echo A project file is missing. Run this from the installer folder inside the project.
exit /b 1
:fail
echo Build failed, see the messages above.
exit /b 1
