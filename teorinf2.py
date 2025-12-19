from collections import defaultdict
import psycopg2
import time

def normalize_text(raw_text: str) -> str:
    text = raw_text.lower()
    for ch in ("\n", "\r", "\t"):
        text = text.replace(ch, " ")
    allowed = set("абвгдеёжзийклмнопрстуфхцчшщъыьэюя .,!?")
    filtered = "".join(c for c in text if c in allowed)
    while "  " in filtered:
        filtered = filtered.replace("  ", " ")
    return filtered.strip()

def create_and_save_markov_chains(text: str, db_config: dict, min_len: int = 10, max_len: int = 13):
    conn = None
    try:
        conn = psycopg2.connect(**db_config)
        cur = conn.cursor()

        cur.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM information_schema.tables 
                WHERE table_name = 'markov_chains'
            )
            """
        )
        if not cur.fetchone()[0]:
            cur.execute(
                """
                CREATE TABLE markov_chains (
                    id            SERIAL PRIMARY KEY,
                    chain_length  INTEGER NOT NULL,
                    state         VARCHAR(50) NOT NULL,
                    next_char     CHAR(1) NOT NULL,
                    probability   DOUBLE PRECISION NOT NULL,
                    state_length  INTEGER GENERATED ALWAYS AS (CHAR_LENGTH(state)) STORED
                );
                """
            )
            conn.commit()
            print("Таблица markov_chains создана")
        else:
            # Очистить существующие данные
            cur.execute("DELETE FROM markov_chains;")
            conn.commit()
            print("Таблица очищена")

        print("Начинаем добавление данных\n")

        total_rows = 0
        total_seconds = 0.0
        stats_list = []

        for length in range(min_len, max_len + 1):
            print("=" * 60)
            print(f"Длина цепи: {length}")
            print("=" * 60)

            t0 = time.time()

            counters = defaultdict(lambda: defaultdict(int))
            text_len = len(text)

            for i in range(text_len - length):
                state = text[i : i + length]
                nxt = text[i + length]
                counters[state][nxt] += 1

            probs = {}
            for state, next_map in counters.items():
                s = sum(next_map.values())
                probs[state] = {ch: cnt / s for ch, cnt in next_map.items()}

            build_time = time.time() - t0
            states_num = len(probs)
            transitions_num = sum(len(v) for v in probs.values())

            print(f"Построение цепей: {build_time:.3f}s")
            print(f"Уникальных состояний: {states_num}")
            print(f"Переходов: {transitions_num}")

            t1 = time.time()
            rows_for_insert = []
            for state, next_map in probs.items():
                for ch, p in next_map.items():
                    rows_for_insert.append((length, state, ch, p))

            BATCH_SIZE = 5000
            inserted = 0

            if rows_for_insert:
                for i in range(0, len(rows_for_insert), BATCH_SIZE):
                    batch = rows_for_insert[i : i + BATCH_SIZE]
                    cur.executemany(
                        """
                        INSERT INTO markov_chains (chain_length, state, next_char, probability)
                        VALUES (%s, %s, %s, %s)
                        """,
                        batch,
                    )
                    conn.commit()
                    inserted += len(batch)

            insert_time = time.time() - t1
            print(f"Вставка {inserted} строк: {insert_time:.3f}s")

            total_rows += inserted
            total_seconds += insert_time + build_time
            print()

        cur.execute("DROP TABLE IF EXISTS markov_statistics;")

        cur.execute(
            """
            CREATE TABLE markov_statistics AS
            SELECT
                chain_length,
                COUNT(*)                      AS total_states,
                SUM(CHAR_LENGTH(state))       AS total_chars,
                AVG(probability)              AS avg_probability,
                MIN(probability)              AS min_probability,
                MAX(probability)              AS max_probability
            FROM markov_chains
            GROUP BY chain_length
            ORDER BY chain_length;
            """
        )
        conn.commit()

        cur.execute("SELECT * FROM markov_statistics ORDER BY chain_length")
        stats = cur.fetchall()

        cur.close()
        return total_rows, stats, total_seconds

    except Exception as e:
        print(f"Ошибка: {e}")
        if conn:
            conn.rollback()
        return 0, [], 0.0
    finally:
        if conn:
            conn.close()

def main():
    db_params = {
        "host": "localhost",
        "port": 5432,
        "database": "markov_db",
        "user": "postgres",
        "password": "243612",
    }

    with open("ti.txt", "r", encoding="utf-8") as f:
        source = f.read()

    norm = normalize_text(source)

    total_rows, stats, total_seconds = create_and_save_markov_chains(
        norm,
        db_params,
        min_len=1,
        max_len=13,
    )


    print("\nСтатистика по всем длинам в таблице:")
    print("length |  states  | avg_p   |  min_p  |  max_p")
    print("-" * 50)
    for length, states, chars, avg_p, min_p, max_p in stats:
        print(
            f"{length:^7}|{states:^9}|{avg_p:^8.4f}|{min_p:^8.4f}|{max_p:^8.4f}"
        )

if __name__ == "__main__":
    main()
