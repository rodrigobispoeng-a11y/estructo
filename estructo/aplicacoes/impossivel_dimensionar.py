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
ESCALA_25_ATE = 2.0             # m: fundação até 2,00 m de maior lado em 1:25, acima 1:50 (`sapata_desenho`)
ESCALA_VIGA, ESCALA_PILAR, ESCALA_MURO = 50, 25, 50
APOIO = 0.40                    # m: o pilar pendurado sob a viga, na elevação

# códigos de ERRO da Central que são de serviço (o elemento dimensiona; o detalhe armado continua): flecha, fissuração
# e vibração das vigas, fissuração do tirante do bloco (D-1290)
SERVICO = frozenset({"VIG-05", "VIG-07", "VIG-08", "BLO-21"})

Ponto = tuple[float, float]


@dataclass
class Vista:
    """Uma vista do elemento, nas coordenadas dele (m): `contornos` (polígonos fechados do concreto), `pilares`
    (polígonos), `estacas` ((centro, raio)), `apoios` (na elevação da viga: (s0, s1, nome), o pilar pendurado sob a
    viga entre as abscissas s0 e s1) e o subtítulo."""
    subtitulo: str
    contornos: list = field(default_factory=list)
    pilares: list = field(default_factory=list)
    estacas: list = field(default_factory=list)
    apoios: list = field(default_factory=list)

    def _apoios(self) -> list:
        return [[(s0, 0.0), (s0, -APOIO), (s1, -APOIO), (s1, 0.0)] for s0, s1, _n in self.apoios]

    def caixa(self) -> tuple[float, float, float, float]:
        pts = [p for c in (*self.contornos, *self.pilares, *self._apoios()) for p in c]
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
              elemento_id: str = "", pavimento_id: str = "", extra: dict | None = None) -> dd.DocumentoDesenho:
    """O detalhe só com a geometria: as vistas lado a lado (topos alinhados), cada uma com a cota da largura embaixo
    e a da altura à esquerda, o nome (4 mm) e a escala na posição do detalhe armado do elemento (`_cabecalho`), e a
    tarja «IMPOSSÍVEL DIMENSIONAR» a 45° por cima. `extra`: a seção «b/h» da viga, o subtítulo e o título do muro."""
    mm = escala / 1000.0
    objetos: list = []
    caixas: list = []
    x, fundo = 0.0, 0.0
    for v in vistas:
        x0, y0, x1, y1 = v.caixa()
        dx, dy = x - x0, -y1                         # o topo de todas as vistas em y = 0

        def t(p, dx=dx, dy=dy):
            return (p[0] + dx, p[1] + dy)
        for c in v.contornos:
            objetos.append(_linha(N_CONTORNO, [t(p) for p in c]))
        for c in v.pilares:
            objetos.append(_linha(N_PILAR, [t(p) for p in c]))
        for c, r in v.estacas:
            objetos.append(dd.ObjetoDesenho(nivel=N_ESTACA, primitiva=Primitiva("Círculo", [t(c)], raio=r)))
        for (s0, s1, nome_apoio), c in zip(v.apoios, v._apoios()):
            objetos.append(_linha(N_PILAR, [t(p) for p in c], fechada=False))
            if nome_apoio:
                _centrado(objetos, N_TITULO, nome_apoio, t(((s0 + s1) / 2, 0.0))[0],
                          t((0.0, -APOIO))[1] - (1.5 + ESCALA_TEXTO_MM) * mm, ESCALA_TEXTO_MM, mm)
        a, b = t((x0, y0)), t((x1, y0))
        if v.apoios:                                 # a cota embaixo dos nomes dos apoios
            a, b = t((x0, y0 - (3.5 + ESCALA_TEXTO_MM) * mm)), t((x1, y0 - (3.5 + ESCALA_TEXTO_MM) * mm))
        _cota(objetos, a, b, (0.0, -1.0), mm)
        _cota(objetos, t((x0, y1 - _altura_concreto(v))), t((x0, y1)), (-1.0, 0.0), mm)
        caixas.append((t((x0, y0))[0], t((x0, y0))[1], t((x1, y1))[0], 0.0))
        if v.subtitulo and elemento == "bloco":     # «PLANTA» na face esquerda da forma (regra fixa, 22/11/2026)
            objetos.append(_texto(N_TITULO, v.subtitulo, (a[0], 4.0 * mm), BLOCO_TITULO_MM))
        elif v.subtitulo:
            _centrado(objetos, N_TITULO, v.subtitulo, (a[0] + b[0]) / 2, 4.0 * mm, SUBTITULO_MM, mm)
        fundo = min(fundo, a[1])
        x = b[0] + ESPACO_VISTAS_MM * mm
    _cabecalho(objetos, elemento, nome, escala, extra or {}, mm)
    doc = dd.DocumentoDesenho(tipo=tipo_documento, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, s) for n, s in NIVEIS], objetos=objetos,
                              aplicacao={"tipo": TIPO, "elemento": elemento, "elemento_id": elemento_id,
                                         "motivo": motivo},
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
    elif elemento == "viga":
        y = y1 + 2.0 * t
        objetos.append(_texto(N_TITULO, nome, (x0, y), TITULO_DETALHE_MM))
        if extra.get("secao"):
            xs = x0 + largura_do_texto(nome, TITULO_DETALHE_MM * mm) + 4.0 * mm
            objetos.append(_texto(N_TITULO, extra["secao"], (xs, y), VIGA_SECAO_MM))
    else:                                            # pilar
        objetos.append(_texto(N_TITULO, nome, (x0, y1 + 3.0 * mm), TITULO_DETALHE_MM))
        _centrado(objetos, N_TITULO, f"1:{escala}", (x0 + _x1) / 2, y0 - 7.0 * mm, PILAR_ESCALA_MM, mm)


