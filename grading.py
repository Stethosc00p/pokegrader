"""Rekenkern: alleen numpy, dus ook los op een pc te testen."""
import numpy as np

# Rechtgetrokken kaart: 63 x 88 mm op 10 pixels per mm
W, H = 630, 880

# Centeringgrenzen: grootste deel van de verhouding, in %.
# PSA: (grade, voorkant, achterkant)
PSA = [(10, 55, 75), (9, 60, 90), (8, 65, 90), (7, 70, 90),
       (6, 80, 90), (5, 85, 90), (3, 90, 90), (1, 100, 100)]
# BGS: (grade, voor slechtste as, voor beste as, achterkant)
BGS = [(10, 50, 50, 55), (9.5, 55, 50, 60), (9, 55, 55, 70), (8, 60, 60, 80),
       (7, 65, 65, 90), (6, 70, 70, 95), (5, 75, 75, 95), (4, 80, 80, 100),
       (3, 85, 85, 100), (2, 90, 90, 100), (1, 100, 100, 100)]


# ---------- Kaart vinden en rechttrekken ----------
def find_corners(img):
    """Voorstel voor de 4 hoeken (LB, RB, RO, LO) in een RGB-foto."""
    h, w = img.shape[:2]
    fallback = [[w * .1, h * .1], [w * .9, h * .1], [w * .9, h * .9], [w * .1, h * .9]]
    step = max(1, max(h, w) // 500)
    small = img[::step, ::step].astype(np.float32)
    border = np.concatenate([small[:5].reshape(-1, 3), small[-5:].reshape(-1, 3),
                             small[:, :5].reshape(-1, 3), small[:, -5:].reshape(-1, 3)])
    dist = np.linalg.norm(small - np.median(border, axis=0), axis=2)
    noise = np.percentile(np.linalg.norm(border - np.median(border, axis=0), axis=1), 95)
    mask = dist > max(35.0, noise * 1.5)
    # losse ruispixels weghalen
    for _ in range(2):
        m = mask.copy()
        m[1:] &= mask[:-1]
        m[:-1] &= mask[1:]
        m[:, 1:] &= mask[:, :-1]
        m[:, :-1] &= mask[:, 1:]
        mask = m
    ys, xs = np.nonzero(mask)
    if len(xs) < 0.1 * mask.size:
        return fallback
    s, d = xs + ys, xs - ys
    idx = [s.argmin(), d.argmax(), s.argmax(), d.argmin()]
    rough = np.array([[xs[i] * step, ys[i] * step] for i in idx], float)
    bg = np.median(border, axis=0)
    return _refine(img, rough, bg, max(35.0, noise * 1.5)) or rough.tolist()


def _refine(img, rough, bg, thr):
    """Past een rechte lijn op elke zijde en snijdt die lijnen.

    Nodig omdat de echte hoeken van een kaart rond zijn: de buitenste
    pixel van een hoek ligt binnen de kaart.
    """
    h, w = img.shape[:2]
    reach = int(0.025 * max(h, w))
    offsets = np.arange(-reach, reach + 1)  # negatief = buiten de kaart
    centre = rough.mean(axis=0)
    lines = []
    for i in range(4):
        a, b = rough[i], rough[(i + 1) % 4]
        along = (b - a) / (np.linalg.norm(b - a) + 1e-9)
        inward = np.array([-along[1], along[0]])
        if np.dot(centre - a, inward) < 0:
            inward = -inward
        base = a + np.linspace(.15, .85, 60)[:, None] * (b - a)
        pts = base[:, None, :] + offsets[None, :, None] * inward
        x = np.clip(np.rint(pts[..., 0]).astype(int), 0, w - 1)
        y = np.clip(np.rint(pts[..., 1]).astype(int), 0, h - 1)
        card = np.linalg.norm(img[y, x].astype(np.float32) - bg, axis=2) > thr
        first = card.argmax(axis=1)
        ok = card.any(axis=1) & (first > 0)
        if ok.sum() < 20:
            return None
        # grens ligt een halve pixel voor het eerste kaartpunt
        hit = base[ok] + (offsets[first[ok]] - .5)[:, None] * inward + .5
        keep = np.ones(len(hit), bool)
        for _ in range(3):  # uitschieters weglaten
            mean = hit[keep].mean(axis=0)
            normal = np.linalg.svd(hit[keep] - mean)[2][1]
            err = np.abs((hit - mean) @ normal)
            keep = err <= max(1.5, 2.5 * np.median(err))
        lines.append((normal, float(normal @ mean)))
    corners = []
    for i in range(4):
        (n1, c1), (n2, c2) = lines[i - 1], lines[i]
        m = np.array([n1, n2])
        if abs(np.linalg.det(m)) < .2:
            return None
        p = np.linalg.solve(m, [c1, c2])
        if np.linalg.norm(p - rough[i]) > 2 * reach:
            return None
        corners.append([float(p[0]), float(p[1])])
    return corners


def warp(img, corners):
    """Perspectiefcorrectie van de 4 hoeken naar een rechte kaart van W x H."""
    dst = [(0, 0), (W, 0), (W, H), (0, H)]
    A, b = [], []
    for (u, v), (x, y) in zip(dst, corners):
        A.append([u, v, 1, 0, 0, 0, -u * x, -v * x]); b.append(x)
        A.append([0, 0, 0, u, v, 1, -u * y, -v * y]); b.append(y)
    m = np.append(np.linalg.solve(np.array(A, float), np.array(b, float)), 1).reshape(3, 3)
    u, v = np.meshgrid(np.arange(W) + .5, np.arange(H) + .5)
    p = m @ np.stack([u.ravel(), v.ravel(), np.ones(u.size)])
    x = np.clip(p[0] / p[2] - .5, 0, img.shape[1] - 1.001)
    y = np.clip(p[1] / p[2] - .5, 0, img.shape[0] - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    top = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    bot = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    return (top * (1 - fy) + bot * fy + .5).astype(np.uint8).reshape(H, W, 3)


# ---------- Centering ----------
def _first_edge(strip):
    """strip: (positie langs de rand, diepte vanaf de rand, RGB)."""
    diff = np.linalg.norm(np.diff(strip.astype(np.float32), axis=1), axis=2)
    profile = np.median(diff, axis=0)
    lo, hi = 8, 85  # zoek tussen 0,8 en 8,5 mm vanaf de rand
    part = profile[lo:hi]
    if part.max() < 4:
        return 30       # geen duidelijke lijn: standaard 3 mm
    i = int(np.argmax(part > 0.5 * part.max()))
    while i + 1 < len(part) and part[i + 1] > part[i]:
        i += 1
    return lo + i + 1


def find_borders(card):
    """Voorstel voor de randbreedtes in pixels: links, rechts, boven, onder."""
    rows = card[int(H * .2):int(H * .8)]
    cols = card[:, int(W * .2):int(W * .8)].transpose(1, 0, 2)
    return {"l": _first_edge(rows), "r": _first_edge(rows[:, ::-1]),
            "t": _first_edge(cols), "b": _first_edge(cols[:, ::-1])}


def ratio(a, b):
    """Verhouding als hele percentages, bv. (54, 46)."""
    p = int(100 * a / (a + b) + .5)
    return p, 100 - p


def centering(borders, side):
    lr = ratio(borders["l"], borders["r"])
    tb = ratio(borders["t"], borders["b"])
    worst, best = max(max(lr), max(tb)), min(max(lr), max(tb))
    back = side == "achter"
    psa = next(g for g, f, bk in PSA if worst <= (bk if back else f))
    bgs = next(g for g, fw, fb, bk in BGS
               if (worst <= bk if back else worst <= fw and best <= fb))
    limits = {bk if back else f for _, f, bk in PSA}
    close = any(abs(worst - x) <= 1 for x in limits if x < 100)
    return {"lr": lr, "tb": tb, "worst": worst, "psa": psa, "bgs": bgs, "close": close}


# ---------- Witte slijtage op de blauwe achterkant (alleen een signaal) ----------
def whitening(card):
    """% witte pixels in de rand en in de hoeken van de achterkant."""
    yy, xx = np.mgrid[0:H, 0:W]
    r = 32  # hoekradius van ongeveer 3 mm
    dx = np.maximum(np.maximum(r - xx, xx - (W - 1 - r)), 0)
    dy = np.maximum(np.maximum(r - yy, yy - (H - 1 - r)), 0)
    depth = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy])
    inside = dx**2 + dy**2 <= (r - 4)**2
    band = inside & (depth >= 4) & (depth < 16)
    corner = ((xx < 60) | (xx >= W - 60)) & ((yy < 60) | (yy >= H - 60))
    c = card.astype(np.int16)
    white = (c.min(axis=2) > 140) & (c.max(axis=2) - c.min(axis=2) < 60)
    return {"randen": float(white[band & ~corner].mean() * 100),
            "hoeken": float(white[band & corner].mean() * 100)}
