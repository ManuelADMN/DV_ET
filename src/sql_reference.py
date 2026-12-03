"""Implementación independiente de los agregados y filtros en SQLite."""

import sqlite3
from contextlib import closing

from .model import MOVIE, ORIGINAL, USA


def database(tables):
    db = sqlite3.connect(':memory:')
    db.executescript('''
        CREATE TABLE title(id TEXT, origin TEXT, kind TEXT, year INTEGER,
                           budget INTEGER, revenue INTEGER, rating REAL, votes INTEGER);
        CREATE TABLE country(id TEXT, label TEXT);
        CREATE TABLE genre(id TEXT, label TEXT);
        CREATE TABLE sample(id TEXT);
        CREATE INDEX country_lookup ON country(id, label);
        CREATE INDEX genre_lookup ON genre(id);
        CREATE INDEX sample_lookup ON sample(id);
    ''')
    fields = ('contenido_id', 'origen_registro', 'tipo_origen', 'anio_estreno',
              'presupuesto_usd_fuente', 'recaudacion_usd_fuente',
              'voto_promedio_fuente', 'votos_numero_fuente')
    db.executemany('INSERT INTO title VALUES (?,?,?,?,?,?,?,?)',
                   (tuple(r[f] or None for f in fields) for r in tables['catalog']))
    for table, source, field in [('country', 'countries', 'pais_produccion'),
                                 ('genre', 'genres', 'genero')]:
        db.executemany(f'INSERT INTO {table} VALUES (?,?)',
                       ((r['contenido_id'], r[field]) for r in tables[source]))
    db.executemany('INSERT INTO sample VALUES (?)', ((r['contenido_id'],) for r in tables['extract']))
    return closing(db)


def cohort(scope):
    return '''SELECT * FROM title t
      WHERE (? = '' OR origin = ?) AND (? = '' OR kind = ?)
        AND (? IS NULL OR year = ?)
        AND (? = '' OR EXISTS (SELECT 1 FROM country p WHERE p.id = t.id AND p.label = ?))''', (
        scope.origin, scope.origin, scope.kind, scope.kind, scope.year, scope.year, scope.country, scope.country)


FINANCE_SQL = """SELECT COUNT(*), COALESCE(SUM(budget > 0), 0),
  COALESCE(SUM(revenue > 0), 0), COALESCE(SUM(budget > 0 AND revenue > 0), 0),
  COALESCE(SUM(CASE WHEN budget > 0 THEN budget END), 0)
  FROM ({}) WHERE kind = ?"""


def slice_results(db, scope):
    sql, args = cohort(scope)
    ids = [r[0] for r in db.execute(f'SELECT id FROM ({sql}) ORDER BY id', args)]
    financial = db.execute(FINANCE_SQL.format(sql), (*args, MOVIE)).fetchone()
    countries = dict(db.execute(f'''SELECT p.label, COUNT(DISTINCT t.id) FROM ({sql}) t
        JOIN country p ON p.id = t.id GROUP BY p.label''', args))
    return ids, financial, countries


def ranking(db, scope, minimum):
    sql, args = cohort(scope)
    rows = db.execute(f'''SELECT id FROM ({sql}) WHERE kind = ? AND rating IS NOT NULL AND votes >= ?
                        ORDER BY rating DESC, votes DESC, id ASC''', (*args, MOVIE, minimum))
    return [r[0] for r in rows]


def case_results(db):
    extract = db.execute(FINANCE_SQL.format('SELECT * FROM title WHERE id IN (SELECT id FROM sample)'),
                         (MOVIE,)).fetchone()
    cross = db.execute('''SELECT COUNT(DISTINCT t.id), COUNT(*) FROM title t
        JOIN country p ON t.id = p.id LEFT JOIN genre g ON g.id = t.id
        WHERE origin = ? AND p.label = ?''', (ORIGINAL, USA)).fetchone()
    whole_cross = db.execute('''SELECT COUNT(DISTINCT t.id), COUNT(*) FROM title t
        LEFT JOIN country p ON t.id = p.id LEFT JOIN genre g ON g.id = t.id
        WHERE origin = ?''', (ORIGINAL,)).fetchone()
    return extract, cross, whole_cross
