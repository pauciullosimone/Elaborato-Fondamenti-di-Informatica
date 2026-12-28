import os
import re
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import psycopg2
from psycopg2 import Error, errors


MESE_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def get_connection():
    """connessione al db"""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "GestioneSpese"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "30092000"),
    )


def parse_positive_decimal(raw_value: str) -> Decimal | None:
    """Converte una stringa in decimale positivo arrotondando a 2 decimali, oppure restituisce un NONE se non valido"""
    cleaned = raw_value.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        val = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not val.is_finite() or val <= 0:
        return None
    return val.quantize(Decimal("0.01"))


def parse_month_bounds(mese: str) -> tuple[date, date] | None:
    """Validazione del formato anno-mese"""
    if not MESE_PATTERN.match(mese):
        return None
    anno_str, mese_str = mese.split("-")
    anno, m = int(anno_str), int(mese_str)
    ultimo_giorno = monthrange(anno, m)[1]
    return date(anno, m, 1), date(anno, m, ultimo_giorno)


def get_category_id(cur, nome: str) -> int | None:
    """Restituisce l'id categoria corrispondente al nome, oppure NONE se non esiste"""
    cur.execute(
        "SELECT id_categoria FROM categorie WHERE LOWER(nome) = LOWER(%s);",
        (nome,),
    )
    row = cur.fetchone()
    return row[0] if row else None


def gestione_categorie(conn):
    nome = input("Nome della categoria: ").strip()
    if not nome:
        print("Errore: il nome della categoria non puo essere vuoto.")
        return

    try:
        with conn.cursor() as cur:
            if get_category_id(cur, nome) is not None:
                print("La categoria esiste gia.")
                return
            cur.execute(
                "INSERT INTO categorie (nome) VALUES (%s);",
                (nome,),
            )
        conn.commit()
        print("Categoria inserita correttamente.")
    except errors.UniqueViolation:
        conn.rollback()
        print("La categoria esiste gia.")
    except errors.CheckViolation:
        conn.rollback()
        print("Errore: il nome della categoria non rispetta i vincoli del database.")
    except Error as e:
        conn.rollback()
        print(f"Errore database durante l'inserimento della categoria: {e}")


def inserisci_spesa(conn):
    """Inserimento di una nuova spesa"""
    data_str = input("Data (YYYY-MM-DD): ").strip()
    try:
        data_spesa = datetime.strptime(data_str, "%Y-%m-%d").date()
    except ValueError:
        print("Errore: formato data non valido. Usa YYYY-MM-DD.")
        return

    importo = parse_positive_decimal(input("Importo: "))
    if importo is None:
        print("Errore: l'importo deve essere maggiore di zero.")
        return

    nome_cat = input("Nome della categoria: ").strip()
    if not nome_cat:
        print("Errore: la categoria non esiste.")
        return

    descrizione_raw = input("Descrizione (facoltativa): ").strip()
    descrizione = descrizione_raw if descrizione_raw else None

    try:
        with conn.cursor() as cur:
            id_cat = get_category_id(cur, nome_cat)
            if id_cat is None:
                print("Errore: la categoria non esiste.")
                return

            cur.execute(
                """
                INSERT INTO spese (id_categoria, data_spesa, importo, descrizione)
                VALUES (%s, %s, %s, %s);
                """,
                (id_cat, data_spesa, importo, descrizione),
            )
        conn.commit()
        print("Spesa inserita correttamente.")
    except errors.ForeignKeyViolation:
        conn.rollback()
        print("Errore: la categoria non esiste.")
    except errors.CheckViolation:
        conn.rollback()
        print("Errore: l'importo deve essere maggiore di zero.")
    except Error as e:
        conn.rollback()
        print(f"Errore database durante l'inserimento della spesa: {e}")


def definisci_budget(conn):
    """Modifiche sul budget mensile di una categoria"""
    mese = input("Mese (YYYY-MM): ").strip()
    if parse_month_bounds(mese) is None:
        print("Errore: formato mese non valido. Usa YYYY-MM.")
        return

    nome_cat = input("Nome della categoria: ").strip()
    if not nome_cat:
        print("Errore: la categoria non esiste.")
        return

    importo = parse_positive_decimal(input("Importo del budget: "))
    if importo is None:
        print("Errore: il budget deve essere maggiore di zero.")
        return

    try:
        with conn.cursor() as cur:
            id_cat = get_category_id(cur, nome_cat)
            if id_cat is None:
                print("Errore: la categoria non esiste.")
                return

            cur.execute(
                """
                INSERT INTO budget_mensili (id_categoria, mese, importo)
                VALUES (%s, %s, %s)
                ON CONFLICT (id_categoria, mese)
                DO UPDATE SET importo = EXCLUDED.importo;
                """,
                (id_cat, mese, importo),
            )
        conn.commit()
        print("Budget mensile salvato correttamente.")
    except errors.ForeignKeyViolation:
        conn.rollback()
        print("Errore: la categoria non esiste.")
    except errors.CheckViolation:
        conn.rollback()
        print("Errore: il budget o il mese non rispettano i vincoli del database.")
    except Error as e:
        conn.rollback()
        print(f"Errore database durante il salvataggio del budget: {e}")


