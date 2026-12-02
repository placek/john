
-- ============================================================
--  BIBLICAL EXEGESIS — database schema (SQLite)
--  Layers:
--    1. canon        : book, verse
--    2. pericope     : pericope
--    3. commentary   : section (tree), commentary_block, analysis_unit
--    4. dictionaries : lexeme, semitic_term (+ links, occurrences)
--    5. apparatus    : scripture_ref, textual_note, work, citation
--    6. cross-cuts   : theme (+ theme_link)
--    7. workshop     : meta, revision_log, FTS5, views
--  Requires SQLite >= 3.37 (STRICT). Recommended: PRAGMA foreign_keys = ON;
-- ============================================================

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------
-- 0. Project metadata
-- ------------------------------------------------------------
CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT
) STRICT;

-- Introduction to the whole book (not a pericope): a section tree like
-- `section`, but not anchored to a pericope. Title/motto/lead paragraph
-- live in meta (intro_title, intro_motto, intro_lead).
CREATE TABLE intro_section (
    id        INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES intro_section(id) ON DELETE CASCADE,
    title     TEXT,
    body_md   TEXT,
    position  INTEGER NOT NULL DEFAULT 0
) STRICT;

-- ------------------------------------------------------------
-- 1. CANON
-- ------------------------------------------------------------
CREATE TABLE book (
    id          INTEGER PRIMARY KEY,
    abbrev_pl   TEXT NOT NULL UNIQUE,          -- 'Rdz', 'Wj', '1 Kor'
    name_pl     TEXT NOT NULL,
    testament   TEXT NOT NULL CHECK (testament IN ('OT','NT')),
    canon_order INTEGER
) STRICT;

-- Canonical verse: one row per verse; Greek text per NA28 plus the working
-- translation (own, literal). Verses of the OT/other books may have no rows —
-- references hold coordinates, not FKs.
CREATE TABLE verse (
    id              INTEGER PRIMARY KEY,
    book_id         INTEGER NOT NULL REFERENCES book(id),
    chapter         INTEGER NOT NULL,
    verse_num       INTEGER NOT NULL,
    text_greek      TEXT,                      -- NA28
    text_working_pl TEXT,                      -- working translation
    UNIQUE (book_id, chapter, verse_num)
) STRICT;

-- ------------------------------------------------------------
-- 2. PERICOPE
-- ------------------------------------------------------------
CREATE TABLE pericope (
    id            INTEGER PRIMARY KEY,
    book_id       INTEGER NOT NULL REFERENCES book(id),
    chapter_start INTEGER NOT NULL,
    verse_start   INTEGER NOT NULL,
    chapter_end   INTEGER NOT NULL,
    verse_end     INTEGER NOT NULL,
    title         TEXT NOT NULL,               -- e.g. 'Prologus (Prolog)'
    motto         TEXT,                        -- 'In principio erat Verbum…'
    status        TEXT NOT NULL DEFAULT 'draft'
                  CHECK (status IN ('draft','in_progress','complete','needs_revision')),
    position      INTEGER,                     -- order in the book
    source_url    TEXT,                        -- e.g. a deepbible link
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at    TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (chapter_start*1000 + verse_start <= chapter_end*1000 + verse_end)
) STRICT;

-- ------------------------------------------------------------
-- 3. COMMENTARY
-- ------------------------------------------------------------
-- Document sections (I–VII, Conclusion, Note) as a tree:
-- parent_id = NULL  -> top-level section; otherwise a subsection.
CREATE TABLE section (
    id           INTEGER PRIMARY KEY,
    pericope_id  INTEGER NOT NULL REFERENCES pericope(id) ON DELETE CASCADE,
    parent_id    INTEGER REFERENCES section(id) ON DELETE CASCADE,
    section_type TEXT NOT NULL CHECK (section_type IN
                 ('philology','context','theology','human_author','divine_author',
                  'references','patristics','reception','conclusion','note','other')),
    title        TEXT,
    body_md      TEXT,                         -- content in Markdown (NULL = container)
    position     INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now'))
) STRICT;

