"""Busca as atividades no intervals.icu e gera public/data.json."""
import base64, json, os, re, time, urllib.request, urllib.error
from datetime import date, datetime, timedelta

API = 'https://intervals.icu/api/v1'

def get(path):
    auth = base64.b64encode(('API_KEY:' + os.environ['INTERVALS_API_KEY']).encode()).decode()
    req = urllib.request.Request(API + path, headers={'Authorization': 'Basic ' + auth, 'User-Agent': 'site-treinos'})
    for tentativa in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or tentativa == 3:
                raise
            time.sleep(30 * (tentativa + 1))

def esporte(t):
    if re.search('Swim', t): return 'S'
    if re.search('Ride', t): return 'B'
    if re.search('Run', t): return 'R'
    return 'F' if t == 'WeightTraining' else None

DURACOES = [5, 15, 30, 60, 120, 180, 300, 480, 600, 900, 1200, 1800, 2700, 3600]

def melhores(t, w):
    """Melhor potência média para cada duração."""
    seg = []
    for i in range(min(len(t), len(w))):
        passo = t[i + 1] - t[i] if i + 1 < len(t) else 1
        # pausas longas contam como zero
        seg.append(w[i] or 0)
        seg.extend([(w[i] or 0) if passo <= 10 else 0] * (min(passo, 3600) - 1))
    soma = [0]
    for v in seg:
        soma.append(soma[-1] + v)
    return {str(d): round(max(soma[i + d] - soma[i] for i in range(len(soma) - d)) / d)
            for d in DURACOES if len(seg) >= d}

def detalhes(aid, potencia):
    """Segundos em cada bpm e melhores potências, a partir do registro do treino."""
    s = {x['type']: x.get('data') or [] for x in get(f'/activity/{aid}/streams.json?types=heartrate,watts,time')}
    hr, t, z = s.get('heartrate', []), s.get('time', []), {}
    for i in range(len(hr) - 1):
        if hr[i] and i + 1 < len(t):
            k = str(round(hr[i]))
            z[k] = z.get(k, 0) + min(t[i + 1] - t[i], 10)  # ignora pausas longas
    return {'z': z, 'p': melhores(t, s.get('watts', [])) if potencia else {}}

def juntar(lista):
    """Completa o histórico com o strava.json, mantendo batimentos e potência do intervals.icu."""
    try:
        hist = json.load(open('strava.json', encoding='utf-8'))
    except (OSError, ValueError):
        return lista
    quando = lambda x: datetime.fromisoformat(x['d'][:19])
    ini, fim = min(h['d'] for h in hist)[:10], max(h['d'] for h in hist)[:10]
    livres, saida = list(lista), []
    for h in hist:
        perto = [x for x in livres if x['k'] == h['k'] and abs((quando(x) - quando(h)).total_seconds()) <= 600]
        item = dict(h, hr=0, w=0)
        if perto:
            x = min(perto, key=lambda x: abs((quando(x) - quando(h)).total_seconds()))
            livres.remove(x)
            item.update({c: x[c] for c in ('hr', 'w', 'z', 'p') if c in x})
        saida.append(item)
    # no período coberto pelo Strava, ele é a lista oficial (evita treino repetido)
    saida += [x for x in livres if not ini <= x['d'][:10] <= fim]
    return sorted(saida, key=lambda x: x['d'], reverse=True)

def garmin(lista):
    """Preenche batimentos e potência que faltam com o CSV exportado do Garmin Connect (garmin.json)."""
    try:
        linhas = json.load(open('garmin.json'))
    except (OSError, ValueError):
        return lista
    quando = lambda x: datetime.fromisoformat(x['d'][:19])
    for g in linhas:
        perto = [x for x in lista if x['k'] == g['k'] and abs((quando(x) - quando(g)).total_seconds()) <= 600]
        if not perto:
            continue
        x = min(perto, key=lambda x: abs((quando(x) - quando(g)).total_seconds()))
        x['hr'] = x.get('hr') or g['hr']
        x['w'] = x.get('w') or g.get('w', 0)
        # sem o registro segundo a segundo, o treino inteiro conta na FC média
        if not x.get('z'):
            x['z'] = {str(x['hr'] and round(x['hr'])): x['t']}
        if g.get('p20') and not x.get('p'):
            x['p'] = {'1200': g['p20']}
    return lista

def main():
    try:
        cache = json.load(open('cache.json'))
    except (OSError, ValueError):
        cache = {}
    amanha = date.today() + timedelta(days=1)
    brutas = get(f'/athlete/0/activities?oldest=2015-01-01&newest={amanha}')
    lista, ocultas = [], 0
    for a in brutas:
        if not a.get('type'):
            ocultas += 1  # atividades vindas do Strava chegam vazias pela API
            continue
        k = esporte(a['type'])
        km = (a.get('distance') or 0) / 1000
        if not k or (k == 'B' and not km):
            continue
        item = {'id': str(a['id']), 'k': k, 'n': a.get('name') or a['type'], 'd': a['start_date_local'],
                't': a.get('moving_time') or 0, 'km': km, 'up': a.get('total_elevation_gain') or 0,
                'hr': a.get('average_heartrate') or 0,
                'w': (a.get('icu_average_watts') or 0) if a.get('device_watts') else 0}
        potencia = k == 'B' and bool(a.get('device_watts'))
        if item['hr'] or potencia:
            if 'z' not in cache.get(item['id'], {}):
                try:
                    cache[item['id']] = detalhes(item['id'], potencia)
                    time.sleep(0.2)
                except Exception as e:  # tenta de novo na próxima execução
                    print('Registro não lido', item['id'], e)
            item.update(cache.get(item['id'], {}))
        lista.append(item)
    json.dump(cache, open('cache.json', 'w'))
    if not lista:
        raise SystemExit(f'Nenhuma atividade legível ({ocultas} ocultas). Conecte o Garmin direto ao intervals.icu.')
    do_intervals, lista = lista, garmin(juntar(lista))
    os.makedirs('public', exist_ok=True)
    json.dump({'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'activities': lista},
              open('public/data.json', 'w'), ensure_ascii=False)
    print(len(lista), 'no site;', len(do_intervals), 'do intervals.icu;', ocultas, 'ocultas')
    # resumo por mês, para conferir com o Strava
    res = {}
    for x in do_intervals:
        c = res.setdefault(x['d'][:7], {})
        c[x['k']] = c.get(x['k'], 0) + 1
    for x in brutas:
        if not x.get('type'):
            c = res.setdefault((x.get('start_date_local') or '?')[:7], {})
            c['ocultas'] = c.get('ocultas', 0) + 1
    for mes in sorted(res):
        if mes >= '2026':
            print('MES', mes, json.dumps(res[mes], sort_keys=True))

if __name__ == '__main__':
    main()
