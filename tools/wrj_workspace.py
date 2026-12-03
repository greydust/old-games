"""Constrain all WRJ writes to disposable copies under local/extracted/."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import shutil

ROOT = Path(__file__).resolve().parents[1]
EXTRACTED = (ROOT / 'local/extracted').resolve()
BINARY = (ROOT / 'local/binary').resolve()
SOURCE = ROOT / 'local/binary/WRJ hydeeric2002 ptt/WRJ'
GAME = ROOT / 'local/extracted/WDRAGON/wrj-chinese-work/game'


def writable(path):
    path = Path(path).resolve()
    if path == EXTRACTED or not path.is_relative_to(EXTRACTED) or path.is_relative_to(BINARY):
        raise ValueError(f'WRJ output must be a subdirectory of {EXTRACTED}: {path}')
    return path


def child(folder, relative):
    """Reject manifest traversal and symlinks escaping the intended directory."""
    folder = Path(folder).resolve()
    relative = Path(relative)
    if relative.drive or relative.is_absolute() or '..' in relative.parts or not relative.parts:
        raise ValueError(f'Invalid manifest path: {relative}')
    result = (folder / relative).resolve()
    if result == folder or not result.is_relative_to(folder):
        raise ValueError(f'Manifest path escapes directory: {relative}')
    return result


def check_tree(folder):
    folder = writable(folder)
    if folder.exists() and any(is_link(p) for p in folder.rglob('*')):
        raise ValueError(f'Working copies must not contain links: {folder}')
    return folder


def is_link(path):
    return path.is_symlink() or bool(getattr(path.lstat(), 'st_file_attributes', 0) & 0x400)


def stage(source, destination):
    source, destination = Path(source).resolve(), writable(destination)
    if source.is_relative_to(destination) or destination.is_relative_to(source):
        raise ValueError('Source and working copy must be separate directory trees')
    if any(is_link(p) for p in source.rglob('*')):
        raise ValueError('Source directory contains links')
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination)  # Existing working copies are never overwritten.
    return destination


def backup_dir(parent, prefix):
    parent = check_tree(parent)
    parent.mkdir(parents=True, exist_ok=True)
    path = parent / (prefix + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
    path.mkdir()
    return path


def require_hash(path, expected):
    actual = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f'File changed; preserve it before applying/restoring: {path}')
