"""Detalhe «IMPOSSÍVEL DIMENSIONAR» (pedido do Eng. Rodrigo, 07/12/2026). Sem Qt.

«Quero que os elementos recusados apareçam com uma tarja (IMPOSSÍVEL DIMENSIONAR) no mesmo estilo da tarja de elemento
igualado»; «a geometria do elemento pode ser desenhada, mas sem armaduras e com a tarja por cima a 45º».

O elemento que o processamento dimensionou e recusou (`recusa_*`: o mesmo crivo de ERRO da Central de avisos, sem os de
serviço; hipótese D-1290) não sai mais calado (antes ficava sem detalhe, só com o aviso) nem com a armação de partida
(sapatas, blocos e pilares, D-353): sai um detalhe com a geometria dele, só fôrma e cotas, com o nome e a escala, e a
tarja de `desenho.tarja_igualado.tarjar_impossivel` por cima, a 45°:
- viga: elevação (comprimento do eixo × h) e seção b × h, 1:50;
- pilar: seção do primeiro lance (a forma real: retângulo, L, U, T, circular ou polígono), 1:25;
- sapata (isolada, associada ou corrida) e bloco: planta com os pilares (e as estacas, no bloco), 1:25 até 2 m de
  maior lado e 1:50 acima, a regra das sapatas;
- muro: seção transversal (base, fuste e dente), 1:50.
A laje sai na planta do pavimento junto com as outras (`laje_desenho`): a recusada fica sem ferro e com a faixa sobre
ela.

O documento é do mesmo tipo do detalhe do elemento (`armadura_viga`, `armadura_pilar`, `armadura_fundacao`) e a
aplicação é `{"tipo": "impossivel_dimensionar", "elemento": <tipo da aplicação do detalhe armado>, ...}`: para o
«Detalhar elementos» ele é o detalhe do elemento (`detalhar.chave`), e as rotinas que leem os dados da armação (3D dos
ferros, memória, editor) não o confundem com um detalhe armado.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.desenho import documento as dd
from estructo.desenho import estilos_cota as est
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import FONTE_FERRO
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.desenho.tarja_igualado import tarjar_impossivel
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo.elementos import DesenhoPlanta

TIPO = "impossivel_dimensionar"
N_CONTORNO, N_PILAR, N_ESTACA, N_TITULO = 253, 254, 250, 222
NIVEIS = ((N_CONTORNO, "Contorno do elemento"), (N_PILAR, "Pilares"), (N_ESTACA, "Estacas"),
          (est.NIVEL_COTAS, est.NOME_NIVEL_COTAS), (N_TITULO, "Título"))
ESCALA_TEXTO_MM = 2.0
SUBTITULO_MM = 2.8              # «ELEVAÇÃO», «SEÇÃO», «PLANTA» (títulos de corte das sapatas)
ESPACO_VISTAS_MM = 22.0         # entre as vistas, com as cotas da seguinte
T_MM = 2.0                      # a unidade do arranjo das sapatas e o texto da escala (`sapata_desenho.T_MM`)
BLOCO_TITULO_MM = 3.0           # «PLANTA» e «(ESCALA 1:25)» dos blocos (`bloco_desenho.TITULO_MM`)
VIGA_SECAO_MM = 3.0             # «20/60» ao lado do nome da viga (`viga_desenho.T_SECAO`)
PILAR_ESCALA_MM = 3.0           # «1:25» embaixo das seções do pilar (`pilar_desenho.ESCALA_MM`)
ESCADA_TEXTO_MM = 3.0           # «PLANTA» e «(ESCALA 1:25)» da escada (`escada_desenho.TITULO_MM`)
ESTACA_TEXTO_MM = 2.2           # «ESCALA 1/25», «x4» e as estacas (`fundacalc.dxf_armadura`)
ESCALA_25_ATE = 2.0             # m: fundação até 2,00 m de maior lado em 1:25, acima 1:50 (`sapata_desenho`)
ESCALA_VIGA, ESCALA_PILAR, ESCALA_MURO = 50, 25, 50
ESCALA_ALAVANCA, ESCALA_ESCADA, ESCALA_PISCINA = 25, 25, 25   # os padrões dos detalhes armados
APOIO = 0.40                    # m: o pilar pendurado sob a viga, na elevação

# códigos de ERRO da Central que são de serviço (o elemento dimensiona; o detalhe armado continua): flecha, fissuração
# e vibração das vigas, fissuração do tirante do bloco (D-1290)
SERVICO = frozenset({"VIG-05", "VIG-07", "VIG-08", "BLO-21"})

Ponto = tuple[float, float]


@dataclass
class Vista:
    """Uma vista do elemento, nas coordenadas dele (m): `contornos` (polígonos fechados do concreto), `pilares`
    (polígonos), `estacas` ((centro, raio)), `apoios` (na elevação da viga: (s0, s1, nome), o pilar pendurado sob a
    viga entre as abscissas s0 e s1), `linhas` (polilinhas abertas: os degraus da escada em planta, a divisa da viga
    alavanca; ID.2) e o subtítulo."""
    subtitulo: str
    contornos: list = field(default_factory=list)
    pilares: list = field(default_factory=list)
    estacas: list = field(default_factory=list)
    apoios: list = field(default_factory=list)
    linhas: list = field(default_factory=list)

    def _apoios(self) -> list:
        return [[(s0, 0.0), (s0, -APOIO), (s1, -APOIO), (s1, 0.0)] for s0, s1, _n in self.apoios]

    def caixa(self) -> tuple[float, float, float, float]:
        pts = [p for c in (*self.contornos, *self.pilares, *self._apoios(), *self.linhas) for p in c]
        pts += [(c[0] + s * r, c[1] + s * r) for c, r in self.estacas for s in (-1, 1)]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)


def _linha(nivel, pts, fechada=True):
    return dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Polilinha", [tuple(p) for p in pts], fechada=fechada))


def _texto(nivel, texto, ponto, altura_mm, angulo=0.0):
    return dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[tuple(ponto)], texto=texto,
                                                                altura_texto=altura_mm, angulo=angulo,
                                                                fonte=FONTE_FERRO))


def _cm(v: float) -> str:
    t = f"{v * 100:.1f}".replace(".", ",")
    return t[:-2] if t.endswith(",0") else t


def _cota(objetos, a, b, lado, mm):
    c = est.em_tracos(a, b, lado, _cm(math.dist(a, b)), mm)
    for ln in c.linhas:
        objetos.append(_linha(est.NIVEL_COTAS, ln, fechada=False))
    objetos.append(_texto(est.NIVEL_COTAS, c.texto, c.insercao, est.DETALHE.texto_mm, math.radians(c.angulo)))


def _centrado(objetos, nivel, texto, x_meio, y_base, altura_mm, mm):
    w = largura_do_texto(texto, altura_mm * mm)
    objetos.append(_texto(nivel, texto, (x_meio - w / 2, y_base), altura_mm))


def documento(nome: str, tipo_documento: str, elemento: str, vistas: list[Vista], escala: int, motivo: str,
              elemento_id: str = "", pavimento_id: str = "", extra: dict | None = None,
              empilhar: bool = False) -> dd.DocumentoDesenho:
    """O detalhe só com a geometria: as vistas lado a lado (topos alinhados), cada uma com a cota da largura embaixo
    e a da altura à esquerda, o nome (4 mm) e a escala na posição do detalhe armado do elemento (`_cabecalho`), e a
    tarja «IMPOSSÍVEL DIMENSIONAR» a 45° por cima. `extra`: a seção «b/h» da viga, o subtítulo e o título do muro.
    `empilhar`: as vistas uma embaixo da outra, alinhadas à esquerda, como a planta e o corte da escada e os cortes da
    piscina no detalhe armado (ID.2)."""
    mm = escala / 1000.0
    objetos: list = []
    caixas: list = []
    x, fundo, topo = 0.0, 0.0, 0.0
    for v in vistas:
        x0, y0, x1, y1 = v.caixa()
        dx, dy = x - x0, topo - y1                   # o topo de todas as vistas em y = 0 (empilhadas: embaixo)

        def t(p, dx=dx, dy=dy):
            return (p[0] + dx, p[1] + dy)
        for c in v.contornos:
            objetos.append(_linha(N_CONTORNO, [t(p) for p in c]))
        for c in v.pilares:
            objetos.append(_linha(N_PILAR, [t(p) for p in c]))
        for c in v.linhas:
            objetos.append(_linha(N_CONTORNO, [t(p) for p in c], fechada=False))
        for c, r in v.estacas:
            objetos.append(dd.ObjetoDesenho(nivel=N_ESTACA, primitiva=Primitiva("Círculo", [t(c)], raio=r)))
        for (s0, s1, nome_apoio), c in zip(v.apoios, v._apoios()):
            objetos.append(_linha(N_PILAR, [t(p) for p in c], fechada=False))
            if nome_apoio:
                _centrado(objetos, N_TITULO, nome_apoio, t(((s0 + s1) / 2, 0.0))[0],
                          t((0.0, -APOIO))[1] - (1.5 + ESCALA_TEXTO_MM) * mm, ESCALA_TEXTO_MM, mm)
        # as cotas e a faixa pelo concreto (sem as linhas de referência, como a divisa da alavanca)
        cx0, cx1, cy1 = _concreto_x(v, x0, x1) + (y1 if not v.linhas else _topo_concreto(v),)
        a, b = t((cx0, y0)), t((cx1, y0))
        if v.apoios:                                 # a cota embaixo dos nomes dos apoios
            a, b = t((cx0, y0 - (3.5 + ESCALA_TEXTO_MM) * mm)), t((cx1, y0 - (3.5 + ESCALA_TEXTO_MM) * mm))
        _cota(objetos, a, b, (0.0, -1.0), mm)
        # a cota da altura à esquerda de tudo (a hachura da divisa da alavanca fica dentro dela)
        _cota(objetos, t((x0, cy1 - _altura_concreto(v))), t((x0, cy1)), (-1.0, 0.0), mm)
        caixas.append((t((cx0, y0))[0], t((cx0, y0))[1], t((cx1, y1))[0], topo))
        if v.subtitulo and elemento == "bloco":     # «PLANTA» na face esquerda da forma (regra fixa, 22/11/2026)
            objetos.append(_texto(N_TITULO, v.subtitulo, (a[0], topo + 4.0 * mm), BLOCO_TITULO_MM))
        elif v.subtitulo:
            _centrado(objetos, N_TITULO, v.subtitulo, (a[0] + b[0]) / 2, topo + 4.0 * mm, SUBTITULO_MM, mm)
        fundo = min(fundo, a[1])
        if empilhar:                                 # a próxima embaixo da cota desta, com lugar para o subtítulo
            topo = a[1] - ESPACO_VISTAS_MM * mm
        else:
            x = b[0] + ESPACO_VISTAS_MM * mm
    _cabecalho(objetos, elemento, nome, escala, extra or {}, mm)
    doc = dd.DocumentoDesenho(tipo=tipo_documento, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, s) for n, s in NIVEIS], objetos=objetos,
                              aplicacao={"tipo": TIPO, "elemento": elemento, "elemento_id": elemento_id,
                                         "motivo": motivo, **({"parte": extra["parte"]} if extra and "parte" in extra
                                                              else {})},
                              pavimento_id=pavimento_id)
    vistas_caixa = (min(c[0] for c in caixas), min(c[1] for c in caixas), max(c[2] for c in caixas),
                    max(c[3] for c in caixas))
    tarjar_impossivel(doc, vistas_caixa, dd.caixa(doc, so_visiveis=False))
    return doc


def _caixa_dos(objetos, mm: float) -> tuple[float, float, float, float]:
    """A caixa do desenho com a altura dos textos (o topo do «PLANTA», do «SEÇÃO»)."""
    d = dd.DocumentoDesenho(tipo="x", nome="x", escala=1, objetos=objetos)
    x0, y0, x1, y1 = dd.caixa(d, so_visiveis=False)
    for o in objetos:
        an = o.anotacao
        if an is not None and an.tipo == "Texto" and an.pontos and abs(an.angulo) < 1e-9:
            y1 = max(y1, float(an.pontos[0][1]) + float(an.altura_texto) * mm)
    return x0, y0, x1, y1


def _cabecalho(objetos: list, elemento: str, nome: str, escala: int, extra: dict, mm: float) -> None:
    """O nome e a escala onde o detalhe armado do elemento os põe (pedido do Eng. Rodrigo, 07/12/2026: «mantenha o
    título e a escala na posição original do elemento»), à esquerda, acima do desenho (`cx[3]` = topo de tudo):
    - sapata e corrida (`sapata_desenho`): «(ESCALA 1:N)» 1,5·t acima e o nome 3,3·t acima, t = 2 mm;
    - bloco (`bloco_desenho`): «(ESCALA 1:N)» de 3 mm 1,5·t acima e o nome 4·t acima;
    - muro (`muro_desenho`): «(ESCALA 1:N)», «<trecho>  L = <c> cm» e «MURO DE ARRIMO EM <tipologia> H=<H>»;
    - viga (`viga_desenho`): o nome e a seção «b/h» à direita dele, sem escala escrita (o detalhe armado não tem);
    - pilar (`pilar_desenho`): o nome em cima e a escala «1:25» embaixo da seção."""
    x0, y0, _x1, y1 = _caixa_dos(objetos, mm)
    t = T_MM * mm
    if elemento in ("sapata", "corrida"):
        objetos.append(_texto(N_TITULO, f"(ESCALA 1:{escala})", (x0, y1 + 1.5 * t), T_MM))
        objetos.append(_texto(N_TITULO, nome, (x0, y1 + 3.3 * t + (TITULO_DETALHE_MM - T_MM) * mm / 2),
                              TITULO_DETALHE_MM))
    elif elemento == "bloco":
        objetos.append(_texto(N_TITULO, f"(ESCALA 1:{escala})", (x0, y1 + 1.5 * t), BLOCO_TITULO_MM))
        objetos.append(_texto(N_TITULO, nome, (x0, y1 + 4.0 * t), TITULO_DETALHE_MM))
    elif elemento == "muro":
        y1 += 2.0 * t
        objetos.append(_texto(N_TITULO, f"(ESCALA 1:{escala})", (x0, y1 + 1.5 * t), T_MM))
        objetos.append(_texto(N_TITULO, extra.get("subtitulo", nome), (x0, y1 + 3.3 * t), T_MM))
        objetos.append(_texto(N_TITULO, extra.get("titulo", nome),
                              (x0, y1 + 5.1 * t + (TITULO_DETALHE_MM - T_MM) * mm), TITULO_DETALHE_MM))
    elif elemento == "alavanca":
        # `alavanca_desenho.documento`: textos pelo meio da altura (`_Folha.texto`), o topo 1,2·t acima do desenho
        y1 += 1.2 * t
        objetos.append(_texto(N_TITULO, f"(ESCALA 1:{escala})", (x0, y1 + 1.5 * t - T_MM * mm / 2), T_MM))
        objetos.append(_texto(N_TITULO, extra.get("subtitulo", ""), (x0, y1 + 3.3 * t - T_MM * mm / 2), T_MM))
        objetos.append(_texto(N_TITULO, extra.get("titulo", nome), (x0, y1 + 5.1 * t), TITULO_DETALHE_MM))
    elif elemento in ("escada", "escada_especial"):
        # `escada_desenho.documento`: «PLANTA», «(ESCALA 1:N)» (3 mm) e o nome (4 mm), pelo meio da altura
        objetos.append(_texto(N_TITULO, "PLANTA", (x0, y1 + 1.5 * t - ESCADA_TEXTO_MM * mm / 2), ESCADA_TEXTO_MM))
        objetos.append(_texto(N_TITULO, f"(ESCALA 1:{escala})", (x0, y1 + 4.5 * t - ESCADA_TEXTO_MM * mm / 2),
                              ESCADA_TEXTO_MM))
        objetos.append(_texto(N_TITULO, nome, (x0, y1 + 7.0 * t - TITULO_DETALHE_MM * mm / 2), TITULO_DETALHE_MM))
    elif elemento == "piscina":
        # `piscina_desenho.documento`: 2·t acima do primeiro corte, «(ESCALA 1:N)» e «PISCINA <nome>»
        y1 += 2.0 * t
        objetos.append(_texto(N_TITULO, f"(ESCALA 1:{escala})", (x0, y1 + 1.5 * t - T_MM * mm / 2), T_MM))
        objetos.append(_texto(N_TITULO, extra.get("titulo", nome), (x0, y1 + 3.3 * t), TITULO_DETALHE_MM))
    elif elemento == "viga" or extra.get("parte") == "viga":       # e a viga de coroamento da cortina
        y = y1 + 2.0 * t
        objetos.append(_texto(N_TITULO, nome, (x0, y), TITULO_DETALHE_MM))
        if extra.get("secao"):
            xs = x0 + largura_do_texto(nome, TITULO_DETALHE_MM * mm) + 4.0 * mm
            objetos.append(_texto(N_TITULO, extra["secao"], (xs, y), VIGA_SECAO_MM))
    elif elemento == "estaca":                       # os textos do detalhe do FundaCalc, sobre a seção
        y = y1 + 3.0 * mm
        for linha in reversed([f"ESCALA 1/{escala}", *extra.get("linhas", ())]):
            objetos.append(_texto(N_TITULO, linha, (x0, y), ESTACA_TEXTO_MM))
            y += (ESTACA_TEXTO_MM + 1.5) * mm
        objetos.append(_texto(N_TITULO, nome.upper(), (x0, y + 0.5 * mm), TITULO_DETALHE_MM))
    else:                                            # pilar
        objetos.append(_texto(N_TITULO, nome, (x0, y1 + 3.0 * mm), TITULO_DETALHE_MM))
        _centrado(objetos, N_TITULO, f"1:{escala}", (x0 + _x1) / 2, y0 - 7.0 * mm, PILAR_ESCALA_MM, mm)


def _concreto_x(v: Vista, x0: float, x1: float) -> tuple[float, float]:
    """(x mínimo, x máximo) do concreto da vista: sem `linhas`, a caixa toda (os apoios ficam dentro da viga)."""
    if not v.linhas:
        return x0, x1
    pts = [p for c in (*v.contornos, *v.pilares) for p in c]
    pts += [(c[0] + s * r, c[1]) for c, r in v.estacas for s in (-1, 1)]
    return min(p[0] for p in pts), max(p[0] for p in pts)


def _topo_concreto(v: Vista) -> float:
    pts = [p for c in (*v.contornos, *v.pilares) for p in c]
    return max([p[1] for p in pts] + [c[1] + r for c, r in v.estacas])


def _altura_concreto(v: Vista) -> float:
    """A altura cotada à esquerda: a do concreto (sem os apoios pendurados da elevação)."""
    pts = [p for c in (*v.contornos, *v.pilares) for p in c]
    pts += [(c[0], c[1] + s * r) for c, r in v.estacas for s in (-1, 1)]
    ys = [p[1] for p in pts]
    return max(ys) - min(ys)


def eh_impossivel(doc) -> bool:
    return isinstance(getattr(doc, "aplicacao", None), dict) and doc.aplicacao.get("tipo") == TIPO


# --- os elementos ----------------------------------------------------------------------------------------------------
_FOLGA_CAIXA = 1e-6      # m: folga da triagem pelas caixas (o shapely decide o toque na borda)


def _longe(contorno, x0, y0, x1, y1) -> bool:
    xs, ys = [float(q[0]) for q in contorno], [float(q[1]) for q in contorno]
    f = _FOLGA_CAIXA
    return max(xs) < x0 - f or min(xs) > x1 + f or max(ys) < y0 - f or min(ys) > y1 + f


def apoios_da_viga(edificio, pavimento_id: str, viga) -> list[tuple[float, float, str]]:
    """(s0, s1, nome) dos pilares da planta que a linha da viga atravessa, pelas abscissas ao longo dela (m)."""
    from shapely.geometry import LineString, Polygon
    from estructo.modelo.blocos import secao_do_pilar
    pts = [tuple(map(float, p)) for p in getattr(viga, "pontos", []) or []]
    if edificio is None or len(pts) < 2:
        return []
    eixo = LineString(pts)
    # IU.F114 (15/12/2026, selecionar com um clique ≤ 50 ms): a seção cuja caixa não chega à caixa do eixo não cruza
    # a linha; ela sai antes do polígono do shapely (o clique numa viga do TÉRREO da OBRA-7 montava ~90 polígonos de
    # pilar em cada uma das ~11 contas dos vãos). Mesma resposta: a de fora também saía no `intersects`.
    x0, y0 = min(q[0] for q in pts), min(q[1] for q in pts)
    x1, y1 = max(q[0] for q in pts), max(q[1] for q in pts)
    saida = []
    for p in edificio.pilares:
        if not any(getattr(ln, "pavimento_id", None) == pavimento_id for ln in p.lances):
            continue
        try:
            contorno = secao_do_pilar(edificio, p, pavimento_id)
            if contorno and _longe(contorno, x0, y0, x1, y1):
                continue
            secao = Polygon(contorno)
        except (ValueError, KeyError, IndexError, TypeError):
            continue
        if not secao.is_valid or not eixo.intersects(secao):
            continue
        trecho = eixo.intersection(secao)
        if trecho.is_empty or trecho.length <= 1e-6:
            continue
        ss = [eixo.project(Point) for Point in _pontos(trecho)]
        saida.append((min(ss), max(ss), p.nome))
    return sorted(saida)


def _pontos(geometria):
    from shapely.geometry import Point
    return [Point(c) for g in getattr(geometria, "geoms", [geometria]) for c in g.coords]


def de_viga(viga, motivo: str, pavimento_id: str = "", nome: str | None = None,
            edificio=None) -> dd.DocumentoDesenho:
    """Elevação (com os pilares de apoio pendurados, quando o `edificio` vem) e seção."""
    pts = [tuple(p) for p in getattr(viga, "pontos", []) or []]
    comp = sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) or 1.0
    b, h = float(viga.b), float(viga.h)
    elev = Vista("ELEVAÇÃO", [[(0.0, 0.0), (comp, 0.0), (comp, h), (0.0, h)]],
                 apoios=apoios_da_viga(edificio, pavimento_id, viga))
    secao = Vista("SEÇÃO", [[(0.0, 0.0), (b, 0.0), (b, h), (0.0, h)]])
    return documento(nome or viga.nome, "armadura_viga", "viga", [elev, secao], ESCALA_VIGA, motivo, viga.id,
                     pavimento_id, {"secao": f"{_cm(b)}/{_cm(h)}"})


def de_pilar(pilar, motivo: str, nome: str | None = None) -> dd.DocumentoDesenho:
    from estructo.geometria.solidos import contorno_do_pilar
    lances = list(getattr(pilar, "lances", []) or [])
    if not lances:
        raise ValueError(f"{pilar.nome}: sem lances")
    contorno = list(contorno_do_pilar(pilar, lances[0]))
    return documento(nome or pilar.nome, "armadura_pilar", "pilar", [Vista("", [contorno])], ESCALA_PILAR,
                     motivo, pilar.id, "")


def _escala_fundacao(contorno) -> int:
    xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
    return 25 if max(max(xs) - min(xs), max(ys) - min(ys)) <= ESCALA_25_ATE + 1e-9 else 50


def _pilares_da_fundacao(edificio, f, pavimento_id) -> list:
    from estructo.modelo.blocos import secao_do_pilar
    por_id = {p.id: p for p in edificio.pilares}
    return [secao_do_pilar(edificio, por_id[i], pavimento_id) for i in (getattr(f, "pilares", None) or [])
            if i in por_id]


def de_sapata(edificio, pavimento_id: str, sapata, motivo: str) -> dd.DocumentoDesenho:
    from estructo.modelo.sapatas import contorno_na_planta
    contorno = contorno_na_planta(sapata)
    planta = Vista("PLANTA", [contorno], _pilares_da_fundacao(edificio, sapata, pavimento_id))
    return documento(sapata.nome, "armadura_fundacao", "sapata", [planta], _escala_fundacao(contorno), motivo,
                     sapata.id, pavimento_id)


def de_bloco(edificio, pavimento_id: str, bloco, motivo: str) -> dd.DocumentoDesenho:
    from estructo.modelo.blocos import contorno_na_planta, estacas_na_planta
    contorno = contorno_na_planta(bloco)
    estacas = [(c, float(e.diametro) / 2) for e, c in estacas_na_planta(bloco)]
    planta = Vista("PLANTA", [contorno], _pilares_da_fundacao(edificio, bloco, pavimento_id), estacas)
    return documento(bloco.nome, "armadura_fundacao", "bloco", [planta], _escala_fundacao(contorno), motivo,
                     bloco.id, pavimento_id)


def de_estacas(diametro: float, letra: str, linhas, motivo: str, pavimento_id: str = "") -> dd.DocumentoDesenho:
    """As estacas de um diâmetro que nenhum arranjo de barras atende (SE.8b): a seção, com o título do detalhe armado e as `linhas` com
    a quantidade e os números delas."""
    r, titulo = diametro / 2, f"Estacas Ø{diametro * 100:g}{letra}"
    return documento(titulo, "armadura_fundacao", "estaca", [Vista("SEÇÃO", estacas=[((0.0, 0.0), r)])], ESCALA_PILAR, motivo, "", pavimento_id,
                     {"linhas": list(linhas)})


def de_tubulao(tubulao, motivo: str, pavimento_id: str = "") -> dd.DocumentoDesenho:
    """O tubulão cujo fuste não se dimensiona (SE.6c): a seção do fuste."""
    return documento(tubulao.nome, "armadura_fundacao", "tubulao", [Vista("SEÇÃO DO FUSTE", estacas=[((0.0, 0.0), float(tubulao.fuste) / 2)])], ESCALA_PILAR,
                     motivo, tubulao.id, pavimento_id)


def de_muro(muro, motivo: str, pavimento_id: str = "") -> list[dd.DocumentoDesenho]:
    """Um documento por trecho, com os nomes do detalhe armado («M1», ou «M1-T1», «M1-T2»... com mais de um trecho,
    `muro.detalhar_muro`), para substituí-los no «Detalhar elementos»."""
    from estructo.modelo import muros as mu
    secao = Vista("SEÇÃO", [list(mu.contorno_secao(muro))])
    trechos = mu._trechos(muro.pontos) or [((0.0, 0.0), (0.0, 0.0))]
    nomes = [f"{muro.nome}-T{k}" for k in range(1, len(trechos) + 1)] if len(trechos) > 1 else [muro.nome]
    titulo = f"MURO DE ARRIMO EM {muro.tipologia} H={_cm(float(muro.altura))}"
    return [documento(nome, "armadura_fundacao", "muro", [secao], ESCALA_MURO, motivo, muro.id, pavimento_id,
                      {"titulo": titulo, "subtitulo": f"{nome}  L = {math.ceil(math.dist(*tr) * 100 - 1e-6)} cm"})
            for nome, tr in zip(nomes, trechos)]


# --- ID.2 (10/12/2026, D-1291): viga alavanca, escada, piscina e cortina ------------------------------------------------
def de_consolo(d, nome: str, motivo: str, elemento_id: str = "", pavimento_id: str = "") -> dd.DocumentoDesenho:
    """O consolo recusado (P.12e1c2): a elevação com o pilar, 50 cm acima e abaixo. `d`: `concreto.consolo.DadosConsolo`."""
    face = [(0.0, d.h), (d.comprimento, d.h), (d.comprimento, d.h - d.h_ponta), (0.0, 0.0)]
    pilar = [(-d.pilar, -0.5), (0.0, -0.5), (0.0, d.h + 0.5), (-d.pilar, d.h + 0.5)]
    return documento(nome, "armadura_consolo", "consolo", [Vista("", contornos=[face], pilares=[pilar])], ESCALA_PILAR, motivo,
                     elemento_id, pavimento_id)


def de_calice(d, nome: str, motivo: str, elemento_id: str = "", pavimento_id: str = "") -> dd.DocumentoDesenho:
    """O cálice recusado (PRE.14): a planta e o corte em x, com o pilar. `d`: `concreto.calice.DadosCalice`."""
    def centrado(x: float, y: float) -> list:
        return _ret(-x / 2, -y / 2, x / 2, y / 2)
    topo, e, i, fundo = d.altura + d.colarinho, d.ext_x / 2, d.furo_x / 2, max(d.fundo, 0.0)

    def meio(s: int) -> list:                        # da base ao fundo do furo, no lado de sinal s
        b = min(d.borda("x", s) or e, e + 0.5)
        plano = min(d.plano("x", s), max(b, e))                                                # a rampa da sapata chanfrada
        return [(s * x, z) for x, z in ((b, 0.0), (b, d.topo_da_base("x", s * b)), (plano, d.altura), (e, d.altura), (e, topo), (i, topo), (i, fundo))]
    corte = meio(1) + meio(-1)[::-1]
    pe = topo - d.lemb
    vistas = [Vista("PLANTA", contornos=[centrado(d.ext_x, d.ext_y), centrado(d.furo_x, d.furo_y)], pilares=[centrado(d.hx, d.hy)]),
              Vista("CORTE", contornos=[corte], pilares=[_ret(-d.hx / 2, pe, d.hx / 2, topo + 0.2)])]
    return documento(nome, "armadura_calice", "calice", vistas, ESCALA_PILAR, motivo, elemento_id, pavimento_id)


def _ret(x0, y0, x1, y1) -> list:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def de_alavanca(edificio, pavimento, va, motivo: str) -> dd.DocumentoDesenho:
    """A planta de forma do detalhe armado (`alavanca_desenho._planta`), só o concreto: a sapata de divisa, a viga, a
    sapata do equilíbrio e os pilares, com a divisa; o título «VIGA ALAVANCA <nome> + SAPATA DE DIVISA», «P1/P2» e a
    escala no lugar do detalhe armado. Coordenadas da alavanca: x ao longo da viga a partir da divisa."""
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import do_modelo as dm
    d0 = av.dados_iniciais()
    d, d2 = dm.dados_da_viga_alavanca(edificio, pavimento, va, d0, av.sapata2_inicial(d0))
    a1 = d.A1 / 2
    contornos = [_ret(0.0, -a1, d.B1, a1)]
    fim = d.xend
    if d2 is not None:
        contornos.append(_ret(d.x_p2 - d2.B / 2, -d2.L / 2, d.x_p2 + d2.B / 2, d2.L / 2))
        fim = d.x_p2 - d2.B / 2
    if fim > d.B1 + 1e-9:
        contornos.append(_ret(d.B1, -d.bw / 2, fim, d.bw / 2))
    pilares = [_ret(d.f, -d.p1.by / 2, d.f + d.p1.bx, d.p1.by / 2),
               _ret(d.x_p2 - d.p2.bx / 2, -d.p2.by / 2, d.x_p2 + d.p2.bx / 2, d.p2.by / 2)]
    # a divisa, como no detalhe armado: a linha em x = 0 passando da peça e a hachura do lado de fora
    ym = max(a1, d2.L / 2 if d2 is not None else 0.0) + 0.15
    passo = 0.10
    linhas = [[(0.0, -ym), (0.0, ym)]]
    linhas += [[(0.0, -ym + (k + 1) * passo), (-passo, -ym + k * passo)] for k in range(int(2 * ym / passo + 1e-9))]
    planta = Vista("", contornos, pilares, linhas=linhas)      # o detalhe armado não escreve «PLANTA»
    return documento(va.nome, "armadura_fundacao", "alavanca", [planta], ESCALA_ALAVANCA, motivo, va.id,
                     pavimento.id, {"subtitulo": f"{d.p1.id}/{d.p2.id}",
                                    "titulo": f"VIGA ALAVANCA {va.nome.upper()} + SAPATA DE DIVISA"})


def de_escada(escada, motivo: str, pavimento_id: str = "", multiplicador: int = 1) -> dd.DocumentoDesenho:
    """A planta do lance (largura × comprimento em projeção, com os degraus) e o «Corte A-A» do perfil do concreto
    (`modelo.escadas.perfil_da_lisa`), 1:25; «PLANTA», a escala e o nome no lugar do detalhe armado, com o «nX» das
    repetições do pavimento."""
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.modelo import escadas as es
    L, b = es.comprimento(escada), float(escada.largura)
    degraus = [[(s, -b / 2), (s, b / 2)] for s in es.inicios_dos_pisos(escada)[1:-1]]
    planta = Vista("", [_ret(0.0, -b / 2, L, b / 2)], linhas=degraus)
    corte = Vista("Corte A-A", [list(es.perfil_da_lisa(escada))])
    doc = documento(escada.nome, "armadura_escada", "escada", [planta, corte], ESCALA_ESCADA, motivo, escada.id,
                    pavimento_id, empilhar=True)
    doc.multiplicador = max(1, int(multiplicador))
    marcar_multiplicador(doc)
    return doc


def de_escada_que_gira(escada, motivo: str, pavimento_id: str = "", multiplicador: int = 1) -> dd.DocumentoDesenho:
    """K.9d5: a escada em L, em U ou helicoidal do modelo que o cálculo não dimensiona: a planta e o corte de cada lance."""
    from estructo.aplicacoes import escada_especial_modelo as em
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    contorno, linhas, perfis = em.contorno_e_corte(escada)
    vistas = [Vista("", [contorno], linhas=linhas)] + [Vista(f"Corte {x}-{x}", [p]) for x, p in zip("AB", perfis)]
    doc = documento(escada.nome, "armadura_escada", em.TIPO, vistas, ESCALA_ESCADA, motivo, escada.id, pavimento_id, empilhar=True)
    doc.multiplicador = max(1, int(multiplicador))
    marcar_multiplicador(doc)
    return doc


def de_escada_com_patamar(conjunto, motivo: str, multiplicador: int = 1) -> dd.DocumentoDesenho:
    """VI.10e8: os dois lances e o patamar que só eles sustentam, quando o cálculo em conjunto não passa."""
    from estructo.aplicacoes import escada_com_patamar as ecp
    from estructo.aplicacoes import escada_especial_modelo as em
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    contornos, linhas, perfis = ecp.contorno_e_corte(conjunto)
    vistas = [Vista("", contornos, linhas=linhas)] + [Vista(f"Corte {x}-{x}", [p]) for x, p in zip("AB", perfis)]
    doc = documento(conjunto.nome, "armadura_escada", em.TIPO, vistas, ESCALA_ESCADA, motivo, conjunto.ids[0], conjunto.pavimento.id,
                    empilhar=True)
    doc.multiplicador = max(1, int(multiplicador))
    marcar_multiplicador(doc)
    return doc


def _corte_da_piscina(calc, eixo: str, plano) -> list:
    """Os polígonos (u, z) do concreto que o plano corta: as lajes de fundo e as paredes (cada uma da laje em que nasce
    ao topo), unidos (sem as linhas dos encontros), como o corte do detalhe armado (`piscina_desenho._corte`)."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    from estructo.aplicacoes import piscina_desenho as pd
    from estructo.piscinas import armacao as ar
    plano = pd._plano(calc, eixo) if plano is None else plano
    pecas = [box(a, lj.z_topo - lj.espessura, b, lj.z_topo) for lj, a, b in pd._lajes_cortadas(calc, eixo, plano)]
    for p, u in pd._paredes_cortadas(calc, eixo, plano):
        zt = ar._laje_da_parede(calc.entrada, p).z_topo
        pecas.append(box(u - p.espessura / 2, zt, u + p.espessura / 2, p.z_topo))
    i = 0 if eixo == "x" else 1
    for t in calc.entrada.tampas:                             # RS.2: a tampa do reservatório, de ponta a ponta
        us = [p[i] for p in t.contorno]
        pecas.append(box(min(us), t.z_fundo, max(us), t.z_topo))
    uniao = unary_union(pecas).buffer(0).simplify(1e-6)       # sem os vértices alinhados dos encontros
    return [list(g.exterior.coords)[:-1] for g in getattr(uniao, "geoms", [uniao]) if not g.is_empty]


