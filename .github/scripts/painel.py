#!/usr/bin/env python3
"""Gera dist/painel.svg: painel de carro com as contribuições do GitHub.
Roda na Action diária; usa GITHUB_TOKEN para consultar a API GraphQL."""
import json, math, os, sys, urllib.request, datetime as dt

USER = os.environ.get("GH_USER", "ViniciusBorsatti")

def fetch():
    q = """query($u:String!){ user(login:$u){ contributionsCollection{
      totalPullRequestContributions
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } } } }"""
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"u": USER}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req))["data"]["user"]["contributionsCollection"]
    days = [x for w in d["contributionCalendar"]["weeks"] for x in w["contributionDays"]]
    days.sort(key=lambda x: x["date"])
    return days, d["contributionCalendar"]["totalContributions"], d["totalPullRequestContributions"]

def stats(days, total, prs):
    counts = [x["contributionCount"] for x in days]
    week, month = sum(counts[-7:]), sum(counts[-30:])
    # sequência: dias seguidos com contribuição (hoje ainda vazio não quebra)
    i = len(counts) - 1
    if counts[i] == 0: i -= 1
    seq = 0
    while i >= 0 and counts[i] > 0: seq += 1; i -= 1
    gear = "N"
    for lim, g in ((1, "1"), (5, "2"), (10, "3"), (20, "4"), (35, "5"), (60, "6")):
        if week >= lim: gear = g
    return dict(week=week, month=month, seq=seq, total=total, prs=prs, gear=gear)

def scale(v, floor):
    for m, major in ((40, 5), (80, 10), (120, 20), (200, 25), (300, 50), (400, 50), (600, 100), (1000, 100), (2000, 250)):
        if m >= max(v * 1.2, floor): return m, major
    return 5000, 500

import math
def pt(cx,cy,r,deg): a=math.radians(deg); return cx+r*math.cos(a), cy+r*math.sin(a)
def arc(cx,cy,r,a0,a1):
    x0,y0=pt(cx,cy,r,a0); x1,y1=pt(cx,cy,r,a1); large=1 if a1-a0>180 else 0
    return f'M{x0:.2f} {y0:.2f} A{r} {r} 0 {large} 1 {x1:.2f} {y1:.2f}'
