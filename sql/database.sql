-- ==========================================
-- SISTEMA SPESE PERSONALI - POSTGRESQL
-- ==========================================
-- 1. Categorie
CREATE TABLE categorie (
    id_categoria SERIAL PRIMARY KEY,
    nome         VARCHAR(80) NOT NULL UNIQUE,
    CONSTRAINT chk_categoria_nome_non_vuoto CHECK (LENGTH(TRIM(nome)) > 0)
);

-- 2. Budget mensili (chiave univoca su categoria + mese YYYY-MM)
CREATE TABLE budget_mensili (
    id_budget    SERIAL PRIMARY KEY,
    id_categoria INTEGER NOT NULL,
    mese         CHAR(7) NOT NULL,
    importo      NUMERIC(12, 2) NOT NULL,
    CONSTRAINT fk_budget_categoria
        FOREIGN KEY (id_categoria) REFERENCES categorie (id_categoria)
        ON DELETE RESTRICT,
    CONSTRAINT uq_budget_categoria_mese UNIQUE (id_categoria, mese),
    CONSTRAINT chk_budget_mese_formato CHECK (mese ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    CONSTRAINT chk_budget_importo_positivo CHECK (importo > 0)
);

-- 3. Spese giornaliere
CREATE TABLE spese (
    id_spesa     SERIAL PRIMARY KEY,
    id_categoria INTEGER NOT NULL,
    data_spesa   DATE NOT NULL,
    importo      NUMERIC(12, 2) NOT NULL,
    descrizione  TEXT,
    CONSTRAINT fk_spese_categoria
        FOREIGN KEY (id_categoria) REFERENCES categorie (id_categoria)
        ON DELETE RESTRICT,
    CONSTRAINT chk_spese_importo_positivo CHECK (importo > 0)
);



INSERT INTO categorie (nome) VALUES
    ('Spesa casa'),
    ('Mobilità'),
    ('Tempo libero'),
    ('Bollette');

INSERT INTO budget_mensili (id_categoria, mese, importo)
SELECT c.id_categoria, '2025-01', v.importo
FROM (VALUES
    ('Spesa casa', 300.00),
    ('Mobilità', 150.00),
    ('Tempo libero', 100.00)
) AS v(nome, importo)
JOIN categorie c ON c.nome = v.nome;

INSERT INTO spese (id_categoria, data_spesa, importo, descrizione)
SELECT c.id_categoria, s.data_spesa, s.importo, s.descrizione
FROM (VALUES
    ('Spesa casa', DATE '2025-01-15', 25.00, 'Pasto fuori'),
    ('Spesa casa', DATE '2025-01-20', 295.50, 'Acquisto alimentari'),
    ('Mobilità', DATE '2025-01-05', 120.00, 'Pass autobus'),
    ('Tempo libero', DATE '2025-01-18', 45.00, 'Serata al cinema')
) AS s(nome_cat, data_spesa, importo, descrizione)
JOIN categorie c ON c.nome = s.nome_cat;