def de_piscina(calc, motivo: str, pavimento_id: str = "", elemento_id: str = "") -> dd.DocumentoDesenho:
    """Os cortes do detalhe armado (os escolhidos em planta ou A-A ao longo de x e B-B ao longo de y), só o concreto,
    1:25, com «PISCINA <nome>» e a escala no lugar do detalhe armado. A planta de fôrmas da piscina (só geometria)
    continua saindo; as plantas de armação do fundo não saem."""
    lista = list(getattr(calc, "cortes", None) or []) or [("A", "x", None), ("B", "y", None)]
    vistas = [Vista(f"CORTE {n}-{n}", _corte_da_piscina(calc, eixo, plano)) for n, eixo, plano in lista]
    doc = documento(calc.nome, "armadura_piscina", "piscina", [v for v in vistas if v.contornos], ESCALA_PISCINA,
                    motivo, elemento_id, pavimento_id,
                    {"titulo": f"{'RESERVATÓRIO' if calc.entrada.reservatorio else 'PISCINA'} {calc.nome}"}, empilhar=True)
    doc.aplicacao["piscina"] = calc.nome
    return doc


def de_cortina(cortina, resultado, cota_planta: float, motivo: str, pavimento_id: str = "") -> list:
    """Dois documentos por trecho, com os nomes do detalhe armado (`cortina_desenho.documentos`), para substituí-los
    no «Detalhar elementos»: «<trecho> ESTACAS» com o CORTE TÍPICO (já só forma no detalhe armado: viga, estaca, solo,
    níveis e cotas) e o título dele, e «<trecho> VIGA DE COROAMENTO» em elevação (as estacas penduradas como os pilares
    da viga) e seção. Sem os detalhes das estacas, da armação da viga, das longarinas e os típicos."""
    from estructo.aplicacoes import cortina_desenho as cd
    n = len(resultado.trechos)
    docs = []
    for k, (tr, seg) in enumerate(zip(resultado.trechos, resultado.projeto_app["segments"])):
        d = cd.dados_do_trecho(cortina, tr, seg, cota_planta)
        nome = cd.nome_trecho(cortina, k, n)
        docs.append(_cortina_corte(d, nome, motivo, cortina.id, pavimento_id))
        b, h, s, D = d["viga"]["b"], d["viga"]["h"], d["s"], d["D"]
        Lv = d["comprimento_trecho"] + b
        apoios = [(b / 2 + i * s - D / 2, b / 2 + i * s + D / 2, "") for i in range(int(d["n_estacas"]))]
        elev = Vista("ELEVAÇÃO", [_ret(0.0, 0.0, Lv, h)], apoios=apoios)
        secao = Vista("SEÇÃO", [_ret(0.0, 0.0, b, h)])
        docs.append(documento(f"{nome} VIGA DE COROAMENTO", "armadura_viga", "cortina", [elev, secao], ESCALA_VIGA,
                              motivo, cortina.id, pavimento_id, {"secao": f"{_cm(b)}/{_cm(h)}", "parte": "viga"}))
    return docs


