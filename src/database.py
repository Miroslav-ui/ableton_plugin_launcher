import os
import psycopg2
from psycopg2.extras import RealDictCursor
from scanner import detect_category, detect_description, normalize_plugin_key

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", 5433)),
    "dbname": os.getenv("DB_NAME", "vst_launcher"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "your_password"),
}


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def init_db():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS plugins (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    file_path TEXT UNIQUE NOT NULL,
                    category TEXT DEFAULT 'Utility',
                    favorite BOOLEAN DEFAULT FALSE,
                    note TEXT DEFAULT '',
                    description TEXT DEFAULT '',
                    use_count INTEGER DEFAULT 0,
                    last_used_at TIMESTAMP NULL
                );
            """)
            cur.execute("ALTER TABLE plugins ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '';")
            cur.execute("ALTER TABLE plugins ADD COLUMN IF NOT EXISTS use_count INTEGER DEFAULT 0;")
            cur.execute("ALTER TABLE plugins ADD COLUMN IF NOT EXISTS last_used_at TIMESTAMP NULL;")

            cur.execute("""
                CREATE TABLE IF NOT EXISTS launch_history (
                    id SERIAL PRIMARY KEY,
                    plugin_id INTEGER NOT NULL REFERENCES plugins(id) ON DELETE CASCADE,
                    launched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS chains (
                    id SERIAL PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS chain_items (
                    id SERIAL PRIMARY KEY,
                    chain_id INTEGER NOT NULL REFERENCES chains(id) ON DELETE CASCADE,
                    plugin_id INTEGER NOT NULL REFERENCES plugins(id) ON DELETE CASCADE,
                    position INTEGER NOT NULL DEFAULT 1
                );
            """)

            cur.execute("SELECT id, name, category, description FROM plugins;")
            rows = cur.fetchall()
            for row_id, name, cat, desc in rows:
                new_cat = detect_category(name) if (not cat or cat == "General") else cat
                new_desc = detect_description(name) if not (desc and desc.strip()) else desc
                cur.execute(
                    "UPDATE plugins SET category = %s, description = %s WHERE id = %s;",
                    (new_cat, new_desc, row_id),
                )
            conn.commit()


def upsert_plugin(name, file_path, category="Utility", description=""):
    sql = """
    INSERT INTO plugins (name, file_path, category, description)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (file_path) DO UPDATE
    SET name = EXCLUDED.name,
        category = CASE
            WHEN plugins.category IS NULL OR plugins.category = '' OR plugins.category = 'General'
            THEN EXCLUDED.category
            ELSE plugins.category
        END,
        description = CASE
            WHEN plugins.description IS NULL OR plugins.description = ''
            THEN EXCLUDED.description
            ELSE plugins.description
        END;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (name, file_path, category, description))
            conn.commit()


def delete_plugin_by_id(plugin_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM plugins WHERE id = %s;", (plugin_id,))
            conn.commit()


def cleanup_junk_plugins():
    sql = """
    DELETE FROM plugins
    WHERE lower(file_path) LIKE '%%.vst3/%%'
       OR lower(file_path) LIKE '%%.vst3\\%%'
       OR lower(name) LIKE '%%webview2%%'
       OR lower(name) LIKE '%%vcruntime%%'
       OR lower(name) LIKE '%%msvcp%%'
       OR lower(name) LIKE '%%d3dcompiler%%'
       OR lower(name) LIKE '%%crashpad%%'
       OR lower(name) LIKE '%%unins%%'
       OR lower(name) LIKE '%%khs host proxy%%'
       OR lower(name) LIKE '%%waveshell%%';
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            deleted = cur.rowcount
            conn.commit()
            return deleted


def get_plugins(category=None, search_text=""):
    query = "SELECT * FROM plugins WHERE 1=1"
    params = []

    if category == "Favorites":
        query += " AND favorite = TRUE"
    elif category == "Recent":
        query += " AND COALESCE(use_count, 0) > 0"
    elif category and category != "All":
        query += " AND category = %s"
        params.append(category)

    if search_text and search_text.strip():
        like_val = f"%{search_text.strip().lower()}%"
        query += """
            AND (
                lower(name) LIKE %s
                OR lower(COALESCE(description, '')) LIKE %s
                OR lower(COALESCE(note, '')) LIKE %s
            )
        """
        params.extend([like_val, like_val, like_val])

    if category == "Recent":
        query += " ORDER BY last_used_at DESC NULLS LAST, use_count DESC, name ASC"
    else:
        query += """
        ORDER BY favorite DESC,
                 CASE WHEN lower(file_path) LIKE '%%.vst3' THEN 0 ELSE 1 END,
                 length(file_path) ASC,
                 name ASC
        """

    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params)
            rows = cur.fetchall()

    unique_rows = []
    seen_names = set()
    for row in rows:
        key = normalize_plugin_key(row["name"])
        if key not in seen_names:
            seen_names.add(key)
            unique_rows.append(row)

    return unique_rows


def update_plugin(plugin_id, category, favorite, note, description=""):
    sql = """
    UPDATE plugins
    SET category = %s, favorite = %s, note = %s, description = %s
    WHERE id = %s;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (category, favorite, note, description, plugin_id))
            conn.commit()


def record_plugin_launch(plugin_id):
    if not plugin_id:
        return
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE plugins
                SET use_count = COALESCE(use_count, 0) + 1,
                    last_used_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (plugin_id,),
            )
            cur.execute(
                "INSERT INTO launch_history (plugin_id) VALUES (%s);",
                (plugin_id,),
            )
            conn.commit()