-- Verse-commentary block: 'w. 1', 'w. 6–8' — a verse range inside the
-- philology section, with the Greek text as printed and the working
-- translation of the whole range.
CREATE TABLE commentary_block (
    id                     INTEGER PRIMARY KEY,
    section_id             INTEGER NOT NULL REFERENCES section(id) ON DELETE CASCADE,
    chapter_start          INTEGER NOT NULL,
    verse_start            INTEGER NOT NULL,
    chapter_end            INTEGER NOT NULL,
    verse_end              INTEGER NOT NULL,
    label                  TEXT NOT NULL,      -- 'w. 1', 'w. 12–13'
    greek_text             TEXT,
    working_translation_pl TEXT,
    position               INTEGER NOT NULL DEFAULT 0,
    created_at             TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at             TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (chapter_start*1000 + verse_start <= chapter_end*1000 + verse_end)
) STRICT;

-- Analysis unit: the smallest building block of exegesis — usually a Greek
-- phrase + an analysis paragraph. phrase_greek = NULL marks a general
-- remark on the block.
CREATE TABLE analysis_unit (
    id                   INTEGER PRIMARY KEY,
    block_id             INTEGER NOT NULL REFERENCES commentary_block(id) ON DELETE CASCADE,
    phrase_greek         TEXT,                 -- 'πρὸς τὸν θεόν'
    phrase_translation_pl TEXT,                -- 'u Boga, dosł. „ku Bogu"' (Polish gloss)
    body_md              TEXT NOT NULL,
    position             INTEGER NOT NULL DEFAULT 0,
    created_at           TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at           TEXT NOT NULL DEFAULT (datetime('now'))
) STRICT;

-- ------------------------------------------------------------
-- 4. DICTIONARIES (reusable across the whole book)
-- ------------------------------------------------------------
CREATE TABLE lexeme (
    id         INTEGER PRIMARY KEY,
    lemma      TEXT NOT NULL UNIQUE,           -- 'λόγος'
    translit   TEXT,                           -- 'logos'
    pos        TEXT,                           -- part of speech
    gloss_pl   TEXT,                           -- short meaning
    article_md TEXT,                           -- collective entry (expandable)
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
) STRICT;

CREATE TABLE semitic_term (
    id       INTEGER PRIMARY KEY,
    term     TEXT NOT NULL,                    -- 'דָּבָר'
    translit TEXT NOT NULL,                    -- 'dawar'
    lang     TEXT NOT NULL CHECK (lang IN ('hbr','aram')),
    gloss_pl TEXT,
    notes_md TEXT,
    UNIQUE (term, lang)
) STRICT;

-- Greek-Semitic double bottom: λόγος ↔ דָּבָר, δόξα ↔ כָּבוֹד etc.
CREATE TABLE lexeme_semitic (
    lexeme_id     INTEGER NOT NULL REFERENCES lexeme(id) ON DELETE CASCADE,
    semitic_id    INTEGER NOT NULL REFERENCES semitic_term(id) ON DELETE CASCADE,
    relation_note TEXT,
    PRIMARY KEY (lexeme_id, semitic_id)
) STRICT;

-- Occurrence of a lexeme in a verse; optionally tied to the analysis unit
-- that discusses it. Gives a semantic map of key words.
CREATE TABLE lexeme_occurrence (
    id               INTEGER PRIMARY KEY,
    lexeme_id        INTEGER NOT NULL REFERENCES lexeme(id) ON DELETE CASCADE,
    verse_id         INTEGER NOT NULL REFERENCES verse(id) ON DELETE CASCADE,
    form_in_text     TEXT,                     -- 'σὰρξ'
    analysis_unit_id INTEGER REFERENCES analysis_unit(id) ON DELETE SET NULL,
    note             TEXT
) STRICT;

