"""README panels for github.com/ALMADADALI, matching the hologram hero.

Writes assets/<panel>-dark.svg and assets/<panel>-light.svg:
  about, stats, arsenal, footer, and one card per featured repo (assets/repo-<n>-<theme>.svg).

Data: live from the GitHub GraphQL API when GITHUB_TOKEN is set (the profile.yml workflow does this daily);
otherwise from assets/data.json, the last good snapshot. Text that is not on GitHub lives in CONFIG below.

Usage: python3 scripts/panels.py [repo_root]
"""
import json
import math
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from html import escape

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
ASSETS = os.path.join(ROOT, "assets")
LOGIN = "ALMADADALI"

CONFIG = {
    "about": [
        "Cybersecurity specialist, ethical hacker and security researcher based in Delhi, India.",
        "My work lives on the offensive side of security: web and API penetration testing,",
        "exploit development, reverse engineering and malware forensics.",
        "",
        "I founded Cyber Mind Space to close the gap between security theory and what really",
        "happens on an engagement: courses, live classes, mentorship and hands-on labs.",
    ],
    "pillars": [
        ("OFFENSE", "red", ["Web app & API pentesting", "Exploit dev & 0-day research", "Red teaming & social eng.", "Bug bounty"]),
        ("ANALYSIS", "cyan", ["Reverse engineering", "Malware forensics", "DFIR & incident response", "Network security & threat intel"]),
        ("COMMUNITY", "green", ["SOC, bug bounty & OSINT courses", "Lab walkthroughs (CMS 2.0)", "CTFs & live sessions", "Open-source security tools"]),
    ],
    "learners": "500K+",            # not on any API: edit by hand
    # Shown with a "+" until that platform's live number arrives (then the live number wins).
    "manual_counts": {"instagram": 111000},
    "youtube_handle": "@CyberMindSpace",
    "discord_invite": "",           # permanent invite code, e.g. "abcXYZ" from discord.gg/abcXYZ (or secret DISCORD_INVITE)
    "arsenal": [
        ("OFFENSIVE SECURITY", "red", ["Burp Suite", "Metasploit", "Nmap", "SQLmap", "ffuf", "Hydra", "Nikto", "DirBuster", "Wireshark"]),
        ("REVERSE ENGINEERING & FORENSICS", "violet", ["Ghidra", "IDA Free", "Volatility", "Autopsy", "YARA"]),
        ("LANGUAGES & SCRIPTING", "cyan", ["Python", "Bash", "PowerShell", "C", "C++", "JavaScript", "PHP", "Java", "Ruby", "HTML"]),
        ("PLATFORMS, CLOUD & INFRA", "green", ["Kali Linux", "Parrot OS", "Debian", "Ubuntu", "Windows", "VirtualBox", "VMware",
                                               "Docker", "AWS", "Azure", "Cloudflare", "DigitalOcean", "Firebase", "Nginx",
                                               "Apache", "MySQL", "MariaDB", "MongoDB", "Cisco", "Raspberry Pi"]),
    ],
    "tagline": [("Learn the ", "attack", ".", "red"), ("Build the ", "defence", ".", "green"), ("Put it to ", "work", ".", "cyan")],
}

W = 1200
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Noto Sans',Helvetica,Arial,sans-serif"
EXPO = "cubic-bezier(.16,1,.3,1)"

THEMES = {
    "dark": dict(bg0="#03060f", bg1="#0a1124", panel="#0b1226", tile="#0e1630", ink="#f1f5ff", sub="#9fb0cc",
                 faint="#5b6b85", frame="#1f2a44", hair="#26324f", cyan="#22d3ee", green="#22ff88", red="#ff3b5c",
                 violet="#a855f7", amber="#fbbf24", logoA="#3651e0", logoB="#6b8bff", glow=1,
                 heat=["#111a33", "#0e4f5c", "#0e7490", "#22d3ee", "#a5f3fc"]),
    "light": dict(bg0="#f7f9fc", bg1="#eef2f9", panel="#ffffff", tile="#f6f8fc", ink="#0a1020", sub="#3c4a63",
                  faint="#8a96aa", frame="#d5dce8", hair="#e1e7f0", cyan="#0e7490", green="#047857", red="#d61f45",
                  violet="#7e22ce", amber="#b45309", logoA="#172880", logoB="#2945c2", glow=0,
                  heat=["#ebeff5", "#bde7ee", "#5cc0d2", "#0e7490", "#0a4a5c"]),
}

