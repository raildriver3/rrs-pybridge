# Prebuilt binaries

Папки внутри:

* `linux-x86_64-qt6/` — `pybridge.so`, собранный против:
  * Ubuntu 22.04 (glibc 2.35)
  * Qt 6.2.4 (`libQt6Core.so.6`, `libQt6Network.so.6`, `libQt6Xml.so.6`)
  * GCC 11.4.0
  * upstream RRS v1.9.0-devel (commit на момент сборки см. в commit-сообщении)
  * связан с `device.so`, `Journal.so`, `CfgReader.so`, `filesystem.so` от той же сборки RRS

* `windows-x86_64-qt6/` — `pybridge.dll` (заполняется CI на Windows runner-е, см.
  `.github/workflows/build.yml`). После первого `git push` зайди во вкладку
  Actions, скачай артефакт `pybridge-windows-x86_64` и скопируй сюда.

> **Важно**: бинарники несовместимы между разными сборками RRS. Если у тебя своя
> сборка RRS с другой версией Qt — собери `pybridge.dll/so` той же тулчейном
> (см. README в корне).
