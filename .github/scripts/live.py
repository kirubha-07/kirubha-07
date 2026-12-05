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
    }


def ago(iso, now):
    d = (datetime.fromisoformat(now.replace("Z", "+00:00")) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    if d < 1: return "today"
    if d < 30: return f"{d}d ago"
    if d < 365: return f"{d // 30}mo ago"
    return f"{d // 365}y ago"


def render(data, font_css=""):
    W, H = 1200, 330
    rows = []
    rows.append(f'<text x="32" y="74" font-size="14" xml:space="preserve"><tspan fill="{AMB[0]}">kirubha@github</tspan><tspan fill="{MUTED}"> ~ $ </tspan><tspan fill="{TEXT}">git log --all --since="last push" --oneline</tspan></text>')
    for i, r in enumerate(data["recent"]):
        y = 112 + i * 30
        head = f'<tspan fill="{AMB[0]}">●</tspan>' if i == 0 else f'<tspan fill="{DIM}">○</tspan>'
        name = r["name"] if len(r["name"]) <= 30 else r["name"][:29] + "…"
        rows.append(f'<text x="32" y="{y}" font-size="14" class="ln" style="animation-delay:{0.2 + i * 0.12:.2f}s" xml:space="preserve">{head}  '
                    f'<tspan fill="{TEXT}">{escape(name):<31}</tspan><tspan fill="{MUTED}">{escape(r["lang"].lower()):<12}</tspan>'
                    f'<tspan fill="{DIM}">{ago(r["pushed"], data["now"])}</tspan></text>')
    # right column: languages
    x0, bw = 760, 400
    tot = sum(data["langs"].values()) or 1
    top = sorted(data["langs"].items(), key=lambda kv: -kv[1])[:5]
    other = tot - sum(v for _, v in top)
    segs = top + ([("other", other)] if other > 0 else [])
    bar, x, legend = [], x0, []
    for i, (k, v) in enumerate(segs):
        w = bw * v / tot
        col = AMB[i] if k != "other" else DIM
        bar.append(f'<rect x="{x:.1f}" y="98" width="{max(w - 2, 1):.1f}" height="10" fill="{col}" class="grow" style="animation-delay:{0.3 + i * 0.1:.2f}s"/>')
        x += w
        ly = 140 + i * 24
        legend.append(f'<rect x="{x0}" y="{ly - 9}" width="10" height="10" fill="{col}"/><text x="{x0 + 20}" y="{ly}" font-size="13" fill="{TEXT}">{escape(k.lower())}</text>'
                      f'<text x="{x0 + bw}" y="{ly}" font-size="13" fill="{MUTED}" text-anchor="end">{100 * v / tot:.1f}%</text>')
    stats = f'<text x="32" y="{H - 22}" font-size="12.5" fill="{DIM}" xml:space="preserve"><tspan fill="{TEXT}">{data["repos"]}</tspan> public repos  ·  <tspan fill="{TEXT}">{data["stars"]}</tspan> stars  ·  <tspan fill="{TEXT}">{data["followers"]}</tspan> followers</text>'
    upd = f'<text x="{W - 32}" y="{H - 22}" font-size="12" fill="{DIM}" text-anchor="end">auto-updated by GitHub Actions · {data["now"][:10]}</text>'
    css = (f"{font_css}.ln{{animation:in .4s ease-out backwards}}@keyframes in{{from{{opacity:0;transform:translateX(-6px)}}}}"
           ".grow{animation:gr .8s ease-out backwards;transform-box:fill-box;transform-origin:left}@keyframes gr{from{transform:scaleX(0)}}"
           "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FF}"><style>{css}</style>
<defs><clipPath id="w"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs><g clip-path="url(#w)">
<rect width="{W}" height="{H}" fill="{BG}"/><rect width="{W}" height="38" fill="{SURF}"/><line x1="0" y1="38" x2="{W}" y2="38" stroke="{BORDER}"/>
{''.join(f'<circle cx="{22 + i * 20}" cy="19" r="5.5" fill="{DIM}"/>' for i in range(3))}
<text x="{W / 2}" y="24" text-anchor="middle" fill="{MUTED}" font-size="12.5">~/activity — live</text>
{''.join(rows)}
<line x1="720" y1="58" x2="720" y2="{H - 50}" stroke="{BORDER}"/>
<text x="{x0}" y="78" font-size="12" fill="{AMB[0]}" letter-spacing="2" font-weight="700">LANGUAGES · BY BYTES</text>
{''.join(bar)}{''.join(legend)}
<line x1="24" y1="{H - 46}" x2="{W - 24}" y2="{H - 46}" stroke="{BORDER}"/>
{stats}{upd}</g><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{BORDER}"/></svg>'''


if __name__ == "__main__":
    font = open(os.path.join(HERE, "font.css")).read() if os.path.exists(os.path.join(HERE, "font.css")) else ""
    data = fetch() if "--sample" not in sys.argv else json.load(open(sys.argv[-1]))
    os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
    open(os.path.join(ROOT, "assets", "live.svg"), "w").write(render(data, font))
    print("wrote assets/live.svg", data["now"])
