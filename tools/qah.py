#!/usr/bin/env python3
"""¿Qué aprender hoy? — generador de carruseles (1080x1350) y stories (1080x1920).
Uso: python3 -I qah.py spec.json OUTDIR
Markup de texto: {a|texto} amarillo, {t|texto} turquesa, {b|texto} negrita, {i|texto} cursiva.
"""
import sys, json, re, asyncio, html
from pathlib import Path
from playwright.async_api import async_playwright
from PIL import Image

BRAND = "@queaprendo.<span>hoy</span>"
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;background:#14121F;color:#F5F1E8;font-family:'Poppins',sans-serif;position:relative;overflow:hidden}
body.c{height:1350px}body.s{height:1920px}
.glow{position:absolute;width:900px;height:900px;border-radius:50%;background:radial-gradient(circle,rgba(255,200,87,.16),rgba(255,200,87,0) 65%);top:-260px;right:-300px}
.glow2{position:absolute;width:800px;height:800px;border-radius:50%;background:radial-gradient(circle,rgba(78,205,196,.10),rgba(78,205,196,0) 65%);bottom:-300px;left:-300px}
.wrap{position:absolute;inset:0;padding:96px 88px 0 88px;display:flex;flex-direction:column}
body.s .wrap{padding:270px 88px 0 88px}
.tag{font-weight:600;font-size:30px;letter-spacing:6px;color:#FFC857;text-transform:uppercase}
.main{flex:1;display:flex;flex-direction:column;justify-content:center;min-height:0}
.in{display:block}
h1{font-weight:800;font-size:112px;line-height:1.05;letter-spacing:-2px}
h2{font-weight:800;font-size:84px;line-height:1.1;letter-spacing:-1px}
body.s h1{font-size:128px}body.s h2{font-size:96px}
.a{color:#FFC857}.t{color:#4ECDC4}b{font-weight:700;color:#fff}
p{font-weight:400;font-size:46px;line-height:1.4;color:#E4DFD3}
body.s p{font-size:52px}
.sub{margin-top:48px}.mt{margin-top:56px}.mb{margin-bottom:56px}
.footer{height:150px;display:flex;align-items:center;justify-content:space-between;border-top:2px solid rgba(245,241,232,.14)}
body.s .footer{height:150px;margin-bottom:260px}
.brand{font-weight:700;font-size:32px;letter-spacing:1px}.brand span{color:#FFC857}
.pg{font-weight:500;font-size:30px;color:#B9B3A4}
.swipe{font-weight:600;font-size:36px;color:#FFC857}
.formula{background:#1F1C2E;border:3px solid #FFC857;border-radius:36px;padding:64px 56px;text-align:center}
.formula .big{font-weight:800;font-size:96px;line-height:1.15}
.formula .small{font-size:44px;color:#E4DFD3;margin-top:28px}
.row{display:flex;align-items:center;justify-content:space-between;background:#1F1C2E;border-radius:28px;padding:26px 48px;margin-bottom:22px}
.row .r{font-weight:800;font-size:70px;color:#FFC857}
.row .eq{font-size:36px;color:#B9B3A4}
.row .y{font-weight:700;font-size:64px}.row .y small{font-size:40px;font-weight:500;color:#E4DFD3}
.bul{display:flex;gap:30px;align-items:flex-start;margin-bottom:44px}
.bul .n{flex:none;width:72px;height:72px;border-radius:50%;background:#FFC857;color:#14121F;font-weight:800;font-size:40px;display:flex;align-items:center;justify-content:center;margin-top:4px}
.bul p{font-size:44px}
.note{font-size:30px;color:#B9B3A4;margin-top:8px}
.book{background:#1F1C2E;border-radius:36px;padding:56px;border-left:14px solid #FFC857}
.book .bt{font-weight:800;font-size:68px;line-height:1.1}
.book .ba{font-size:42px;color:#FFC857;margin-top:16px;font-weight:600}
.book .bd{font-size:42px;margin-top:28px;line-height:1.4;color:#E4DFD3}
.cta{font-weight:700;font-size:52px;line-height:1.3;margin-top:56px}
.stat{font-weight:800;font-size:260px;line-height:1;letter-spacing:-6px;color:#FFC857}
body.s .stat{font-size:300px}
.stat-l{font-weight:700;font-size:62px;line-height:1.2;margin-top:12px}
"""

def esc(s):
    s = html.escape(s or "")
    s = re.sub(r"\{(a|t|b|i)\|(.*?)\}", lambda m: {
        "a": f'<span class="a">{m.group(2)}</span>',
        "t": f'<span class="t">{m.group(2)}</span>',
        "b": f"<b>{m.group(2)}</b>",
        "i": f"<i>{m.group(2)}</i>"}[m.group(1)], s)
    return s

def body(sl):
    k = sl["kind"]; e = esc
    if k in ("cover", "story_hook"):
        out = f'<h1>{e(sl["title"])}</h1>'
        if sl.get("text"): out += f'<p class="sub">{e(sl["text"])}</p>'
        return out
    if k == "formula":
        out = f'<div class="formula"><div class="big">{e(sl["big"])}</div><div class="small">{e(sl["small"])}</div></div>'
        if sl.get("text"): out += f'<p class="sub">{e(sl["text"])}</p>'
        return out
    if k == "rows":
        rows = "".join(f'<div class="row"><div class="r">{e(r["left"])}</div><div class="eq">{e(r.get("mid",""))}</div><div class="y">{e(r["right"])} <small>{e(r.get("unit",""))}</small></div></div>' for r in sl["rows"])
        return f'<h2 style="margin:28px 0 44px 0">{e(sl["title"])}</h2>{rows}'
    if k in ("statement", "story_fact"):
        out = f'<h2>{e(sl["title"])}</h2>' if k == "statement" else f'<h1 style="font-size:104px">{e(sl["title"])}</h1>'
        if sl.get("text"): out += f'<p class="sub">{e(sl["text"])}</p>'
        if sl.get("big"): out += f'<div class="formula mt"><div class="big">{e(sl["big"])}</div><div class="small">{e(sl.get("small",""))}</div></div>'
        return out
    if k == "stat":
        out = f'<div class="stat">{e(sl["number"])}</div><div class="stat-l">{e(sl["label"])}</div>'
        if sl.get("text"): out += f'<p class="sub">{e(sl["text"])}</p>'
        return out
    if k == "bullets":
        items = "".join(f'<div class="bul"><div class="n">{i}</div><p>{e(it)}</p></div>' for i, it in enumerate(sl["items"], 1))
        note = f'<div class="note">{e(sl["note"])}</div>' if sl.get("note") else ""
        return f'<h2 class="mb">{e(sl["title"])}</h2>{items}{note}'
    if k in ("book", "story_cta"):
        out = f'<div class="book"><div class="bt">{e(sl["title"])}</div><div class="ba">{e(sl["author"])}</div><div class="bd">{e(sl["desc"])}</div></div>'
        if sl.get("cta"): out += f'<div class="cta">{e(sl["cta"])}</div>'
        return out
    raise ValueError(f"kind desconocido: {k}")

def page(sl, n, total, story):
    right = ""
    if not story:
        if n == 1: right = '<div class="swipe">Desliza &rarr;</div>'
        elif n < total: right = f'<div class="swipe">{n}/{total} &rarr;</div>'
        else: right = f'<div class="pg">{n}/{total}</div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body class="{'s' if story else 'c'}"><div class="glow"></div><div class="glow2"></div>
<div class="wrap"><div class="tag">{html.escape(sl.get('tag',''))}</div>
<div class="main"><div class="in">{body(sl)}</div></div>
<div class="footer"><div class="brand">{BRAND}</div>{right}</div></div></body></html>"""

async def render(spec, out):
    out.mkdir(parents=True, exist_ok=True)
    warns = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for name, slides, story, h in [("carousel", spec.get("carousel", []), False, 1350), ("story", spec.get("stories", []), True, 1920)]:
            pg = await b.new_page(viewport={"width": 1080, "height": h})
            for i, sl in enumerate(slides, 1):
                await pg.set_content(page(sl, i, len(slides), story))
                await pg.evaluate("document.fonts.ready")
                await pg.wait_for_timeout(150)
                # auto-ajuste si el contenido no cabe en el área central
                fit = await pg.evaluate("""()=>{const m=document.querySelector('.main'),c=document.querySelector('.in');
                  const need=c.getBoundingClientRect().height,have=m.getBoundingClientRect().height;
                  if(need>have){const z=Math.max(.7,have/need);c.style.zoom=z;return [need,have,z]}return null}""")
                if fit:
                    chk = await pg.evaluate("()=>{const m=document.querySelector('.main'),c=document.querySelector('.in');return c.getBoundingClientRect().height>m.getBoundingClientRect().height+2}")
                    warns.append(f"{name}-{i}: contenido grande, zoom {fit[2]:.2f}" + (" y AÚN NO CABE" if chk else ""))
                png = out / f"{name}-{i}.png"
                await pg.screenshot(path=str(png))
                Image.open(png).convert("RGB").save(out / f"{name}-{i}.jpg", quality=92, optimize=True)
                png.unlink()
            await pg.close()
        await b.close()
    if spec.get("caption"):
        (out / "caption.txt").write_text(spec["caption"], encoding="utf-8")
    return warns

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    out = Path(sys.argv[2]) / spec["id"]
    w = asyncio.run(render(spec, out))
    print("OK", out, *w, sep="\n")