def _altura_concreto(v: Vista) -> float:
    """A altura cotada à esquerda: a do concreto (sem os apoios pendurados da elevação)."""
    pts = [p for c in (*v.contornos, *v.pilares) for p in c]
    pts += [(c[0], c[1] + s * r) for c, r in v.estacas for s in (-1, 1)]
    ys = [p[1] for p in pts]
    return max(ys) - min(ys)


def eh_impossivel(doc) -> bool:
    return isinstance(getattr(doc, "aplicacao", None), dict) and doc.aplicacao.get("tipo") == TIPO


# --- os elementos ----------------------------------------------------------------------------------------------------
def apoios_da_viga(edificio, pavimento_id: str, viga) -> list[tuple[float, float, str]]:
    """(s0, s1, nome) dos pilares da planta que a linha da viga atravessa, pelas abscissas ao longo dela (m)."""
    from shapely.geometry import LineString, Polygon
    from estructo.modelo.blocos import secao_do_pilar
    pts = [tuple(map(float, p)) for p in getattr(viga, "pontos", []) or []]
    if edificio is None or len(pts) < 2:
        return []
    eixo = LineString(pts)
    saida = []
    for p in edificio.pilares:
        if not any(getattr(ln, "pavimento_id", None) == pavimento_id for ln in p.lances):
            continue
        try:
            secao = Polygon(secao_do_pilar(edificio, p, pavimento_id))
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


def de_muro(muro, motivo: str, pavimento_id: str = "") -> list[dd.DocumentoDesenho]:
    """Um documento por trecho, com os nomes do detalhe armado («M1», ou «M1-T1», «M1-T2»... com mais de um trecho,
    `muro.detalhar_muro`), para substituí-los no «Detalhar elementos»."""
    from estructo.modelo import muros as mu
    secao = Vista("SEÇÃO", [list(p) for p in mu.poligonos_secao(muro).values() if p])
    trechos = mu._trechos(muro.pontos) or [((0.0, 0.0), (0.0, 0.0))]
    nomes = [f"{muro.nome}-T{k}" for k in range(1, len(trechos) + 1)] if len(trechos) > 1 else [muro.nome]
    titulo = f"MURO DE ARRIMO EM {muro.tipologia} H={_cm(float(muro.altura))}"
    return [documento(nome, "armadura_fundacao", "muro", [secao], ESCALA_MURO, motivo, muro.id, pavimento_id,
                      {"titulo": titulo, "subtitulo": f"{nome}  L = {math.ceil(math.dist(*tr) * 100 - 1e-6)} cm"})
            for nome, tr in zip(nomes, trechos)]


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


__all__ = ["TIPO", "Vista", "documento", "eh_impossivel", "de_viga", "de_pilar", "de_sapata", "de_bloco", "de_muro",
           "recusa_viga", "recusa_pilar", "recusa_sapata", "recusa_corrida", "recusa_bloco", "recusa_muro"]