-- ------------------------------------------------------------
-- 5. APPARATUS: references, variants, authors
-- ------------------------------------------------------------
-- Scripture reference. Source = exactly one of the three (CHECK).
CREATE TABLE scripture_ref (
    id                   INTEGER PRIMARY KEY,
    pericope_id          INTEGER REFERENCES pericope(id)      ON DELETE CASCADE,
    section_id           INTEGER REFERENCES section(id)       ON DELETE CASCADE,
    analysis_unit_id     INTEGER REFERENCES analysis_unit(id) ON DELETE CASCADE,
    target_book_id       INTEGER NOT NULL REFERENCES book(id),
    target_chapter_start INTEGER,
    target_verse_start   INTEGER,
    target_chapter_end   INTEGER,
    target_verse_end     INTEGER,
    target_label         TEXT NOT NULL,        -- 'Wj 34,6', 'Ps 33(32),6'
    relation             TEXT NOT NULL CHECK (relation IN
                         ('quotation','allusion','typology','parallel',
                          'contrast','elaboration','background','compare')),
    note_md              TEXT,
    CHECK ((pericope_id IS NOT NULL) + (section_id IS NOT NULL)
         + (analysis_unit_id IS NOT NULL) = 1)
) STRICT;

-- Textual-criticism note (variants, punctuation).
CREATE TABLE textual_note (
    id            INTEGER PRIMARY KEY,
    verse_id      INTEGER NOT NULL REFERENCES verse(id) ON DELETE CASCADE,
    lemma_text    TEXT NOT NULL,               -- 'ὃ γέγονεν'
    issue         TEXT NOT NULL,               -- 'interpunkcja' (punctuation), 'wariant lekcji' (variant reading)
    readings_md   TEXT,                        -- readings and witnesses
    assessment_md TEXT                         -- assessment
) STRICT;

-- Works and authors (patristic, scholastic, magisterium, literature).
CREATE TABLE work (
    id        INTEGER PRIMARY KEY,
    author    TEXT,
    title     TEXT,                            -- original title
    title_pl  TEXT,                            -- Polish title
    century   TEXT,                            -- 'II', 'XIII', 'XX'
    tradition TEXT CHECK (tradition IN
              ('patristic','scholastic','magisterium','modern',
               'jewish','ancient_philosophy','other')),
    CHECK (author IS NOT NULL OR title IS NOT NULL),
    UNIQUE (author, title)
) STRICT;

-- Citation of a work at a specific place in the commentary (source: one of three).
CREATE TABLE citation (
    id               INTEGER PRIMARY KEY,
    work_id          INTEGER NOT NULL REFERENCES work(id) ON DELETE CASCADE,
    locus            TEXT,                     -- 'nr 11–13', 'ks. I'
    pericope_id      INTEGER REFERENCES pericope(id)      ON DELETE CASCADE,
    section_id       INTEGER REFERENCES section(id)       ON DELETE CASCADE,
    analysis_unit_id INTEGER REFERENCES analysis_unit(id) ON DELETE CASCADE,
    note_md          TEXT,
    CHECK ((pericope_id IS NOT NULL) + (section_id IS NOT NULL)
         + (analysis_unit_id IS NOT NULL) = 1)
) STRICT;

-- ------------------------------------------------------------
-- 6. THEMATIC CROSS-CUTS
-- ------------------------------------------------------------
CREATE TABLE theme (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,       -- 'ἦν / ἐγένετο — trwanie a stawanie się' (a Polish theme name)
    description_md TEXT
) STRICT;

-- Thematic thread attached to a pericope / section / block / unit
-- (exactly one source).
CREATE TABLE theme_link (
    id               INTEGER PRIMARY KEY,
    theme_id         INTEGER NOT NULL REFERENCES theme(id) ON DELETE CASCADE,
    pericope_id      INTEGER REFERENCES pericope(id)         ON DELETE CASCADE,
    section_id       INTEGER REFERENCES section(id)          ON DELETE CASCADE,
    block_id         INTEGER REFERENCES commentary_block(id) ON DELETE CASCADE,
    analysis_unit_id INTEGER REFERENCES analysis_unit(id)    ON DELETE CASCADE,
    CHECK ((pericope_id IS NOT NULL) + (section_id IS NOT NULL)
         + (block_id IS NOT NULL) + (analysis_unit_id IS NOT NULL) = 1)
) STRICT;

