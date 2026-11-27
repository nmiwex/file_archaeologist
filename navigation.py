import os
import stat
from datetime import datetime
from typing import List, Dict, Any, Tuple, Generator
import ctypes
import string
import utils
import fnmatch
from utils import get_parent_path, is_hidden_windows_file, validate_windows_path


def get_current_drive() -> str:
    """Получение текущего диска Windows"""
    current_path = os.getcwd()
    drive, _ = os.path.splitdrive(current_path)
    return drive

def list_available_drives() -> List[str]:
    """Получение списка доступных дисков Windows"""
    drives = []
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()

    for letter in string.ascii_uppercase:
        if bitmask & 1:
            drives.append(f"{letter}:\\")
        bitmask >>= 1

    return drives

def list_directory(path: str) -> Tuple[bool, List[Dict[str, Any]]]:
    """Отображение содержимого каталога в Windows"""
    results = []
    file_names = utils.safe_windows_listdir(path)
    for file_name in file_names:
        dict_of_results = {
            "name": file_name,
            'type': 'Unknown',
            'size': 0,
            'modified': 'Unknown',
            'hidden': 'Unknown',
        }

        full_path = os.path.join(path, file_name)
        if os.path.isdir(full_path):
            dict_of_results['type'] = 'directory'
        if os.path.isfile(full_path):
            dict_of_results['type'] = 'file'
        if utils.is_hidden_windows_file(full_path):
            dict_of_results['hidden'] = True
        else:
            dict_of_results['hidden'] = False

        try:
            os_stat = os.stat(full_path)
            dict_of_results['size'] = os_stat.st_size
            dict_of_results['modified'] = datetime.fromtimestamp(os_stat.st_mtime).strftime('%Y-%m-%d')


        except (FileNotFoundError, PermissionError, OSError):
            pass
        results.append(dict_of_results)
    return True, results

def format_directory_output(items: List[Dict[str, Any]]) -> None:
    """Форматированный вывод содержимого каталога для Windows"""
    print(f"{'Имя':<30} | {'Тип':<10} | {'Размер':>10} | {'Изменен':<12} | {'Скрытый'}")
    print("-" * 80)

    for item in items:
        size_str = utils.format_size(item['size'])
        hidden_str = "[скрыт]" if item['hidden'] else ""
        print(f"{item['name']:<30} | {item['type']:<10} | {size_str:>10} | {item['modified']:<12} | {hidden_str}")

def move_up(current_path: str) -> str:
    """Переход в родительский каталог в Windows"""
    parent_path = utils.get_parent_path(current_path)
    if utils.validate_windows_path(parent_path)[0]:
        return parent_path
    else:
        return current_path

def move_down(current_path: str, target_dir: str) -> Tuple[bool, str]:
    """Переход в указанный подкаталог в Windows"""

    items = utils.safe_windows_listdir(current_path)

    matched_name = None
    for item in items:
        if item.lower() == target_dir.lower():
            matched_name = item
            break

    if matched_name is not None:
        new_path = os.path.join(current_path, matched_name)
        if utils.validate_windows_path(new_path)[0]:
            return True, new_path
        else:
            return False, current_path
    else:
        return False, current_path

def get_windows_special_folders() -> Dict[str, str]:
    """Получение путей к специальным папкам Windows"""

    path = os.environ.get('USERPROFILE')
    if path:
        return {
            "Desktop": os.path.join(path, "Desktop"),
            "Documents": os.path.join(path, "Documents"),
            "Downloads": os.path.join(path, "Downloads")
        }
    else:
        return {}


def build_windows_tree_recursive(path: utils.PathString, depth: int = 0, max_depth: int = 5) -> Dict[str, Any]:
    """
    Рекурсивное построение дерева каталогов Windows с визуализацией
    """
    dict_of_results = {
        'name': os.path.basename(path) or str(path),
        'type': "directory",
        'children': []
    }
    if depth >= max_depth:
        return dict_of_results
    inside = utils.safe_windows_listdir(path)
    for item_name in inside:
        full_path = os.path.join(path, item_name)
        if os.path.isdir(full_path):
            try:
                info = os.stat(full_path)
                if info.st_file_attributes & stat.FILE_ATTRIBUTE_SYSTEM:
                    continue
            except (FileNotFoundError, PermissionError, OSError):
                    continue

            tree  = build_windows_tree_recursive(full_path, depth + 1, max_depth)
            dict_of_results['children'].append(tree)
        else:
            tree = {"name": item_name, "type": "file"}
            dict_of_results['children'].append(tree)
    return dict_of_results


def recursive_path_explorer(start_path: str, history: List[str] = None) -> Generator[Tuple[str, List[str]], None, None]:
    """
    Рекурсивный генератор для навигации с сохранением истории посещений
    """
    if history is None:
        history = []
    if start_path in history:
        return
    yield start_path, history
    new_history = history + [start_path]
    items = utils.safe_windows_listdir(start_path)
    for item_name in items:
        full_path = os.path.join(start_path, item_name)
        if os.path.isdir(full_path):
            for sub_path, sub_hist in recursive_path_explorer(full_path, new_history):
                yield sub_path, sub_hist


def analyze_windows_structure_recursive(path: str, pattern: str = "*", level: int = 0) -> List[Tuple[int, str, str]]:
    """
    Рекурсивный анализ структуры каталогов с поиском по шаблонам
    """
    results = []
    if level == 0:
        results.append((level, 'DIR', path))
    items = utils.safe_windows_listdir(path)
    for item in items:
        full_path = os.path.join(path, item)
        system_or_not = False
        hidden_or_not = False
        try:
            info = os.stat(full_path)
            if info.st_file_attributes & stat.FILE_ATTRIBUTE_SYSTEM:
                system_or_not = True
        except (FileNotFoundError, PermissionError, OSError):
            pass
        if utils.is_hidden_windows_file(full_path):
            hidden_or_not = True
        if os.path.isdir(full_path):
            if system_or_not and hidden_or_not:
                dir_type = "SYSTEM_HIDDEN_DIR"
            elif system_or_not:
                dir_type = "SYSTEM_DIR"
            elif hidden_or_not:
                dir_type = "HIDDEN_DIR"
            else:
                dir_type = "DIR"
            results.append((level + 1, dir_type, full_path))
            results.extend(analyze_windows_structure_recursive(full_path, pattern, level + 1))
        else:
            if fnmatch.fnmatch(item, pattern):
                if system_or_not and hidden_or_not:
                    results.append((level + 1, "SYSTEM_HIDDEN_FILE", full_path))
                elif system_or_not and not hidden_or_not:
                    results.append((level + 1, "SYSTEM_FILE", full_path))
                elif hidden_or_not and not system_or_not:
                    results.append((level + 1, "HIDDEN_FILE", full_path))
                else:
                    results.append((level + 1, "FILE", full_path))
    return results







