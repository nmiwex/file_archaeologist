import os
import re
from typing import Dict, Any, List, Tuple
from collections import defaultdict
import utils
import datetime
import navigation
import hashlib

def count_files(path: str) -> Tuple[bool, int]:
    """Recursively count files in a Windows directory."""
    count = 0

    if not os.path.exists(path):
        return False, 0

    if os.path.isfile(path):
        if utils.is_hidden_windows_file(path):
            return True, 0
        return True, 1

    if os.path.isdir(path):
        safe_items = utils.safe_windows_listdir(path)
        success, items = navigation.list_directory(path)

        if not success:
            return False, 0

        for item in items:
            if item['name'] not in safe_items:
                continue

            full_path = os.path.join(path, item['name'])

            if os.path.islink(full_path):
                continue

            if item['type'] == 'file':
                if item['hidden']:
                    continue
                count += 1

            elif item['type'] == 'directory':
                subsuccess, subcount = count_files(full_path)
                if subsuccess == False:
                    return False, 0
                count += subcount

        return True, count

    return False, 0


def count_bytes(path: str) -> Tuple[bool, int]:
    """Recursively calculate the total size of files on Windows."""
    count = 0

    if not os.path.exists(path):
        return False, 0

    if os.path.isfile(path):
        if utils.is_hidden_windows_file(path):
            return True, 0

        try:
            return True, os.path.getsize(path)
        except (PermissionError, FileNotFoundError, OSError):
            return True, 0

    if os.path.isdir(path):
        safe_items = utils.safe_windows_listdir(path)
        success, items = navigation.list_directory(path)

        if not success:
            return False, 0

        for item in items:
            if item['name'] not in safe_items:
                continue

            full_path = os.path.join(path, item['name'])

            if os.path.islink(full_path):
                continue

            if item['type'] == 'file':
                if item['hidden']:
                    continue
                try:
                    count += os.path.getsize(full_path)
                except (PermissionError, FileNotFoundError, OSError):
                    continue

            elif item['type'] == 'directory':
                subsuccess, subcount = count_bytes(full_path)

                if subsuccess == False:
                    return False, 0

                count += subcount

        return True, count

    return False, 0


def analyze_windows_file_types(path: str) -> Tuple[bool, Dict[str, Dict[str, Any]]]:
    """Analyze file types, taking Windows extensions into account."""
    info = {}

    if not os.path.exists(path):
        return False, {}

    if os.path.isfile(path):
        if utils.is_hidden_windows_file(path):
            return True, {}

        extension = os.path.splitext(path)[1].lower()

        if not extension:
            extension = 'without extension'

        try:
            size = os.path.getsize(path)
        except (PermissionError, FileNotFoundError, OSError):
            return True, {}

        info[extension] = {
            'count': 1,
            'total_size': size
        }

        return True, info

    if os.path.isdir(path):
        safe_items = utils.safe_windows_listdir(path)
        success, items = navigation.list_directory(path)

        if not success:
            return False, {}

        for item in items:
            if item['name'] not in safe_items:
                continue

            full_path = os.path.join(path, item['name'])

            if os.path.islink(full_path):
                continue

            if item['type'] == 'file':
                if item['hidden']:
                    continue

                extension = os.path.splitext(item['name'])[1].lower()

                if not extension:
                    extension = 'without extension'

                if extension not in info:
                    info[extension] = {'count': 0, 'total_size': 0}

                try:
                    size = os.path.getsize(full_path)
                except (PermissionError, FileNotFoundError, OSError):
                    continue

                info[extension]['total_size'] += size
                info[extension]['count'] += 1

            elif item['type'] == 'directory':
                subsuccess, subinfo = analyze_windows_file_types(full_path)

                if subsuccess == False:
                    return False, {}

                for extension, stats in subinfo.items():
                    if extension not in info:
                        info[extension] = {'count': 0, 'total_size': 0}

                    info[extension]['count'] += stats['count']
                    info[extension]['total_size'] += stats['total_size']

        return True, info

    return False, {}