# --- Р¦РµРїРѕС‡РєРё РїР»Р°РіРёРЅРѕРІ (Chains) ---

def get_chains():
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name FROM chains ORDER BY name ASC;")
            chains = cur.fetchall()
            for chain in chains:
                cur.execute(
                    """
                    SELECT ci.id AS item_id, ci.position, p.id AS plugin_id, p.name, p.category
                    FROM chain_items ci
                    JOIN plugins p ON p.id = ci.plugin_id
                    WHERE ci.chain_id = %s
                    ORDER BY ci.position ASC, ci.id ASC;
                    """,
                    (chain["id"],),
                )
                chain["items"] = cur.fetchall()
            return chains


def create_chain(name):
    clean = name.strip()
    if not clean:
        return None
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO chains (name) VALUES (%s) ON CONFLICT (name) DO NOTHING RETURNING id;",
                (clean,),
            )
            row = cur.fetchone()
            conn.commit()
            return row[0] if row else None


def delete_chain(chain_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chains WHERE id = %s;", (chain_id,))
            conn.commit()


def add_plugin_to_chain(chain_id, plugin_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM chain_items WHERE chain_id = %s;",
                (chain_id,),
            )
            next_pos = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO chain_items (chain_id, plugin_id, position) VALUES (%s, %s, %s);",
                (chain_id, plugin_id, next_pos),
            )
            conn.commit()


def remove_chain_item(item_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chain_items WHERE id = %s;", (item_id,))
            conn.commit()


# --- Р­РєСЃРїРѕСЂС‚ / РРјРїРѕСЂС‚ JSON ---

def export_user_data():
    plugins = get_plugins("All")
    chains = get_chains()
    return {
        "plugins": [
            {
                "name": p["name"],
                "key": normalize_plugin_key(p["name"]),
                "file_path": p["file_path"],
                "category": p["category"],
                "favorite": bool(p["favorite"]),
                "description": p.get("description") or "",
                "note": p.get("note") or "",
            }
            for p in plugins
        ],
        "chains": [
            {
                "name": c["name"],
                "plugins": [item["name"] for item in c["items"]],
            }
            for c in chains
        ],
    }


def import_user_data(data):
    updated_plugins = 0
    restored_chains = 0

    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name, file_path FROM plugins;")
            existing = cur.fetchall()
            by_path = {row["file_path"]: row["id"] for row in existing}
            by_key = {}
            for row in existing:
                k = normalize_plugin_key(row["name"])
                if k not in by_key:
                    by_key[k] = row["id"]

            for item in data.get("plugins", []):
                pid = by_path.get(item.get("file_path")) or by_key.get(
                    item.get("key") or normalize_plugin_key(item.get("name", ""))
                )
                if pid:
                    cur.execute(
                        """
                        UPDATE plugins
                        SET category = %s, favorite = %s, description = %s, note = %s
                        WHERE id = %s;
                        """,
                        (
                            item.get("category") or "Utility",
                            bool(item.get("favorite", False)),
                            item.get("description") or "",
                            item.get("note") or "",
                            pid,
                        ),
                    )
                    updated_plugins += 1

            for ch in data.get("chains", []):
                cname = (ch.get("name") or "").strip()
                if not cname:
                    continue
                cur.execute(
                    "INSERT INTO chains (name) VALUES (%s) ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name RETURNING id;",
                    (cname,),
                )
                cid = cur.fetchone()["id"]
                cur.execute("DELETE FROM chain_items WHERE chain_id = %s;", (cid,))
                for pos, pname in enumerate(ch.get("plugins", []), start=1):
                    pid = by_key.get(normalize_plugin_key(pname))
                    if pid:
                        cur.execute(
                            "INSERT INTO chain_items (chain_id, plugin_id, position) VALUES (%s, %s, %s);",
                            (cid, pid, pos),
                        )
                restored_chains += 1

            conn.commit()

    return updated_plugins, restored_chains
