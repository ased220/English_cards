"""Сборка Verbs на Windows. Зависимости устанавливаются во временную среду."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "Verbs.exe"


def build():
    with tempfile.TemporaryDirectory(prefix="Verbs-") as folder:
        work = Path(folder)
        env = work / "env"
        python = env / "Scripts" / "python.exe"
        print("1/3  Подготовка временной среды", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
        print("2/3  Установка PyInstaller", flush=True)
        subprocess.run([str(python), "-m", "pip", "install", "pyinstaller>=6.12,<7"],
                       check=True, cwd=work)
        print("3/3  Сборка Verbs.exe", flush=True)
        subprocess.run([str(python), "-m", "PyInstaller", "--onefile", "--windowed",
                        "--noconfirm", "--name", "Verbs", "--distpath", str(OUTPUT.parent),
                        str(HERE / "verbs.py")], check=True, cwd=work)
    if not OUTPUT.is_file() or not OUTPUT.stat().st_size:
        raise RuntimeError("Не найден файл Verbs.exe")
    print(OUTPUT)


def shortcut():
    command = """
$ErrorActionPreference = 'Stop'
$desk = [Environment]::GetFolderPath('DesktopDirectory')
$link = Join-Path $desk 'Verbs.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
if ((Test-Path -LiteralPath $link) -and ($shortcut.TargetPath -ne $env:VERBS_TARGET)) {
    throw 'A different shortcut named Verbs already exists.'
}
$shortcut.TargetPath = $env:VERBS_TARGET
$shortcut.WorkingDirectory = Split-Path -Parent $env:VERBS_TARGET
$shortcut.Save()
"""
    try:
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                       env=dict(os.environ, VERBS_TARGET=str(OUTPUT)), check=True)
        print("Ярлык Verbs создан на рабочем столе.")
    except (OSError, subprocess.CalledProcessError):
        print("Ярлык не создан. Запускайте Verbs.exe двойным щелчком.")


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Сборка доступна на Windows.")
    subprocess.run([sys.executable, str(HERE / "verbs.py"), "--check"], check=True)
    build()
    subprocess.run([str(OUTPUT), "--check"], cwd=HERE, check=True, timeout=90)
    if "--ci" not in sys.argv:
        shortcut()
