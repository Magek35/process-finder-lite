"""
Process Finder Lite

Простая программа для поиска и завершения процессов по имени или части имени.

Примеры:
    python process_finder.py chrome
    python process_finder.py chrome --yes
"""

import argparse
import os

import psutil


# Процессы, которые нельзя завершать через эту программу
PROTECTED_NAMES = {
    "systemd",
    "init",
    "sshd",
    "cron",
    "dbus-daemon",
    "python",
    "python3",
    "cmd.exe",
    "explorer.exe",
    "svchost.exe",
    "wininit.exe",
    "csrss.exe",
}


def get_process_info(process):
    """Получает информацию о процессе. Возвращает None, если процесс недоступен."""
    try:
        with process.oneshot():
            name = process.name()
            username = process.username()
            cpu = process.cpu_percent(interval=None)
            memory = process.memory_info().rss / (1024 * 1024)

        return {
            "process": process,
            "pid": process.pid,
            "name": name,
            "username": username,
            "cpu": cpu,
            "memory": memory,
        }

    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return None


def find_processes(search_name):
    """Ищет процессы, имя которых содержит search_name."""
    found = []

    for process in psutil.process_iter(["name"]):
        info = get_process_info(process)

        if info is None:
            continue

        if search_name.lower() in info["name"].lower():
            found.append(info)

    return found


def print_processes(processes):
    """Выводит таблицу найденных процессов."""
    print()
    print(f"{'PID':>7} | {'Имя':<25} | {'Пользователь':<20} | {'CPU %':>6} | {'RAM, МБ':>8}")
    print("-" * 85)

    for info in processes:
        print(
            f"{info['pid']:>7} | "
            f"{info['name']:<25} | "
            f"{info['username']:<20} | "
            f"{info['cpu']:>6.1f} | "
            f"{info['memory']:>8.1f}"
        )

    print()


def can_kill_process(info):
    """Проверяет, можно ли завершать процесс."""
    pid = info["pid"]
    name = info["name"].lower()

    if pid == os.getpid():
        return False, "нельзя завершить сам скрипт"

    if pid == 1:
        return False, "PID 1 защищён"

    if name in PROTECTED_NAMES:
        return False, "процесс находится в списке защиты"

    try:
        if not info["process"].is_running():
            return False, "процесс уже завершился"

    except psutil.NoSuchProcess:
        return False, "процесс уже завершился"

    return True, ""


def kill_process(info, timeout=3):
    """Завершает процесс: сначала SIGTERM, затем SIGKILL при необходимости."""
    process = info["process"]

    try:
        process.terminate()
        process.wait(timeout=timeout)
        return True, "завершён через SIGTERM"

    except psutil.TimeoutExpired:
        try:
            process.kill()
            process.wait(timeout=timeout)
            return True, "завершён через SIGKILL"

        except psutil.TimeoutExpired:
            return False, "процесс не завершился даже после SIGKILL"

    except psutil.AccessDenied:
        return False, "нет прав для завершения процесса"

    except psutil.NoSuchProcess:
        return False, "процесс уже завершился"

    except psutil.ZombieProcess:
        return False, "это зомби-процесс"


def main():
    parser = argparse.ArgumentParser(
        description="Поиск и завершение процессов по имени или части имени"
    )

    parser.add_argument(
        "name",
        help="имя или часть имени процесса, например chrome"
    )

    parser.add_argument(
        "--yes",
        action="store_true",
        help="подтвердить завершение найденных процессов"
    )

    args = parser.parse_args()

    processes = find_processes(args.name)

    if not processes:
        print(f"Процессы с именем '{args.name}' не найдены.")
        return

    print(f"Найдено процессов: {len(processes)}")
    print_processes(processes)

    if not args.yes:
        print("Для завершения процессов запустите команду с флагом --yes.")
        return

    print("Завершение процессов...")
    print()

    total_found = len(processes)
    total_killed = 0
    total_failed = 0

    for info in processes:
        allowed, reason = can_kill_process(info)

        if not allowed:
            print(f"[ПРОПУЩЕН] PID {info['pid']} ({info['name']}): {reason}")
            total_failed += 1
            continue

        success, message = kill_process(info)

        if success:
            print(f"[ЗАВЕРШЁН] PID {info['pid']} ({info['name']}): {message}")
            total_killed += 1
        else:
            print(f"[ОШИБКА] PID {info['pid']} ({info['name']}): {message}")
            total_failed += 1

    print()
    print("Итог:")
    print(f"Найдено: {total_found}")
    print(f"Завершено: {total_killed}")
    print(f"Не удалось: {total_failed}")


if __name__ == "__main__":
    main()