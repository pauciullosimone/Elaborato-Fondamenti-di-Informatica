# Requisiti

Interprete: Python 3.10+

Database: PostgreSQL 14+ (utilizzato PostgreSQL 19)

Libreria esterna: psycopg2

Librerie standard Python utilizzate: os, re, calendar, datetime, decima


# Sistema gestione spese

Sistema di Gestione delle Spese Personali e del Budget sviluppato in *Python* con database relazionale *PostgreSQL*.

Permette a un singolo utente di gestire le categorie di spesa, registrare spese giornaliere, definire o aggiornare budget mensili e consultare report riepilogativi generati tramite query SQL.

# Avvio del programma
python src/main.py

# Dipendenze

pip install psycopg2

DB utilizzato in locale (utilizzato PGAdmin 4)

## Struttura del Repository

PersonalExpenseSystem/
src/
 main.py

sql/
database.sql

demo/
demo_video.mp4
README.md