def _cortina_corte(d: dict, nome: str, motivo: str, elemento_id: str, pavimento_id: str) -> dd.DocumentoDesenho:
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.aplicacoes import sapata_desenho as sd
    corte = cd.documento_corte(d, nome)
    f = sd._Folha(corte.escala)
    cx = dd.caixa(corte, so_visiveis=False)
    k = corte.escala / 1000.0
    cd._titulo(f, cx[0], cx[3] + cd.ACIMA_TITULO_MM * k, f"{nome} CORTE TÍPICO", f"(ESCALA 1:{corte.escala})",
               cd.texto_tipologia(d))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=f"{nome} ESTACAS", escala=corte.escala,
                              niveis=list(corte.niveis), objetos=list(corte.objetos) + list(f.objetos),
                              aplicacao={"tipo": TIPO, "elemento": "cortina", "elemento_id": elemento_id,
                                         "motivo": motivo, "parte": "estaca",
                                         # CA3D.2: a estaca vai ao pé calculado também no 3D da cortina recusada
                                         "dados_3d": {k: d[k] for k in ("cortina_id", "trecho", "pe", "H", "D",
                                                                        "topo", "n_estacas")}},
                              pavimento_id=pavimento_id)
    tarjar_impossivel(doc, cx, dd.caixa(doc, so_visiveis=False))
    return doc