def get_windows_file_attributes_stats(path: str) -> Dict[str, int]:
    """Statistics on Windows file attributes."""
    stats = {'hidden': 0, 'system': 0, 'readonly': 0}

    if not os.path.exists(path):
        return stats

    if os.path.isfile(path):
        if os.path.islink(path):
            return stats

        if utils.is_hidden_windows_file(path):
            stats['hidden'] += 1

        try:
            attributes = os.stat(path).st_file_attributes

            if attributes & utils.FILE_ATTRIBUTE_SYSTEM:
                stats['system'] += 1

            if attributes & utils.FILE_ATTRIBUTE_READONLY:
                stats['readonly'] += 1

        except (PermissionError, FileNotFoundError, OSError):
            pass

        return stats

    if os.path.isdir(path):
        safe_items = utils.safe_windows_listdir(path)
        success, items = navigation.list_directory(path)

        if not success:
            return stats

        for item in items:
            if item['name'] not in safe_items:
                continue

            full_path = os.path.join(path, item['name'])

            if os.path.islink(full_path):
                continue

            if item['type'] == 'file':
                if utils.is_hidden_windows_file(full_path):
                    stats['hidden'] += 1

                try:
                    attributes = os.stat(full_path).st_file_attributes

                    if attributes & utils.FILE_ATTRIBUTE_SYSTEM:
                        stats['system'] += 1

                    if attributes & utils.FILE_ATTRIBUTE_READONLY:
                        stats['readonly'] += 1

                except (PermissionError, FileNotFoundError, OSError, AttributeError):
                    continue

            elif item['type'] == 'directory':
                substats = get_windows_file_attributes_stats(full_path)

                stats['hidden'] += substats['hidden']
                stats['system'] += substats['system']
                stats['readonly'] += substats['readonly']

        return stats

    return stats


def show_windows_directory_stats(path: str) -> bool:
    """Comprehensive output of Windows directory statistics."""
    if not os.path.exists(path):
        print('Указанный путь не существует')
        return False

    if not os.path.isfile(path) and not os.path.isdir(path):
        print('Указанный путь не является файлом или каталогом')
        return False

    success, files_count = count_files(path)

    if not success:
        print('Не удалось посчитать файлы')
        return False

    success, total_bytes = count_bytes(path)

    if not success:
        print('Не удалось подсчитать размер файлов')
        return False

    success, file_types = analyze_windows_file_types(path)

    if not success:
        print('Не удалось проанализировать типы файлов')
        return False

    attributes_stats = get_windows_file_attributes_stats(path)

    largest_files = []
    directories_count = 0
    directories_to_check = []

    if os.path.isdir(path):
        directories_to_check.append(path)

    elif os.path.isfile(path) and not os.path.islink(path):
        if not utils.is_hidden_windows_file(path):
            try:
                size = os.path.getsize(path)
                largest_files.append((size, path))
            except (PermissionError, FileNotFoundError, OSError):
                pass

    while directories_to_check:
        current_path = directories_to_check.pop()

        success, items = navigation.list_directory(current_path)

        if not success:
            continue

        for item in items:
            full_path = os.path.join(current_path, item['name'])

            if os.path.islink(full_path):
                continue

            if item['type'] == 'file':
                if item['hidden']:
                    continue

                try:
                    size = os.path.getsize(full_path)
                    largest_files.append((size, full_path))
                except (PermissionError, FileNotFoundError, OSError):
                    continue

            elif item['type'] == 'directory':
                directories_count += 1
                directories_to_check.append(full_path)

    largest_files.sort(reverse=True)
    print('========== СТАТИСТИКА КАТАЛОГА ==========')

    print(f'Путь: {path}')

    print('===== Общая информация =====')
    print(f'Количество файлов: {files_count}')
    print(f'Количество папок: {directories_count}')
    print(f'Общий размер: {utils.format_size(total_bytes)}')

    print('--- Распределение по типам файлов ---')

    if file_types:
        for extension, stats in sorted(file_types.items()):
            print(
                f'{extension}: '
                f"{stats['count']} файлов, "
                f"{utils.format_size(stats['total_size'])}"
            )
    else:
        print('Файлы не найдены')

    print('--- Атрибуты файлов ---')
    print(f'Скрытые: {attributes_stats["hidden"]}')
    print(f'Системные: {attributes_stats["system"]}')
    print(f'Только для чтения: {attributes_stats["readonly"]}')

    print('--- 5 крупнейших файлов ---')

    if largest_files:
        for size, file_path in largest_files[:5]:
            print(f'{file_path} — {utils.format_size(size)}')
    else:
        print('Файлы не найдены')

    return True




