#!/usr/bin/env python3
"""¿Qué aprender hoy? — generador de reels (1080x1920, mp4 H.264 sin sonido + pista de audio silenciosa).
Uso: python3 -I tools/reel.py spec.json OUTDIR [--fps 30]
Reutiliza el diseño de qah.py (colores, Poppins, marcado {a|..} {t|..} {b|..} {i|..}).

Spec: {"id":"tema","caption":"...","scenes":[{"kind":..., "tag":"...", "dur":seg (opcional), ...}]}
Escenas:
  hook   {tag,title,text}                      portada con gancho
  text   {tag,title,text,note}                 una idea
  stat   {tag,number|count:{to,dec},label,text} cifra grande (count la anima desde 0)
  bars   {tag,title,rows:[{label,value,text,color:a|t}],suffix,note}   barras que crecen (value 0-100)
  duo    {tag,title,cards:[{label,text,color:a|t}]}                    dos tarjetas
  split  {tag,title,unit,span,panels:[{label,sub,value,done,badge,color:a|t}],note}
         dos escenas en paralelo; cada panel avanza su temporizador hasta `value` (unidades `unit`);
         `span` = segundos que dura el valor máximo. El panel más corto termina antes y espera.
  outro  {tag,title,author,desc,cta,sources}   recomendación + llamado a guardar/compartir
"""
import sys, json, html, asyncio, subprocess, shutil, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qah
from qah import esc, CSS, BRAND
from playwright.async_api import async_playwright

FPS = 30
W, H = 1080, 1920

EXTRA_CSS = """
.main{position:relative}
.scene{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;opacity:0;visibility:hidden}
.sc{display:block}
.sc [data-in]{opacity:0}
.kicker{font-weight:600;font-size:34px;color:#B9B3A4;margin-bottom:10px}
.panel{background:#1F1C2E;border-radius:32px;padding:34px 44px 30px;margin-bottom:26px;border-left:14px solid #FFC857}
.panel.t{border-left-color:#4ECDC4}
.ph{display:flex;align-items:baseline;justify-content:space-between;gap:20px}
.pl{font-weight:800;font-size:56px}
.ps{font-weight:500;font-size:32px;color:#B9B3A4;text-align:right}
.pbar{height:30px;border-radius:15px;background:rgba(245,241,232,.12);margin:22px 0 14px;overflow:hidden}
.pbar i{display:block;height:100%;width:0;border-radius:15px;background:#FFC857}
.panel.t .pbar i{background:#4ECDC4}
.pt{font-weight:800;font-size:96px;line-height:1.05;color:#FFC857}
.panel.t .pt{color:#4ECDC4}
.pt small{font-size:44px;font-weight:600;color:#E4DFD3;margin-left:12px}
.prow{display:flex;align-items:center;gap:22px;min-height:70px;margin-top:6px;flex-wrap:wrap}
.pdone{font-weight:700;font-size:40px;color:#F5F1E8}
.pbadge{font-weight:700;font-size:38px;padding:8px 26px;border-radius:40px;border:3px solid #FFC857;color:#FFC857}
.panel.t .pbadge{border-color:#4ECDC4;color:#4ECDC4}
.brow{margin-bottom:34px}
.bl{font-weight:700;font-size:48px;display:flex;justify-content:space-between;align-items:baseline}
.bl .v{font-weight:800;font-size:76px;color:#FFC857}
.bl.t .v{color:#4ECDC4}
.btrack{height:44px;border-radius:22px;background:rgba(245,241,232,.12);margin-top:12px;overflow:hidden}
.btrack i{display:block;height:100%;width:0;border-radius:22px;background:#FFC857}
.btrack.t i{background:#4ECDC4}
.bsub{font-size:34px;color:#B9B3A4;margin-top:10px;line-height:1.3}
.card{background:#1F1C2E;border-radius:32px;padding:44px 48px;margin-bottom:30px;border-left:14px solid #FFC857}
.card.t{border-left-color:#4ECDC4}
.card .cl{font-weight:700;font-size:34px;letter-spacing:4px;text-transform:uppercase;color:#FFC857}
.card.t .cl{color:#4ECDC4}
.card .ct{font-weight:600;font-size:54px;line-height:1.25;margin-top:14px}
.src{font-size:28px;color:#B9B3A4;margin-top:34px;line-height:1.4}
.pbarall{position:absolute;left:0;top:0;height:8px;background:#FFC857;width:0;z-index:5}
"""