# --- o crivo da recusa (D-1290) ----------------------------------------------------------------------------------------
def _erros(avisos) -> list:
    from estructo import avisos as av
    return [a for a in avisos if a.gravidade == av.ERRO and a.codigo not in SERVICO]


def _motivo(erros) -> str | None:
    if not erros:
        return None
    return "; ".join(dict.fromkeys(f"{a.codigo}: {a.mensagem.split(': ', 1)[-1]}" for a in erros))


def recusa_viga(vp) -> str | None:
    """A viga processada que não dimensiona: sem resultado (VIG-01) ou com ERRO de ELU na Central (VIG-02/03/04,
    furos VIG-09/10). Flecha, fissuras e vibração (ELS) não recusam."""
    if not getattr(vp, "ok", True):
        return f"VIG-01: viga não dimensionada ({getattr(vp, 'erro', None) or 'sem resultado do processamento'})"
    from estructo.vigas.central import ResultadoVigaEdificio, avisos_de_vigas
    d = getattr(vp, "dimensionamento", None)
    if d is None:
        return None
    r = ResultadoVigaEdificio("", getattr(vp, "viga_id", "") or "", dimensionamento=d)
    return _motivo(_erros(avisos_de_vigas(None, _SemModelo(), [r])))


class _SemModelo:
    """Edifício vazio para os avisos de uma viga só (o nome e o ponto não entram no motivo)."""
    pavimentos: tuple = ()


