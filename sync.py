"""Busca as atividades no intervals.icu e gera public/data.json."""
import base64, json, os, re, time, urllib.request, urllib.error
from datetime import date, timedelta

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

def histograma(aid):
    """Segundos em cada bpm, a partir do registro do treino."""
    s = {x['type']: x.get('data') or [] for x in get(f'/activity/{aid}/streams.json?types=heartrate,time')}
    hr, t, z = s.get('heartrate', []), s.get('time', []), {}
    for i in range(len(hr) - 1):
        if hr[i] and i + 1 < len(t):
            k = str(round(hr[i]))
            z[k] = z.get(k, 0) + min(t[i + 1] - t[i], 10)  # ignora pausas longas
    return z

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
        if item['hr']:
            if item['id'] not in cache:
                try:
                    cache[item['id']] = histograma(item['id'])
                    time.sleep(0.2)
                except Exception as e:  # tenta de novo na próxima execução
                    print('FC não lida', item['id'], e)
            item['z'] = cache.get(item['id'], {})
        lista.append(item)
    json.dump(cache, open('cache.json', 'w'))
    if not lista:
        raise SystemExit(f'Nenhuma atividade legível ({ocultas} ocultas). Conecte o Garmin direto ao intervals.icu.')
    os.makedirs('public', exist_ok=True)
    json.dump({'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'activities': lista},
              open('public/data.json', 'w'), ensure_ascii=False)
    print(len(lista), 'atividades;', ocultas, 'ocultas')

if __name__ == '__main__':
    main()
