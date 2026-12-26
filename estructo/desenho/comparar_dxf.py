"""Comparação do DXF do Estructo com o DXF de um app da família (P.6a5, tolerâncias propostas na seção 10 de
`docs/desenho/REFERENCIA-SAPATACALC.md`, D-149). Sem Qt.

Como compara:

1. Geometria. As entidades das camadas comparadas (no app, as `SAP-*` do mapa; no Estructo, os níveis do mapa,
   camadas `N239-...`, D-136) viram segmentos (linha; cada lado da polilinha, com o bulge), círculos (centro e raio)
   e arcos (centro, início, fim e raio). Assim uma
   polilinha de um lado casa com linhas soltas do outro. A camada não é comparada (seção 10), só a forma.
2. Vistas. A posição dos blocos na folha também não é comparada: os segmentos do app se agrupam em vistas (blocos
   separados por mais de `AFASTAMENTO_VISTAS_CM`), e cada vista é transladada para o Estructo pela translação mais
   votada entre os pontos dos dois lados (até `BUSCA_CM`). O deslocamento vai para o relatório como informação.
3. Casamento. Cada segmento e ponto do app casa com um do Estructo quando as pontas ficam a até `tol` (±0,1 cm), sem
   importar o sentido. O que sobra de cada lado vai para o relatório, agrupado pela camada de origem.
4. Textos e cotas. Conteúdo normalizado dos textos, MTEXT e textos impostos das cotas (`%%c` e `φ` viram `ø`) e
   valor medido das cotas, como multiconjuntos.
5. Fora da comparação: hachuras (preenchimento, seção 10). Entidade de outro tipo numa camada comparada vai para
   «Não comparado» e reprova a comparação, para que nada passe sem ser visto.

Diferença fora da tolerância é defeito do Estructo ou divergência registrada, nunca ajuste da referência.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

TOLERANCIA_CM = 0.1          # coordenadas, contorno, raios e cotas (seção 10)
TOLERANCIA_BULGE = 0.01      # arco de polilinha: tan(ângulo/4)
AFASTAMENTO_VISTAS_CM = 10.0  # vistas do app separadas por mais que isto são blocos distintos na folha
BUSCA_CM = 15.0              # maior deslocamento de uma vista entre as duas folhas

# camadas comparadas na aplicação de sapata (níveis de `sapata_desenho`; os croquis são os ferros do N220, de cantos
# vivos no formato da família, D-157 c)
CAMADAS_SAPATACALC = ("SAP-ARMADURA", "SAP-ARMADURA-SUP", "SAP-FORMA", "SAP-PILAR", "SAP-MAGRO", "SAP-TEXTOS")
NIVEIS_SAPATA = (239, 211, 212, 220, 221, 224, 253, 225, 254, 227, 250)   # 212: arranques tracejados (20/11/2026);
# 250: o pilar no corte (24/11/2026, branco na tela), a camada SAP-PILAR do app


@dataclass
class Diferenca:
    categoria: str
    so_no_app: list = field(default_factory=list)
    so_no_estructo: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.so_no_app and not self.so_no_estructo


@dataclass
class Relatorio:
    categorias: list = field(default_factory=list)       # Diferenca
    deslocamentos: list = field(default_factory=list)    # (caixa da vista no app, (dx, dy)) em cm

    @property
    def ok(self) -> bool:
        return all(d.ok for d in self.categorias)

    def texto(self) -> str:
        linhas = []
        for caixa, (dx, dy) in self.deslocamentos:
            if abs(dx) > TOLERANCIA_CM or abs(dy) > TOLERANCIA_CM:
                linhas.append(f"Vista do app em x {caixa[0]:.1f}..{caixa[2]:.1f}, y {caixa[1]:.1f}..{caixa[3]:.1f}: "
                              f"deslocada ({dx:+.1f}, {dy:+.1f}) cm na folha do Estructo (não comparado)")
        for d in self.categorias:
            if d.ok:
                linhas.append(f"{d.categoria}: igual")
                continue
            linhas.append(f"{d.categoria}: {len(d.so_no_app)} só no app, {len(d.so_no_estructo)} só no Estructo")
            linhas += [f"  app: {x}" for x in d.so_no_app]
            linhas += [f"  Estructo: {x}" for x in d.so_no_estructo]
        return "\n".join(linhas)


def nivel_da_camada(nome: str) -> int | None:
    """O número do nível de uma camada exportada pelo Estructo (`N239-Barras...`, D-136)."""
    m = re.match(r"^N(\d{3})-", nome)
    return int(m.group(1)) if m else None


def normalizar_texto(t: str) -> str:
    """O conteúdo comparável de um texto: `%%c` e `φ` viram `ø`, espaços repetidos viram um."""
    for s in ("%%c", "%%C", "φ", "Φ"):
        t = t.replace(s, "ø")
    return " ".join(t.split())


TIPOS_FORA = ("HATCH",)       # preenchimentos: o contorno e as cores não são comparados (seção 10)
TIPOS_TEXTO = ("TEXT", "MTEXT", "DIMENSION")   # comparados pelo conteúdo, na parte dos textos e cotas


@dataclass(frozen=True)
class Elemento:
    """Um pedaço comparável: `tipo` "S" (segmento, pontas em qualquer ordem; `extra` = (bulge,) quando é arco de
    polilinha, com o sinal trocado ao inverter), "C" (círculo: centro; `extra` = (raio,)) ou "A" (arco: centro,
    início e fim no sentido anti-horário; `extra` = (raio,))."""
    tipo: str
    pontos: tuple
    extra: tuple = ()

    def movido(self, dx: float, dy: float) -> "Elemento":
        return Elemento(self.tipo, tuple((p[0] + dx, p[1] + dy) for p in self.pontos), self.extra)


def elementos(e) -> list | None:
    """Os elementos de uma entidade; None para tipo não tratado (vai para «Não comparado» e reprova a comparação)."""
    tipo = e.dxftype()
    if tipo == "LINE":
        return [Elemento("S", ((e.dxf.start[0], e.dxf.start[1]), (e.dxf.end[0], e.dxf.end[1])))]
    if tipo == "CIRCLE":
        return [Elemento("C", ((e.dxf.center[0], e.dxf.center[1]),), (e.dxf.radius,))]
    if tipo == "ARC":
        c, r = e.dxf.center, e.dxf.radius
        a0, a1 = math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)
        return [Elemento("A", ((c[0], c[1]), (c[0] + r * math.cos(a0), c[1] + r * math.sin(a0)),
                               (c[0] + r * math.cos(a1), c[1] + r * math.sin(a1))), (r,))]
    if tipo == "LWPOLYLINE":
        vs = [(p[0], p[1], p[4]) for p in e.get_points("xyseb")]
        if e.closed and len(vs) > 2:
            vs.append(vs[0])
        return [Elemento("S", ((a[0], a[1]), (b[0], b[1])), (a[2],) if abs(a[2]) > 1e-9 else ())
                for a, b in zip(vs, vs[1:]) if (a[0], a[1]) != (b[0], b[1])]
    if tipo in TIPOS_FORA or tipo in TIPOS_TEXTO:
        return []
    return None


def _perto(p, q, tol) -> bool:
    return abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol


def _iguais(a: Elemento, b: Elemento, tol: float) -> bool:
    if a.tipo != b.tipo or len(a.pontos) != len(b.pontos) or len(a.extra) != len(b.extra):
        return False
    if a.tipo == "S":
        p0, p1 = a.pontos
        q0, q1 = b.pontos
        bulge_a = a.extra[0] if a.extra else 0.0
        bulge_b = b.extra[0] if b.extra else 0.0
        if _perto(p0, q0, tol) and _perto(p1, q1, tol):
            return abs(bulge_a - bulge_b) <= TOLERANCIA_BULGE
        if _perto(p0, q1, tol) and _perto(p1, q0, tol):
            return abs(bulge_a + bulge_b) <= TOLERANCIA_BULGE
        return False
    return all(_perto(p, q, tol) for p, q in zip(a.pontos, b.pontos)) and \
        all(abs(x - y) <= tol for x, y in zip(a.extra, b.extra))


def casar(app: list, nosso: list, tol: float = TOLERANCIA_CM) -> tuple[list, list]:
    """(índices que sobram do app, índices que sobram do Estructo) depois de casar um a um."""
    livres = set(range(len(nosso)))
    por_celula = defaultdict(list)
    for j, b in enumerate(nosso):
        for q in b.pontos:
            por_celula[(round(q[0]), round(q[1]))].append(j)
    sobra = []
    for i, a in enumerate(app):
        p = a.pontos[0]
        candidatos = {j for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                      for j in por_celula.get((round(p[0]) + dx, round(p[1]) + dy), ())}
        achou = next((j for j in sorted(candidatos) if j in livres and _iguais(a, nosso[j], tol)), None)
        if achou is None:
            sobra.append(i)
        else:
            livres.discard(achou)
    return sobra, sorted(livres)


def _caixa(els) -> tuple:
    xs = [p[0] for e in els for p in e.pontos]
    ys = [p[1] for e in els for p in e.pontos]
    return (min(xs), min(ys), max(xs), max(ys))


def vistas(els: list, afastamento: float = AFASTAMENTO_VISTAS_CM) -> list[list[int]]:
    """Grupos de índices de elementos cujas caixas ficam a até `afastamento` umas das outras (blocos da folha)."""
    caixas = [_caixa([e]) for e in els]
    pai = list(range(len(els)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    ordem = sorted(range(len(els)), key=lambda i: caixas[i][0])
    for k, i in enumerate(ordem):              # varredura em x: só os que podem tocar
        for j in ordem[k + 1:]:
            if caixas[j][0] > caixas[i][2] + afastamento:
                break
            a, b = caixas[i], caixas[j]
            if b[1] <= a[3] + afastamento and a[1] <= b[3] + afastamento:
                pai[raiz(i)] = raiz(j)
    grupos = defaultdict(list)
    for i in range(len(els)):
        grupos[raiz(i)].append(i)
    return sorted(grupos.values(), key=lambda g: (round(_caixa([els[i] for i in g])[0]), -_caixa([els[i] for i in g])[3]))


def translacao(app_els: list, nossos: list, busca: float = BUSCA_CM, tol: float = TOLERANCIA_CM) -> tuple:
    """A translação (dx, dy) mais votada entre os pontos de uma vista do app e os do Estructo a até `busca`."""
    pts_nossos = defaultdict(list)
    for e in nossos:
        for q in e.pontos:
            pts_nossos[(math.floor(q[0] / busca), math.floor(q[1] / busca))].append(q)
    votos = Counter()
    for e in app_els:
        for p in e.pontos:
            cx, cy = math.floor(p[0] / busca), math.floor(p[1] / busca)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for q in pts_nossos.get((cx + dx, cy + dy), ()):
                        t = (q[0] - p[0], q[1] - p[1])
                        if abs(t[0]) <= busca and abs(t[1]) <= busca:
                            votos[(round(t[0] / tol), round(t[1] / tol))] += 1
    if not votos:
        return (0.0, 0.0)
    (ix, iy), _ = max(votos.items(), key=lambda kv: (kv[1], -abs(kv[0][0]) - abs(kv[0][1])))
    return (ix * tol, iy * tol)


def _fmt(e: Elemento) -> str:
    pts = " ".join(f"({x:.1f}, {y:.1f})" for x, y in e.pontos)
    if e.tipo == "C":
        return f"círculo {pts} r {e.extra[0]:.2f}"
    if e.tipo == "A":
        return f"arco {pts} r {e.extra[0]:.2f}"
    return pts + (f" bulge {e.extra[0]:.3f}" if e.extra else "")


def _sobras_multiconjunto(a: Counter, b: Counter) -> tuple[list, list]:
    return sorted((a - b).elements()), sorted((b - a).elements())


def comparar(app, nosso, camadas_app=CAMADAS_SAPATACALC, niveis=NIVEIS_SAPATA,
             tol: float = TOLERANCIA_CM) -> Relatorio:
    """Compara dois documentos ezdxf (`app`, o do app da família; `nosso`, o exportado pelo Estructo), ambos em cm."""
    ma, mn = app.modelspace(), nosso.modelspace()
    fora_app, fora_nos = [], []
    els_app, cam_app = [], []
    for e in ma:
        if e.dxf.layer in camadas_app:
            xs = elementos(e)
            if xs is None:
                fora_app.append(f"{e.dxf.layer}: {e.dxftype()}")
                continue
            for x in xs:
                els_app.append(x)
                cam_app.append(e.dxf.layer)
    els_nos, cam_nos = [], []
    for e in mn:
        if nivel_da_camada(e.dxf.layer) in niveis:
            xs = elementos(e)
            if xs is None:
                fora_nos.append(f"{e.dxf.layer}: {e.dxftype()}")
                continue
            for x in xs:
                els_nos.append(x)
                cam_nos.append(e.dxf.layer)
    rel = Relatorio()
    rel.categorias.append(Diferenca("Não comparado (tipo de entidade não tratado)", fora_app, fora_nos))
    movidos = list(els_app)
    for g in vistas(els_app):
        grupo = [els_app[i] for i in g]
        dx, dy = translacao(grupo, els_nos, tol=tol)
        rel.deslocamentos.append((_caixa(grupo), (dx, dy)))
        for i in g:
            movidos[i] = els_app[i].movido(dx, dy)
    sa, sn = casar(movidos, els_nos, tol)
    por_camada_app, por_camada_nos = defaultdict(list), defaultdict(list)
    for i in sa:
        por_camada_app[cam_app[i]].append(_fmt(els_app[i]))
    for j in sn:
        por_camada_nos[cam_nos[j]].append(_fmt(els_nos[j]))
    for c in camadas_app:
        rel.categorias.append(Diferenca(f"Geometria {c}", por_camada_app.get(c, [])))
    rel.categorias.append(Diferenca("Geometria do Estructo", [], [f"{c}: {x}" for c in sorted(por_camada_nos)
                                                                  for x in por_camada_nos[c]]))
    textos = [Counter([normalizar_texto(e.dxf.text) for e in m.query("TEXT")]
                      + [normalizar_texto(e.plain_text()) for e in m.query("MTEXT")]
                      + [normalizar_texto(e.dxf.text) for e in m.query("DIMENSION")
                         if e.dxf.get("text", "") not in ("", "<>")]) for m in (ma, mn)]
    rel.categorias.append(Diferenca("Textos", *_sobras_multiconjunto(*textos)))
    casas = max(0, round(-math.log10(tol))) if tol < 1 else 0
    cotas = [Counter(f"{round(e.get_measurement(), casas):.{casas}f}" for e in m.query("DIMENSION")) for m in (ma, mn)]
    rel.categorias.append(Diferenca("Cotas (valor)", *_sobras_multiconjunto(*cotas)))
    return rel
