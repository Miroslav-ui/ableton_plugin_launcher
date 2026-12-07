import json
import os
import socket
import subprocess
import time
from database import (
    upsert_plugin,
    update_plugin,
    cleanup_junk_plugins,
    delete_plugin_by_id,
    record_plugin_launch,
    export_user_data,
    import_user_data,
)
from scanner import scan_plugin_folder, check_plugin_file


BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 19845


def run_folder_scan(folder_path="", on_progress=None):
    items = scan_plugin_folder(folder_path)
    total = len(items)
    for idx, entry in enumerate(items, start=1):
        name = entry[0]
        path = entry[1]
        category = entry[2] if len(entry) > 2 else "Utility"
        description = entry[3] if len(entry) > 3 else ""
        upsert_plugin(name, path, category=category, description=description)
        if on_progress and (idx % 10 == 0 or idx == total):
            on_progress(idx, total, name)
    return total


def clean_database_junk():
    return cleanup_junk_plugins()


def remove_plugin(plugin_id):
    delete_plugin_by_id(plugin_id)


def save_plugin_details(plugin_id, category, favorite, note, description=""):
    clean_cat = category.strip() or "Utility"
    clean_note = note.strip()
    clean_desc = description.strip()
    update_plugin(plugin_id, clean_cat, bool(favorite), clean_note, clean_desc)


def inspect_plugin(file_path):
    return check_plugin_file(file_path)


def open_in_explorer(file_path):
    if file_path and os.path.exists(file_path):
        subprocess.Popen(["explorer", "/select,", os.path.normpath(file_path)])


def send_to_ableton(plugin_name, plugin_id=None):
    if not plugin_name:
        return False, "Плагин не выбран."

    payload = json.dumps({"name": plugin_name}, ensure_ascii=False).encode("utf-8")

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2.5)
        sock.sendto(payload, (BRIDGE_HOST, BRIDGE_PORT))
        data, _ = sock.recvfrom(4096)
        sock.close()

        resp = json.loads(data.decode("utf-8", errors="ignore"))
        ok = bool(resp.get("ok"))
        if ok and plugin_id:
            record_plugin_launch(plugin_id)
        return ok, resp.get("msg", "Готово.")
    except socket.timeout:
        return False, "Ableton не ответил. Открой Ableton и включи VstBridge в Settings -> MIDI."
    except Exception as exc:
        return False, f"Ошибка связи с Ableton: {exc}"


def send_chain_to_ableton(plugin_entries):
    if not plugin_entries:
        return False, "В цепочке нет плагинов."

    loaded = 0
    failed = []
    for idx, (plugin_id, plugin_name) in enumerate(plugin_entries):
        ok, _ = send_to_ableton(plugin_name, plugin_id=plugin_id)
        if ok:
            loaded += 1
        else:
            failed.append(plugin_name)
        if idx < len(plugin_entries) - 1:
            time.sleep(0.6)

    if loaded == len(plugin_entries):
        return True, f"Цепочка загружена полностью ({loaded}/{len(plugin_entries)})."
    if loaded > 0:
        return False, f"Загружено {loaded}/{len(plugin_entries)}. Не найдены: {', '.join(failed)}"
    return False, "Не удалось загрузить цепочку. Проверь, открыт ли Ableton с VstBridge."


def export_backup_json(file_path):
    data = export_user_data()
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return len(data["plugins"]), len(data["chains"])


def import_backup_json(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return import_user_data(data)