def find_duplicate_files_recursive(path, checkfhash=None, visited=None):
    """
    Recursive search for duplicate files by content in Windows
    """
    if visited is None:
        visited = set()

    if checkfhash is None:

        def checkfunc(file_path):
            """
            Standard sha-256 function
            """
            sha256 = hashlib.sha256() #объект калькулятор хеша
            try:
                with open(file_path, 'rb') as f:
                    while True:
                        chunk = f.read(1024 * 1024) #1мб
                        if not chunk:
                            break
                        sha256.update(chunk)
                return sha256.hexdigest() #хеш в виде 16-ричной строки
            except (PermissionError, FileNotFoundError, OSError):
                return None

    duplicates = defaultdict(list)

    if not os.path.exists(path):
        return {}

    if os.path.islink(path):
        return {}

    if os.path.isfile(path):
        if utils.is_hidden_windows_file(path):
            return {}
        try:
            h = checkfhash(path)
            if h:
                duplicates[h].append(os.path.abspath(path))
        except (PermissionError, FileNotFoundError, OSError):
            pass
        return dict(duplicates)

    if not os.path.isdir(path):
        return {}

    norm = os.path.normcase(os.path.abspath(path)) #нижний регистр и замена / на \
    if norm in visited: #уже обрабатывали папку
        return {}
    visited.add(norm)

    ok, items = navigation.list_directory(path)
    if not ok:
        return {}

    for item in items:
        full_path = os.path.join(path, item['name'])

        if os.path.islink(full_path):
            continue

        try:
            attrs = os.stat(full_path).st_file_attributes
            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue
        except (PermissionError, FileNotFoundError, OSError, AttributeError):
            continue

        if item['type'] == 'file':
            if utils.is_hidden_windows_file(full_path):
                continue
            try:
                h = checkfhash(full_path)
                if h:
                    duplicates[h].append(os.path.abspath(full_path))
            except (PermissionError, FileNotFoundError, OSError):
                continue

        elif item['type'] == 'directory':
            sub = find_duplicate_files_recursive(full_path, checkfhash, visited) #результаты вложенной папки
            for h, paths in sub.items(): #кортеж: 1 - хеш, 2 - список путей
                duplicates[h].extend(paths)

    result = {}
    for h, paths in duplicates.items():
        if len(paths) > 1:
            result[h] = paths
    return result



def analyze_file_dependencies_recursive(root_path, target_extensions=None, dependency_tree=None): #папка, расширения, словарь(от чего - кто)
    """
    Recursive analysis of dependencies between files (e.g., .h → .cpp)
    """

    if target_extensions is None:
        target_extensions = ['.txt', '.md', '.py']

    if dependency_tree is None:
        dependency_tree = {}

    target_extensions = {ext.lower() for ext in target_extensions}
    import_pattern = re.compile(r'^\s*(?:import\s+([a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*)|'
    r'from\s+([a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*)\s+import)', re.MULTILINE)

    file_index = defaultdict(list) #словарь с найденными файлами - их полные пути список
    visited = set()

    def collect_files(current_path):
        """
        Recursive traversal of the specified folder and all its subfolders
        to search for files with the specified extensions
        """
        if not os.path.exists(current_path) or os.path.islink(current_path):
            return #прекращение обработки пути

        if os.path.isfile(current_path):
            try:
                attrs = getattr(os.stat(current_path), 'st_file_attributes', 0)#0 - если нет атрибута
            except OSError:
                return

            if (utils.is_hidden_windows_file(current_path)
                    or attrs & utils.FILE_ATTRIBUTE_SYSTEM):
                return

            ext = os.path.splitext(current_path)[1].lower()

            if ext in target_extensions:
                name = os.path.basename(current_path).lower() #имя без пути
                file_index[name].append(os.path.abspath(current_path))

            return

        norm = os.path.normcase(os.path.abspath(current_path))

        if norm in visited:
            return

        visited.add(norm)
        success, items = navigation.list_directory(current_path) #успех и список объектов в папке, где содерж. имя тип размер и пр

        if not success:
            return

        for item in items:
            full_path = os.path.join(current_path, item['name'])

            if os.path.islink(full_path) or item['hidden']:
                continue

            try:
                attrs = getattr(os.stat(full_path), 'st_file_attributes', 0)
            except OSError:
                continue

            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue

            if item['type'] == 'directory':
                collect_files(full_path)

            elif item['type'] == 'file':
                ext = os.path.splitext(item['name'])[1].lower()

                if ext in target_extensions:
                    name = item['name'].lower()
                    file_index[name].append(os.path.abspath(full_path))

    collect_files(root_path)

    def resolve_dependency(source_path, dependency_name): #где встретилось include путь, имя файла в include
        """
        Determine the full path to the file that is included via the include directive
        """
        source_dir = os.path.dirname(source_path) #извлекает из полного пути путь к папке, в которой находится файл
        candidate = os.path.normpath(
            os.path.join(source_dir, dependency_name)
        )

        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

        filename = os.path.basename(dependency_name).lower() #имя без пути
        candidates = file_index.get(filename, [])#если есть ключ - получаем список путей. нет - пустой список

        return candidates[0] if candidates else None #первый найденный путь


    processed = set() #обработанные файлы

    def build_tree(file_path):
        """
        Building a file dependency tree
        """
        norm = os.path.normcase(os.path.abspath(file_path))

        if norm in processed:
            return

        processed.add(norm)
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

        except (PermissionError, FileNotFoundError, OSError):
            dependency_tree[file_path] = []
            return

        deps = [] #зависимости

        matches = import_pattern.findall(content)

        for match in matches:
            dep_name = match[0] or match[1] + '.py'
            dep_path = resolve_dependency(file_path, dep_name) #полный путь к зависимости

            if dep_path is None:
                continue

            if os.path.normcase(os.path.abspath(dep_path)) == norm:
                continue

            deps.append(dep_path)

        dependency_tree[file_path] = list(dict.fromkeys(deps))

        for dep_path in dependency_tree[file_path]:
            build_tree(dep_path)

    for files in file_index.values():
        for file_path in files:
            build_tree(file_path)

    cycles = []
    visited_nodes = set()
    active_nodes = set() #файлы в текущей цепочке проверки
    current_stack = [] #файлы в текущей цепочке с запоминанием последовтельности. восстановление цикла

    def detect_cycles(node):
        """
        Search for cyclic dependencies between files
        """
        norm = os.path.normcase(os.path.abspath(node))

        if norm in active_nodes:
            start = current_stack.index(norm)
            cycle = current_stack[start:] + [norm]

            if cycle not in cycles:
                cycles.append(cycle)

            return

        if norm in visited_nodes:
            return

        active_nodes.add(norm)
        current_stack.append(norm)

        for dep in dependency_tree.get(node, []): #из списка зависимостей текущего файла
            detect_cycles(dep)

        current_stack.pop() #удаляет последний файл
        active_nodes.remove(norm)
        visited_nodes.add(norm)

    for file_path in dependency_tree:
        detect_cycles(file_path)

    return {
        "tree": dependency_tree,
        "graph": dependency_tree,
        "cycles": cycles
    }