def recusa_pilar(projeto, edificio, resultados, pilar_id: str) -> str | None:
    """O pilar com algum lance recusado pelo dimensionamento (PIL-01/02/03/04/09 da Central)."""
    if resultados is None:
        return None
    from estructo.pilares.avisos import avisos_de_pilares
    # só o que a Central lê: a exceção do lance ou o `calculadora.ResultadoPilar` (com `ok`)
    meus = {k: v for k, v in resultados.items() if isinstance(k, tuple) and k and k[0] == pilar_id
            and (isinstance(v, BaseException) or hasattr(v, "ok"))}
    if not meus:
        return None
    return _motivo(_erros(avisos_de_pilares(projeto, edificio, meus)))


def recusa_sapata(item) -> str | None:
    """A sapata calculada (`processamento.SapataProcessada`) com ERRO na Central (solo, flexão, cortante, punção, motor
    do SapataCalc) ou que o motor recusou (`ResultadoSapata.erro`). Sem resultado (sem ações do pórtico) não recusa."""
    if item is None or item.resultado is None:
        return None
    if getattr(item.resultado, "erro", None):
        return f"cálculo recusado ({item.resultado.erro})"
    from estructo.fundacoes.sapatas.central import avisos_de_sapata
    falhas = ((item.resultado.motor or {}).get("envoltoria") or {}).get("falhas") if item.resultado.motor else None
    motivo = _motivo(_erros(avisos_de_sapata(item.nome, item.sapata_id, item.pavimento_id, None, item.resultado)))
    if falhas and not motivo:
        motivo = "; ".join(falhas)
    return motivo


