"""Render the public contribution calendar using the GitHub CLI and Python 3."""
import calendar
import datetime as dt
import json
from pathlib import Path
import subprocess

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionLevel } }
      }
    }
  }
}"""
LEVELS = ('NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE')
THEMES = {
    'light': ('#eaf0f8','#b8d9fa','#82b6f3','#517fda','#514cb8','#64758d'),
    'dark': ('#1b283d','#26498a','#386bc0','#659ff3','#a6e6ff','#96aac9'),
}

def fetch():
    raw = subprocess.check_output([
        'gh', 'api', 'graphql', '-f', 'query=' + QUERY, '-f', 'login=Abysstsuki'])
    data = json.loads(raw)['data']['user']['contributionsCollection']['contributionCalendar']
    days = {}
    for x, week in enumerate(data['weeks']):
        for day in week['contributionDays']:
            date = dt.date.fromisoformat(day['date'])
            days[x, (date.weekday()+1) % 7] = date, LEVELS.index(day['contributionLevel'])
    if not 360 <= len(days) <= 378:
        raise ValueError('Expected one year of contributions')
    return days

def route(days, width):
    # Cross each active column once, entering from the nearer end.
    path = [(-1,3)]
    for x in range(width):
        y = path[-1][1]
        path.append((x,y))
        targets = [j for j in range(7) if days.get((x,j),(None,0))[1]]
        if not targets and x%6 == 2:
            targets = [2 if (x//6)%2 else 4]
        if targets:
            low, high = min(targets), max(targets)
            ends = (low,high) if y-low <= high-y else (high,low)
            for end in ends:
                while y != end:
                    y += 1 if end > y else -1
                    path.append((x,y))
    path.append((width, path[-1][1]))
    return path

def render(days, mode, animated=True):
    colors = THEMES[mode]
    width = max(x for x,y in days) + 1
    path = route(days,width)
    hit = {pos:i for i,pos in enumerate(path)}
    # Reserve enough off-screen space for the entire tail before looping.
    frames = len(path) + 11
    step = min(0.16, 30/frames)
    duration = frames*step
    start = int(len(path)*.31)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width*16} 143" overflow="hidden">',
           '<title>Abysstsuki · GitHub contributions</title>']
    def pct(i):
        return f'{i/frames*100:.4f}%'
    if animated:
        out.append('<style>@media (prefers-reduced-motion: no-preference){@keyframes swim{')
        for i,(x,y) in enumerate(path):
            out.append(f'{pct(i)}{{transform:translate({x*16+8}px,{y*16+38}px)}}')
        out.append(f'100%{{transform:translate({(width+12)*16+8}px,86px)}}}}')
        out.append(f'.swimmer{{animation:swim {duration:.4f}s linear infinite}}')
        for (x,y),(date,lvl) in days.items():
            if not lvl:
                continue
            i = hit[x,y]
            out.append(f'@keyframes fade{i}{{0%,{pct(i)}{{opacity:1}}{pct(i+1)},{pct(i+6)}{{opacity:0}}{pct(i+10)},100%{{opacity:1}}}}')
            out.append(f'.d{i}{{animation:fade{i} {duration:.4f}s linear {-start*step:.4f}s infinite}}')
        out.append('}</style>')
    label_end = -1
    for (x,y),(date,lvl) in sorted(days.items()):
        if date.day == 1 and x >= label_end and width-x >= 3:
            out.append(f'<text x="{x*16+1}" y="18" fill="{colors[5]}" font-family="Arial,sans-serif" font-size="14">{calendar.month_abbr[date.month]}</text>')
            label_end=x+3
        square = f'<rect x="{x*16+1.5}" y="{y*16+31.5}" width="13" height="13" rx="3.4"'
        out.append(f'{square} fill="{colors[0]}"/>')
        if lvl:
            out.append(f'{square} class="d{hit[x,y]}" fill="{colors[lvl]}"/>')
    if not animated:
        return '\n'.join(out+['</svg>'])+'\n'
    body = ['#314ca8','#4366cc','#5484e1','#61a5ed','#73c8f5','#91defb','#b6ebff']
    if mode=='dark':
        body = ['#ccf7ff','#a5e4ff','#80c6ff','#619aea','#4977cf','#3a60a8','#294a84']
    for j in reversed(range(len(body))):
        size=14-j*.85
        out.append(f'<g class="swimmer" transform="translate(-25 0)" style="animation-delay:{(j-start)*step:.4f}s">')
        out.append(f'<rect x="{-size/2}" y="{-size/2}" width="{size}" height="{size}" rx="4.5" fill="{body[j]}"/>')
        if j==0:
            eyes='#10214d' if mode=='dark' else 'white'
            out.append(f'<g fill="{eyes}"><circle cx="2.7" cy="-2.8" r="1.25"/><circle cx="2.7" cy="2.8" r="1.25"/></g>')
        out.append('</g>')
    out.append('</svg>')
    return '\n'.join(out)+'\n'

if __name__ == '__main__':
    days = fetch()
    for mode in THEMES:
        (ASSETS / f'tide-{mode}.svg').write_text(render(days,mode),encoding='utf-8')
        (ASSETS / f'still-{mode}.svg').write_text(render(days,mode,animated=False),encoding='utf-8')
