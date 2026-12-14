import argparse
import csv
import hashlib
import io
import json
import re
import unicodedata
from collections import Counter, defaultdict
from contextlib import contextmanager
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

import pymupdf
from pypdf import PdfReader

LAYOUT = {2022: (6, 14, 2, 27, 1523, 374), 2023: (7, 19, 3, 36, 5102, 525),
          2024: (7, 17, 3, 41, 3520, 525), 2025: (7, 17, 10, 57, 1590, 420),
          2026: (7, 14, 8, 45, 1121, 420)}
SCHEMES = ('K', 'KC', 'KI', 'PI', 'PM', 'RE', 'RSH', 'VGK')
SECTIONS_2024 = ((8,'K'), (17,'RE'), (23,'RSH'), (29,'PM'), (33,'KC'),
                 (35,'PI'), (37,'KI'), (39,'GFT'), (41,'VGK'))
MASTER_FIELDS = ('project_id','year','institution_code','institution_name','scheme','funding_title',
                 'pimnas_qualified','funding_file','funding_page','funding_row','finalist_file','institution_code_source')
LINK_FIELDS = ('project_id','year','scheme','finalist_page','finalist_row','match_evidence')
COUNT_FIELDS = ('year','institution_code','institution_name','scheme','official_count','dataset_count','finalists','nonfinalists','institution_code_source')
def require(condition, message):
    if not condition:
        raise ValueError(message)

def key(text):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', text).casefold())

def institution_in_scope(name):
    return name.casefold().startswith(('universitas ', 'institut '))

def scheme(value):
    return re.sub('[^A-Z]', '', value.upper()).removeprefix('PKM')

def rows(page, keep_empty=False):
    for table in page.find_tables().tables:
        for raw in table.extract():
            cells = [' '.join(v.split()) for v in raw if v is not None]
            yield cells if keep_empty else [v for v in cells if v]

def institution_code(text):
    match = re.fullmatch(r'[_\s]*(\d{6})', text)
    require(match, f'Invalid institutional code: {text}')
    return match[1]

def fund_recap(pdf, year):
    first, last = LAYOUT[year][:2]
    offset = int(year == 2025)
    counts = Counter()
    names = {}
    for page in range(first, last):
        for r in rows(pdf[page-1], keep_empty=True):
            if len(r) < 13+offset or not r[0].isdigit() or not institution_in_scope(r[3+offset]):
                continue
            code = institution_code(r[2+offset])
            names[code] = r[3+offset]
            values = [int(v or 0) for v in r[4+offset:12+offset]]
            require(sum(values)==int(r[12+offset].replace('.','')), f'Funding recap subtotal {year} {code}')
            for s, v in zip(SCHEMES, values):
                counts[code,s] += v
    return counts, names

def page_stream(text):
    raw = ''.join(unicodedata.normalize('NFKC',c) if 0x1D400 <= ord(c) <= 0x1D7FF else c for c in text)
    compact, positions = [], []
    for i,c in enumerate(raw):
        part = key(c)
        if part:
            compact.append(part)
            positions.extend([i]*len(part))
    return raw, ''.join(compact), positions

def original_title(stream, prefix, name, student_id, year):
    raw, compact, positions = stream
    left = key(prefix)
    right = key(student_id+name if year==2025 else name+student_id)
    start = compact.find(left)
    end = compact.find(right, start+len(left)) if start>=0 else -1
    require(start>=0 and 0 < end-start-len(left) < 1000, f'Funding title boundaries: {prefix}')
    return ' '.join(raw[positions[start+len(left)-1]+1:positions[end]].split())

