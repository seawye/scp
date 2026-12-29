python3 - <<'P'
from pathlib import Path
import json,statistics as s,re
root=Path('/tmp/perf-evidence')
summary={'runtime':{},'chunks':{},'instructions':{}}
for side in ['base','head']:
    runs=[json.loads((root/f'server-{i}-{side}'/'results.json').read_text())['rounds'][0] for i in [1,2,3]]
    values={}
    def series(name, xs):
        values[name]={'median':s.median(xs),'min':min(xs),'max':max(xs),'rounds':xs}
    for mode in ['fresh','restart']:
        series(mode+'_startup_seconds',[r[mode]['startup_seconds'] for r in runs])
        for key in ['cpu_percent_one_core','rss_median_mib','rss_peak_mib','threads_max']:
            series(mode+'_idle_'+key,[r[mode]['idle'][key] for r in runs])
    for key in ['cpu_percent_one_core','rss_median_mib','rss_peak_mib','threads_max']:
        series('players_'+key,[r['fresh']['players'][key] for r in runs])
    values['players_online_each_round']=[r['fresh']['online_last'] for r in runs]
    values['bot_failed_each_round']=[r['fresh']['bot_failed'] for r in runs]
    values['bot_disconnected_each_round']=[r['fresh']['bot_disconnected'] for r in runs]
    values['bot_chunks_each_round']=[r['fresh']['bot_chunks'] for r in runs]
    summary['runtime'][side]=values
    rows=[json.loads(l) for i in [1,2,3] for l in (root/f'chunks-{i}-{side}.jsonl').read_text().splitlines()]
    chunks={}
    for phase in ['generate','load']:
        chunks[phase]={key:{'median':s.median(xs),'rounds':xs} for key in ['wall_ms','full_per_s','process_cpu_ms','rss_mib','peak_rss_mib'] for xs in [[r[key] for r in rows if r['phase']==phase]]}
    chunks['hashes']=[r['hash'] for r in rows if r['phase']=='hash']
    summary['chunks'][side]=chunks
    totals={n:int(re.search(r'^summary: (\d+)',(root/f'palette-{side}-{n}.callgrind').read_text(),re.M)[1]) for n in [200,400]}
    summary['instructions'][side]={'total_200':totals[200],'total_400':totals[400],'difference_per_iteration':(totals[400]-totals[200])/200}
assert len(set(summary['chunks']['base']['hashes']+summary['chunks']['head']['hashes']))==1
(root/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
P
printf '\n---RUNTIME TPS/ERRORS---\n'; rg 'TPS|MSPT|tick|Tick|ERROR|Unknown|Exception|panic' /tmp/perf-evidence/server-1-{base,head}/*-server.log | tail -28
printf '\n---EVIDENCE SIZE---\n'; du -sh /tmp/perf-evidence; find /tmp/perf-evidence -maxdepth 3 -type d