def recusa_corrida(item) -> str | None:
    if item is None:
        return None
    return item.erro


def recusa_bloco(item) -> str | None:
    """O bloco calculado (`processamento.BlocoProcessado`) que não fecha (`erro`) ou com ERRO na Central, menos a
    fissuração do tirante (ELS). Sem resultado (sem ações do pórtico) não recusa."""
    if item is None or item.resultado is None:
        return None
    if item.erro:
        return item.erro
    return _motivo(_erros(item.avisos_central()))


def recusa_muro(muro, res) -> str | None:
    """O muro calculado com o cálculo recusado (`ResultadoMuro.erro`) ou com ERRO na Central (estabilidade, tensão no
    solo, fuste ou base, estacas)."""
    if res is None:
        return None
    if getattr(res, "erro", None):
        return f"cálculo recusado ({res.erro})"
    from estructo.fundacoes.muros.central import avisos_de_muro
    return _motivo(_erros(avisos_de_muro(muro.nome, muro.id, "", None, res)))


def recusa_alavanca(item) -> str | None:
    """A viga alavanca calculada (`processamento.AlavancaProcessada`) com verificação de ELU que não atende (`recusa`:
    viga, sapata de divisa, geotecnia, geometria; e a envoltória da sapata do equilíbrio). Recalque e distorção (ELS)
    não recusam (D-1290); sem combinação de cálculo não recusa (fica a armação de partida, avisada)."""
    return getattr(item, "recusa", None) if item is not None else None