def funding(data, year):
    first = LAYOUT[year][1]
    result, numbers = [], []
    offset = int(year==2025)
    reader = PdfReader(io.BytesIO(data))
    with pymupdf.open(stream=data, filetype='pdf') as pdf:
        recap, names = fund_recap(pdf,year)
        for p in range(first,len(pdf)+1):
            stream = None
            for r in rows(pdf[p-1]):
                if not r or not r[0].isdigit():
                    continue
                n = int(r[0])
                numbers.append(n)
                inst = r[3+offset]
                if not institution_in_scope(inst):
                    continue
                code_text = r[2+offset]
                if year==2022 and 670<=n<=673:
                    code_text=code_text.removeprefix('I')
                code = institution_code(code_text)
                s = scheme(r[4+offset])
                require(s in SCHEMES, f'Unknown funding scheme: {year}/{n}')
                name, student_id = r[6+offset:8+offset]
                if year==2025:
                    name, student_id = student_id, name
                authority = r[1]
                if year==2022 and 670<=n<=673:
                    authority = 'LLDIKTI-XVI'
                if year==2024 and n==74:
                    name = 'PRISILIA DEVRA KATERINA'
                prefix = str(n)+authority+(r[2] if offset else '')+code+inst+'PKM'+s
                if stream is None:
                    stream = page_stream(reader.pages[p-1].extract_text())
                title = original_title(stream,prefix,name,student_id,year)
                result.append(dict(n=n,p=p,code=code,inst=inst,s=s,title=title,name=name,student_id=student_id))
    require(numbers==list(range(1,LAYOUT[year][4]+1)),f'Funding serial numbers {year}')
    require(Counter((f['code'],f['s']) for f in result)==recap,f'Funding census by campus/scheme {year}')
    require(len({(f['code'],f['s'],key(f['title'])) for f in result})==len(result),f'Duplicate projects {year}')
    return result,recap,names

def finalist_recap(pdf,year):
    counts=Counter()
    for p in range(4,LAYOUT[year][2]):
        for r in rows(pdf[p-1],keep_empty=True):
            if len(r) not in (12,14) or not r[0].isdigit():
                continue
            code=re.search(r'\((\d{6})\)',r[1])[1]
            for s,v in zip(('GFT',)+SCHEMES,r[2:11]):
                counts[code,s]+=int(v or 0)
    return counts

def finalists(data,year):
    _,_,first,last,_,total=LAYOUT[year]
    result=[]
    with pymupdf.open(stream=data,filetype='pdf') as pdf:
        for p in range(first,last+1):
            for r in rows(pdf[p-1]):
                if not r or not r[0].isdigit():
                    continue
                n=int(r[0])
                code=student_id=''
                if year==2022:
                    _,name,s,title,inst=r
                elif year==2023:
                    _,s,name,title,inst,_=r
                elif year==2024:
                    _,name,inst,title=r
                    s=next(s for end,s in SECTIONS_2024 if p<=end)
                else:
                    _,s,inst,name,title=r
                    code=re.search(r'\((\d{6})\)',inst)[1]
                    inst=inst.split(' (')[0]
                    lead=re.fullmatch(r'(.+?)\s*[\[(]([^\[\]()]+)[\])]',name)
                    if lead:
                        name,student_id=lead.groups()
                result.append(dict(n=n,p=p,s=scheme(s),code=code,inst=inst,title=title,name=name,student_id=student_id))
        if year>=2025:
            require(Counter((l['code'],l['s']) for l in result)==finalist_recap(pdf,year),
                    f'Finalist recap by campus/scheme {year}')
    require(len(result)==total, f'Finalist count {year}')
    groups=defaultdict(list)
    for l in result:
        groups[l['s'] if year==2024 else 'all'].append(l['n'])
    for s,seq in groups.items():
        require(seq==list(range(1,len(seq)+1)),f'Finalist serial numbers {year}/{s}')
    return result

