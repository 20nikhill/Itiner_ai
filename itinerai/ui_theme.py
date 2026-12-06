"""Look & feel for the Streamlit app (inspired by full-bleed travel landing pages).

Everything is self-contained: the hero scenery is an inline SVG drawn in code (no image download, no
copyright issues). To use your own photo, save it as  assets/hero.jpg  (or .png / .webp)  and it is used instead.
"""
import base64
import html
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional

ASSETS = Path(__file__).resolve().parent.parent / "assets"


# ----------------------------------------------------------------------------- hero background
def _scenery_svg() -> str:
    return """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 800' preserveAspectRatio='xMidYMax slice'>
<defs>
<linearGradient id='sky' x1='0' y1='0' x2='0' y2='1'>
<stop offset='0' stop-color='#1a5a9a'/><stop offset='.38' stop-color='#4f87bd'/>
<stop offset='.62' stop-color='#cfae9a'/><stop offset='.78' stop-color='#f0c294'/><stop offset='1' stop-color='#f5d3ac'/>
</linearGradient>
<radialGradient id='glow' cx='.46' cy='.62' r='.4'><stop offset='0' stop-color='#fff3d6' stop-opacity='.85'/><stop offset='1' stop-color='#fff3d6' stop-opacity='0'/></radialGradient>
<linearGradient id='mtn' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#5c6b45'/><stop offset='.5' stop-color='#34452f'/><stop offset='1' stop-color='#1b261d'/></linearGradient>
<linearGradient id='cone' x1='0' y1='0' x2='1' y2='0'><stop offset='0' stop-color='#2c4a73'/><stop offset='.55' stop-color='#1f3556'/><stop offset='1' stop-color='#172a44'/></linearGradient>
<filter id='b1'><feGaussianBlur stdDeviation='14'/></filter><filter id='b2'><feGaussianBlur stdDeviation='34'/></filter>
</defs>
<rect width='1600' height='800' fill='url(#sky)'/><rect width='1600' height='800' fill='url(#glow)'/>
<g fill='#ffffff' filter='url(#b1)' opacity='.55'><ellipse cx='260' cy='150' rx='260' ry='26'/><ellipse cx='1180' cy='120' rx='320' ry='22'/><ellipse cx='820' cy='215' rx='220' ry='16'/><ellipse cx='1450' cy='260' rx='200' ry='18'/></g>
<polygon points='0,470 120,420 230,455 340,400 470,450 560,430 700,470 700,800 0,800' fill='#46607f' opacity='.75'/>
<polygon points='1000,470 1130,430 1240,380 1350,430 1460,395 1600,445 1600,800 1000,800' fill='#3a5472' opacity='.8'/>
<polygon points='560,520 700,400 760,330 795,300 830,335 900,420 1010,520 1010,800 560,800' fill='url(#cone)'/>
<polygon points='795,300 830,335 900,420 1010,520 905,520 860,430' fill='#102038' opacity='.55'/>
<ellipse cx='795' cy='286' rx='34' ry='12' fill='#fff' opacity='.55' filter='url(#b1)'/>
<polygon points='0,610 170,520 330,560 470,500 640,560 800,480 980,540 1130,470 1310,540 1450,500 1600,560 1600,800 0,800' fill='#2b3b2a'/>
<polygon points='430,800 720,560 930,470 1000,455 1090,500 1380,640 1600,720 1600,800' fill='url(#mtn)'/>
<g stroke='#142016' stroke-width='5' opacity='.32' fill='none'>
<path d='M1000 455 L930 800'/><path d='M1000 455 L1010 800'/><path d='M1000 455 L1100 800'/><path d='M1000 455 L1210 800'/>
<path d='M1000 455 L850 800'/><path d='M1000 455 L770 800'/><path d='M1000 455 L690 800'/></g>
<polygon points='0,690 200,610 390,650 560,590 740,660 900,600 1100,670 1300,620 1600,690 1600,800 0,800' fill='#18231a'/>
<g fill='#e6ebf0' filter='url(#b2)'><ellipse cx='300' cy='715' rx='420' ry='46' opacity='.5'/><ellipse cx='1050' cy='735' rx='560' ry='50' opacity='.55'/><ellipse cx='1500' cy='700' rx='300' ry='40' opacity='.4'/></g>
</svg>"""


