# PC maintenance & weekly backup (Windows)

> **⚠️ Read this first**
> - **`MANTENIMENT_LLEUGER` can shut down your PC if you answer `S`.** Windows shuts down in 60 seconds and closes open apps. To cancel: `shutdown /a`.
> - **`MANTENIMENT_LLEUGER` can empty the Recycle Bin if you answer `S`.**
> - **`MANTENIMENT_SISTEMIC` never restarts your PC.** It only tells you if Windows recommends a restart.
> - **No updates.** None of these scripts installs Windows updates or upgrades programs.
>
> Use at your own risk · *Úsalo bajo tu responsabilidad* · *Fes-los servir sota la teva responsabilitat*

![Batchfile](https://img.shields.io/badge/Batchfile-C1F12E?logo=windowsterminal&logoColor=black)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4)

These are the scripts I use on my own work PC. I am sharing them as they are, in case they help someone. They are small, plain and readable: please read them before you run them.

*CA: Scripts que faig servir al meu PC de feina. Els comparteixo tal com són. Llegiu-los abans d'executar-los.*
*ES: Scripts que uso en mi PC de trabajo. Los comparto tal cual. Léelos antes de ejecutarlos.*

## Before you run anything

- Both maintenance scripts ask for administrator rights (UAC).
- Run maintenance **only after a backup that finished without errors**.
- No warranty. See [LICENSE](LICENSE).

## What is inside

| Script | What it does |
|---|---|
| `bat/COPIA_SETMANAL.bat` + `bat/copia_drive.py` | Weekly backup: one ZIP per week (`COPIA_YYYY-MM-DD.zip`) in your Google Drive folder, checked (CRC and file list) and with a SHA-256 file next to it. Keeps the last 6 (about 35 days). Deletes old ZIPs only after the new one is verified. `--check` shows what it would do and writes nothing. |
| `bat/MANTENIMENT_LLEUGER.bat` | Deletes temporary files older than 2 days (`%WINDIR%\Temp`, `%TEMP%`), runs Windows Disk Cleanup, and offers an optional shutdown. Does not touch Prefetch. |
| `bat/MANTENIMENT_SISTEMIC.bat` | `DISM /RestoreHealth` (max. 90 min), then `sfc /scannow` only if DISM worked, then an optional online `chkdsk C: /scan` (no repair, no restart). |

## Requirements

- Windows 10 or 11.
- Python 3.10 or newer (backup only). Standard library only.
- Google Drive for desktop (backup only). The script finds `My Drive`, `La meva unitat` or `Mi unidad`; or use `--dest`.

## Usage

1. Copy `config/ORIGENS.example.txt` to `config/ORIGENS.txt` and write your own folders (one per line).
2. Test first: `bat\COPIA_SETMANAL.bat --check`
3. Backup: `bat\COPIA_SETMANAL.bat`
4. Only if the backup ended with `FET` and exit code 0: run the maintenance scripts. Each one has `--check` to test that the tools exist.

## Is it safe to run a script from the internet?

Good question to ask. Read the files (they are short), or use a repository security scanner or an AI code reviewer before running anything. These scripts do not connect to the internet by themselves and do not send data anywhere.

## Status

The backup was tested on my own PC (December 2026). The maintenance scripts come from versions I use on my PC; this version adds small fixes. Not tested on other machines.

## License

MIT. See [LICENSE](LICENSE).
