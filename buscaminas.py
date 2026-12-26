#!/usr/bin/env python3
"""Genera buscaminas.svg: partidas de buscaminas que se juegan solas.

Cada día salen partidas nuevas. El resultado depende solo de la fecha, así que
no hace falta guardar ningún historial: el marcador se calcula cada vez.

    python3 buscaminas.py                  # partidas de hoy
    python3 buscaminas.py --dia 3          # partidas de otro día (0 = primer día)
    python3 buscaminas.py --salida x.svg   # otro archivo de salida

Solo usa la biblioteca estándar de Python.
"""
import argparse
import datetime
import random
from math import comb

# ---------------------------------------------------------------- ajustes
INICIO = datetime.date(2026, 12, 26)  # día 0 del marcador
PARTIDAS_POR_DIA = 4
UNA_VICTORIA_CADA = 20
VELOCIDAD = 0.9                       # 1 = normal, menos = más lento

LADO = 9
MINAS = 10
CELDAS = LADO * LADO

VECINAS = [
    [f * LADO + c
     for f in range(i // LADO - 1, i // LADO + 2)
     for c in range(i % LADO - 1, i % LADO + 2)
     if 0 <= f < LADO and 0 <= c < LADO and f * LADO + c != i]
    for i in range(CELDAS)
]


def nombre(i):
    return "ABCDEFGHI"[i % LADO] + str(i // LADO + 1)


def distancia(a, b):
    return max(abs(a // LADO - b // LADO), abs(a % LADO - b % LADO))


# ---------------------------------------------------------------- lógica
def riesgos(abiertas, numeros):
    """Probabilidad exacta de mina de cada casilla cerrada.

    Solo mira lo que vería un jugador: los números ya abiertos y el total de
    minas. Cuenta todas las distribuciones de minas compatibles.
    """
    cerradas = [i for i in range(CELDAS) if i not in abiertas]
    reglas = []
    for i in abiertas:
        tocadas = frozenset(v for v in VECINAS[i] if v not in abiertas)
        if tocadas:
            reglas.append((tocadas, numeros[i]))

    # Las casillas que comparten números se analizan juntas.
    grupos = []
    for tocadas, n in reglas:
        juntos = [g for g in grupos if g[0] & tocadas]
        grupos = [g for g in grupos if not g[0] & tocadas]
        grupos.append((set(tocadas).union(*(g[0] for g in juntos)),
                       [r for g in juntos for r in g[1]] + [(tocadas, n)]))

    analizados = [_contar(sorted(celdas), rs) for celdas, rs in grupos]
    borde = set().union(*(g[0] for g in grupos)) if grupos else set()
    lejos = [i for i in cerradas if i not in borde]

    def combinar(lista):
        total = {0: 1}
        for formas, _ in lista:
            nuevo = {}
            for a, x in total.items():
                for b, y in formas.items():
                    nuevo[a + b] = nuevo.get(a + b, 0) + x * y
            total = nuevo
        return total

    def cierre(k, n_lejos, minas):
        return comb(n_lejos, minas - k) if 0 <= minas - k <= n_lejos else 0

    todas = combinar(analizados)
    total = sum(x * cierre(k, len(lejos), MINAS) for k, x in todas.items())
    p = {}
    for j, (_, con_mina) in enumerate(analizados):
        resto = combinar(analizados[:j] + analizados[j + 1:])
        for celda, formas in con_mina.items():
            p[celda] = sum(x * y * cierre(a + b, len(lejos), MINAS)
                           for a, x in formas.items()
                           for b, y in resto.items()) / total
    if lejos:
        con = sum(x * cierre(k, len(lejos) - 1, MINAS - 1) for k, x in todas.items())
        for celda in lejos:
            p[celda] = con / total
    return p


def _contar(celdas, reglas):
    """Cuenta las formas de poner minas en un grupo, según cuántas use."""
    de_celda = {c: [k for k, (t, _) in enumerate(reglas) if c in t] for c in celdas}
    # Orden que cierra reglas cuanto antes, para descartar ramas rápido.
    orden, vistas = [], set()
    for t, _ in reglas:
        for c in sorted(t):
            if c not in vistas:
                vistas.add(c)
                orden.append(c)
    faltan = [n for _, n in reglas]
    libres = [len(t) for t, _ in reglas]
    formas, con_mina, puestas = {}, {c: {} for c in celdas}, []

    def probar(pos):
        if pos == len(orden):
            k = len(puestas)
            formas[k] = formas.get(k, 0) + 1
            for c in puestas:
                con_mina[c][k] = con_mina[c].get(k, 0) + 1
            return
        c = orden[pos]
        for mina in (0, 1):
            if mina and len(puestas) >= MINAS:
                continue
            for r in de_celda[c]:
                libres[r] -= 1
                faltan[r] -= mina
            if all(0 <= faltan[r] <= libres[r] for r in de_celda[c]):
                if mina:
                    puestas.append(c)
                probar(pos + 1)
                if mina:
                    puestas.pop()
            for r in de_celda[c]:
                libres[r] += 1
                faltan[r] += mina

    probar(0)
    return formas, con_mina


def abrir(i, minas, numeros, abiertas):
    """Abre una casilla y, si es un 0, sus vecinas. Devuelve anillos."""
    anillos, actual, vistas = [], [i], {i}
    while actual:
        anillos.append(actual)
        siguiente = []
        for c in actual:
            if numeros[c] == 0:
                for v in VECINAS[c]:
                    if v not in vistas and v not in abiertas:
                        vistas.add(v)
                        siguiente.append(v)
        actual = siguiente
    abiertas |= vistas
    return anillos


def intentar(rng):
    """Juega un tablero al azar. Devuelve None si no llega a un 50/50 final."""
    inicio = rng.randrange(CELDAS)
    posibles = [i for i in range(CELDAS) if i != inicio and i not in VECINAS[inicio]]
    minas = set(rng.sample(posibles, MINAS))
    numeros = [sum(v in minas for v in VECINAS[i]) for i in range(CELDAS)]

    abiertas, banderas = set(), set()
    jugadas = [("abrir", inicio, abrir(inicio, minas, numeros, abiertas))]
    donde, seguras, peligrosas = inicio, set(), set()
    while True:
        seguras -= abiertas
        if not seguras and not peligrosas:
            p = riesgos(abiertas, numeros)
            seguras = {i for i, x in p.items() if x == 0}
            peligrosas = {i for i, x in p.items() if x == 1} - banderas
            if not seguras and not peligrosas:
                break
        cerca = min(distancia(donde, i) for i in seguras | peligrosas)
        donde = rng.choice(sorted(i for i in seguras | peligrosas
                                  if distancia(donde, i) == cerca))
        if donde in seguras:
            jugadas.append(("abrir", donde, abrir(donde, minas, numeros, abiertas)))
        else:
            peligrosas.discard(donde)
            banderas.add(donde)
            jugadas.append(("marcar", donde))

    dudosas = sorted(i for i in range(CELDAS) if i not in abiertas | banderas)
    if len(dudosas) != 2:
        return None
    elegida = rng.choice(dudosas)
    return {"minas": minas, "numeros": numeros, "jugadas": jugadas,
            "dudosas": dudosas, "elegida": elegida, "gana": elegida not in minas}


def toca_ganar(n):
    """Una victoria en cada bloque de partidas, en una posición al azar."""
    bloque, pos = divmod(n, UNA_VICTORIA_CADA)
    return pos == random.Random(f"victoria-{bloque}").randrange(UNA_VICTORIA_CADA)


def partida(n):
    """Partida número n: siempre la misma para el mismo número."""
    rng = random.Random(f"buscaminas-{n}")
    while True:
        p = intentar(rng)
        if p and p["gana"] == toca_ganar(n) and 18 <= len(p["jugadas"]) <= 34:
            return p


# ---------------------------------------------------------------- dibujo
ANCHO, ALTO = 850, 392
TAM = 32
BX, BY = 50, 76          # esquina del tablero
PX, PX2 = 372, 820       # panel derecho
LINEAS, ALTO_LINEA, LOG_Y = 7, 25, 100

FONDO, BORDE, TEXTO, GRIS = "#0d1117", "#30363d", "#e6edf3", "#8b949e"
VERDE, AZUL, AMBAR, ROJO = "#3fb950", "#58a6ff", "#e3b341", "#ff7b72"
COLOR_NUM = [None, AZUL, VERDE, ROJO, "#bc8cff", "#ffa657", "#39c5cf", TEXTO, GRIS]


def xy(i):
    return BX + i % LADO * TAM, BY + i // LADO * TAM


def texto(x, y, s, color, extra=""):
    s = s.replace("&", "&amp;").replace("<", "&lt;")
    return (f'<text x="{x:g}" y="{y:g}" fill="{color}" textLength="{len(s) * 9.6:.1f}" '
            f'lengthAdjust="spacingAndGlyphs"{extra}>{s}</text>')


class Animacion:
    """Reúne lo que aparece en cada momento y lo convierte en CSS."""

    def __init__(self):
        self.t = 0.0
        self.tramos = {}     # (desde, hasta) -> clase
        self.cursor = []     # (tiempo, x, y)
        self.temblores = []
        self.reglas = []

    def clase(self, desde, hasta):
        clave = (round(desde, 3), round(hasta, 3))
        return self.tramos.setdefault(clave, f"a{len(self.tramos)}")

    def grupo(self, desde, hasta, contenido):
        return f'<g class="v {self.clase(desde, hasta)}">{contenido}</g>'

    def mover(self, i, duracion):
        x, y = xy(i)
        if self.cursor:
            self.cursor.append((self.t, *self.cursor[-1][1:]))
        self.t += duracion
        self.cursor.append((self.t, x, y))

    def css(self):
        def pc(t):
            return f"{min(100, t / self.t * 100):.3f}".rstrip("0").rstrip(".") + "%"

        dura = self.t / VELOCIDAD
        r = [f".v{{animation:{dura:.2f}s step-end infinite}}"]
        for (a, b), c in self.tramos.items():
            pasos = "" if a <= 0 else "0%{visibility:hidden}"
            pasos += f"{pc(a)}{{visibility:visible}}"
            if b < self.t - 0.001:
                pasos += f"{pc(b)}{{visibility:hidden}}"
            r.append(f".{c}{{animation-name:{c}}}@keyframes {c}{{{pasos}}}")

        r.append(f".cur{{animation:cur {dura:.2f}s ease-in-out infinite}}@keyframes cur{{")
        r.append("".join(f"{pc(t)}{{transform:translate({x}px,{y}px)}}"
                         for t, x, y in [(0, *self.cursor[-1][1:]), *self.cursor]))
        r.append("}")

        quieto = "{transform:none}"
        r.append(f".tab{{animation:tab {dura:.2f}s linear infinite}}@keyframes tab{{0%{quieto}")
        for t in self.temblores:
            r.append(pc(t) + quieto)
            for k, d in enumerate((-6, 5, -4, 3, -2), 1):
                r.append(f"{pc(t + k * .06)}{{transform:translateX({d}px)}}")
            r.append(pc(t + .36) + quieto)
        r.append(f"100%{quieto}}}")

        for clase, puntos in self.reglas:
            r.append(f".{clase}{{transform:translateY({puntos[-1][1]}px);"
                     f"animation:{clase} {dura:.2f}s linear infinite}}@keyframes {clase}{{0%{quieto}")
            previo = 0
            for t, y in puntos:
                r.append(f"{pc(t)}{{transform:translateY({previo}px)}}"
                         f"{pc(t + .12)}{{transform:translateY({y}px)}}")
                previo = y
            r.append(f"100%{{transform:translateY({previo}px)}}}}")
        return "".join(r)


def dibujar_partida(an, orden, numero, marcador):
    """Devuelve (tablero, panel) de una partida y avanza el reloj."""
    juego = partida(numero)
    t0 = an.t
    tablero, log, riesgo = [], [], []   # con tiempos; se cierran al final

    def anotar(marca, s, color, dato=""):
        log.append((an.t, marca, s, color, dato))

    def casillas_abiertas(anillos):
        for k, anillo in enumerate(anillos):
            dibujo = ""
            for i in anillo:
                x, y = xy(i)
                n = juego["numeros"][i]
                dibujo += f'<use href="#o" x="{x}" y="{y}"/>'
                if n:
                    dibujo += f'<text class="n" x="{x + 16}" y="{y + 22}" fill="{COLOR_NUM[n]}">{n}</text>'
            tablero.append((an.t + k * .07, None, dibujo))

    anotar("[*]", f"Escaneando red de {CELDAS} nodos...", GRIS)
    riesgo.append((t0, 0, VERDE, "0%"))
    donde = None
    for jugada in juego["jugadas"]:
        tipo, i = jugada[:2]
        lejos = distancia(donde, i) if donde is not None else 4
        an.mover(i, .16 + .05 * lejos if donde is not None else .7)
        donde = i
        an.t += .1
        x, y = xy(i)
        if tipo == "abrir":
            casillas_abiertas(jugada[2])
            otras = sum(map(len, jugada[2])) - 1
            s = f"{nombre(i)} segura" + (f" (+{otras} nodos)" if otras else "")
            anotar("[+]", s, VERDE, "riesgo: 0%")
            an.t += .16 + min(.5, .07 * len(jugada[2]))
        else:
            tablero.append((an.t, None, f'<use href="#b" x="{x}" y="{y}"/>'))
            anotar("[!]", f"{nombre(i)} amenaza marcada", "#ffa657", "riesgo: 100%")
            an.t += .2

    # El 50/50: la lógica ya no alcanza.
    a, b = juego["dudosas"]
    elegida = juego["elegida"]
    an.t += .35
    duda = an.t
    anotar("[?]", f"Quedan 2 nodos: {nombre(a)} y {nombre(b)}", AMBAR)
    riesgo.append((an.t, 50, AMBAR, "50%"))
    an.t += .7
    anotar("[?]", "La lógica no alcanza", AMBAR, "riesgo: 50%")
    otra = a if elegida == b else b
    for i, pausa in ((elegida, .55), (otra, .6), (elegida, .35), (otra, .3)):
        an.mover(i, .3)
        an.t += pausa
    an.mover(elegida, .3)
    anotar("[?]", f"Me la juego por {nombre(elegida)}...", AMBAR)
    an.t += 1.1
    fin_duda = an.t
    for i in (a, b):
        x, y = xy(i)
        tablero.append((duda, fin_duda, f'<use href="#d" x="{x}" y="{y}"/>'))

    marco = f'<rect x="{BX - 3}" y="{BY - 3}" width="{LADO * TAM + 6}" height="{LADO * TAM + 6}" rx="5" fill="none" stroke="%s" stroke-width="2"/>'
    if juego["gana"]:
        casillas_abiertas([[elegida]])
        x, y = xy(otra)
        tablero.append((an.t, None, f'<use href="#b" x="{x}" y="{y}"/>'))
        for k, i in enumerate(sorted(juego["minas"], key=lambda m: distancia(m, elegida))):
            x, y = xy(i)
            tablero.append((an.t + .1 + k * .07, None, f'<use href="#s" x="{x}" y="{y}"/>'))
        tablero.append((an.t, None, marco % VERDE))
        riesgo.append((an.t, 0, VERDE, "0%"))
        anotar("[+]", f"{nombre(elegida)} segura", VERDE, "¡por suerte!")
        an.t += .7
        anotar("[+]", f"Red asegurada: {MINAS}/{MINAS} amenazas", VERDE)
        cierre = "Buscando otra red..."
    else:
        an.temblores.append(an.t)
        x, y = xy(elegida)
        tablero.append((an.t, None, f'<use href="#x" x="{x}" y="{y}"/><use href="#m" x="{x}" y="{y}"/>' + marco % "#f85149"))
        x, y = xy(otra)
        tablero.append((an.t + .15, None, f'<use href="#o" x="{x}" y="{y}"/><text class="n" x="{x + 16}" y="{y + 22}" fill="{COLOR_NUM[juego["numeros"][otra]] or GRIS}">{juego["numeros"][otra] or ""}</text>'))
        for i in juego["minas"] - {elegida}:
            x, y = xy(i)
            tablero.append((an.t + .12 + .07 * distancia(i, elegida), None,
                            f'<use href="#o" x="{x}" y="{y}"/><use href="#m" x="{x}" y="{y}"/>'))
        riesgo.append((an.t, 100, "#f85149", "100%"))
        anotar("[x]", f"Brecha detectada en {nombre(elegida)}", ROJO)
        an.t += .7
        cierre = "Reiniciando..."
    final = an.t - .7
    an.t += 1.1
    anotar("[*]", cierre, GRIS)
    an.t += 1.6
    fin = an.t

    # ---- se arma el dibujo, ahora que se sabe cuándo termina la partida
    por_momento = {}
    for desde, hasta, dibujo in tablero:
        por_momento.setdefault((round(desde, 3), hasta or fin), []).append(dibujo)
    salida_tablero = "".join(an.grupo(d, h, "".join(v))
                             for (d, h), v in sorted(por_momento.items()))

    lineas, puntos = "", []
    for k, (t, marca, s, color, dato) in enumerate(log):
        y = LOG_Y + 18 + k * ALTO_LINEA
        linea = texto(PX, y, marca, color) + texto(PX + 38.4, y, s, TEXTO if marca == "[+]" else color)
        if dato:
            linea += texto(PX2 - len(dato) * 9.6, y, dato, GRIS)
        lineas += an.grupo(t, fin, linea)
        if k >= LINEAS:
            puntos.append((t, -(k - LINEAS + 1) * ALTO_LINEA))
    an.reglas.append((f"r{orden}", puntos))
    panel = f'<g clip-path="url(#log)"><g class="r{orden}">{lineas}</g></g>'

    # Sin animación (accesibilidad) solo queda a la vista el estado final.
    def por_tramos(tramos):
        r = ""
        for k, (t, dibujo) in enumerate(tramos):
            ultimo = k == len(tramos) - 1
            g = an.grupo(t, fin if ultimo else tramos[k + 1][0], dibujo)
            r += g if ultimo else f'<g class="q">{g}</g>'
        return r

    y = 312
    panel += por_tramos([
        (t, f'<rect x="446" y="{y - 11}" width="{max(3, 3.1 * v):g}" height="12" rx="2" fill="{c}"/>'
            + texto(PX2 - len(s) * 9.6, y, s, c))
        for t, v, c, s in riesgo])

    def fila(m):
        return "".join(
            texto(x, 350, str(v), c) for x, v, c in
            ((468, m[0], TEXTO), (631.2, m[1], VERDE), (784.8, m[2], ROJO)))

    antes = tuple(marcador)
    marcador[0] += 1
    marcador[1 if juego["gana"] else 2] += 1
    panel += por_tramos([(t0, fila(antes)), (final, fila(marcador))])
    s = f"partida #{numero + 1}"
    panel += an.grupo(t0, fin, texto(PX2 - len(s) * 9.6, 80, s, GRIS))
    return f'<g class="j{orden}">{salida_tablero}</g>', f'<g class="j{orden}">{panel}</g>'


DIBUJOS = f"""<defs>
<clipPath id="log"><rect x="{PX}" y="{LOG_Y}" width="{PX2 - PX + 2}" height="{LINEAS * ALTO_LINEA}"/></clipPath>
<clipPath id="tab"><rect x="{BX - 2}" y="{BY - 2}" width="{LADO * TAM + 4}" height="{LADO * TAM + 4}"/></clipPath>
<g id="c"><rect x="1" y="1" width="30" height="30" rx="4" fill="#21262d"/><path d="M4 2.5H28" stroke="#3d444d" stroke-linecap="round"/></g>
<g id="o"><rect x="1" y="1" width="30" height="30" rx="4" fill="#0d1117"/><rect x="1.5" y="1.5" width="29" height="29" rx="3.5" fill="#11161d" stroke="#1c2128"/></g>
<g id="b"><path d="M12 7V25M9 25H16" stroke="#8b949e" stroke-width="2" stroke-linecap="round"/><path d="M13 7L24 12L13 17Z" fill="#ffa657"/></g>
<g id="d"><rect x="1.5" y="1.5" width="29" height="29" rx="3.5" fill="#3b2f12" stroke="#e3b341"/><text class="n" x="16" y="22" fill="#e3b341">?</text></g>
<g id="m"><path d="M16 6V26M6 16H26M9 9L23 23M23 9L9 23" stroke="#e6edf3" stroke-width="2" stroke-linecap="round"/><circle cx="16" cy="16" r="6.5" fill="#e6edf3"/><circle cx="14" cy="14" r="1.8" fill="#0d1117"/></g>
<rect id="x" x="1" y="1" width="30" height="30" rx="4" fill="#da3633"/>
<rect id="s" x="1.5" y="1.5" width="29" height="29" rx="3.5" fill="#3fb950" fill-opacity=".18" stroke="#3fb950"/>
</defs>"""


def generar(dia):
    primera = dia * PARTIDAS_POR_DIA
    victorias = sum(toca_ganar(n) for n in range(primera))
    marcador = [primera, victorias, primera - victorias]
    an = Animacion()
    tableros, paneles = zip(*(dibujar_partida(an, k, primera + k, marcador)
                              for k in range(PARTIDAS_POR_DIA)))
    an.cursor.append((an.t, *an.cursor[-1][1:]))  # queda quieto hasta el final

    fijo = "".join(f'<use href="#c" x="{xy(i)[0]}" y="{xy(i)[1]}"/>' for i in range(CELDAS))
    guias = "".join(
        f'<text class="g" x="{BX + k * TAM + 16}" y="{BY - 9}">{"ABCDEFGHI"[k]}</text>'
        f'<text class="g" x="{BX - 14}" y="{BY + k * TAM + 21}">{k + 1}</text>' for k in range(LADO))
    ocultas = ",".join(f".j{k}" for k in range(1, PARTIDAS_POR_DIA))
    estilo = (an.css()
              + ".n{font-weight:700;font-size:17px;text-anchor:middle}"
              + f".g{{font-size:12px;text-anchor:middle;fill:#6e7681}}"
              + "@media (prefers-reduced-motion:reduce){*{animation:none!important}"
              + f"{ocultas},.q,.cur{{display:none}}}}")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="{ALTO}" viewBox="0 0 {ANCHO} {ALTO}" role="img" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace" font-size="16">
<title>Buscaminas que se juega solo, ambientado como un escaneo de red</title>
<style>{estilo}</style>
{DIBUJOS}
<rect x=".5" y=".5" width="{ANCHO - 1}" height="{ALTO - 1}" rx="10" fill="{FONDO}" stroke="{BORDE}"/>
<path d="M1 40H{ANCHO - 1}" stroke="{BORDE}"/>
<circle cx="24" cy="20" r="6" fill="#ff5f56"/><circle cx="44" cy="20" r="6" fill="#ffbd2e"/><circle cx="64" cy="20" r="6" fill="#27c93f"/>
<text x="{ANCHO / 2}" y="25" fill="{GRIS}" font-size="13" text-anchor="middle">carlos@github: ~/buscaminas</text>
{guias}
<g class="tab">{fijo}{"".join(tableros)}
<g clip-path="url(#tab)"><g class="cur"><path d="M16 -300V0M16 32V332M-300 16H0M32 16H332" stroke="{AZUL}" stroke-opacity=".22"/><path d="M0 9V3Q0 0 3 0H9M23 0H29Q32 0 32 3V9M32 23V29Q32 32 29 32H23M9 32H3Q0 32 0 29V23" fill="none" stroke="{AZUL}" stroke-width="2.5"/></g></g></g>
{texto(PX, 80, "$", VERDE)}{texto(PX + 19.2, 80, "./escanear --auto", TEXTO)}
{texto(PX, 312, "Riesgo", GRIS)}<rect x="446" y="301" width="310" height="12" rx="2" fill="#21262d"/>
{texto(PX, 350, "Partidas", GRIS)}{texto(525.6, 350, "Victorias", GRIS)}{texto(688.8, 350, "Derrotas", GRIS)}
{"".join(paneles)}
</svg>
"""


def main():
    ap = argparse.ArgumentParser(description="Genera el buscaminas animado del perfil")
    ap.add_argument("--dia", type=int, help="día a generar (0 = primer día); por defecto, hoy")
    ap.add_argument("--salida", default="buscaminas.svg")
    args = ap.parse_args()
    dia = args.dia
    if dia is None:
        dia = max(0, (datetime.datetime.now(datetime.timezone.utc).date() - INICIO).days)
    svg = generar(dia)
    with open(args.salida, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{args.salida}: día {dia}, {len(svg.encode()) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
