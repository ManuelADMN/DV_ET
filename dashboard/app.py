"""Servidor local del dashboard. Inicio: python -m dashboard.app."""

import argparse
import json
from decimal import InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import BadZipFile

from src.model import csv_bytes
from src.run_audit import ROOT
from .api import coverage_export, snapshot
from .data import Dashboard, Query, csv_safe, export_data, read_publication
from .views import blocked, render

STYLE = Path(__file__).with_name('style.css')
DIST = Path(__file__).with_name('web') / 'dist'
BLOCKED = ('Publicación bloqueada. Ejecuta python src/run_audit.py desde la raíz y '
           'revisa evidence/validation.json antes de volver a cargar.')


class Handler(BaseHTTPRequestHandler):
    def send(self, payload, kind, status=200, attachment=None):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if attachment:
            self.send_header('Content-Disposition', f'attachment; filename="{attachment}"')
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        target = urlsplit(self.path)
        if target.path == '/style.css':
            self.send(STYLE.read_bytes(), 'text/css; charset=utf-8')
            return
        if target.path == '/favicon.ico':
            self.send(b'', 'image/x-icon', 204)
            return
        if target.path.startswith('/assets/'):
            asset = DIST / 'assets' / Path(target.path).name
            if target.path == f'/assets/{asset.name}' and asset.is_file():
                self.send(asset.read_bytes(), guess_type(asset.name)[0] or 'application/octet-stream')
                return
        if target.path not in ('/', '/api/dashboard'):
            self.send(b'Recurso inexistente', 'text/plain; charset=utf-8', 404)
            return
        params = parse_qs(target.query, keep_blank_values=True)
        export = params.get('exportar', [''])[-1]
        api = target.path == '/api/dashboard'
        if not api and not export and not self.server.legacy_evidence:
            page = DIST / 'index.html'
            if page.is_file():
                self.send(page.read_bytes(), 'text/html; charset=utf-8')
            else:
                self.send('Compila la interfaz con npm run build en dashboard/web.'.encode(),
                          'text/plain; charset=utf-8', 503)
            return
        try:
            catalog, release, validation, anomalies = read_publication(self.server.root)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, BadZipFile, InvalidOperation):
            if api:
                self.send(json.dumps({'error': BLOCKED}, ensure_ascii=False).encode(), 'application/json; charset=utf-8', 503)
            else:
                self.send(blocked().encode(), 'text/html; charset=utf-8', 503)
            return
        if api:
            model = Dashboard(catalog, release, Query.parse(params, catalog))
            self.send(json.dumps(snapshot(model, validation), ensure_ascii=False).encode(), 'application/json; charset=utf-8')
        elif export == 'validacion':
            self.send(validation, 'application/json; charset=utf-8', attachment='validation-g05.json')
        elif export == 'anomalias':
            self.send(anomalies, 'text/csv; charset=utf-8', attachment='anomalies-g05.csv')
        else:
            model = Dashboard(catalog, release, Query.parse(params, catalog))
            if export in ('pagina', 'detalle', 'catalogo', 'ranking'):
                headers, rows, scope = export_data(model, export)
                payload = csv_bytes(headers, (tuple(map(csv_safe, row)) for row in rows))
                self.send(payload, 'text/csv; charset=utf-8', attachment=f'g05-{scope}-{export}.csv')
            elif export == 'cobertura':
                headers, rows = coverage_export(model)
                self.send(csv_bytes(headers, (tuple(map(csv_safe, row)) for row in rows)),
                          'text/csv; charset=utf-8', attachment='g05-cobertura-anual.csv')
            elif export:
                self.send(b'Exportacion inexistente', 'text/plain; charset=utf-8', 404)
            else:
                self.send(render(model).encode(), 'text/html; charset=utf-8')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--port', type=int, default=8501)
    args.add_argument('--root', type=Path, default=ROOT, help='Raíz de los ZIP y la publicación')
    args.add_argument('--legacy-evidence', action='store_true', help='Reproduce la interfaz de las capturas originales de defensa')
    options = args.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', options.port), Handler) as server:
        server.root = options.root.resolve()
        server.legacy_evidence = options.legacy_evidence
        print(f'Streamview Indicator en http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