def gauge(cx,cy,maxv,step,minor,val,title,unit,red_from,idle=False,delay=0):
    val=min(val,maxv)
    R=92; out=[]
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{R+14}" fill="url(#face)" stroke="#30363d" stroke-width="1.5"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{R+9}" fill="none" stroke="#21262d" stroke-width="1"/>')
    th=lambda v:135+270*v/maxv
    out.append(f'<path d="{arc(cx,cy,R-4,th(red_from),405)}" stroke="#e5383b" stroke-width="7" fill="none" opacity=".9"/>')
    # arco de progresso com brilho
    L=2*math.pi*(R-16)*270/360; f=val/maxv
    out.append(f'<path d="{arc(cx,cy,R-16,135,404.9)}" stroke="#e5383b" stroke-width="3" fill="none" stroke-linecap="round" filter="url(#glow)" stroke-dasharray="{L:.1f} {L:.1f}" stroke-dashoffset="{L:.1f}" opacity=".85">'
               f'<animate attributeName="stroke-dashoffset" values="{L:.1f};{L*(1-f)-L*0.04:.1f};{L*(1-f):.1f}" keyTimes="0;.7;1" dur="2.2s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines=".25 .1 .25 1;.4 0 .6 1"/></path>')
    v=0
    while v<=maxv+1e-9:
        big=abs(v/step-round(v/step))<1e-6
        a=th(v); r0=R-(12 if big else 7)
        x0,y0=pt(cx,cy,r0,a); x1,y1=pt(cx,cy,R,a)
        hot=v>=red_from
        out.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{"#ff6b6e" if hot else "#c9d1d9"}" stroke-width="{2.2 if big else 1}" opacity="{1 if big else .6}"/>')
        if big:
            tx,ty=pt(cx,cy,R-26,a)
            out.append(f'<text x="{tx:.1f}" y="{ty+4:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="{"#ff6b6e" if hot else "#e6edf3"}">{int(v)}</text>')
        v+=minor
    out.append(f'<text x="{cx}" y="{cy+30}" text-anchor="middle" font-size="10" letter-spacing="1.5" fill="#8b949e">{title}</text>')
    out.append(f'<text x="{cx}" y="{cy+62}" text-anchor="middle" font-size="28" font-weight="700" fill="#f0f6fc" font-family="Consolas,Menlo,monospace">{val}</text>')
    # ponteiro
    va=th(val); a0=135
    idle_anim=(f'<animateTransform attributeName="transform" type="rotate" additive="sum" values="0;1.2;-.6;.9;0" dur=".5s" begin="{2.2+delay}s" repeatCount="indefinite"/>' if idle else '')
    out.append(f'''<g transform="translate({cx} {cy})"><g>
      <animateTransform attributeName="transform" type="rotate" values="{a0};{a0+270};{va+6};{va-2};{va}" keyTimes="0;.32;.68;.86;1" dur="2.2s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines=".4 0 .2 1;.4 0 .3 1;.4 0 .6 1;.4 0 .6 1"/>
      <set attributeName="transform" to="rotate({a0})" begin="0s"/>
      <g>{idle_anim}
      <path d="M-14 -2.2 L{R-10} -.8 L{R-10} .8 L-14 2.2 Z" fill="#ff3b3e" filter="url(#glow2)"/>
      <path d="M-14 -2.2 L{R-10} -.8 L{R-10} .8 L-14 2.2 Z" fill="#ff5a5d"/>
      </g></g>
      <circle r="11" fill="#161b22" stroke="#30363d" stroke-width="2"/><circle r="4" fill="#e5383b"/></g>''')
    return '\n'.join(out)

def spaced(n, width=0):
    s = f"{n:0{width}d}" if width else str(n)
    out = ""
    for k, ch in enumerate(reversed(s)):
        if k and k % 3 == 0: out = " " + out
        out = ch + out
    return out

def render(s):
    wm, wj = scale(s["week"], 40); mm, mj = scale(s["month"], 120)
    wr = wm - 2 * wj if wm >= 80 else wm - wj
    mr = mm - 2 * mj if mm >= 120 else mm - mj
    leds=''
    for k in range(10):
        x=440-10*13+k*26+13; colr='#f0f6fc' if k<4 else ('#ff8a8d' if k<7 else '#ff2a2e')
        t0=0.15+k*0.07
        leds+=(f'<circle cx="{x}" cy="30" r="5.5" fill="#21262d"/><circle cx="{x}" cy="30" r="5.5" fill="{colr}" opacity="0" filter="url(#glow2)">'
               f'<animate attributeName="opacity" values="0;1;1;0;{1 if k<7 else 0}" keyTimes="0;.15;.45;.6;1" dur="1.6s" begin="{t0:.2f}s" fill="freeze"/></circle>')
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 250" width="880" height="250" font-family="Segoe UI,Helvetica,Arial,sans-serif">
    <defs>
      <radialGradient id="face" cx=".5" cy=".4" r=".7"><stop offset="0" stop-color="#1c2128"/><stop offset="1" stop-color="#0b0e13"/></radialGradient>
      <linearGradient id="panel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#161b22"/><stop offset="1" stop-color="#0d1117"/></linearGradient>
      <linearGradient id="lcd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1a0607"/><stop offset="1" stop-color="#0d0304"/></linearGradient>
      <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      <filter id="glow2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2"/></filter>
    </defs>
    <rect x="1" y="1" width="878" height="248" rx="18" fill="url(#panel)" stroke="#30363d"/>
    {leds}
    {gauge(185,132,wm,wj,wj/2,s["week"],"CONTRIB. / SEMANA","",wr,idle=True)}
    {gauge(695,132,mm,mj,mj/2,s["month"],"CONTRIB. / 30 DIAS","",mr,delay=.25)}
    <g>
     <rect x="335" y="62" width="210" height="150" rx="10" fill="url(#lcd)" stroke="#4a0f12"/>
     <text x="352" y="86" font-size="10" letter-spacing="1.5" fill="#b31b23">MARCHA</text>
     <text x="440" y="150" text-anchor="middle" font-size="72" font-weight="800" fill="#ff4d4f" font-family="Consolas,Menlo,monospace" filter="url(#glow)" opacity="0">{s["gear"]}<animate attributeName="opacity" values="0;1" begin="1.4s" dur=".3s" fill="freeze"/></text>
     <text x="528" y="86" text-anchor="end" font-size="10" letter-spacing="1" fill="#b31b23">SEQ <tspan fill="#ff6b6e" font-weight="700">{s["seq"]} {"DIA" if s["seq"]==1 else "DIAS"}</tspan></text>
     <line x1="350" y1="168" x2="530" y2="168" stroke="#4a0f12"/>
     <text x="352" y="188" font-size="10" letter-spacing="1.5" fill="#b31b23">ODÔMETRO</text>
     <text x="528" y="189" text-anchor="end" font-size="15" font-weight="700" fill="#ff6b6e" font-family="Consolas,Menlo,monospace">{spaced(s["total"],6)}</text>
     <text x="352" y="204" font-size="10" letter-spacing="1.5" fill="#b31b23">PRs</text>
     <text x="528" y="205" text-anchor="end" font-size="11" font-weight="700" fill="#ff6b6e" font-family="Consolas,Menlo,monospace">{spaced(s["prs"])}</text>
    </g>
    <text x="440" y="238" text-anchor="middle" font-size="10" letter-spacing="2" fill="#484f58">VINICIUSBORSATTI · GITHUB</text>
    </svg>'''
    return svg

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        s = dict(week=48, month=176, seq=3, total=2900, prs=1400, gear="5")
    else:
        s = stats(*fetch())
    os.makedirs("dist", exist_ok=True)
    open("dist/painel.svg", "w", encoding="utf-8").write(render(s))
    print(s)