def predict_storage_growth_recursive(path: str, days_back: int = 30, growth_data: Dict[str, List] = None) -> Dict[str, float]:
    """
    Recursive analysis and prediction of data growth in Windows file system.
    """
    if growth_data is None: #путь: список кортежей с датой и размером
        growth_data = defaultdict(list)

    if not os.path.exists(path) or os.path.islink(path):
        return {}

    if os.path.isfile(path):
        if utils.is_hidden_windows_file(path):
            return {}

        try:
            info = os.stat(path) #размер, имя изменения и пр
            modified = datetime.fromtimestamp(info.st_mtime)#info.st_mtime количество секунд с 1 января 1970 года, время послед изменения
            size = info.st_size

            if (datetime.now() - modified).days <= days_back:
                date = modified.strftime('%Y-%m-%d') #strftime() преобразует дату в строку заданного формата.
                growth_data[path].append((date, size))

        except (PermissionError, FileNotFoundError, OSError):
            pass

        return {}

    if not os.path.isdir(path):
        return {}

    norm = os.path.normcase(os.path.abspath(path))
    if norm in growth_data:
        return {}

    growth_data[norm] = []

    success, items = navigation.list_directory(path) #items - список файлов и папок внутри

    if not success:
        return {}

    for item in items:
        full_path = os.path.join(path, item['name'])

        if os.path.islink(full_path) or item['hidden']:
            continue

        try:
            attrs = os.stat(full_path).st_file_attributes
            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue
        except (PermissionError, FileNotFoundError, OSError, AttributeError):
            continue

        if item['type'] == 'directory':
            predict_storage_growth_recursive(
                full_path, days_back, growth_data
            )

        elif item['type'] == 'file':
            predict_storage_growth_recursive(
                full_path, days_back, growth_data
            )

    results = {}

    for folder, files in growth_data.items(): #путь и список записей
        if not files:
            continue

        daily_sizes = defaultdict(int) #накапливание значений

        for date, size in files:
            daily_sizes[date] += size

        dates = sorted(daily_sizes.keys()) #сортировка списка из ключей словаря по датам

        if len(dates) < 2:
            continue

        x = list(range(len(dates))) #номеровка дат
        y = [daily_sizes[date] for date in dates]
        n = len(x)
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_x2 = sum(i * i for i in x)
        denominator = n * sum_x2 - sum_x * sum_x #знаменатель формулы коэффициента наклона прямой линейной регрессии

        if denominator == 0:
            continue

        growth_rate = (n * sum_xy - sum_x * sum_y) / denominator #формула коэффициента наклона прямой линейной регрессии - вычисление скорости роста
        growth_rate_mb = growth_rate / (1024 * 1024)#из байтов в мегабайты

        if len(y) >= 7:
            weekly_growth = []

            for i in range(7, len(y)):
                weekly_growth.append(y[i] - y[i - 7])

            if weekly_growth:
                average_weekly = sum(weekly_growth) / len(weekly_growth)
                weekly_rate = average_weekly / (7 * 1024 * 1024) #мегабайты за день
                growth_rate_mb = (growth_rate_mb + weekly_rate) / 2

        results[folder] = round(growth_rate_mb, 3)

    return results

