"""Schermlogica (PyScript). Alles staat alleen in het werkgeheugen."""
import numpy as np
from js import document, window, createImageBitmap, ImageData, Uint8ClampedArray
from pyodide.ffi import create_proxy, to_js

import grading as g

el = document.getElementById
canvas = el("canvas")
ctx = canvas.getContext("2d")
SIDES = ("voor", "achter")
NAMES = {"l": "Links", "r": "Rechts", "t": "Boven", "b": "Onder"}


def empty():
    return {"photo": None, "img": None, "corners": None, "card": None,
            "card_canvas": None, "borders": None}


state = {s: empty() for s in SIDES}
side = "voor"
drag = None


def on(node, event, fn):
    node.addEventListener(event, create_proxy(fn))


def new_canvas(w, h):
    c = document.createElement("canvas")
    c.width, c.height = w, h
    return c


def rgb_to_canvas(arr):
    h, w = arr.shape[:2]
    rgba = np.dstack([arr, np.full((h, w), 255, np.uint8)]).ravel()
    c = new_canvas(w, h)
    data = ImageData.new(Uint8ClampedArray.new(to_js(rgba)), w, h)
    c.getContext("2d").putImageData(data, 0, 0)
    return c


async def load(event):
    files = event.target.files
    if not files.length:
        return
    target = side
    el("status").textContent = "Foto verwerken..."
    try:
        bmp = await createImageBitmap(files.item(0))
        scale = min(1, 2000 / max(bmp.width, bmp.height))
        w, h = int(bmp.width * scale), int(bmp.height * scale)
        photo = new_canvas(w, h)
        c = photo.getContext("2d")
        c.drawImage(bmp, 0, 0, w, h)
        rgba = np.asarray(c.getImageData(0, 0, w, h).data.to_py(), np.uint8)
        img = rgba.reshape(h, w, 4)[:, :, :3].copy()
        state[target] = empty()
        state[target].update(photo=photo, img=img, corners=g.find_corners(img))
        el("status").textContent = ""
    except Exception as e:
        el("status").textContent = f"Kon de foto niet lezen: {e}"
    event.target.value = ""
    render()


def draw():
    s = state[side]
    if s["photo"] is None:
        canvas.style.display = "none"
        return
    canvas.style.display = "block"
    if s["card"] is None:
        photo, pts = s["photo"], s["corners"]
        canvas.width, canvas.height = photo.width, photo.height
        ctx.drawImage(photo, 0, 0)
        unit = photo.width / 360  # ongeveer 1 schermpunt
        ctx.strokeStyle, ctx.lineWidth = "#00e5ff", 1.5 * unit
        ctx.beginPath()
        for i, (x, y) in enumerate(pts):
            ctx.moveTo(x, y) if i == 0 else ctx.lineTo(x, y)
        ctx.closePath()
        ctx.stroke()
        for x, y in pts:
            ctx.beginPath()
            ctx.arc(x, y, 12 * unit, 0, 6.2832)
            ctx.stroke()
        if drag is not None:  # vergrootglas tijdens het slepen
            x, y = pts[drag]
            size, zoom = 130 * unit, 4
            left = photo.width - size if x < photo.width / 2 else 0
            src = size / zoom
            ctx.fillStyle = "#000"
            ctx.fillRect(left, 0, size, size)
            ctx.drawImage(photo, x - src / 2, y - src / 2, src, src, left, 0, size, size)
            ctx.lineWidth = unit
            ctx.beginPath()
            ctx.moveTo(left + size / 2, 0); ctx.lineTo(left + size / 2, size)
            ctx.moveTo(left, size / 2); ctx.lineTo(left + size, size / 2)
            ctx.stroke()
    else:
        canvas.width, canvas.height = g.W, g.H
        ctx.drawImage(s["card_canvas"], 0, 0)
        b = s["borders"]
        ctx.strokeStyle, ctx.lineWidth = "#ff00c8", 2
        ctx.beginPath()
        for x in (b["l"], g.W - b["r"]):
            ctx.moveTo(x, 0); ctx.lineTo(x, g.H)
        for y in (b["t"], g.H - b["b"]):
            ctx.moveTo(0, y); ctx.lineTo(g.W, y)
        ctx.stroke()


def pointer_xy(e):
    r = canvas.getBoundingClientRect()
    return ((e.clientX - r.left) * canvas.width / r.width,
            (e.clientY - r.top) * canvas.height / r.height)


def down(e):
    global drag
    s = state[side]
    if s["photo"] is None or s["card"] is not None:
        return
    x, y = pointer_xy(e)
    d = [((px - x)**2 + (py - y)**2)**.5 for px, py in s["corners"]]
    i = min(range(4), key=d.__getitem__)
    if d[i] < canvas.width * .12:
        drag = i
        canvas.setPointerCapture(e.pointerId)
        draw()


def move(e):
    if drag is None:
        return
    x, y = pointer_xy(e)
    state[side]["corners"][drag] = [min(max(x, 0), canvas.width), min(max(y, 0), canvas.height)]
    draw()


def up(e):
    global drag
    drag = None
    draw()


