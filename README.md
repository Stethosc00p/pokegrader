# Pokemon Grader

Meet de centering van een kaart en geeft een PSA/BGS-inschatting. Persoonlijk gebruik.

## Bestanden
- `index.html`    scherm en opmaak
- `main.py`       bediening (camera, slepen, sliders, uitslag)
- `grading.py`    rekenkern (hoeken, rechttrekken, centering, normen)
- `pyscript.toml` vertelt PyScript welke pakketten en bestanden nodig zijn

## Optie A: snel proberen via je pc (zelfde wifi)
1. Installeer Python op je pc.
2. Open een terminal in deze map: `python -m http.server 8000`
   (Windows: sta Python toe door de firewall, alleen op privénetwerken.)
3. Zoek het IP-adres van je pc (`ipconfig` of `ifconfig`).
4. Open op je iPhone in Safari: `http://<ip-van-pc>:8000`

Je pc moet hierbij aan staan. De iPhone heeft ook internet nodig (PyScript en numpy
worden van internet geladen).

## Optie B: altijd beschikbaar via GitHub Pages (aanbevolen)
1. Maak op github.com een repository, bv. `pokegrader` (gratis account: public).
2. Upload de 4 bestanden in de hoofdmap.
3. Settings > Pages > Deploy from a branch > `main` / `(root)` > Save.
4. Open na een minuut `https://<gebruikersnaam>.github.io/pokegrader/` in Safari.
5. Deelknop > Zet op beginscherm.

De code is dan openbaar; je foto's niet: die verlaten je telefoon niet.

## Goede foto's
- Kaart uit de sleeve, op een effen donkere mat ondergrond.
- Recht van boven, hele kaart in beeld met wat ruimte eromheen.
- Egaal licht, geen flits.

## Beperkingen
- Controleer altijd de 4 hoeken en de 4 lijnen; het automatische voorstel kan fout zijn,
  vooral bij full art en op de achterkant.
- Een bolle of kromme kaart geeft meetfouten.
- Hoeken, randen en oppervlak beoordeel je zelf.
- Normen staan in `grading.py` (`PSA` en `BGS`), stand december 2026.
- Werkt niet gegarandeerd zonder internet.