def link_projects(funded, roster, year, evidence):
    by_name={key(f['inst']):f['code'] for f in funded}
    all_codes=set(by_name.values())
    pools=defaultdict(list)
    for f in funded:
        pools[f['code'],f['s']].append(f)
    links={}
    for l in roster:
        require(l['s'] in SCHEMES+('GFT',),f'Unexpected finalist scheme {year}/{l["n"]}')
        if l['s']=='GFT' or not institution_in_scope(l['inst']):
            continue
        code=l['code'] or by_name.get(key(l['inst']))
        require(code in all_codes,f'Finalist institution outside funding list: {year}/{l["inst"]}')
        pool=pools[code,l['s']]
        signals={}
        for field,label in [('title','title'),('name','team_leader'),('student_id','student_id')]:
            val=key(l[field])
            hits=[f for f in pool if val and key(f[field])==val]
            if len(hits)==1:
                signals[label]=hits[0]['n']
        ids=set(signals.values())
        if year==2023 and l['n']==315:
            f=next(x for x in pool if x['n']==3119)
            require(code=='001001' and l['s']=='RE' and key(f['title']).startswith(key(l['title']))
                    and key(f['name'])=='anisadewirahayu' and key(l['name'])=='atikahnurunnissa'
                    and b'Atikah' in evidence and b'Anisa Dewi Rahayu' in evidence,'UGM corroboration')
            n=f['n']
            method='unique_title_prefix_and_ugm_team_confirmation'
            require(sum(key(x['title']).startswith(key(l['title'])) for x in pool)==1,'UGM title uniqueness')
        else:
            require(len(ids)==1,f'Unresolved or conflicting finalist: {year}/{l["p"]}/{l["n"]}')
            n=ids.pop()
            f=next(x for x in pool if x['n']==n)
            method='+'.join(signals)
            if set(signals)=={'team_leader'}:
                t1,t2=key(f['title']),key(l['title'])
                require(t1[:30]==t2[:30] and len(t2)>=30,'Insufficient title corroboration')
                method+='+title_prefix'
        require(n not in links,f'Double linkage: {year}/{n}')
        links[n]=(l,method)
    return links

@contextmanager
def open_package(source):
    if source.is_dir():
        yield lambda name: (source / name).read_bytes()
    else:
        with ZipFile(source) as archive:
            yield archive.read

def load_aliases(read):
    contents = read('audit/institution_code_crosswalk.csv').decode('utf-8-sig')
    aliases = {}
    canonical_codes = set()
    for row in csv.DictReader(io.StringIO(contents)):
        old = institution_code(row['old_code'])
        new = institution_code(row['institution_code'])
        require(old != new and old not in aliases and new not in canonical_codes, 'Invalid institution mapping')
        aliases[old] = (new, row['institution_name'])
        canonical_codes.add(new)
    require(not (set(aliases) & canonical_codes), 'Chained institution mappings')
    return aliases

def resolve_code(code, name, aliases):
    if code not in aliases:
        return code
    canonical, expected_name = aliases[code]
    require(name == expected_name, f'Institution name mismatch for {code}: {name}')
    return canonical

def process_year(args):
    path,year,aliases=args
    fund_name=f'documents/funding_{year}.pdf'
    final_name=f'documents/pimnas_finalists_{year}.pdf'
    with open_package(path) as read:
        funded,recap,names=funding(read(fund_name),year)
        roster=finalists(read(final_name),year)
        links=link_projects(funded,roster,year,read('documents/ugm_team_confirmation_2023.html'))
    invalid_groups = {(f['code'],f['s']) for f in funded
                      if not re.search('[A-Za-z]',f['title']) or key(f['title'])==key(f['student_id'])}
    expected_invalid = {('081030','PM')} if year==2024 else set()
    require(invalid_groups==expected_invalid, f'Unexpected invalid-title cohort {year}')
    master,ledger,counts=[],[],[]
    positives=Counter()
    for f in funded:
        if (f['code'],f['s']) in invalid_groups:
            continue
        n=f['n']
        ident=f'PKM-{year}-{n:04d}'
        label=int(n in links)
        campus_code = resolve_code(f['code'], f['inst'], aliases)
        master.append((ident,year,campus_code,f['inst'],'PKM-'+f['s'],f['title'],label,fund_name,f['p'],n,final_name,f['code']))
        if label:
            l,method=links[n]
            ledger.append((ident,year,'PKM-'+l['s'],l['p'],l['n'],method))
            positives[f['code'],f['s']]+=1
    for (code,s),n in sorted(recap.items()):
        if (code,s) in invalid_groups:
            continue
        pos=positives[code,s]
        campus_code = resolve_code(code, names[code], aliases)
        counts.append((year,campus_code,names[code],'PKM-'+s,n,n,pos,n-pos,code))
    print(f'{year}: {len(master)} funded, {len(ledger)} finalists',flush=True)
    return master,ledger,counts

