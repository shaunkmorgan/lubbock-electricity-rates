"""Refresh links/layout in the existing snapshot without fetching rates."""
from pathlib import Path
from dashboard_layout import header, footer

def refresh(page):
    start = page.index('<p class="card">Collection:')
    end = page.index('<section id="renewal"')
    snapshot = page[start:end].strip()
    if snapshot.count('<table>') != 3 or snapshot.count('</table>') != 3:
        raise ValueError('Expected three existing usage tables; no changes made')
    return header() + '\n' + snapshot + '\n' + footer()

if __name__ == '__main__':
    path = Path(__file__).resolve().parent / 'index.html'
    updated = refresh(path.read_text(encoding='utf-8'))
    path.write_text(updated, encoding='utf-8')
