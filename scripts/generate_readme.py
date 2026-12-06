#!/usr/bin/env python3
"""Validate the paper catalog and update or check the README."""
import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import quote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOMAINS = {
    'Model': ['Training', 'Perception', 'Planning', 'Robot Control', 'Adaptation'],
    'Data': ['Collection', 'Annotation', 'Refinement'],
    'Environment': ['Reconstruction', 'Task Generation', 'Benchmarking'],
    'Harness': ['Orchestration', 'Memory', 'Monitoring and Recovery', 'Skills', 'Infrastructure', 'Layered Systems'],
}
TAXONOMY = {f'{domain.lower()}.{name.lower().replace(" ", "_")}': (domain, name)
            for domain, names in DOMAINS.items() for name in names}


class DisplayMarkup(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag not in ('strong', 'em', 'sup', 'sub') or attrs:
            raise ValueError('Unexpected display markup: ' + tag)
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise ValueError('Unbalanced display markup')

    def handle_startendtag(self, tag, attrs):
        raise ValueError('Unexpected self-closing display markup')

    def handle_comment(self, data):
        raise ValueError('Unexpected display comment')

    def handle_decl(self, decl):
        raise ValueError('Unexpected display declaration')


def markup(value):
    if not isinstance(value, str) or '\\' in value:
        raise ValueError('Display fields must be converted HTML strings')
    parser = DisplayMarkup(); parser.feed(value); parser.close()
    if parser.stack: raise ValueError('Unclosed display markup')


def url(value, optional=False):
    if optional and value is None: return
    if not isinstance(value, str) or re.search(r'[\s<>"\\]', value):
        raise ValueError('Invalid public URL')
    parsed = urlsplit(value)
    if parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError('Invalid public URL')


def load_catalog():
    catalog = yaml.safe_load((ROOT / 'data/papers.yaml').read_text(encoding='utf-8'))
    validate_catalog(catalog)
    return catalog


def validate_catalog(catalog):
    if not isinstance(catalog, dict) or set(catalog) != {'checked_on', 'papers', 'tables'}:
        raise ValueError('Invalid catalog structure')
    cutoff = date.fromisoformat(catalog['checked_on'])
    papers = catalog['papers']
    if not isinstance(papers, list) or not papers:
        raise ValueError('Expected a nonempty paper list')
    for paper in papers:
        record = paper['publication']
        if set(record) != {'first_public', 'venue', 'venue_year', 'sources'}:
            raise ValueError('Invalid publication record')
        first = record['first_public']
        if first is not None:
            if not isinstance(first, str) or not re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?', first):
                raise ValueError('Invalid first public date')
            padded = first + {4: '-01-01', 7: '-01', 10: ''}[len(first)]
            if date.fromisoformat(padded) > cutoff:
                raise ValueError('First public date is after the verification cutoff')
        if not isinstance(record['venue'], str) or not record['venue'].strip():
            raise ValueError('Missing venue')
        year = record['venue_year']
        if year is not None and (type(year) is not int or not 1900 <= year <= cutoff.year):
            raise ValueError('Invalid venue year')
        if first is None and year is None:
            raise ValueError('A record needs a verified date or venue year')
        if not isinstance(record['sources'], list) or not record['sources']:
            raise ValueError('Publication metadata needs source URLs')
        for source in record['sources']: url(source)
    return validate(papers, catalog['tables'])


def validate(papers, tables):
    ids = {}; placements = set(); counts = Counter()
    for p in papers:
        required = {'id', 'title', 'categories', 'added_in', 'publication'}
        if not required <= p.keys() or p.keys() - required - {'paper', 'code', 'code_partial', 'report_year'}:
            raise ValueError('Unexpected paper schema')
        if not re.fullmatch(r'v[1-9][0-9]*', p['added_in']):
            raise ValueError('Invalid catalog release')
        if 'paper' in p or 'code' in p or 'code_partial' in p:
            url(p['paper'])
            url(p['code'], optional=True)
            if type(p.get('code_partial', False)) is not bool or p.get('code_partial') and not p['code']:
                raise ValueError('Invalid partial code release')
        if 'report_year' in p and type(p['report_year']) is not int:
            raise ValueError('Invalid report year')
        if not re.fullmatch(r'[\w:.\-/]+', p['id']) or p['id'] in ids:
            raise ValueError('Duplicate or invalid manuscript identity')
        if not isinstance(p['title'], str) or not p['title'].strip(): raise ValueError('Missing title')
        cats = p['categories']
        if not isinstance(cats, list) or not cats or len(cats) != len(set(cats)) or set(cats)-TAXONOMY.keys():
            raise ValueError('Unknown or duplicate manuscript placements')
        ids[p['id']] = p
    if [t['key'] for t in tables] != list(TAXONOMY):
        raise ValueError('Tables must follow the full manuscript taxonomy and order')
    for t in tables:
        if set(t) != {'key', 'domain', 'category', 'headers', 'widths', 'caption', 'notes', 'rows'}:
            raise ValueError('Unexpected comparison-table schema')
        if TAXONOMY[t['key']] != (t['domain'], t['category']): raise ValueError('Category label mismatch')
        headers = t['headers']; widths = t['widths']
        if not 4 <= len(headers) <= 8 or headers[:2] != ['Work', 'Link'] or len(headers) != len(set(headers)):
            raise ValueError('Invalid comparison headers')
        for h in headers: markup(h)
        if len(widths) != len(headers) or any(type(w) not in (int,float) or w <= 0 for w in widths) or abs(sum(widths)-100) > .01:
            raise ValueError('Invalid comparison column widths')
        markup(t['caption'])
        for note in t['notes']: markup(note)
        if not isinstance(t['rows'], list) or not t['rows']: raise ValueError('Empty comparison table')
        seen = set()
        for row in t['rows']:
            if set(row) != {'bibkey','work','paper','code','code_partial','group','cells'}:
                raise ValueError('Unexpected comparison row schema')
            if row['bibkey'] not in ids: raise ValueError('Unknown comparison identity')
            markup(row['work'])
            if not row['work']: raise ValueError('Missing work label')
            if row['group'] is not None: markup(row['group'])
            if len(row['cells']) != len(headers)-2: raise ValueError('Incorrect comparison cell count')
            for cell in row['cells']: markup(cell)
            url(row['paper']); url(row['code'], optional=True)
            if type(row['code_partial']) is not bool or row['code_partial'] and not row['code']:
                raise ValueError('Invalid partial code release')
            # A work can appear in multiple annotation output groups.
            position = (row['bibkey'], row['group'])
            if position in seen: raise ValueError('Duplicate table group placement')
            seen.add(position); placements.add((row['bibkey'], t['key'])); counts[t['key']] += 1
    allowed = {(p['id'], c) for p in papers for c in p['categories']}
    if placements - allowed or any('paper' not in ids[key] for key, _ in allowed - placements):
        raise ValueError('Paper/table membership mismatch')
    return counts


BEGIN = '<!-- BEGIN AUTO-GENERATED PAPER LIST -->'
END = '<!-- END AUTO-GENERATED PAPER LIST -->'


def figure_src(name):
    path = f'assets/figures/{name}.webp'
    version = sha256((ROOT / path).read_bytes()).hexdigest()[:12]
    return ('https://raw.githubusercontent.com/chonghanqin/'
            f'Awesome-Agentic-Robots/main/{path}?v={version}')


def link(label, url):
    target = escape(quote(url, safe=':/?#=&%+@~.-_'), quote=True)
    return f'<a href="{target}">{label}</a>'


def icon_link(label, name, url):
    icon = (f'<picture><source media="(prefers-color-scheme: dark)" '
            f'srcset="assets/icons/{name}-dark.svg">'
            f'<img src="assets/icons/{name}.svg" width="18" height="18" '
            f'alt="{label}" title="{label}"></picture>')
    return link(icon, url)


def publication_sort_key(record):
    first = record['first_public']
    parts = [int(part) for part in (first or str(record['venue_year'])).split('-')]
    return tuple(parts + [0] * (3 - len(parts)))


def publication_label(record):
    first = record['first_public']
    released = first[2:7].replace('-', '/') if first else ''
    venue = record['venue']
    if venue != 'arXiv' and record['venue_year'] is not None:
        venue += '’' + str(record['venue_year'])[-2:]
    return ' · '.join(part for part in (released, venue) if part)


def listing_rows(table, additions=(), publications=None):
    # Annotation output groups can repeat a work; list each work once per category.
    grouped = {}
    for row in table['rows']:
        grouped.setdefault(row['bibkey'], []).append(row)
    for p in additions:
        if table['key'] in p['categories'] and p['id'] not in grouped:
            grouped[p['id']] = [dict(bibkey=p['id'], paper=p['paper'], code=p['code'],
                                     code_partial=p.get('code_partial', False))]
    rows = list(grouped.values())
    if publications is not None:
        rows.sort(key=lambda group: publication_sort_key(publications[group[0]['bibkey']]), reverse=True)
    return rows


def table_lines(table, papers, additions, publications):
    lines = ['<table width="100%">', '<thead><tr>',
             '<th width="19%" align="left">Publication</th>',
             '<th width="75%" align="left">Paper Title</th>',
             '<th width="6%" align="center" nowrap>Code</th>',
             '</tr></thead>', '<tbody>']
    groups = listing_rows(table, additions, publications)
    for rows in groups:
        row = rows[0]
        # Prefer a recorded code link if another annotation group supplies it.
        codes = {r['code'] for r in rows if r['code']}
        if len(codes) > 1: raise ValueError('Conflicting code links: '+row['bibkey'])
        code = next(iter(codes), None)
        title = link(escape(papers[row['bibkey']]['title']), row['paper'])
        links = icon_link('GitHub repository', 'github', code) if code else '—'
        publication = escape(publication_label(publications[row['bibkey']]))
        lines.append('<tr><td>'+publication+'</td><td>'+title+'</td><td align="center" nowrap>'+links+'</td></tr>')
    lines += ['</tbody>', '</table>']
    return lines


def render(catalog):
    papers, tables = catalog['papers'], catalog['tables']
    lookup = {p['id']: p for p in papers}
    publications = {p['id']: p['publication'] for p in papers}
    additions = [p for p in papers if 'paper' in p]
    lines = []
    for domain in DOMAINS:
        navigation = ' · '.join(link(escape(category), '#'+category.lower().replace(' ', '-'))
                                for category in DOMAINS[domain])
        lines += [f'### {domain}', '', f'<p>{navigation}</p>', '',
                  '<details open>', f'<summary>{domain} overview figure</summary>', '',
                  f'<p><a href="assets/figures/{domain.lower()}.png">'
                  f'<img src="{figure_src(domain.lower())}" '
                  f'alt="{domain} in agentic robotics" width="100%"></a></p>', '',
                  '</details>', '']
        for table in tables:
            if table['domain'] == domain:
                anchor = table['category'].lower().replace(' ', '-')
                lines += [f'<a id="{anchor}"></a>', '',
                          f'#### {domain} · {table["category"]}', '', *table_lines(table,lookup,additions,publications), '']
        lines += ['<p align="right"><a href="#taxonomy">↑ Back to contents</a></p>', '', '---', '']
    return '\n'.join(lines)


def updated_readme(readme, catalog):
    if readme.count(BEGIN) != 1 or readme.count(END) != 1 or readme.index(BEGIN) >= readme.index(END):
        raise ValueError('README must contain one ordered generation marker pair')
    before, rest = readme.split(BEGIN,1); _,after = rest.split(END,1)
    for name in ('mountain', 'relation', 'taxonomy'):
        before = re.sub(rf'(?:https://raw\.githubusercontent\.com/chonghanqin/Awesome-Agentic-Robots/main/)?assets/figures/{name}(?:-[a-f0-9]+)?\.webp(?:\?v=[a-f0-9]+)?', figure_src(name), before)
    return before+BEGIN+'\n\n'+render(catalog)+'\n'+END+after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true',
                        help='check README freshness without writing the file')
    args = parser.parse_args()
    try:
        catalog = load_catalog()
        path = ROOT / 'README.md'
        current = path.read_text(encoding='utf-8')
        updated = updated_readme(current, catalog)
        if current != updated:
            if args.check:
                raise ValueError('README is stale. Run scripts/generate_readme.py to update it.')
            path.write_text(updated, encoding='utf-8')
            print('Updated README.md')
        papers = catalog['papers']
        listed = sum(len(paper['categories']) for paper in papers)
        print(f"PASS: {len(papers)} works, {len(catalog['tables'])} categories, {listed} listed entries")
    except (ValueError, OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
