#!/usr/bin/env python3
import sys
import subprocess
import time
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib

def run_zenity(args, check=False):
    return subprocess.run(['zenity'] + args, capture_output=True, text=True, check=check)

def show_error(msg):
    run_zenity(['--error', '--text', msg])
    sys.exit(1)

if len(sys.argv) < 2:
    show_error("Нет выбранных файлов для отправки.")

# Select destination
try:
    res = run_zenity(['--file-selection', '--directory', '--title', 'Выберите папку назначения'], check=True)
    dest_path = res.stdout.strip()
    if not dest_path:
        sys.exit(0)
except subprocess.CalledProcessError:
    sys.exit(0)

dest_dir = Gio.File.new_for_commandline_arg(dest_path)

input_files = [Gio.File.new_for_commandline_arg(p) for p in sys.argv[1:]]

# We need to collect all files recursively to compute total size and check conflicts
all_tasks = [] # list of (src_file, dest_file, is_dir, size)
total_size = 0

def scan_recursive(src, dest):
    global total_size
    info = src.query_info(Gio.FILE_ATTRIBUTE_STANDARD_TYPE + "," + Gio.FILE_ATTRIBUTE_STANDARD_SIZE, Gio.FileQueryInfoFlags.NONE, None)
    file_type = info.get_file_type()
    
    if file_type == Gio.FileType.DIRECTORY:
        all_tasks.append((src, dest, True, 0))
        enumerator = src.enumerate_children(
            Gio.FILE_ATTRIBUTE_STANDARD_NAME, 
            Gio.FileQueryInfoFlags.NONE, None)
        for child_info in enumerator:
            child_src = src.get_child(child_info.get_name())
            child_dest = dest.get_child(child_info.get_name())
            scan_recursive(child_src, child_dest)
    else:
        size = info.get_size()
        total_size += size
        all_tasks.append((src, dest, False, size))

for src_file in input_files:
    basename = src_file.get_basename()
    dest_file = dest_dir.get_child(basename)
    try:
        scan_recursive(src_file, dest_file)
    except Exception as e:
        show_error(f"Ошибка при чтении {basename}: {e}")

# Check conflicts
conflicts = []
for src, dest, is_dir, size in all_tasks:
    if not is_dir and dest.query_exists(None):
        conflicts.append(dest.get_basename())

overwrite_all = False
skip_existing = False

if conflicts:
    msg = "Следующие файлы уже существуют в папке назначения:\n\n"
    msg += "\n".join(conflicts[:10])
    if len(conflicts) > 10:
        msg += f"\n...и еще {len(conflicts) - 10} шт."
    msg += "\n\nПерезаписать их?"
    
    ans = run_zenity(['--question', '--title', 'Файлы существуют', '--text', msg])
    if ans.returncode == 0:
        overwrite_all = True
    else:
        ans2 = run_zenity(['--question', '--title', 'Пропустить?', '--text', 'Пропустить существующие файлы и скопировать только новые?'])
        if ans2.returncode == 0:
            skip_existing = True
        else:
            sys.exit(0)

# Setup progress
zenity_cmd = [
    'zenity', '--progress', '--auto-close', '--auto-kill',
    '--title', 'Копирование файлов',
    '--text', f'Копирование в {dest_path} ...'
]
progress_proc = subprocess.Popen(zenity_cmd, stdin=subprocess.PIPE, text=True)

copied_bytes = 0
last_update = 0

def copy_progress_cb(current, total, src_file):
    global copied_bytes, last_update
    now = time.time()
    if now - last_update > 0.1:
        overall = copied_bytes + current
        if total_size > 0:
            pct = int((overall / total_size) * 100)
            progress_proc.stdin.write(f"{pct}\n")
            progress_proc.stdin.flush()
        last_update = now

for src, dest, is_dir, size in all_tasks:
    if progress_proc.poll() is not None:
        break # User canceled
        
    basename = src.get_basename()
    progress_proc.stdin.write(f"# Копирование {basename}...\n")
    progress_proc.stdin.flush()

    if is_dir:
        try:
            dest.make_directory(None)
        except GLib.Error as e:
            if e.code != Gio.IOErrorEnum.EXISTS:
                pass # Just ignore if directory already exists
        continue

    # It's a file
    if dest.query_exists(None):
        if skip_existing and not overwrite_all:
            continue
            
    flags = Gio.FileCopyFlags.OVERWRITE if overwrite_all else Gio.FileCopyFlags.NONE
    try:
        src.copy(dest, flags, None, copy_progress_cb, src)
        copied_bytes += size
    except GLib.Error as e:
        if e.code == Gio.IOErrorEnum.EXISTS:
            pass # handled above, but if something races
        else:
            run_zenity(['--error', '--text', f'Ошибка при копировании {basename}:\n{e.message}'])
            progress_proc.kill()
            sys.exit(1)

run_zenity(['--info', '--text', 'Успешно скопировано!', '--timeout', '3'])