def recusa_escada(dim) -> str | None:
    """A escada lisa calculada (`escada_lisa_dimensionamento.Dimensionamento`) que não dimensiona no ELU: o Md (vão ou
    negativo) que não cabe no lance com armadura simples, armadura sem bitola que atenda ou cortante além de VRd1. A
    flecha (ELS) não recusa (D-1290); o dado inválido segue como antes (partida, avisada)."""
    if dim is None:
        return None
    if getattr(dim, "recusa", None):
        return dim.recusa
    r = dim.resultado
    if r is None:
        return None
    falhas = []
    if not r.principal.ok:
        falhas.append(f"armadura principal As,ef < As,nec = {r.principal.as_necessaria:.2f} cm²/m".replace(".", ","))
    if not r.distribuicao.ok:
        falhas.append("armadura de distribuição")
    for ponta, ng in (r.negativos or {}).items():
        if not ng.camada.ok:
            falhas.append(f"negativo do {ponta}")
    if not r.cortante_ok:
        falhas.append(f"cortante Vd = {r.vd:.1f} > VRd1 = {r.vrd1:.1f} kN/m".replace(".", ","))
    return "; ".join(falhas) or None


# a piscina: só a abertura de fissuras é de serviço (D-1291)
SERVICO_PISCINA = ("Abertura de fissuras",)


