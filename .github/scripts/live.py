"""Builds assets/live.svg from the GitHub API. Run daily by .github/workflows/live.yml.
No third-party packages: standard library only."""
import json, os, sys, urllib.request
from datetime import datetime, timezone
from html import escape

USER = os.environ.get("GH_USER", "kirubha-07")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
BG, SURF, BORDER, TEXT, MUTED, DIM = "#0d1117", "#161b22", "#30363d", "#e6edf3", "#8b949e", "#484f58"
AMB = ["#f5a524", "#c98a1e", "#9c6c18", "#6f4d12", "#4a340c"]
FF = "JB,'JetBrains Mono',ui-monospace,SFMono-Regular,Consolas,monospace"
SKIP = {USER, "my_first_repository", "test-full-stack"}


def api(path):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={"Accept": "application/vnd.github+json", "User-Agent": USER})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok: req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def gql(query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={"User-Agent": USER, "Content-Type": "application/json"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok: req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"): raise RuntimeError(out["errors"])
    return out["data"]


Q = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){createdAt
contributionsCollection(from:$from,to:$to){totalCommitContributions restrictedContributionsCount totalPullRequestContributions
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def contributions():
    """All-time commits / PRs and streaks, one GraphQL call per calendar year."""
    now = datetime.now(timezone.utc)
    first = gql(Q, {"login": USER, "from": now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0).isoformat(), "to": now.isoformat()})["user"]
    start = int(first["createdAt"][:4])
    commits = prs = 0
    days, this_year = {}, 0
    for yr in range(start, now.year + 1):
        if yr == now.year:
            c = first["contributionsCollection"]
            this_year = c["contributionCalendar"]["totalContributions"]
        else:
            c = gql(Q, {"login": USER, "from": f"{yr}-01-01T00:00:00Z", "to": f"{yr}-12-31T23:59:59Z"})["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"] + c["restrictedContributionsCount"]
        prs += c["totalPullRequestContributions"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    seq = [days[k] for k in sorted(days) if k <= now.strftime("%Y-%m-%d")]
    longest = run = 0
    for v in seq:
        run = run + 1 if v else 0
        longest = max(longest, run)
    cur, tail = 0, seq[:]
    if tail and tail[-1] == 0: tail.pop()          # today not counted until you commit
    while tail and tail.pop() > 0: cur += 1
    return {"commits": commits, "prs": prs, "this_year": this_year, "year": now.year,
            "streak": cur, "longest": longest, "since": start}


def fetch():
    user = api(f"users/{USER}")
    repos = [r for r in api(f"users/{USER}/repos?per_page=100&type=owner") if not r["fork"]]
    langs = {}
    for r in repos:
        if r["name"] in SKIP: continue
        for k, v in api(f"repos/{USER}/{r['name']}/languages").items():
            langs[k] = langs.get(k, 0) + v
    recent = sorted((r for r in repos if r["name"] not in SKIP), key=lambda r: r["pushed_at"], reverse=True)[:6]
    return {
        "repos": user["public_repos"], "followers": user["followers"],
        "stars": sum(r["stargazers_count"] for r in repos),
        "recent": [{"name": r["name"], "lang": r["language"] or "—", "pushed": r["pushed_at"]} for r in recent],
        "langs": langs, "now": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "c": contributions(),
    }


def ago(iso, now):
    d = (datetime.fromisoformat(now.replace("Z", "+00:00")) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    if d < 1: return "today"
    if d < 30: return f"{d}d ago"
    if d < 365: return f"{d // 30}mo ago"
    return f"{d // 365}y ago"


def render(data, font_css=""):
    W = 1200
    c = data.get("c")
    T = 58 if not c else 150                     # top of the git-log block
    H = T + 300
    tiles = []
    if c:
        items = [(f'{c["commits"]:,}', "commits", f"since {c['since']}"),
                 (f'{c["this_year"]:,}', "contributions", f"in {c['year']}"),
                 (f'{c["streak"]}d', "current streak", "days in a row"),
                 (f'{c["longest"]}d', "longest streak", "all time"),
                 (f'{c["prs"]:,}', "pull requests", "all time"),
                 (f'{data["repos"]}', "public repos", "on GitHub")]
        tw = (W - 64 - 5 * 12) / 6
        for i, (v, k, sub) in enumerate(items):
            x = 32 + i * (tw + 12)
            tiles.append(f'<g class="ln" style="animation-delay:{i * 0.08:.2f}s"><rect x="{x:.0f}" y="58" width="{tw:.0f}" height="74" rx="8" fill="{SURF}" stroke="{BORDER}"/>'
                         f'<text x="{x + 16:.0f}" y="92" font-size="26" font-weight="800" fill="{AMB[0] if i == 0 else TEXT}">{v}</text>'
                         f'<text x="{x + 16:.0f}" y="112" font-size="12" fill="{TEXT}">{k}</text>'
                         f'<text x="{x + 16:.0f}" y="125" font-size="10.5" fill="{DIM}">{sub}</text></g>')
    rows = [f'<text x="32" y="{T + 22}" font-size="14" xml:space="preserve"><tspan fill="{AMB[0]}">kirubha@github</tspan><tspan fill="{MUTED}"> ~ $ </tspan><tspan fill="{TEXT}">git log --all --oneline -6</tspan></text>']
    for i, r in enumerate(data["recent"]):
        y = T + 58 + i * 30
        head = f'<tspan fill="{AMB[0]}">●</tspan>' if i == 0 else f'<tspan fill="{DIM}">○</tspan>'
        name = r["name"] if len(r["name"]) <= 30 else r["name"][:29] + "…"
        rows.append(f'<text x="32" y="{y}" font-size="14" class="ln" style="animation-delay:{0.4 + i * 0.1:.2f}s" xml:space="preserve">{head}  '
                    f'<tspan fill="{TEXT}">{escape(name):<31}</tspan><tspan fill="{MUTED}">{escape(r["lang"].lower()):<12}</tspan>'
                    f'<tspan fill="{DIM}">{ago(r["pushed"], data["now"])}</tspan></text>')
    x0, bw = 760, 400
    tot = sum(data["langs"].values()) or 1
    top = sorted(data["langs"].items(), key=lambda kv: -kv[1])[:5]
    other = tot - sum(v for _, v in top)
    segs = top + ([("other", other)] if other > 0 else [])
    bar, x, legend = [], x0, []
    for i, (k, v) in enumerate(segs):
        w = bw * v / tot
        col = AMB[i] if k != "other" else DIM
        bar.append(f'<rect x="{x:.1f}" y="{T + 40}" width="{max(w - 2, 1):.1f}" height="10" fill="{col}" class="grow" style="animation-delay:{0.5 + i * 0.1:.2f}s"/>')
        x += w
        ly = T + 82 + i * 24
        legend.append(f'<rect x="{x0}" y="{ly - 9}" width="10" height="10" fill="{col}"/><text x="{x0 + 20}" y="{ly}" font-size="13" fill="{TEXT}">{escape(k.lower())}</text>'
                      f'<text x="{x0 + bw}" y="{ly}" font-size="13" fill="{MUTED}" text-anchor="end">{100 * v / tot:.1f}%</text>')
    upd = f'<text x="{W - 32}" y="{H - 20}" font-size="12" fill="{DIM}" text-anchor="end">auto-updated daily by GitHub Actions · {data["now"][:10]}</text>'
    note = f'<text x="32" y="{H - 20}" font-size="12" fill="{DIM}">public activity · {data["followers"]} followers</text>'
    css = (f"{font_css}.ln{{animation:in .4s ease-out backwards}}@keyframes in{{from{{opacity:0;transform:translateX(-6px)}}}}"
           ".grow{animation:gr .8s ease-out backwards;transform-box:fill-box;transform-origin:left}@keyframes gr{from{transform:scaleX(0)}}"
           "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FF}"><style>{css}</style>
<defs><clipPath id="w"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs><g clip-path="url(#w)">
<rect width="{W}" height="{H}" fill="{BG}"/><rect width="{W}" height="38" fill="{SURF}"/><line x1="0" y1="38" x2="{W}" y2="38" stroke="{BORDER}"/>
{''.join(f'<circle cx="{22 + i * 20}" cy="19" r="5.5" fill="{DIM}"/>' for i in range(3))}
<text x="{W / 2}" y="24" text-anchor="middle" fill="{MUTED}" font-size="12.5">~/activity — live</text>
{''.join(tiles)}{''.join(rows)}
<line x1="720" y1="{T + 4}" x2="720" y2="{H - 50}" stroke="{BORDER}"/>
<text x="{x0}" y="{T + 22}" font-size="12" fill="{AMB[0]}" letter-spacing="2" font-weight="700">LANGUAGES · BY BYTES</text>
{''.join(bar)}{''.join(legend)}
<line x1="24" y1="{H - 44}" x2="{W - 24}" y2="{H - 44}" stroke="{BORDER}"/>
{note}{upd}</g><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{BORDER}"/></svg>'''


if __name__ == "__main__":
    font = open(os.path.join(HERE, "font.css")).read() if os.path.exists(os.path.join(HERE, "font.css")) else ""
    data = fetch() if "--sample" not in sys.argv else json.load(open(sys.argv[-1]))
    os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
    open(os.path.join(ROOT, "assets", "live.svg"), "w").write(render(data, font))
    print("wrote assets/live.svg", data["now"])