def _hero_image_css() -> str:
    for ext, mime in (("jpg", "jpeg"), ("jpeg", "jpeg"), ("png", "png"), ("webp", "webp")):
        f = ASSETS / f"hero.{ext}"
        if f.exists():
            b64 = base64.b64encode(f.read_bytes()).decode()
            return f"url(data:image/{mime};base64,{b64})"
    b64 = base64.b64encode(_scenery_svg().encode()).decode()
    return f"url(data:image/svg+xml;base64,{b64})"


# ----------------------------------------------------------------------------- CSS
_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@300;400;500;600;700&display=swap');
:root{--bg:#0a0f12;--ink:#f6f3ee;--mut:rgba(246,243,238,.62);--line:rgba(255,255,255,.16);--amber:#f0b27a;--card:#11181d;}
.stApp,.stApp *:not([data-testid*="Icon"]):not([class*="material"]){font-family:'Manrope','Inter',system-ui,-apple-system,'Segoe UI',sans-serif;}
.stApp{background:var(--bg);color:var(--ink);}
header[data-testid="stHeader"],footer,[data-testid="stToolbar"],[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],[data-testid="stDecoration"]{display:none !important;}
.block-container{padding:0 !important;max-width:100% !important;}
[data-testid="stVerticalBlock"]{gap:0;}

/* ---------------- hero ---------------- */
.hero{position:relative;height:660px;overflow:hidden;background-image:__HERO__;background-size:cover;background-position:center bottom;}
.hero:before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(6,12,20,.35) 0%,rgba(6,12,20,0) 35%,rgba(10,15,18,0) 62%,var(--bg) 100%);}
.hero *{position:relative;z-index:2;}
.nav{display:flex;justify-content:space-between;align-items:center;padding:30px 5.2%;font-size:14px;letter-spacing:.14em;font-weight:600;}
.nav .menu{letter-spacing:.04em;font-weight:500;opacity:.92;}
.h1a,.h1b{font-weight:500;text-transform:uppercase;line-height:.95;letter-spacing:-.01em;font-size:clamp(46px,8.4vw,128px);margin:0;text-shadow:0 2px 40px rgba(0,0,0,.18);}
.h1a{position:absolute;left:5.2%;top:150px;}
.h1b{position:absolute;right:3%;top:268px;text-align:right;}
.rail{position:absolute;left:5.2%;top:392px;font-size:15px;line-height:1;}
.rail div{margin-bottom:17px;font-weight:500;}
.rail div small{opacity:.7;font-weight:400;margin-left:6px;font-size:12px;}
.rail .on{display:flex;align-items:center;gap:22px;margin-left:0;}
.rail .on:before{content:"";display:inline-block;width:70px;height:1px;background:#fff;}
.sub{position:absolute;right:3%;top:410px;width:300px;font-size:13px;line-height:1.55;opacity:.95;}

/* ---------------- booking bar ---------------- */
.st-key-bar{position:relative;z-index:6;margin:-92px 0 0 0;background:rgba(32,38,44,.72);backdrop-filter:blur(18px);
  -webkit-backdrop-filter:blur(18px);border-top:1px solid var(--line);padding:0 !important;}
.st-key-bar [data-testid="stHorizontalBlock"]{gap:0 !important;align-items:stretch;}
.st-key-bar [data-testid="stColumn"]{border-right:1px solid var(--line);padding:14px 26px 12px 26px;min-width:0;}
.st-key-bar [data-testid="stColumn"]:last-child{border-right:none;}
.st-key-bar label p,.st-key-bar label{font-size:12px !important;color:var(--mut) !important;font-weight:400 !important;margin-bottom:2px !important;}
.st-key-bar [data-testid="stTextInputRootElement"],.st-key-bar [data-testid="stDateInputField"],
.st-key-bar [data-testid="stNumberInputContainer"],.st-key-bar [data-baseweb="input"],.st-key-bar [data-baseweb="base-input"]{
  background:transparent !important;border:none !important;box-shadow:none !important;}
.st-key-bar [data-testid="stNumberInput"] > div,.st-key-bar [data-testid="stNumberInput"] [data-baseweb]{background:transparent !important;border:none !important;}
.st-key-bar input{color:#fff !important;font-size:15px !important;padding-left:0 !important;font-weight:500;}
.st-key-bar [data-baseweb="select"] div{color:#fff !important;font-size:15px;}
.st-key-bar svg{fill:rgba(255,255,255,.7);}
.st-key-bar [data-testid="stNumberInputStepDown"],.st-key-bar [data-testid="stNumberInputStepUp"]{display:none;}
.st-key-bar .stButton button,.st-key-bar button[kind="primary"]{background:#0c0c0e;color:#fff;border:none;border-radius:0;height:100%;
  min-height:62px;font-weight:600;font-size:15px;letter-spacing:.01em;width:100%;}
.st-key-bar .stButton button:hover{background:var(--amber);color:#111;}
.st-key-bar [data-testid="stColumn"]:has(.stButton){padding:0;}
.st-key-bar [data-testid="stColumn"]:has(.stButton) [data-testid="stVerticalBlock"],
.st-key-bar [data-testid="stColumn"]:has(.stButton) .stButton,.st-key-bar [data-testid="stColumn"]:has(.stButton) [data-testid="stElementContainer"]{height:100%;}
.st-key-bar2{background:rgba(14,19,23,.92);border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:12px 5.2% 8px 5.2%;}
.st-key-bar2 [data-testid="stHorizontalBlock"]{gap:28px !important;align-items:center;flex-wrap:nowrap !important;}
.st-key-bar2 label p{font-size:12px !important;color:var(--mut) !important;}
.st-key-bar2 [data-testid="stButtonGroup"] button{background:transparent;border:1px solid rgba(255,255,255,.28);color:#fff;border-radius:999px;
  font-size:13px;padding:4px 14px;cursor:pointer;}
.st-key-bar2 [data-testid="stButtonGroup"] button:hover{border-color:#fff;}
/* "selected" is marked differently by different Streamlit versions: cover all of them */
.st-key-bar2 [data-testid="stButtonGroup"] button[aria-pressed="true"],
.st-key-bar2 [data-testid="stButtonGroup"] button[aria-checked="true"],
.st-key-bar2 [data-testid="stButtonGroup"] button[data-selected="true"],
.st-key-bar2 [data-testid="stButtonGroup"] button[kind="pillsActive"],
.st-key-bar2 [data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"]{
  background:#f6f3ee !important;border-color:#f6f3ee !important;color:#111 !important;font-weight:600;}
.st-key-bar2 [data-testid="stButtonGroup"] button[aria-pressed="true"] *,
.st-key-bar2 [data-testid="stButtonGroup"] button[aria-checked="true"] *,
.st-key-bar2 [data-testid="stButtonGroup"] button[data-selected="true"] *,
.st-key-bar2 [data-testid="stButtonGroup"] button[kind="pillsActive"] *,
.st-key-bar2 [data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] *{color:#111 !important;}
.sel{font-size:12px;color:var(--mut);margin-top:6px;}
.sel b{color:var(--amber);font-weight:600;}
.st-key-bar2 [data-baseweb="select"] > div{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.2);}
.st-key-bar2 [data-baseweb="select"] div{color:#fff;}
.st-key-bar2 [data-testid="stPopover"] button{background:transparent;border:1px solid rgba(255,255,255,.28);color:#fff;border-radius:999px;}

/* ---------------- results ---------------- */
.wrap{padding:34px 5.2% 10px 5.2%;}
.eyebrow{font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:var(--amber);font-weight:600;margin-bottom:8px;}
.title{font-size:clamp(28px,3.4vw,46px);font-weight:500;letter-spacing:-.01em;margin:0 0 10px 0;}
.lead{color:var(--mut);max-width:760px;font-size:15px;line-height:1.6;margin:0 0 26px 0;}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-bottom:26px;}
.metric{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;}
.metric .k{font-size:12px;color:var(--mut);letter-spacing:.04em;}
.metric .v{font-size:26px;font-weight:600;margin:6px 0 2px 0;}
.metric .v small{font-size:13px;font-weight:400;color:var(--mut);}
.bar{height:6px;border-radius:99px;background:rgba(255,255,255,.12);overflow:hidden;margin-top:10px;}
.bar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#7bd3a8,#f0b27a);}
.bar i.hot{background:linear-gradient(90deg,#f0b27a,#ef6f5e);}
.days{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:18px;}
.day{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:22px 22px 14px 22px;}
.dh{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:14px;gap:10px;}
.dn{font-size:13px;letter-spacing:.18em;font-weight:700;}
.dd{font-size:12px;color:var(--mut);margin-top:3px;}
.wx.typ{border-style:dashed;color:var(--mut);}
.wx{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:5px 11px;white-space:nowrap;color:var(--ink);}
.tl{position:relative;margin-left:4px;}
.ti{display:grid;grid-template-columns:54px 1fr;gap:10px;padding:11px 0;border-top:1px solid rgba(255,255,255,.07);}
.tt{font-size:13px;color:var(--amber);font-weight:600;padding-top:2px;}
.tp{font-size:15px;font-weight:600;line-height:1.3;}
.ts{font-size:13px;color:var(--mut);line-height:1.5;margin-top:3px;}
.chips{margin-top:7px;display:flex;gap:6px;flex-wrap:wrap;}
.chip{font-size:11px;border-radius:99px;padding:3px 9px;background:rgba(255,255,255,.08);color:var(--ink);}
.chip.go{background:rgba(240,178,122,.16);color:var(--amber);}
.chip.meal{background:rgba(123,211,168,.14);color:#8fe0b9;}
.df{display:flex;justify-content:space-between;font-size:12px;color:var(--mut);border-top:1px solid var(--line);margin-top:6px;padding:12px 0 6px 0;}
.warn{background:rgba(239,111,94,.12);border:1px solid rgba(239,111,94,.5);border-radius:14px;padding:16px 20px;margin-bottom:22px;font-size:14px;line-height:1.55;}
.warn b{color:#ff9d8f;}
.sect{font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:var(--mut);margin:34px 0 12px 0;font-weight:600;}
.foot{padding:30px 5.2% 40px 5.2%;color:var(--mut);font-size:12px;}
.st-key-status_wrap{padding:22px 5.2% 0 5.2% !important;}
.st-key-tail{padding:22px 5.2% 0 5.2% !important;}
.st-key-tail [data-testid="stDeckGlJsonChart"],.st-key-tail [data-testid="stMap"]{border-radius:16px;overflow:hidden;border:1px solid var(--line);}
.st-key-tail [data-testid="stVerticalBlock"]{gap:.4rem;}
.st-key-bar [data-testid="stDateInputField"]{padding-left:0 !important;}
.st-key-bar [data-testid="stDateInputFieldsScroller"],.st-key-bar [data-testid="stDateInputField"] > div{padding-left:0 !important;margin-left:0 !important;justify-content:flex-start !important;}
.st-key-bar [data-testid="stDateInputField"] input:first-of-type{padding-left:0 !important;}
[data-testid="stStatus"],[data-testid="stExpander"]{background:var(--card);border:1px solid var(--line);border-radius:14px;}
.stDownloadButton button{background:#f6f3ee;color:#111;border:none;border-radius:999px;font-weight:600;}
.stMarkdown,[data-testid="stMetric"]{color:var(--ink);}
@media (max-width:900px){.h1b{top:230px}.rail,.sub{display:none}.st-key-bar [data-testid="stColumn"]{padding:10px 16px}}
</style>
"""


def css() -> str:
    return _CSS.replace("__HERO__", _hero_image_css())


def hero_html() -> str:
    return ("".join([
        '<div class="hero">',
        '<div class="nav"><span>ITINER-AI</span><span class="menu">LangGraph &nbsp;·&nbsp; Gemini &nbsp;≡</span></div>',
        '<div class="h1a">Plan beyond</div><div class="h1b">the ordinary</div>',
        '<div class="rail">',
        '<div>Grounded<small>/real places</small></div>',
        '<div class="on">Forecast-aware<small>/live weather</small></div>',
        '<div>Verified<small>/budget + travel</small></div>',
        '<div>Self-correcting<small>/up to 3 retries</small></div></div>',
        '<div class="sub">Tell us where, when and how much. Itiner-AI finds real places, checks the forecast, '
        'drafts with Gemini, then verifies cost and travel time before you see a plan.</div>',
        '</div>']))


# ----------------------------------------------------------------------------- results
def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _wx_chip(w: Optional[dict]) -> str:
    if not w:
        return ""
    icon = "🌧" if w["rain_pct"] >= 50 else ("⛅" if w["rain_pct"] >= 25 else "☀")
    if w.get("source") == "typical":
        return (f'<span class="wx typ" title="Average of the same dates over the last 5 years. Not a forecast.">'
                f'{icon} Typical {w["min_c"]:.0f}–{w["max_c"]:.0f}°C · rainy {w["rain_pct"]}% of days</span>')
    return f'<span class="wx">{icon} {w["min_c"]:.0f}–{w["max_c"]:.0f}°C · rain {w["rain_pct"]}%</span>'


def results_html(final: dict, start: Optional[date], eyebrow: str = "Your itinerary") -> str:
    view: List[dict] = final.get("plan_view", [])
    m = final.get("metrics", {})
    geo = final.get("geo", {})
    status = final.get("status", "ok")
    budget, cost = m.get("budget_inr", 1), m.get("total_cost_inr", 0)
    pct = min(100, round(cost / budget * 100)) if budget else 0
    trav = m.get("travel_min_per_day", [])
    avg_trav = round(sum(trav) / len(trav)) if trav else 0
    limit = m.get("max_travel_min", 1)
    tpct = min(100, round(avg_trav / limit * 100)) if limit else 0
    verified = len(final.get("points", []))
    out = ['<div class="wrap">', f'<div class="eyebrow">{_e(eyebrow)}</div>',
           f'<h2 class="title">{len(view)} days in {_e(geo.get("name", ""))}</h2>']
    summary = (final.get("itinerary") or {}).get("summary", "")
    out.append(f'<p class="lead">{_e(summary)}</p>')

    if final.get("violations"):
        items = "".join(f"<li>{_e(v)}</li>" for v in final["violations"])
        out.append(f'<div class="warn"><b>Best effort only.</b> After {final.get("attempts", 0)} attempts the plan still '
                   f'breaks these limits. Try a higher budget, more travel time, or fewer days:<ul>{items}</ul></div>')

    if any(w and w.get("source") == "typical" for w in (d.get("weather") for d in view)):
        out.append('<p class="lead" style="font-size:13px;margin-bottom:18px">Dashed weather badges are <b>typical</b> '
                   'conditions (average of the same dates over the last 5 years), not a forecast: real forecasts '
                   'only exist about 15 days ahead.</p>')
    out.append('<div class="metrics">')
    out.append(f'<div class="metric"><div class="k">ESTIMATED COST</div><div class="v">₹{cost:,} <small>of ₹{budget:,}</small></div>'
               f'<div class="bar"><i class="{"hot" if pct > 90 else ""}" style="width:{pct}%"></i></div></div>')
    out.append(f'<div class="metric"><div class="k">AVG TRAVEL / DAY</div><div class="v">{avg_trav} <small>min of {limit}</small></div>'
               f'<div class="bar"><i class="{"hot" if tpct > 90 else ""}" style="width:{tpct}%"></i></div></div>')
    out.append(f'<div class="metric"><div class="k">VERIFIED PLACES</div><div class="v">{verified} <small>matched to real locations</small></div></div>')
    out.append(f'<div class="metric"><div class="k">AGENT ATTEMPTS</div><div class="v">{final.get("attempts", 1)} '
               f'<small>{"self-corrected" if final.get("attempts", 1) > 1 else "passed first time"}</small></div></div>')
    out.append('</div><div class="days">')

    for i, d in enumerate(view):
        when = (start + timedelta(days=i)).strftime("%a, %d %b") if start else ""
        out.append(f'<div class="day"><div class="dh"><div><div class="dn">DAY {d["day"]}</div>'
                   f'<div class="dd">{_e(when)}</div></div>{_wx_chip(d.get("weather"))}</div><div class="tl">')
        for a in d["activities"]:
            is_meal = a["kind"] == "meal"
            cost_txt = "Free" if a["cost_inr"] == 0 else "₹{:,}".format(a["cost_inr"])
            chips = ['<span class="chip %s">%s</span>' % ("meal" if is_meal else "", "Meal" if is_meal else "Sight"),
                     '<span class="chip">%s</span>' % cost_txt]
            if a.get("travel_min"):
                chips.append(f'<span class="chip go">~{a["travel_min"]} min travel</span>')
            out.append(f'<div class="ti"><div class="tt">{_e(a["time"])}</div><div><div class="tp">{_e(a["place"])}</div>'
                       f'<div class="ts">{_e(a["description"])}</div><div class="chips">{"".join(chips)}</div></div></div>')
        out.append(f'</div><div class="df"><span>Day total ₹{d["day_cost"]:,}</span><span>Travel ~{d["day_travel"]} min</span></div></div>')
    out.append('</div></div>')
    return "".join(out)