def recusa_piscina(calc) -> str | None:
    """A piscina calculada (`piscinas.processamento.CalculoPiscina`) com verificação que não atende, menos a abertura
    de fissuras (ELS, D-1291): tensões no solo, flutuação, armadura de flexão, cortante e reações (elevada)."""
    if calc is None:
        return None
    ruins = [v for v in calc.verificacoes() if not v.atende and not v.item.startswith(SERVICO_PISCINA)]
    return "; ".join(f"{v.item}: {v.valor} (limite {v.limite})" for v in ruins) or None


def recusa_cortina(res) -> str | None:
    """A cortina dimensionada (`fundacoes.cortinas.dimensionamento.ResultadoCortina`) com algum trecho que não atende
    na geotecnia (ficha, passivo, ruptura hidráulica...) ou na estrutura no ELU (flexão, cortante da estaca, viga).
    Fissuração e deslocamento (serviço) não recusam (D-1291); o dado inválido (`erro`) segue como antes (sem detalhe)."""
    if res is None or getattr(res, "erro", None):
        return None
    falhas = []
    for tr in res.trechos:
        st = ((tr.analise or {}).get("resumo") or {}).get("status") or {}
        if not any((st.get(g) or {}).get("estado") == "Não atende" for g in ("geotecnia", "elu")):
            continue
        geo = [c for c in ((tr.analise.get("geotecnia") or {}).get("checks") or ())
               if c.get("origem") != "deslocamento" and c.get("estado") == "Não atende"]
        est = [c for c in ((tr.analise.get("estrutura") or {}).get("checks") or ())
               if c.get("origem") != "fissuracao" and c.get("estado") == "Não atende"]
        nomes = list(dict.fromkeys(str(c.get("verificacao", "")) for c in geo + est)) or ["não atende"]
        falhas.append(f"{tr.nome}: {', '.join(nomes)}")
    return "; ".join(falhas) or None


__all__ = ["TIPO", "Vista", "documento", "eh_impossivel", "de_viga", "de_pilar", "de_sapata", "de_bloco", "de_muro",
           "recusa_viga", "recusa_pilar", "recusa_sapata", "recusa_corrida", "recusa_bloco", "recusa_muro",
           "de_alavanca", "de_escada", "de_escada_que_gira", "de_piscina", "de_cortina", "recusa_alavanca", "recusa_escada",
           "recusa_piscina", "recusa_cortina"]