def straighten(e):
    s = state[side]
    try:
        s["card"] = g.warp(s["img"], s["corners"])
    except np.linalg.LinAlgError:
        el("status").textContent = "Zet de 4 hoeken elk op een eigen plek."
        return
    s["card_canvas"] = rgb_to_canvas(s["card"])
    s["borders"] = g.find_borders(s["card"])
    el("status").textContent = ""
    render()


def redo(e):
    state[side]["card"] = None
    render()


def set_border(key, value):
    state[side]["borders"][key] = min(max(int(value), 1), 150)
    el(f"in_{key}").value = state[side]["borders"][key]
    el(f"val_{key}").textContent = f'{state[side]["borders"][key] / 10:.1f} mm'
    draw()
    results()


def build_sliders():
    for key, name in NAMES.items():
        row = document.createElement("div")
        row.className = "slider"
        row.innerHTML = (f'<label>{name} <span id="val_{key}"></span></label>'
                         f'<button id="min_{key}">−</button>'
                         f'<input type="range" id="in_{key}" min="1" max="150">'
                         f'<button id="plus_{key}">+</button>')
        el("sliders").appendChild(row)
        on(el(f"in_{key}"), "input", lambda e, k=key: set_border(k, e.target.value))
        on(el(f"min_{key}"), "click", lambda e, k=key: set_border(k, state[side]["borders"][k] - 1))
        on(el(f"plus_{key}"), "click", lambda e, k=key: set_border(k, state[side]["borders"][k] + 1))


def results():
    done = {s: g.centering(state[s]["borders"], s)
            for s in SIDES if state[s]["card"] is not None}
    el("result").hidden = not done
    if not done:
        return
    html = "<h2>Centering</h2>"
    for s, c in done.items():
        warn = " <em>grensgeval</em>" if c["close"] else ""
        html += (f'<div class="box"><b>{s.title()}kant</b>{warn}<br>'
                 f'<span class="big">L/R {c["lr"][0]}/{c["lr"][1]}</span><br>'
                 f'<span class="big">B/O {c["tb"][0]}/{c["tb"][1]}</span><br>'
                 f'Past bij: PSA {c["psa"]} · BGS {c["bgs"]}</div>')
    el("centering").innerHTML = html

    cen_psa = min(c["psa"] for c in done.values())
    cen_bgs = min(c["bgs"] for c in done.values())
    cond = [el(i).value for i in ("corners", "edges", "surface")]
    if all(cond):
        low = min(float(v) for v in cond)
        psa = int(min(cen_psa, low))
        bgs = min(cen_bgs, low)
        text = (f'<span class="big">PSA ≈ {psa}</span><br>'
                f'<span class="big">BGS ≈ {bgs:g}</span> (laagste subgrade)<br>'
                f'Subgrades: centering {cen_bgs:g}, hoeken {cond[0]}, '
                f'randen {cond[1]}, oppervlak {cond[2]}')
    else:
        text = (f'Maximaal op basis van centering: <b>PSA {cen_psa}</b> · <b>BGS {cen_bgs:g}</b><br>'
                'Vul hoeken, randen en oppervlak in voor een totaalinschatting.')
    if len(done) < 2:
        text += "<br><em>Nog maar één kant gemeten.</em>"
    el("grade").innerHTML = text

    hint = ""
    if state["achter"]["card"] is not None:
        w = g.whitening(state["achter"]["card"])
        hint = (f'Witte pixels achterkant: hoeken {w["hoeken"]:.1f}%, randen {w["randen"]:.1f}%. '
                'Alleen een aandachtspunt: glans telt ook mee. Kijk zelf na.')
    el("whitening").textContent = hint


def render():
    s = state[side]
    for name in SIDES:
        el(f"tab_{name}").className = "active" if name == side else ""
    el("straighten").hidden = s["photo"] is None or s["card"] is not None
    el("adjust").hidden = s["card"] is None
    el("help").textContent = (
        "Maak een foto recht van boven, op een effen contrasterende ondergrond." if s["photo"] is None
        else "Sleep de 4 cirkels precies op de (denkbeeldige, scherpe) hoeken van de kaart." if s["card"] is None
        else "Zet de 4 roze lijnen op de binnenkant van de kaartrand.")
    if s["card"] is not None:
        for key in NAMES:
            set_border(key, s["borders"][key])
    draw()
    results()


def choose(name):
    global side, drag
    side, drag = name, None
    el("status").textContent = ""
    render()


def reset(e):
    for s in SIDES:
        state[s] = empty()
    for i in ("corners", "edges", "surface"):
        el(i).value = ""
    choose("voor")


def setup():
    build_sliders()
    options = '<option value="">–</option>' + "".join(
        f'<option>{v / 2:g}</option>' for v in range(20, 1, -1))
    for i in ("corners", "edges", "surface"):
        el(i).innerHTML = options
        on(el(i), "change", lambda e: results())
    for i in ("camera", "library"):
        on(el(i), "change", load)
    for name in SIDES:
        on(el(f"tab_{name}"), "click", lambda e, n=name: choose(n))
    on(canvas, "pointerdown", down)
    on(canvas, "pointermove", move)
    on(canvas, "pointerup", up)
    on(canvas, "pointercancel", up)
    on(el("straighten"), "click", straighten)
    on(el("redo"), "click", redo)
    on(el("reset"), "click", reset)
    el("loading").hidden = True
    el("app").hidden = False
    render()


setup()