JS = """
const S=[...document.querySelectorAll('.scene')];
const TAG=document.querySelector('.tag');
const ease=x=>{x=Math.min(1,Math.max(0,x));return 1-Math.pow(1-x,3)};
const fmt=(v,dec)=>v.toFixed(dec).replace('.',',');
const TOTAL=+document.body.dataset.total;
function update(t){
  document.querySelector('.pbarall').style.width=(Math.min(1,t/TOTAL)*100)+'%';
  S.forEach(s=>{
    const st=+s.dataset.start,d=+s.dataset.dur,last=s.dataset.last==='1';
    const l=t-st;let op=0;
    if(l>=0&&(l<d||last)){op=1;if(l<0.25)op=l/0.25;if(!last&&l>d-0.25)op=(d-l)/0.25}
    s.style.opacity=op;s.style.visibility=op>0?'visible':'hidden';
    if(op<=0)return;
    if(l>=0.05&&l<d-0.2)TAG.textContent=s.dataset.tag;
    s.querySelectorAll('[data-in]').forEach(e=>{
      const p=ease((l-(+e.dataset.in))/0.5);
      e.style.opacity=p;e.style.transform='translateY('+((1-p)*36)+'px)';
    });
    s.querySelectorAll('[data-anim]').forEach(e=>{
      const a=JSON.parse(e.dataset.anim);
      const p=Math.min(1,Math.max(0,(l-a.start)/(a.end-a.start)));
      if(a.type==='bar')e.style.width=(a.to*p)+'%';
      else if(a.type==='count')e.firstChild.textContent=fmt(a.to*p,a.dec||0)+(a.suffix||'');
      else if(a.type==='timer')e.firstChild.textContent=String(Math.floor(a.to*p+1e-9));
    });
  });
}
"""

def words(*parts):
    return sum(len((p or "").split()) for p in parts)

def auto_dur(sc):
    if sc.get("dur"): return float(sc["dur"])
    n = words(sc.get("title"), sc.get("text"), sc.get("note"), sc.get("label"))
    return round(min(7.5, max(2.8, 1.6 + n / 2.9)), 1)

def scene_html(sc, dur):
    k = sc["kind"]; e = esc
    if k == "hook":
        out = f'<h1 data-in="0.1">{e(sc["title"])}</h1>'
        if sc.get("text"): out += f'<p class="sub" data-in="0.9">{e(sc["text"])}</p>'
    elif k == "text":
        out = f'<h2 data-in="0.1">{e(sc["title"])}</h2>'
        if sc.get("text"): out += f'<p class="sub" data-in="0.7">{e(sc["text"])}</p>'
        if sc.get("note"): out += f'<div class="note" style="margin-top:36px;font-size:34px" data-in="1.4">{e(sc["note"])}</div>'
    elif k == "stat":
        if "count" in sc:
            c = sc["count"]
            anim = json.dumps({"type": "count", "to": c["to"], "dec": c.get("dec", 0), "suffix": c.get("suffix", ""), "start": 0.4, "end": min(2.2, dur - 0.6)})
            num = f'<div class="stat" data-anim=\'{html.escape(anim, quote=True)}\'><span>0</span></div>'
        else:
            num = f'<div class="stat" data-in="0.1">{e(sc["number"])}</div>'
        out = num + f'<div class="stat-l" data-in="0.6">{e(sc["label"])}</div>'
        if sc.get("text"): out += f'<p class="sub" data-in="1.3">{e(sc["text"])}</p>'
    elif k == "bars":
        out = f'<h2 data-in="0.1" style="margin-bottom:46px">{e(sc["title"])}</h2>'
        for i, r in enumerate(sc["rows"]):
            d0 = 0.6 + i * 0.9
            c = r.get("color", "a")
            anim_b = json.dumps({"type": "bar", "to": r["value"], "start": d0, "end": d0 + 1.4})
            anim_v = json.dumps({"type": "count", "to": r["value"], "dec": r.get("dec", 0), "suffix": sc.get("suffix", "%"), "start": d0, "end": d0 + 1.4})
            sub = f'<div class="bsub">{e(r["text"])}</div>' if r.get("text") else ""
            out += (f'<div class="brow" data-in="{d0 - 0.2:.1f}"><div class="bl {c}"><span>{e(r["label"])}</span>'
                    f'<span class="v" data-anim=\'{html.escape(anim_v, quote=True)}\'><span>0</span></span></div>'
                    f'<div class="btrack {c}"><i data-anim=\'{html.escape(anim_b, quote=True)}\'></i></div>{sub}</div>')
        if sc.get("note"): out += f'<div class="note" style="font-size:34px" data-in="{0.6 + len(sc["rows"]) * 0.9 + 0.8:.1f}">{e(sc["note"])}</div>'
    elif k == "duo":
        out = f'<h2 data-in="0.1" style="margin-bottom:40px">{e(sc["title"])}</h2>' if sc.get("title") else ""
        for i, cd in enumerate(sc["cards"]):
            out += (f'<div class="card {cd.get("color", "a")}" data-in="{0.6 + i * 1.1:.1f}"><div class="cl">{e(cd["label"])}</div>'
                    f'<div class="ct">{e(cd["text"])}</div></div>')
        if sc.get("note"): out += f'<div class="note" style="font-size:34px" data-in="{0.6 + len(sc["cards"]) * 1.1 + 0.4:.1f}">{e(sc["note"])}</div>'
    elif k == "split":
        out = f'<h2 data-in="0.1" style="font-size:72px;margin-bottom:34px">{e(sc["title"])}</h2>'
        unit = sc.get("unit", "min")
        panels = sc["panels"]; vmax = max(p["value"] for p in panels)
        t0 = 0.9
        for p in panels:
            tend = t0 + sc.get("span", 7) * p["value"] / vmax
            anim_b = json.dumps({"type": "bar", "to": 100, "start": t0, "end": tend})
            anim_t = json.dumps({"type": "timer", "to": p["value"], "start": t0, "end": tend})
            c = p.get("color", "a")
            done = f'<div class="pdone" data-in="{tend + 0.1:.2f}">{e(p["done"])}</div>' if p.get("done") else ""
            badge = f'<div class="pbadge" data-in="{tend + 0.7:.2f}">{e(p["badge"])}</div>' if p.get("badge") else ""
            out += (f'<div class="panel {c}" data-in="0.3"><div class="ph"><span class="pl">{e(p["label"])}</span><span class="ps">{e(p.get("sub", ""))}</span></div>'
                    f'<div class="pbar"><i data-anim=\'{html.escape(anim_b, quote=True)}\'></i></div>'
                    f'<div class="pt"><span data-anim=\'{html.escape(anim_t, quote=True)}\'><span>0</span></span><small>{e(unit)}</small></div>'
                    f'<div class="prow">{done}{badge}</div></div>')
        if sc.get("note"): out += f'<div class="note" style="font-size:34px;margin-top:6px" data-in="0.6">{e(sc["note"])}</div>'
    elif k == "outro":
        out = (f'<div class="book" data-in="0.2"><div class="bt">{e(sc["title"])}</div><div class="ba">{e(sc["author"])}</div>'
               f'<div class="bd">{e(sc["desc"])}</div></div>')
        out += f'<div class="cta" data-in="0.9">{e(sc.get("cta", "Guárdalo y compártelo con alguien curioso."))}</div>'
        if sc.get("sources"): out += f'<div class="src" data-in="1.4">{e(sc["sources"])}</div>'
    else:
        raise ValueError(f"escena desconocida: {k}")
    return f'<div class="sc-in">{out}</div>'