-- ------------------------------------------------------------
-- 7. WORKSHOP: revision log
-- ------------------------------------------------------------
CREATE TABLE revision_log (
    id         INTEGER PRIMARY KEY,
    entity     TEXT NOT NULL,                  -- 'pericope', 'analysis_unit', …
    entity_id  INTEGER NOT NULL,
    changed_at TEXT NOT NULL DEFAULT (datetime('now')),
    note       TEXT
) STRICT;

-- ------------------------------------------------------------
-- INDEXES (SQLite does not index FKs automatically)
-- ------------------------------------------------------------
CREATE INDEX idx_section_pericope ON section(pericope_id, position);
CREATE INDEX idx_section_parent   ON section(parent_id);
CREATE INDEX idx_block_section    ON commentary_block(section_id, position);
CREATE INDEX idx_unit_block       ON analysis_unit(block_id, position);
CREATE INDEX idx_occ_lexeme       ON lexeme_occurrence(lexeme_id);
CREATE INDEX idx_occ_verse        ON lexeme_occurrence(verse_id);
CREATE INDEX idx_ref_target       ON scripture_ref(target_book_id);
CREATE INDEX idx_ref_pericope     ON scripture_ref(pericope_id);
CREATE INDEX idx_ref_section      ON scripture_ref(section_id);
CREATE INDEX idx_ref_unit         ON scripture_ref(analysis_unit_id);
CREATE INDEX idx_cit_work         ON citation(work_id);
CREATE INDEX idx_theme_link_theme ON theme_link(theme_id);
CREATE INDEX idx_txtnote_verse    ON textual_note(verse_id);

-- ------------------------------------------------------------
-- updated_at TRIGGERS
-- ------------------------------------------------------------
CREATE TRIGGER trg_pericope_upd AFTER UPDATE ON pericope
BEGIN UPDATE pericope SET updated_at = datetime('now') WHERE id = NEW.id; END;

CREATE TRIGGER trg_section_upd AFTER UPDATE ON section
BEGIN UPDATE section SET updated_at = datetime('now') WHERE id = NEW.id; END;

CREATE TRIGGER trg_block_upd AFTER UPDATE ON commentary_block
BEGIN UPDATE commentary_block SET updated_at = datetime('now') WHERE id = NEW.id; END;

CREATE TRIGGER trg_unit_upd AFTER UPDATE ON analysis_unit
BEGIN UPDATE analysis_unit SET updated_at = datetime('now') WHERE id = NEW.id; END;

CREATE TRIGGER trg_lexeme_upd AFTER UPDATE ON lexeme
BEGIN UPDATE lexeme SET updated_at = datetime('now') WHERE id = NEW.id; END;

-- ------------------------------------------------------------
-- FULL-TEXT SEARCH (FTS5)
-- Note: remove_diacritics works only for decomposable Latin characters
-- (ó, é, á...). Search Greek, Hebrew and the Polish „ł" in full
-- spelling: MATCH 'λόγος', MATCH 'światłość'.
-- ------------------------------------------------------------
CREATE VIRTUAL TABLE fts_content USING fts5(
    body,
    entity    UNINDEXED,
    entity_id UNINDEXED,
    tokenize = "unicode61 remove_diacritics 2"
);

-- analysis_unit -> FTS
CREATE TRIGGER trg_fts_unit_ins AFTER INSERT ON analysis_unit BEGIN
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (coalesce(NEW.phrase_greek,'') || ' ' ||
            coalesce(NEW.phrase_translation_pl,'') || ' ' || NEW.body_md,
            'analysis_unit', NEW.id);
END;
CREATE TRIGGER trg_fts_unit_del AFTER DELETE ON analysis_unit BEGIN
    DELETE FROM fts_content WHERE entity='analysis_unit' AND entity_id=OLD.id;
END;
CREATE TRIGGER trg_fts_unit_upd AFTER UPDATE ON analysis_unit BEGIN
    DELETE FROM fts_content WHERE entity='analysis_unit' AND entity_id=OLD.id;
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (coalesce(NEW.phrase_greek,'') || ' ' ||
            coalesce(NEW.phrase_translation_pl,'') || ' ' || NEW.body_md,
            'analysis_unit', NEW.id);