def report_totale_categorie(conn):
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.nome, COALESCE(SUM(s.importo), 0) AS totale_speso
                FROM categorie c
                LEFT JOIN spese s ON s.id_categoria = c.id_categoria
                GROUP BY c.id_categoria, c.nome
                ORDER BY totale_speso DESC, c.nome ASC;
                """
            )
            rows = cur.fetchall()
    except Error as e:
        print(f"Errore database nel Report 1: {e}")
        return

    print("\nCategoria........Totale Speso")
    for nome, totale in rows:
        totale_dec = Decimal(str(totale))
        print(f"{nome:.<16}{totale_dec:>8.2f}")


def report_mensile_vs_budget(conn):
    mese = input("Mese (YYYY-MM): ").strip()
    bounds = parse_month_bounds(mese)
    if bounds is None:
        print("Errore: formato mese non valido. Usa YYYY-MM.")
        return

    inizio_mese, fine_mese = bounds

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    b.mese,
                    c.nome,
                    b.importo AS budget,
                    COALESCE((
                        SELECT SUM(s.importo)
                        FROM spese s
                        WHERE s.id_categoria = b.id_categoria
                          AND s.data_spesa BETWEEN %s AND %s
                    ), 0) AS speso
                FROM budget_mensili b
                JOIN categorie c ON c.id_categoria = b.id_categoria
                WHERE b.mese = %s
                ORDER BY c.nome ASC;
                """,
                (inizio_mese, fine_mese, mese),
            )
            rows = cur.fetchall()
    except Error as e:
        print(f"Errore database nel Report 2: {e}")
        return

    if not rows:
        print(f"Nessun budget impostato per il mese {mese}.")
        return

    for m, categoria, budget, speso in rows:
        budget_dec = Decimal(str(budget))
        speso_dec = Decimal(str(speso))

        if speso_dec > budget_dec:
            stato = "SUPERAMENTO BUDGET"
        else:
            stato = "ENTRO BUDGET"

        print(f"Mese: {m}")
        print(f"Categoria: {categoria}")
        print(f"Budget: {budget_dec:.2f}")
        print(f"Speso: {speso_dec:.2f}")
        print(f"Stato: {stato}")
        print("-" * 30)


def report_elenco_spese(conn):
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.data_spesa, c.nome, s.importo, COALESCE(s.descrizione, '')
                FROM spese s
                JOIN categorie c ON c.id_categoria = s.id_categoria
                ORDER BY s.data_spesa ASC, s.id_spesa ASC;
                """
            )
            rows = cur.fetchall()
    except Error as e:
        print(f"Errore database nel Report 3: {e}")
        return

    print("\nData             Categoria    Importo  Descrizione")
    print("-" * 62)
    for data_spesa, categoria, importo, descrizione in rows:
        importo_dec = Decimal(str(importo))
        print(f"{data_spesa}  {categoria:<12} {importo_dec:>7.2f}  {descrizione}")


def menu_report(conn):
    while True:
        print("\n--- MENU REPORT ---")
        print("1. Totale spese per categoria")
        print("2. Spese mensili vs budget")
        print("3. Elenco completo delle spese ordinate per data")
        print("4. Ritorna al menu principale")
        scelta = input("Inserisci la tua scelta: ").strip()

        if scelta == "1":
            report_totale_categorie(conn)
        elif scelta == "2":
            report_mensile_vs_budget(conn)
        elif scelta == "3":
            report_elenco_spese(conn)
        elif scelta == "4":
            break
        else:
            print("Scelta non valida. Riprovare.")


def main():
    print("Benvenuto nel Sistema di Gestione delle Spese Personali!")

    try:
        conn = get_connection()
    except Error as e:
        print(f"Errore di connessione a PostgreSQL: {e}")
        return

    try:
        while True:
            print("\n-------------------------")
            print(" SISTEMA SPESE PERSONALI")
            print("-------------------------")
            print("1. Gestione Categorie")
            print("2. Inserisci Spesa")
            print("3. Definisci Budget Mensile")
            print("4. Visualizza Report")
            print("5. Esci")
            print("-------------------------")
            scelta = input("Inserisci la tua scelta: ").strip()

            if scelta == "1":
                gestione_categorie(conn)
            elif scelta == "2":
                inserisci_spesa(conn)
            elif scelta == "3":
                definisci_budget(conn)
            elif scelta == "4":
                menu_report(conn)
            elif scelta == "5":
                print("Uscita dal programma.")
                break
            else:
                print("Scelta non valida. Riprovare.")
    except KeyboardInterrupt:
        print("\nInterruzione rilevata. Chiusura in corso...")
    finally:
        if conn and not conn.closed:
            conn.close()


if __name__ == "__main__":
    main()