def build_page(spec):
    scenes = spec["scenes"]
    t = 0.0; parts = []
    for i, sc in enumerate(scenes):
        d = auto_dur(sc)
        last = "1" if i == len(scenes) - 1 else "0"
        parts.append(f'<div class="scene" data-start="{t:.2f}" data-dur="{d}" data-last="{last}" data-tag="{html.escape(sc.get("tag", ""), quote=True)}">{scene_html(sc, d)}</div>')
        t += d
    total = round(t + 0.8, 2)  # cola final con la última escena fija
    first_tag = html.escape(scenes[0].get("tag", ""))
    doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}{EXTRA_CSS}</style></head>
<body class="s" data-total="{total}"><div class="glow"></div><div class="glow2"></div><div class="pbarall"></div>
<div class="wrap"><div class="tag">{first_tag}</div><div class="main">{''.join(parts)}</div>
<div class="footer"><div class="brand">{BRAND}</div><div class="pg">Reel</div></div></div>
<script>{JS}</script></body></html>"""
    return doc, total

async def render(spec, out, fps=FPS):
    out.mkdir(parents=True, exist_ok=True)
    doc, total = build_page(spec)
    warns = []
    tmp = Path(tempfile.mkdtemp(prefix="reel_"))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": W, "height": H})
        await pg.set_content(doc)
        await pg.evaluate("document.fonts.ready")
        await pg.wait_for_timeout(300)
        # auto-ajuste de cada escena al alto disponible
        fits = await pg.evaluate("""()=>{const res=[];const m=document.querySelector('.main').getBoundingClientRect().height;
          document.querySelectorAll('.scene').forEach((s,i)=>{s.style.visibility='visible';const c=s.querySelector('.sc-in');
            const need=c.getBoundingClientRect().height;
            if(need>m){const z=Math.max(.6,m/need);c.style.zoom=z;res.push([i+1,need,m,z,c.getBoundingClientRect().height>m+2])}
            s.style.visibility='hidden'});return res}""")
        for i, need, have, z, still in fits:
            warns.append(f"escena {i}: contenido grande ({need:.0f}>{have:.0f}), zoom {z:.2f}" + (" y AÚN NO CABE" if still else ""))
        n = int(round(total * fps))
        for f in range(n):
            await pg.evaluate(f"update({f / fps})")
            await pg.screenshot(path=str(tmp / f"{f:05d}.jpg"), type="jpeg", quality=90)
            if f == int(1.8 * fps):
                shutil.copy(tmp / f"{f:05d}.jpg", out / "portada.jpg")
        await b.close()
    mp4 = out / "reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(tmp / "%05d.jpg"),
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(fps),
                    "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(mp4)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    if spec.get("caption"):
        (out / "caption.txt").write_text(spec["caption"], encoding="utf-8")
    warns.append(f"duración {total:.1f}s, {mp4.stat().st_size/1e6:.1f} MB")
    return warns

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    out = Path(sys.argv[2]) / spec["id"]
    fps = int(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else FPS
    w = asyncio.run(render(spec, out, fps))
    print("OK", out, *w, sep="\n")