END;

-- section -> FTS
CREATE TRIGGER trg_fts_section_ins AFTER INSERT ON section
WHEN NEW.body_md IS NOT NULL BEGIN
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (coalesce(NEW.title,'') || ' ' || NEW.body_md, 'section', NEW.id);
END;
CREATE TRIGGER trg_fts_section_del AFTER DELETE ON section BEGIN
    DELETE FROM fts_content WHERE entity='section' AND entity_id=OLD.id;
END;
CREATE TRIGGER trg_fts_section_upd AFTER UPDATE ON section BEGIN
    DELETE FROM fts_content WHERE entity='section' AND entity_id=OLD.id;
    INSERT INTO fts_content(body, entity, entity_id)
    SELECT coalesce(NEW.title,'') || ' ' || NEW.body_md, 'section', NEW.id
    WHERE NEW.body_md IS NOT NULL;
END;

-- commentary_block -> FTS (Greek + translation)
CREATE TRIGGER trg_fts_block_ins AFTER INSERT ON commentary_block BEGIN
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (NEW.label || ' ' || coalesce(NEW.greek_text,'') || ' ' ||
            coalesce(NEW.working_translation_pl,''), 'commentary_block', NEW.id);
END;
CREATE TRIGGER trg_fts_block_del AFTER DELETE ON commentary_block BEGIN
    DELETE FROM fts_content WHERE entity='commentary_block' AND entity_id=OLD.id;
END;
CREATE TRIGGER trg_fts_block_upd AFTER UPDATE ON commentary_block BEGIN
    DELETE FROM fts_content WHERE entity='commentary_block' AND entity_id=OLD.id;
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (NEW.label || ' ' || coalesce(NEW.greek_text,'') || ' ' ||
            coalesce(NEW.working_translation_pl,''), 'commentary_block', NEW.id);
END;

-- lexeme -> FTS
CREATE TRIGGER trg_fts_lexeme_ins AFTER INSERT ON lexeme BEGIN
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (NEW.lemma || ' ' || coalesce(NEW.translit,'') || ' ' ||
            coalesce(NEW.gloss_pl,'') || ' ' || coalesce(NEW.article_md,''),
            'lexeme', NEW.id);
END;
CREATE TRIGGER trg_fts_lexeme_del AFTER DELETE ON lexeme BEGIN
    DELETE FROM fts_content WHERE entity='lexeme' AND entity_id=OLD.id;
END;
CREATE TRIGGER trg_fts_lexeme_upd AFTER UPDATE ON lexeme BEGIN
    DELETE FROM fts_content WHERE entity='lexeme' AND entity_id=OLD.id;
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (NEW.lemma || ' ' || coalesce(NEW.translit,'') || ' ' ||
            coalesce(NEW.gloss_pl,'') || ' ' || coalesce(NEW.article_md,''),
            'lexeme', NEW.id);
END;

-- ------------------------------------------------------------
-- VIEWS
-- ------------------------------------------------------------
-- Verse with its siglum ('Rdz 1,14')
CREATE VIEW v_verse AS
SELECT v.id,
       b.abbrev_pl || ' ' || v.chapter || ',' || v.verse_num AS siglum,
       v.text_greek, v.text_working_pl, v.book_id, v.chapter, v.verse_num
FROM verse v JOIN book b ON b.id = v.book_id;

-- Pericope index with counts
CREATE VIEW v_pericope_index AS
SELECT p.id,
       b.abbrev_pl || ' ' ||
       CASE WHEN p.chapter_start = p.chapter_end
            THEN p.chapter_start || ',' || p.verse_start || '–' || p.verse_end
            ELSE p.chapter_start || ',' || p.verse_start || ' – '
                 || p.chapter_end || ',' || p.verse_end
       END AS siglum,
       p.title, p.motto, p.status,
       (SELECT count(*) FROM section s
         WHERE s.pericope_id = p.id)                             AS sections,
       (SELECT count(*) FROM commentary_block cb
         JOIN section s2 ON s2.id = cb.section_id
        WHERE s2.pericope_id = p.id)                             AS blocks,
       (SELECT count(*) FROM analysis_unit u
         JOIN commentary_block cb2 ON cb2.id = u.block_id
         JOIN section s3 ON s3.id = cb2.section_id
        WHERE s3.pericope_id = p.id)                             AS units
