"""Install the complete source tree, keeping the previous project data."""
from pathlib import Path
from datetime import datetime
import shutil
import sqlite3
import subprocess
import sys

src=Path(__file__).resolve().parent
root=Path(sys.argv[1]).expanduser().resolve()
if src==root:
    raise SystemExit('Распакуйте архив вне рабочей папки.')
root.mkdir(parents=True,exist_ok=True)
backup=root/'backups'/('clean-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
backup.mkdir(parents=True)
files=['app.py','database.py','parser.py','monitor.py','remote_source.py','product_rules.py','desktop.py','templates','static','fixtures','tests','requirements.txt','README.md','TECH_SPEC.md','install_launcher.sh','install.sh','install_project.py','PriceMonitor.icns','.gitignore']
# Validate the Python source before touching the installed code.
for p in src.rglob('*.py'):
    compile(p.read_text(encoding='utf-8'),str(p),'exec')
existing_db=(root/'prices.db').is_file()
if existing_db:
    with sqlite3.connect(root/'prices.db') as db, sqlite3.connect(backup/'prices.db') as copy:
        db.backup(copy)
for name in files:
    old=root/name
    if old.exists():
        if old.is_dir(): shutil.copytree(old,backup/name)
        else: shutil.copy2(old,backup/name)
for name in ['club_voice.py', 'club_lines.json']:
    old=root/name
    if old.is_file(): shutil.move(str(old),str(backup/name))
# Preserve old installers in their own backup instead of loading layered themes.
for name in ['alt_theme','club','voice','meme_fm','branding','launcher']:
    old=root/name
    if old.is_dir(): shutil.move(str(old),str(backup/name))
for name in files:
    new=src/name; dest=root/name
    if new.is_dir():
        if dest.exists(): shutil.rmtree(dest)
        shutil.copytree(new,dest,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    else: shutil.copy2(new,dest)
# Keep the versions actually installed on the user's machine.
with (root/'requirements.txt').open('w',encoding='utf-8') as f:
    subprocess.run([sys.executable,'-m','pip','freeze'],stdout=f,check=True)
if not existing_db:
    subprocess.run([sys.executable,'-m','flask','--app','app','seed-demo'],cwd=root,check=True)
subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=root,check=True)
print('Исходники установлены. Резервная копия:',backup)
print('Рабочая база не заменена.' if existing_db else 'Создана новая база с учебным товаром.')
