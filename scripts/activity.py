"""Render GitHub calendar days in UTC. No third-party dependencies."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

QUERY = """
query($login:String!, $start:DateTime!, $jan:DateTime!, $end:DateTime!) {
  user(login:$login) {
    recent: contributionsCollection(from:$start, to:$end) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    annual: contributionsCollection(from:$jan, to:$end) {
      contributionCalendar { totalContributions }
    }
  }
}"""


def fetch(today):
    start = today - timedelta(days=29)
    variables = dict(login=os.environ['GITHUB_REPOSITORY_OWNER'],
                     start=f'{start}T00:00:00Z', jan=f'{today.year}-01-01T00:00:00Z',
                     end=f'{today}T23:59:59Z')
    request = Request('https://api.github.com/graphql',
                      data=json.dumps(dict(query=QUERY, variables=variables)).encode(),
                      headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
                               'Content-Type': 'application/json'})
    with urlopen(request, timeout=40) as response:
        result = json.load(response)
    if result.get('errors'):
        raise RuntimeError([e['message'] for e in result['errors']])
    user = result['data']['user']
    counts = {day['date']: day['contributionCount']
              for week in user['recent']['contributionCalendar']['weeks']
              for day in week['contributionDays']}
    days = [start + timedelta(days=i) for i in range(30)]
    return days, [counts[str(d)] for d in days], user['annual']['contributionCalendar']['totalContributions']


def render(days, values, annual):
    top = max(values)
    peak = max(i for i, n in enumerate(values) if n == top)
    best = days[peak].strftime('%d %b').upper() + f' / {top}' if top else '—'
    step = max(1, (top + 2) // 3)
    grid = ''
    for i in range(4):
        y = 292 - 42*i
        grid += f'<path d="M62 {y}H1019" stroke="#303740"/><text x="49" y="{y+5}" text-anchor="end">{i*step}</text>'
    points = []
    dots = ''
    for i, (day, n) in enumerate(zip(days, values)):
        x, y = 62 + 33*i, 292 - 42*n/step
        points.append(f'{x},{y:.2f}')
        color = '#F2C200' if top and i == peak else '#00C8FF'
        dots += f'<circle cx="{x}" cy="{y:.2f}" r="{6 if color=="#F2C200" else 3}" fill="{color}"><title>{day}: {n}</title></circle>'
        if i in (0, 5, 10, 15, 20, 25, 29):
            grid += f'<text x="{x}" y="325" text-anchor="middle">{day:%d %b}</text>'
    line = ' '.join(points)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="350" viewBox="0 0 1060 350" role="img" aria-labelledby="title">
<title id="title">{days[0]} – {days[-1]} UTC · {sum(values)} contributions · Peak day {best} · Year to date {annual}</title>
<defs><linearGradient id="area" x2="0" y2="1"><stop stop-color="#00C8FF" stop-opacity=".32"/><stop offset="1" stop-color="#00C8FF" stop-opacity=".02"/></linearGradient>
<style>text{{font:16px 'Liberation Mono',Consolas,monospace;fill:#C4CAD1}}.value{{font-size:29px;font-weight:bold;fill:#EAECEF}}@media(prefers-reduced-motion:no-preference){{#line{{animation:draw 2s ease-out}}}}@keyframes draw{{from{{stroke-dashoffset:6000}}to{{stroke-dashoffset:0}}}}</style></defs>
<rect x="1" y="1" width="1058" height="348" fill="#141619" stroke="#303740" stroke-width="2"/>
<path d="M1 2H205" stroke="#F2C200" stroke-width="4"/>
<text x="32" y="37" style="fill:#F2C200;font-weight:bold;letter-spacing:2px">ACTIVITY // 30 DAYS</text>
<text x="1025" y="37" text-anchor="end">{days[0]:%d %b %Y} — {days[-1]:%d %b %Y} UTC</text>
<path stroke="#343A43" d="M32 55H1028M332 73V133M728 73V133"/>
<text x="40" y="89">CONTRIBUTIONS</text><text class="value" x="40" y="127" style="fill:#00C8FF">{sum(values):,}</text>
<text x="369" y="89">PEAK DAY / COUNT</text><text class="value" x="369" y="127" style="fill:#F2C200">{best}</text>
<text x="764" y="89">{days[-1].year} YEAR TO DATE</text><text class="value" x="764" y="127">{annual:,}</text>
{grid}
<polygon points="62,292 {line} 1019,292" fill="url(#area)"/>
<polyline id="line" points="{line}" fill="none" stroke="#00C8FF" stroke-width="3" stroke-linejoin="round" stroke-dasharray="6000"/>
{dots}</svg>
"""


if __name__ == '__main__':
    Path('assets/activity.svg').write_text(render(*fetch(datetime.now(timezone.utc).date())), encoding='utf-8')