def csv_bytes(header,rows):
    buffer=io.StringIO(newline='')
    writer=csv.writer(buffer,lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode('utf-8-sig')

def save_atomic(path, data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=path.parent,delete=False) as t:
        t.write(data)
        temp=Path(t.name)
    temp.replace(path)

def main():
    data_dir = Path(__file__).resolve().parents[1] / "data"
    parser=argparse.ArgumentParser(description='Rebuild the PKMGraph master from its source documents.')
    parser.add_argument('archive',type=Path,nargs='?',default=data_dir, help='Extracted package directory or package ZIP')
    parser.add_argument('output',type=Path,nargs='?',default=data_dir / 'raw' / 'PKMGraph_Master_2022_2026.csv')
    parser.add_argument('--audit',type=Path)
    parser.add_argument('--workers',type=int,default=2,choices=range(1,6))
    args=parser.parse_args()
    require(args.archive.resolve()!=args.output.resolve(),'Choose a CSV output distinct from the archive')
    with open_package(args.archive) as read:
        manifest = json.loads(read('manifest.json'))
        archived = {
            "documents/ugm_team_confirmation_2023.html": "7d4b687b04538a490fd760904db806adb4997cbf00dd2fb876784a2fe4f578fe",
            "documents/uts_title_clarification_2024.html": "399a03100c9812ab629355f14c467327dd36aa3bdef93e161a4e1f660098eb95",
        }
        for entry in manifest:
            name = entry["file"]
            digest = hashlib.sha256(read(name)).hexdigest()
            require(digest in (entry["sha256"], archived.get(name)), name)
        expected = read('audit/master.sha256').decode().split()[0]
        aliases = load_aliases(read)
    jobs = [(args.archive, year, aliases) for year in LAYOUT]
    if args.workers==1:
        result=list(map(process_year,jobs))
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            result=list(pool.map(process_year,jobs))
    master_rows = [row for master, _, _ in result for row in master]
    printed_names = defaultdict(set)
    resolved_codes = defaultdict(set)
    for row in master_rows:
        record = dict(zip(MASTER_FIELDS, row))
        printed_names[record['institution_code_source']].add(record['institution_name'])
        resolved_codes[key(record['institution_name'])].add(record['institution_code'])
    for old, (new, name) in aliases.items():
        require(printed_names[old] == printed_names[new] == {name}, f'Unverified identity: {old} / {new}')
    require(all(len(codes) == 1 for codes in resolved_codes.values()), 'Institution name still spans graph identifiers')
    contents = csv_bytes(MASTER_FIELDS, master_rows)
    digest=hashlib.sha256(contents).hexdigest()
    require(digest==expected,'Output differs from reference SHA-256')
    save_atomic(args.output,contents)
    if args.audit:
        save_atomic(args.audit/'finalist_matches.csv',csv_bytes(LINK_FIELDS,[r for _,l,_ in result for r in l]))
        save_atomic(args.audit/'cohort_reconciliation.csv',csv_bytes(COUNT_FIELDS,[r for _,_,c in result for r in c]))
    print(f'{args.output}  SHA-256 {digest}')

if __name__=='__main__':
    main()