FROM pericope p JOIN book b ON b.id = p.book_id
ORDER BY p.book_id, p.chapter_start, p.verse_start;

-- Membership of verses in pericopes (by range)
CREATE VIEW v_pericope_verse AS
SELECT p.id AS pericope_id, v.id AS verse_id, v.chapter, v.verse_num
FROM pericope p
JOIN verse v ON v.book_id = p.book_id
 AND (v.chapter*1000 + v.verse_num)
     BETWEEN (p.chapter_start*1000 + p.verse_start)
         AND (p.chapter_end*1000  + p.verse_end);

-- Lexicon with the list of occurrences
CREATE VIEW v_lexicon AS
SELECT l.id, l.lemma, l.translit, l.pos, l.gloss_pl,
       (SELECT group_concat(b.abbrev_pl || ' ' || v.chapter || ',' || v.verse_num, '; ')
          FROM lexeme_occurrence o
          JOIN verse v ON v.id = o.verse_id
          JOIN book  b ON b.id = v.book_id
         WHERE o.lexeme_id = l.id) AS occurrences
FROM lexeme l;

-- ------------------------------------------------------------
-- 8. PATRISTIC CATENA
--    A Church Father's comment attached to a verse block
--    (or to the whole pericope). work = author+work, locus = place.
-- ------------------------------------------------------------
CREATE TABLE patristic_comment (
    id          INTEGER PRIMARY KEY,
    work_id     INTEGER NOT NULL REFERENCES work(id) ON DELETE CASCADE,
    pericope_id INTEGER REFERENCES pericope(id)         ON DELETE CASCADE,
    block_id    INTEGER REFERENCES commentary_block(id) ON DELETE CASCADE,
    locus       TEXT,                          -- 'Tract. in Io. 1,17'
    body_md     TEXT NOT NULL,                 -- paraphrase/summary + quotations
    position    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK ((pericope_id IS NOT NULL) + (block_id IS NOT NULL) = 1)
) STRICT;

CREATE INDEX idx_patristic_block ON patristic_comment(block_id, position);
CREATE INDEX idx_patristic_work  ON patristic_comment(work_id);

CREATE TRIGGER trg_patristic_upd AFTER UPDATE ON patristic_comment
BEGIN UPDATE patristic_comment SET updated_at = datetime('now') WHERE id = NEW.id; END;

-- patristic_comment -> FTS
CREATE TRIGGER trg_fts_patristic_ins AFTER INSERT ON patristic_comment BEGIN
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (coalesce(NEW.locus,'') || ' ' || NEW.body_md, 'patristic_comment', NEW.id);
END;
CREATE TRIGGER trg_fts_patristic_del AFTER DELETE ON patristic_comment BEGIN
    DELETE FROM fts_content WHERE entity='patristic_comment' AND entity_id=OLD.id;
END;
CREATE TRIGGER trg_fts_patristic_upd AFTER UPDATE ON patristic_comment BEGIN
    DELETE FROM fts_content WHERE entity='patristic_comment' AND entity_id=OLD.id;
    INSERT INTO fts_content(body, entity, entity_id)
    VALUES (coalesce(NEW.locus,'') || ' ' || NEW.body_md, 'patristic_comment', NEW.id);
END;

-- Catena: block -> author -> comment
CREATE VIEW v_catena AS
SELECT b.label AS block, w.author AS author, w.title AS work,
       p.locus, p.body_md, p.position
FROM patristic_comment p
JOIN work w ON w.id = p.work_id
LEFT JOIN commentary_block b ON b.id = p.block_id
ORDER BY b.position, p.position;