ICONS = {}  # tool name -> {"p": path, "h": brand hex}, from assets/icons.json (simple-icons, CC0)
LOGO = None  # filled from assets/logo-paths.txt (two path strings), see load_logo()


# ------------------------------------------------------------------ data

QUERY = """
query($login:String!){ user(login:$login){
  login createdAt followers{totalCount}
  pinnedItems(first:6, types:REPOSITORY){ nodes{ ... on Repository{
    name description url stargazerCount forkCount primaryLanguage{name color} } } }
  repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC){
    totalCount nodes{ name stargazerCount
      languages(first:10, orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name color } } } } }
  contributionsCollection{ contributionCalendar{ totalContributions
    weeks{ contributionDays{ date contributionCount } } } }
}}"""


def fetch_live(token):
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                                          "User-Agent": "profile-panels"})
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.load(r)
    if res.get("errors"):
        raise RuntimeError(res["errors"][0]["message"])
    u = res["data"]["user"]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        if repo["name"].lower() == LOGIN.lower():
            continue
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            langs.setdefault(n, [0, e["node"]["color"] or "#8b949e"])
            langs[n][0] += e["size"]
    tot = sum(v[0] for v in langs.values()) or 1
    days = [(d["date"], d["contributionCount"]) for w in u["contributionsCollection"]["contributionCalendar"]["weeks"]
            for d in w["contributionDays"]]
    return {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "followers": u["followers"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "joined": int(u["createdAt"][:4]),
        "contributions": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "days": days,
        "languages": [(n, round(v[0] / tot, 4), v[1]) for n, v in sorted(langs.items(), key=lambda kv: -kv[1][0])][:6],
        "pinned": [{"name": p["name"], "description": p["description"] or "", "stars": p["stargazerCount"],
                    "forks": p["forkCount"], "language": (p["primaryLanguage"] or {}).get("name", ""),
                    "color": (p["primaryLanguage"] or {}).get("color") or "#8b949e"}
                   for p in u["pinnedItems"]["nodes"] if p],
    }


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-panels (github.com/ALMADADALI)", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_social(old):
    """Live follower counts. Each source is optional; a failure keeps yesterday's number."""
    soc = dict(old or {})
    key = os.environ.get("YT_API_KEY")
    if key:
        try:
            r = get_json("https://www.googleapis.com/youtube/v3/channels?part=statistics&forHandle="
                         + urllib.parse.quote(CONFIG["youtube_handle"]) + "&key=" + key)
            st = r["items"][0]["statistics"]
            if not st.get("hiddenSubscriberCount"):
                soc["youtube"] = int(st["subscriberCount"])
                soc.pop("youtube_manual", None)  # live number now, so no "+"
                print("YouTube:", soc["youtube"])
        except Exception as e:
            print("YouTube failed:", e)
    invite = os.environ.get("DISCORD_INVITE") or CONFIG["discord_invite"]
    if invite:
        try:
            code = invite.rstrip("/").split("/")[-1]
            r = get_json(f"https://discord.com/api/v10/invites/{code}?with_counts=true")
            soc["discord"] = int(r["approximate_member_count"])
            print("Discord:", soc["discord"])
        except Exception as e:
            print("Discord failed:", e)
    tok = os.environ.get("IG_TOKEN")
    if tok:
        try:
            uid = os.environ.get("IG_USER_ID")
            url = (f"https://graph.facebook.com/v21.0/{uid}?fields=followers_count&access_token={tok}" if uid
                   else f"https://graph.instagram.com/v21.0/me?fields=followers_count&access_token={tok}")
            soc["instagram"] = int(get_json(url)["followers_count"])
            soc.pop("instagram_manual", None)
            print("Instagram:", soc["instagram"])
        except Exception as e:  # never print the URL: it holds the token
            print("Instagram failed:", type(e).__name__)
    return soc


def social_display(d):
    soc = d.get("social") or {}
    vals, out = {}, {}
    for k in ("youtube", "instagram", "discord"):
        v, manual = soc.get(k), bool(soc.get(f"{k}_manual"))
        if v is None and k in CONFIG["manual_counts"]:
            v, manual = CONFIG["manual_counts"][k], True
        vals[k] = v
        out[k] = "—" if v is None else compact(v) + ("+" if manual else "")
    out["github"] = compact(d.get("followers"))
    out["learners"] = CONFIG["learners"]
    known = [x for x in (vals["youtube"], vals["instagram"], vals["discord"], d.get("followers")) if x]
    out["reach"] = (compact(sum(known)) + "+") if known else "—"
    return out


def streaks(days):
    cur = best = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        best = max(best, run)
    # current streak: count back from today; an empty "today" does not break it
    seq = [c for _, c in days]
    if seq and seq[-1] == 0:
        seq = seq[:-1]
    for c in reversed(seq):
        if not c:
            break
        cur += 1
    return cur, best


def compact(n):
    if n is None:
        return "—"
    if n >= 1_000_000:
        return f"{n / 1e6:.1f}M"
    if n >= 100_000:
        return f"{n // 1000}K"
    if n >= 1000:
        return f"{n / 1000:.1f}K".replace(".0K", "K")
    return str(n)


# ------------------------------------------------------------------ svg helpers

def T(x, y, s, size, fill, family=MONO, weight=400, extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" {extra}>{escape(str(s))}</text>')


def head(w, h, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-labelledby="t d"><title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>')


def style():
    return ("<style>"
            f".up{{opacity:0;transform:translateY(10px);animation:up .9s {EXPO} forwards}}"
            ".in{opacity:0;animation:in .8s ease-out forwards}"
            f".grow{{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow 1.3s {EXPO} forwards}}"
            ".cur{animation:blink 1s steps(1,end) infinite}"
            ".ping{transform-box:fill-box;transform-origin:center;animation:ping 2.2s ease-out infinite}"
            "@keyframes up{to{opacity:1;transform:none}}@keyframes in{to{opacity:1}}"
            "@keyframes grow{to{transform:scaleX(1)}}@keyframes blink{50%{opacity:0}}"
            "@keyframes ping{0%{transform:scale(1);opacity:.9}80%,100%{transform:scale(3);opacity:0}}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}.up,.in{opacity:1!important;transform:none!important}"
            ".grow{transform:none!important}}</style>")


def defs(t, w, h):
    return ("<defs>"
            f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["bg1"]}"/>'
            f'<stop offset="1" stop-color="{t["bg0"]}"/></linearGradient>'
            f'<linearGradient id="accent" x1="0" x2="1"><stop offset="0" stop-color="{t["cyan"]}"/>'
            f'<stop offset=".55" stop-color="{t["violet"]}"/><stop offset="1" stop-color="{t["red"]}"/></linearGradient>'
            f'<pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0V22" fill="none" '
            f'stroke="{t["hair"]}" stroke-width=".6"/></pattern>'
            '<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="10"/></filter>'
            "</defs>")


def window(t, w, h, title, right=""):
    """Outer frame shared by every panel: glass box, traffic lights, path title, accent hairline."""
    o = [f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="url(#bg)"/>',
         f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="url(#grid)" opacity=".5"/>',
         f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="14" fill="none" stroke="{t["frame"]}"/>',
         f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="14" fill="none" stroke="url(#accent)" stroke-opacity=".3"/>',
         f'<line x1="2" y1="44" x2="{w - 2}" y2="44" stroke="{t["frame"]}"/>']
    for k, c in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        o.append(f'<circle cx="{24 + k * 16}" cy="23" r="5" fill="{c}"/>')
    o.append(T(84, 27.5, title, 12, t["green"]))
    if right:
        o.append(T(w - 22, 27.5, right, 11, t["faint"], extra='text-anchor="end" letter-spacing=".6"'))
    return "".join(o)


def logo(t, x, y, scale):
    return (f'<g transform="translate({x},{y}) scale({scale})"><circle cx="13" cy="13" r="12" fill="{t["logoB"]}"/>'
            f'<path d="{LOGO[0]}" fill="{t["logoA"]}"/><path d="{LOGO[1]}" fill="{t["logoB"]}"/></g>')


def wrap(text, n):
    words, lines, line = text.split(), [], ""
    for w_ in words:
        if len(line) + len(w_) + 1 > n and line:
            lines.append(line)
            line = w_
        else:
            line = (line + " " + w_).strip()
    if line:
        lines.append(line)
    return lines


# ------------------------------------------------------------------ panels

def about(t, name):
    h = 470
    o = [head(W, h, "About Almadad Ali", " ".join(CONFIG["about"]) + " Pillars: " +
              "; ".join(f"{p[0].title()}: {', '.join(p[2])}" for p in CONFIG["pillars"])), defs(t, W, h), style(),
         window(t, W, h, "almadad@cybermindspace:~$ cat about.md", "ABOUT.MD · UTF-8")]
    # right brand block
    o.append(f'<circle cx="1030" cy="150" r="110" fill="{t["logoB"]}" opacity="{.18 if t["glow"] else .08}" filter="url(#soft)"/>')
    o.append(f'<g class="in" style="animation-delay:.2s">{logo(t, 930, 98, .78)}</g>')
    o.append(f'<g class="up" style="animation-delay:.35s">' +
             T(1030, 210, "FOUNDER", 11, t["faint"], MONO, 700, 'text-anchor="middle" letter-spacing="4"') +
             T(1030, 236, "CYBER MIND SPACE", 19, t["ink"], SANS, 800, 'text-anchor="middle" letter-spacing="2.5"') +
             T(1030, 258, "cybermindspace.com", 12, t["cyan"], MONO, 400, 'text-anchor="middle"') + "</g>")
    # bio
    y = 86
    o.append(f'<g class="in" style="animation-delay:.1s">' + T(32, y, "# whoami", 13, t["faint"]) + "</g>")
    y += 32
    o.append(f'<g class="up" style="animation-delay:.2s">' +
             T(32, y, "Almadad Ali", 30, t["ink"], SANS, 800, 'letter-spacing="-.5"') + "</g>")
    o.append(f'<rect class="grow" style="animation-delay:.5s" x="32" y="{y + 12}" width="96" height="3" rx="1.5" fill="url(#accent)"/>')
    y += 44
    for k, line in enumerate(CONFIG["about"]):
        if line:
            o.append(f'<g class="up" style="animation-delay:{.35 + k * .07:.2f}s">' + T(32, y, line, 15, t["sub"], SANS) + "</g>")
        y += 24 if line else 12
    # pillars: three equal boxes
    bx, by, bw, bh, gap = 24, 300, 376, 146, 12
    for k, (title, col, items) in enumerate(CONFIG["pillars"]):
        x = bx + k * (bw + gap)
        c = t[col]
        o.append(f'<g class="up" style="animation-delay:{.8 + k * .12:.2f}s">'
                 f'<rect x="{x}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="{t["tile"]}" stroke="{t["hair"]}"/>'
                 f'<rect x="{x}" y="{by + 14}" width="3" height="22" rx="1.5" fill="{c}"/>'
                 + T(x + 18, by + 30, f"0{k + 1} / {title}", 12.5, c, MONO, 700, 'letter-spacing="2"'))
        for j, it in enumerate(items):
            o.append(T(x + 18, by + 60 + j * 23, "▸", 12, c) + T(x + 34, by + 60 + j * 23, it, 13.5, t["ink"], SANS))
        o.append("</g>")
    o.append("</svg>")
    return "".join(o)


def stats(t, d):
    h = 520
    cur, best = streaks(d["days"]) if d.get("days") else (None, None)
    sd = social_display(d)
    tiles = [(sd["youtube"], "YOUTUBE SUBSCRIBERS", "red"), (CONFIG["learners"], "LEARNERS REACHED", "violet")] + [
        (compact(d.get("followers")), "GITHUB FOLLOWERS", "cyan"),
        (compact(d.get("stars")), "TOTAL STARS", "amber"),
        (compact(d.get("contributions")), "CONTRIBUTIONS · 12 MO", "green"),
        (f"{cur}d" if cur is not None else "—", "CURRENT STREAK", "red"),
        (f"{best}d" if best is not None else "—", "LONGEST STREAK", "violet"),
        (str(d.get("repos", "—")), "PUBLIC REPOS", "cyan"),
    ]
    desc = "; ".join(f"{v} {lab.lower()}" for v, lab, _ in tiles)
    o = [head(W, h, "Almadad Ali in numbers", desc), defs(t, W, h), style(),
         window(t, W, h, "almadad@cybermindspace:~$ ./stats --live", f"SYNCED {d.get('updated', '')} · GITHUB API")]
    # 4 x 2 equal tiles
    tw_, th, gap, x0, y0 = 279, 104, 12, 24, 64
    for k, (v, lab, col) in enumerate(tiles):
        x = x0 + (k % 4) * (tw_ + gap)
        y = y0 + (k // 4) * (th + gap)
        c = t[col]
        o.append(f'<g class="up" style="animation-delay:{.1 + k * .07:.2f}s">'
                 f'<rect x="{x}" y="{y}" width="{tw_}" height="{th}" rx="10" fill="{t["tile"]}" stroke="{t["hair"]}"/>'
                 f'<rect x="{x}" y="{y}" width="{tw_}" height="3" rx="1.5" fill="{c}" opacity=".9"/>'
                 f'<circle cx="{x + tw_ - 20}" cy="{y + 22}" r="3.5" fill="{c}"/>'
                 + T(x + 20, y + 58, v, 38, t["ink"], SANS, 900, 'letter-spacing="-1"')
                 + T(x + 20, y + 84, lab, 10.5, t["sub"], MONO, 700, 'letter-spacing="1.6"') + "</g>")
    # contribution heatmap
    hy = y0 + 2 * th + gap + 24
    o.append(T(24, hy + 8, "CONTRIBUTIONS · LAST 12 MONTHS", 11, t["faint"], MONO, 700, 'letter-spacing="2"'))
    cell, cg = 12, 3
    gx, gy = 24, hy + 22
    days = d.get("days") or []
    if days:
        mx = max(c for _, c in days) or 1
        first = date.fromisoformat(days[0][0])
        off = (first.weekday() + 1) % 7  # Sunday-first rows like GitHub
        months_drawn = set()
        for i, (ds, c) in enumerate(days):
            idx = i + off
            col, row = idx // 7, idx % 7
            lvl = 0 if c == 0 else min(4, 1 + int(3 * c / mx + .5) if c < mx else 4)
            x, y = gx + col * (cell + cg), gy + row * (cell + cg)
            o.append(f'<rect class="in" style="animation-delay:{.4 + col * .012:.2f}s" x="{x}" y="{y}" width="{cell}" '
                     f'height="{cell}" rx="2.5" fill="{t["heat"][lvl]}"/>')
            dd = date.fromisoformat(ds)
            if dd.day <= 7 and row == 0 and (dd.year, dd.month) not in months_drawn:
                months_drawn.add((dd.year, dd.month))
                o.append(T(x, gy + 7 * (cell + cg) + 14, dd.strftime("%b").upper(), 9.5, t["faint"], MONO, 600))
    else:
        for col in range(53):
            for row in range(7):
                o.append(f'<rect x="{gx + col * (cell + cg)}" y="{gy + row * (cell + cg)}" width="{cell}" height="{cell}" '
                         f'rx="2.5" fill="{t["heat"][0]}"/>')
        o.append(T(gx + 53 * (cell + cg) / 2, gy + 58, "syncing from GitHub on the first workflow run…", 13, t["faint"],
                   MONO, 400, 'text-anchor="middle"'))
    # languages
    lx, lw = 848, 328
    o.append(T(lx, hy + 8, "TOP LANGUAGES", 11, t["faint"], MONO, 700, 'letter-spacing="2"'))
    langs = d.get("languages") or []
    if langs:
        bx = lx
        o.append(f'<clipPath id="lbar"><rect x="{lx}" y="{gy}" width="{lw}" height="10" rx="5"/></clipPath><g clip-path="url(#lbar)">')
        for k, (n, share, col) in enumerate(langs):
            wv = lw * share / sum(s for _, s, _ in langs)
            o.append(f'<rect class="grow" style="animation-delay:{.5 + k * .1:.2f}s" x="{bx:.1f}" y="{gy}" width="{wv + .5:.1f}" height="10" fill="{col}"/>')
            bx += wv
        o.append("</g>")
        for k, (n, share, col) in enumerate(langs[:6]):
            x = lx + (k % 2) * 168
            y = gy + 38 + (k // 2) * 26
            o.append(f'<g class="in" style="animation-delay:{.7 + k * .08:.2f}s"><circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{col}"/>'
                     + T(x + 16, y, n, 13, t["ink"], SANS, 600)
                     + T(x + 150, y, f"{share * 100:.0f}%", 12, t["sub"], MONO, 400, 'text-anchor="end"') + "</g>")
    else:
        o.append(f'<rect x="{lx}" y="{gy}" width="{lw}" height="10" rx="5" fill="{t["heat"][0]}"/>')
        o.append(T(lx, gy + 40, "syncing…", 13, t["faint"]))
    o.append("</svg>")
    return "".join(o)


def repo_card(t, r, k):
    w, h = 586, 184
    desc = wrap(r["description"] or "No description yet.", 66)[:2]
    o = [head(w, h, f"{r['name']} repository", f"{r['name']}: {r['description']} {r['stars']} stars, {r['forks']} forks."
              + (f" Language: {r['language']}." if r["language"] else "")),
         defs(t, w, h), style()]
    o.append(f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="url(#bg)"/>'
             f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="12" fill="none" stroke="{t["frame"]}"/>'
             f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="12" fill="none" stroke="url(#accent)" stroke-opacity=".25"/>'
             f'<rect x="1" y="22" width="3" height="40" rx="1.5" fill="{[t["cyan"], t["violet"], t["red"], t["green"]][k % 4]}"/>')
    o.append(f'<g class="in">' + T(24, 34, f"~/repos/{k + 1:02d}", 11, t["faint"], MONO, 600, 'letter-spacing="1"')
             + T(w - 24, 34, "PUBLIC", 10, t["green"], MONO, 700, 'text-anchor="end" letter-spacing="2"') + "</g>")
    o.append(f'<g class="up" style="animation-delay:.1s">' + T(24, 70, r["name"], 24, t["ink"], SANS, 800, 'letter-spacing="-.3"') + "</g>")
    for j, line in enumerate(desc):
        o.append(f'<g class="up" style="animation-delay:{.2 + j * .06:.2f}s">' + T(24, 100 + j * 21, line, 14, t["sub"], SANS) + "</g>")
    fy = h - 22
    o.append(f'<line x1="24" y1="{fy - 18}" x2="{w - 24}" y2="{fy - 18}" stroke="{t["hair"]}"/>')
    x = 24
    if r["language"]:
        o.append(f'<circle cx="{x + 5}" cy="{fy - 4}" r="5" fill="{r["color"]}"/>' + T(x + 16, fy, r["language"], 12.5, t["sub"], SANS, 600))
        x += 30 + len(r["language"]) * 8
    o.append(T(x, fy, f"★ {r['stars']}", 12.5, t["amber"], MONO, 700) + T(x + 72, fy, f"⑂ {r['forks']}", 12.5, t["sub"], MONO, 700))
    o.append(T(w - 24, fy, "OPEN →", 11, t["cyan"], MONO, 700, 'text-anchor="end" letter-spacing="2"'))
    o.append("</svg>")
    return "".join(o)


def arsenal(t):
    groups = CONFIG["arsenal"]
    # lay out chips per group to know heights
    inner_w = 564
    layouts = []
    for title, col, tools in groups:
        rows, x, y = [], 0, 0
        for tool in tools:
            cw = len(tool) * 7.6 + (40 if tool in ICONS else 30)
            if x + cw > inner_w - 36:
                x, y = 0, y + 36
            rows.append((tool, x, y, cw))
            x += cw + 8
        layouts.append((title, col, rows, y + 30))
    gh = [max(layouts[0][3], layouts[1][3]) + 68, max(layouts[2][3], layouts[3][3]) + 68]
    h = 64 + gh[0] + 12 + gh[1] + 24
    o = [head(W, h, "Arsenal: tools and technologies", "; ".join(f"{g[0].title()}: {', '.join(g[2])}" for g in groups)),
         defs(t, W, h), style(), window(t, W, h, "almadad@cybermindspace:~$ cat arsenal.yml", f"{sum(len(g[2]) for g in groups)} TOOLS")]
    for k, (title, col, rows, ih) in enumerate(layouts):
        gx = 24 + (k % 2) * (inner_w + 24)
        gy = 64 + (0 if k < 2 else gh[0] + 12)
        bh = gh[k // 2]
        c = t[col]
        o.append(f'<g class="up" style="animation-delay:{.1 + k * .12:.2f}s">'
                 f'<rect x="{gx}" y="{gy}" width="{inner_w}" height="{bh}" rx="10" fill="{t["tile"]}" stroke="{t["hair"]}"/>'
                 f'<rect x="{gx}" y="{gy + 14}" width="3" height="22" rx="1.5" fill="{c}"/>'
                 + T(gx + 18, gy + 30, title, 12, c, MONO, 700, 'letter-spacing="2"')
                 + T(gx + inner_w - 18, gy + 30, f"{len(rows):02d}", 12, t["faint"], MONO, 700, 'text-anchor="end"'))
        for (tool, x, y, cw) in rows:
            px, py = gx + 18 + x, gy + 50 + y
            o.append(f'<rect x="{px:.1f}" y="{py}" width="{cw:.1f}" height="28" rx="14" fill="{t["panel"]}" stroke="{t["hair"]}"/>')
            if tool in ICONS:
                ic = ICONS[tool]
                o.append(f'<path transform="translate({px + 9:.1f},{py + 7}) scale(.5833)" d="{ic["p"]}" fill="{icon_color(t, ic["h"])}"/>'
                         + T(round(px + 30, 1), py + 18.5, tool, 12.5, t["ink"], MONO, 500))
            else:
                o.append(f'<circle cx="{px + 13:.1f}" cy="{py + 14}" r="3" fill="{c}"/>'
                         + T(round(px + 22, 1), py + 18.5, tool, 12.5, t["ink"], MONO, 500))
        o.append("</g>")
    o.append("</svg>")
    return "".join(o)


def footer(t):
    h = 220
    o = [head(W, h, "Learn the attack. Build the defence. Put it to work.",
              "Sign-off from Almadad Ali, Cyber Mind Space. All content is for education and authorised testing only."),
         defs(t, W, h), style(), window(t, W, h, "almadad@cybermindspace:~$ exit", "SESSION CLOSED · HACK ETHICALLY")]
    o.append(f'<circle cx="140" cy="132" r="70" fill="{t["logoB"]}" opacity="{.2 if t["glow"] else .08}" filter="url(#soft)"/>')
    o.append(f'<g class="in" style="animation-delay:.1s">{logo(t, 64, 100, .6)}</g>')
    x = 270
    for k, (pre, key, post, col) in enumerate(CONFIG["tagline"]):
        o.append(f'<g class="up" style="animation-delay:{.2 + k * .15:.2f}s"><text x="{x}" y="{100 + k * 34}" font-family="{SANS}" '
                 f'font-size="26" font-weight="800" fill="{t["ink"]}">{escape(pre)}<tspan fill="{t[col]}">{escape(key)}</tspan>{escape(post)}</text></g>')
    o.append(f'<line x1="690" y1="74" x2="690" y2="176" stroke="{t["hair"]}"/>')
    o.append(f'<g class="in" style="animation-delay:.7s">'
             + T(720, 96, "CYBER MIND SPACE", 14, t["ink"], SANS, 800, 'letter-spacing="3"')
             + T(720, 122, "cybermindspace.com", 13, t["cyan"])
             + T(720, 146, "youtube.com/@CyberMindSpace", 13, t["sub"])
             + T(720, 170, "For education & authorised testing only.", 12, t["faint"]) + "</g>")
    o.append("</svg>")
    return "".join(o)


# ------------------------------------------------------------------ keep README + banner in step

def sync_readme_and_banner(data):
    import re
    pinned = data["pinned"][:6]
    rp = os.path.join(ROOT, "README.md")
    if os.path.exists(rp):  # repo cards link to whatever is pinned on the profile
        with open(rp, encoding="utf-8") as fh:
            readme = fh.read()
        cards = "\n".join(
            f'<a href="https://github.com/{LOGIN}/{r["name"]}"><picture><source media="(prefers-color-scheme: dark)" '
            f'srcset="./assets/repo-{k + 1}-dark.svg"><img src="./assets/repo-{k + 1}-light.svg" width="49%" '
            f'alt="{escape(r["name"])} — {escape(r["description"] or "repository")}"></picture></a>'
            for k, r in enumerate(pinned))
        new = re.sub(r"(<!-- REPOS:START[^>]*-->\n).*?(\n<!-- REPOS:END -->)", lambda m: m.group(1) + cards + m.group(2),
                     readme, flags=re.S)
        if new != readme:
            with open(rp, "w", encoding="utf-8") as fh:
                fh.write(new)
    for k in range(len(pinned) + 1, 7):  # drop cards for pin slots that are now empty
        for th in THEMES:
            f = os.path.join(ASSETS, f"repo-{k}-{th}.svg")
            if os.path.exists(f):
                os.remove(f)
    vals = social_display(data)  # live tiles inside the hero banner
    for th in THEMES:
        f = os.path.join(ROOT, f"{th}.svg")
        if os.path.exists(f):
            with open(f, encoding="utf-8") as fh:
                svg = fh.read()
            svg2 = svg
            for k, v in vals.items():
                svg2 = re.sub(rf'(<text[^>]*id="s-{k}"[^>]*>)[^<]*(</text>)', lambda m, v=v: m.group(1) + escape(v) + m.group(2), svg2)
            if svg2 != svg:
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(svg2)


# ------------------------------------------------------------------ main

def lum(hexc):
    r, g, b = (int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def icon_color(t, hexc):
    """Brand colour, unless it would vanish on this theme's chip background."""
    l = lum(hexc)
    if t is THEMES["dark"] and l < .06:
        return t["ink"]
    if t is THEMES["light"] and l > .6:
        return t["ink"]
    return hexc


def load_logo():
    global LOGO, ICONS
    ip = os.path.join(ASSETS, "icons.json")
    if os.path.exists(ip):
        with open(ip, encoding="utf-8") as fh:
            ICONS = json.load(fh)
    with open(os.path.join(ASSETS, "logo-paths.txt"), encoding="utf-8") as fh:
        LOGO = fh.read().strip().split("\n")


def main():
    load_logo()
    snap = os.path.join(ASSETS, "data.json")
    with open(snap, encoding="utf-8") as fh:
        data = json.load(fh)
    token = os.environ.get("GITHUB_TOKEN")
    old_social = data.get("social", {})
    if token:
        try:
            data = fetch_live(token)
            with open(snap, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=1)
            print("live data:", data["followers"], "followers,", data["contributions"], "contributions")
        except Exception as e:  # keep the last good snapshot rather than publishing an empty panel
            print("GitHub API failed, using snapshot:", e)
    soc = fetch_social(old_social)
    data["social"] = soc
    with open(snap, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    for name, t in THEMES.items():
        out = {"about": about(t, name), "stats": stats(t, data), "arsenal": arsenal(t), "footer": footer(t)}
        for k, r in enumerate(data["pinned"][:6]):
            out[f"repo-{k + 1}"] = repo_card(t, r, k)
        for key, svg in out.items():
            with open(os.path.join(ASSETS, f"{key}-{name}.svg"), "w", encoding="utf-8") as fh:
                fh.write(svg)
    sync_readme_and_banner(data)
    print("panels written to", ASSETS)


if __name__ == "__main__":
    main()
