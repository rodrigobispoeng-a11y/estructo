"""Perspectiva e planta de montagem das vigas da estrutura metálica (MET.22d): cada peça vista por cima no lugar, a marca ao longo dela e os
nós circulados com o número do detalhe. Sem Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes import metalica_nos as mn
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    ESCALAS_DE_PLANTA,
    MONTAGEM,
    N_MARCA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    PLANTA_MM,
    _documento,
    _escala,
    _Folha,
    _largura,
    _unicos,
)
from estructo.desenho.dxf_documento import PERSPECTIVA
from estructo.geometria import encontro_de_solidos as enc
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps

AZIMUTE, ELEVACAO = -105.0, 35.264          # graus: de onde se olha a perspectiva
ESCALAS_DA_PERSPECTIVA = (20, 25, 30, 40, 50, 60, 70, 75, 80, 90, 100, 120, 125, 150, 175, 200, 250, 300, 400, 500)
PERSPECTIVA_MM = (620.0, 430.0)
DO_CANTO_MM = (330.0, 200.0)             # AS.2y: as quatro cabem numa folha A1
ESCALAS_DOS_CANTOS = tuple(x for x in ESCALAS_DA_PERSPECTIVA if x >= 100)          # Eng. Rodrigo, 01/01/2027: em 1:100
ESCALAS_MAIORES_DOS_CANTOS = (50, 75)    # a maior em que as quatro cabem na folha, antes do 1:100: «adote a que obtiver o melhor aproveitamento» (01/01/2027)
MESMO_NIVEL = 300.0                        # mm entre os topos das vigas do mesmo pavimento
MIUDO_MM = 0.5                             # no papel: a chapa menor do que isto não sai na planta
MENOR_LINHA_MM = 0.05                      # no papel, na perspectiva
CF = "CF = contraflecha no meio do vão, em mm"               # AS.9l


# --- perspectiva ------------------------------------------------------------------------------------------------------------
DE_PERTO = 20                                            # escala: daí para baixo a vista é um detalhe, com o perfil do contraventamento
CORTADA_MM = 100.0                                       # a peça que acaba a mais do que isto da ponta dela foi cortada pela vista
FILA_DO_MEIO_MM = 7.0                                    # MET.37: a fila das terças, entre o desenho e a dos eixos


def olhar(azimute: float = AZIMUTE, elevacao: float = ELEVACAO) -> tuple[np.ndarray, np.ndarray]:
    az, el = math.radians(azimute), math.radians(elevacao)
    para = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    direita = np.cross(mv.Z, para)
    direita /= np.linalg.norm(direita)
    return direita, np.cross(para, direita)


def perspectiva(o, corpos, titulo: str, ordem: int, papel=PERSPECTIVA_MM, furos=(), de_onde=(AZIMUTE, ELEVACAO), escala: int = 0, nome: str = "", escalas=None,
                **dados):
    """Todas as peças como estão no modelo. `furos`: [(corpo, segmentos)] de `metalica_cena.aneis_dos_furos`; `de_onde`: (azimute, elevação)
    em graus; `escala` 0: a que couber no papel."""
    if not corpos:
        return None
    x, y = olhar(*de_onde)
    lo, hi = extensao(corpos, x, y)
    nome = nome or titulo.capitalize()
    f = _Folha(escala or o.escala(nome, _escala(escalas or ESCALAS_DA_PERSPECTIVA, (hi[0] - lo[0], papel[0]), (hi[1] - lo[1], papel[1]))))
    f.em(0.0, 0.0)
    linhas_da_perspectiva(f, corpos, x, y, furos)
    x0, y0, x1, _y1 = f.caixa()
    mv.titulo(f, titulo, ((x0 + x1) / 2 - _largura(titulo, 4.0) / 2 * f.mm, y0 - 8.0 * f.mm))
    d = _documento(f, nome, MONTAGEM, ordem, **dados)
    for n in d.niveis:                                       # a pena fina: na escala dela, parafusos e chapas ficam a menos de 0,3 mm um do outro
        if n.numero in mv.NIVEL_DO_TIPO.values():
            n.nome += " " + PERSPECTIVA
    return d


ESCALA_DAS_CONCORDANCIAS = 20                            # em escala menor as duas linhas do raio encostam uma na outra
CANTOS = ((-120.0, "FRENTE E ESQUERDA"), (-60.0, "FRENTE E DIREITA"), (60.0, "FUNDOS E DIREITA"), (120.0, "FUNDOS E ESQUERDA"))
DO_TITULO_MM = 16.0                                      # de papel: o título e a escala embaixo da perspectiva
ALTURA_DO_CANTO = 19.0                                   # graus


def dos_cantos(o, cena: mc.Cena) -> list:
    """AS.2y: a estrutura vista dos quatro cantos, com os eixos que se encontram em cada um no título."""
    corpos, furos = da_perspectiva(cena), dos_furos(cena.pecas)
    exs, eys = mv.ortogonais(o.eixos)
    saida = []
    maior = next((x for x in ESCALAS_MAIORES_DOS_CANTOS if _cabem_os_cantos(corpos, x)), 0)
    escalas, papel = ((maior,), (math.inf, math.inf)) if maior else (ESCALAS_DOS_CANTOS, DO_CANTO_MM)
    for k, (az, lados) in enumerate(CANTOS):
        canto = f"CANTO DOS EIXOS {(exs[0] if math.cos(math.radians(az)) < 0 else exs[-1])[1]} E {(eys[0] if az < 0 else eys[-1])[1]}" if exs and eys else lados
        saida.append(perspectiva(o, corpos, f"PERSPECTIVA {k + 1} - {canto}", k / 10, papel, furos=furos, de_onde=(az, ALTURA_DO_CANTO), nome=f"Perspectiva {k + 1}", escalas=escalas))
    return saida


def _cabem_os_cantos(corpos, escala: int) -> bool:
    """As quatro perspectivas numa folha A1, em fileiras de cima para baixo: a fileira que passa da altura do carimbo só tem a largura ao lado dele."""
    from estructo.desenho import folhas_metalicas as fm
    from estructo.modelo.pranchas import CriteriosPranchas
    if not corpos:
        return False
    c = CriteriosPranchas()
    (largura, acima), (ao_lado, altura) = fm.espacos("A1", c)
    x = topo = da_fileira = 0.0
    for az, _lados in CANTOS:
        lo, hi = extensao(corpos, *olhar(az, ALTURA_DO_CANTO))
        w, h = (hi[0] - lo[0]) / escala, (hi[1] - lo[1]) / escala + DO_TITULO_MM
        if x and x + w > (largura if topo + max(da_fileira, h) <= acima else ao_lado):
            x, topo, da_fileira = 0.0, topo + da_fileira + c.espacamento_vertical, 0.0
        if x + w > (largura if topo + h <= acima else ao_lado) or topo + h > altura:
            return False
        x, da_fileira = x + w + c.espacamento_horizontal, max(da_fileira, h)
    return True


def extensao(corpos, x, y) -> tuple:
    """(menores, maiores) das caixas dos corpos nas direções x e y da vista, mm."""
    q = np.array([p for c in corpos for p in np.array(np.meshgrid(*zip(*c.caixa))).T.reshape(-1, 3)]) @ np.column_stack([x, y])
    return q.min(0), q.max(0)


def linhas_da_perspectiva(f: _Folha, corpos, x, y, furos=()) -> None:
    """O desenho com o meio dos corpos na origem de `f`."""
    lo, hi = extensao(corpos, x, y)
    if f.escala <= ESCALA_DAS_CONCORDANCIAS:
        corpos = [enc.com_os_raios(c) if c.tipo == pd.PERFIL else c for c in corpos]
        furos = [*furos, *enc.interseccoes([c for c in corpos if c.tipo in (pd.PERFIL, pd.CHAPA)])]
        furos = [*furos, *((replace(c, tipo=mv.CONCORDANCIA), c.concordancias) for c in corpos if c.concordancias is not None and len(c.concordancias))]
    ls = vs.perspectiva(corpos, x, y, MENOR_LINHA_MM * f.escala, furos)
    meio = (lo + hi) / 2
    ls = [vs.Linha((a.a[0] - meio[0], a.a[1] - meio[1]), (a.b[0] - meio[0], a.b[1] - meio[1]), a.oculta, a.cortada, a.corpo) for a in ls]
    mv.desenhar(f, ls)


def da_perspectiva(cena: mc.Cena) -> list:
    """Tudo, menos as lajes, que esconderiam a estrutura."""
    return [*(c for p in cena.pecas for c in p.corpos), *cena.blocos, *cena.grouts, *miudos(cena.parafusos, cena.chumbadores),
            *cena.arruelas, *cena.porcas, *cena.ancoras]


def miudos(parafusos, chumbadores) -> list:
    return [*(c for b in parafusos for c in mc.corpos_do_parafuso(b, 0.0 if b.forma is not None else mv.pega(b))),
            *(c for b in chumbadores for c in mc.corpos_do_chumbador(b))]


def dos_furos(pecas) -> list:
    return [x for p in pecas for x in mc.aneis_dos_furos(p)]


JUNTOS_MM = 1.5                  # de papel: dois nós no mesmo ponto da vista


# --- níveis -----------------------------------------------------------------------------------------------------------------
@dataclass(eq=False)
class Nivel:
    z: float                                  # topo das vigas, mm
    nome: str
    vigas: list = field(default_factory=list)


def niveis(edificio, cena: mc.Cena) -> list[Nivel]:
    """Os topos das vigas, de baixo para cima, com o nome do pavimento mais perto."""
    saida: list[Nivel] = []
    inclinadas = [v for v in cena.vigas if abs(float(v.R[2, 0])) > 0.01]
    retas = [v for v in cena.vigas if v not in inclinadas]
    for v in sorted(retas or inclinadas, key=lambda v: v.topo):
        if not saida or v.topo - saida[-1].z > MESMO_NIVEL:
            saida.append(Nivel(v.topo, ""))
        saida[-1].vigas.append(v)
    for n in saida:
        tops = sorted(round(v.topo) for v in n.vigas)
        n.z = float(max(set(tops), key=tops.count))
        pav = min(edificio.pavimentos, key=lambda p: abs(1000 * p.cota - n.z), default=None)
        n.nome = pav.nome if pav is not None and abs(1000 * pav.cota - n.z) < 700 else f"Nível {n.z / 1000:+.2f}".replace(".", ",")
    # MET.28c: a inclinada sai na planta do nível mais perto do topo dela
    for v in inclinadas if retas else ():
        min(saida, key=lambda n: abs(n.z - v.topo)).vigas.append(v)
    return saida


# --- a peça vista por cima ----------------------------------------------------------------------------------------------------
class Desenhista:
    """As linhas de cada forma de peça, uma vez só, levadas para cada lugar."""

    def __init__(self, f: _Folha) -> None:
        self.f, self.guardadas = f, {}

    def viga(self, v: mc.Peca) -> tuple[list, list]:
        """([(a, b)] cheias, [(a, b)] das almas), em mm no edifício."""
        k = v.forma if v.forma is not None else id(v)
        if k not in self.guardadas:
            es = v.R[:, 0] * (1, 1, 0)
            deitada = np.linalg.norm(es) > 0.5
            es = es / np.linalg.norm(es) if deitada else mv.X
            eu = np.cross(mv.Z, es)
            menor = MIUDO_MM * self.f.escala
            cs = [c for c in v.corpos if c.tipo == pd.PERFIL or min(np.ptp(np.array(c.caixa), 0)[:2]) > menor]
            ls = mv.linhas(self.f, cs, v.T, es, eu)
            almas = [tuple(np.array([(p - v.T) @ es, (p - v.T) @ eu]) for p in s) for c in v.corpos if c.tipo == pd.PERFIL and (s := _eixo(c)) is not None]
            self.guardadas[k] = ([(np.array(x.a), np.array(x.b)) for x in ls], almas, v.R.copy())
        ls, almas, _R = self.guardadas[k]
        es = v.R[:, 0] * (1, 1, 0)
        es = es / np.linalg.norm(es) if np.linalg.norm(es) > 0.5 else mv.X
        B = np.column_stack([es, np.cross(mv.Z, es)])[:2]
        T = v.T[:2]
        return [(T + B @ a, T + B @ b) for a, b in ls], [(T + B @ a, T + B @ b) for a, b in almas]

    def pilar(self, p: mc.Peca, topo: float) -> list:
        """A seção logo abaixo do topo das vigas, com as chapas do nó."""
        k = ("p", p.forma if p.forma is not None else id(p), round(topo - p.T[2]))
        x, y = p.R[:, 1], p.R[:, 2]
        if k not in self.guardadas:
            z = min(topo + 1.0, p.topo - 40.0)
            cs = [c for c in p.corpos if c.caixa[1][2] > z - 700 and (c.tipo == pd.PERFIL or not _tampa(c, p, z))]
            ls = mv.linhas(self.f, cs, p.T, x, y, [((0, 0, z), (0, 0, -1.0)), ((0, 0, z - 700), mv.Z)] if np.cross(x, y)[2] > 0 else
                           [((0, 0, z), (0, 0, -1.0)), ((0, 0, z - 700), mv.Z)])
            self.guardadas[k] = [(np.array(a.a), np.array(a.b), a.cortada) for a in ls]
        B = np.column_stack([x, y])[:2]
        return [(p.T[:2] + B @ a, p.T[:2] + B @ b, c) for a, b, c in self.guardadas[k]]


def _tampa(c, p: mc.Peca, z: float) -> bool:
    eixo = p.T[:2]
    return c.caixa[1][2] - c.caixa[0][2] < 60 and c.caixa[0][2] > z - 60 and bool((c.caixa[0][:2] < eixo).all() and (c.caixa[1][:2] > eixo).all())


def _eixo(c: vs.Corpo):
    """A linha da alma do perfil deitado, de ponta a ponta."""
    ps = np.vstack(c.faces)
    m = (ps.min(0) + ps.max(0)) / 2
    d = np.linalg.svd(ps - ps.mean(0), full_matrices=False)[2][0]
    s = (ps - m) @ d
    if np.ptp(s) < 600:
        return None
    u = np.cross(mv.Z, d)
    n = np.linalg.norm(u)
    if n < 0.3:
        return None
    u /= n
    h = (ps - m) @ u
    m = m + u * (h.min() + h.max()) / 2
    return m + d * s.min(), m + d * s.max()


def vigas_e_pilares(f: _Folha, vigas, pilares, topo: float, parafusos, oc: mv.Ocupado | None = None, recorte=None) -> None:
    """`f` em m do edifício. `recorte`: polígono (m) fora do qual nada sai."""
    des = Desenhista(f)

    def reta(nivel, a, b, traco=None):
        for p, q in _aparada((a / 1000, b / 1000), recorte):
            if traco:
                mv._tracejar(f, nivel, p, q, traco)
            else:
                f.prim(nivel, "Linha", [p, q])
            if oc is not None:
                oc.reta(p, q)
    for v in vigas:
        cheias, almas = des.viga(v)
        for a, b in cheias:
            reta(N_PERFIL, a, b)
        for a, b in almas:
            reta(N_OCULTA, a, b, mv.TRACO_LONGO)
    for p in pilares:
        for a, b, cortada in des.pilar(p, topo):
            reta(N_PERFIL if cortada else mv.N_CHAPA, a, b)
    vistos = set()
    for b in parafusos:
        k = tuple(np.round((b.p[:2] + b.d[:2] * b.mm / 2) / 8).astype(int))
        if k in vistos or recorte is not None and not _dentro(recorte, b.p / 1000):
            continue
        vistos.add(k)
        f.em(0.0, 0.0)
        mv.parafuso(f, b, np.zeros(3), mv.X, mv.Y, simples=True)


def _dentro(poli, p) -> bool:
    from shapely.geometry import Point
    return poli.contains(Point(p[0], p[1]))


def _aparada(s, poli) -> list:
    a, b = (tuple(map(float, p[:2])) for p in s)
    if poli is None:
        return [(a, b)]
    from shapely.geometry import LineString
    g = LineString([a, b]).intersection(poli)
    return [(q.coords[0], q.coords[-1]) for q in getattr(g, "geoms", [g]) if q.geom_type == "LineString" and q.length > 1e-4]


# --- marcas -----------------------------------------------------------------------------------------------------------------
def marca_ao_longo(f: _Folha, oc: mv.Ocupado, texto: str, a, b, meia: float, altura: float = sd.TEXTO_MM, preferir: float = 0.0, inteira: bool = False) -> None:
    """A marca paralela à peça, ao lado dela, no lugar mais livre. `a`, `b` e `meia` (largura) em m da folha. `inteira`: nenhum outro texto passa entre as letras dela."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = float(np.linalg.norm(b - a))
    if n < 1e-6:
        return
    d = (b - a) / n
    if d[0] < -1e-6 or abs(d[0]) <= 1e-6 and d[1] < 0:
        a, b, d = b, a, -d
    g = np.array([-d[1], d[0]])
    w = _largura(texto, altura) * f.mm
    melhor, opcoes, quadros = None, [], []
    r = 0.42 * altura * f.mm
    for i, t in enumerate((0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.18, 0.82)):
        for lado in (-1.0, 1.0):
            for k, fora in enumerate((1.5, 2.3)):
                c = a + d * n * t + g * lado * (meia + (altura / 2 + fora - 0.5) * f.mm)
                opcoes.append((c, 0.12 * i + 0.3 * k + 0.05 * (lado != (preferir or -1.0)) + 0.6 * (w > n)))
                quadros += [(m[0] - r, m[1] - r, m[0] + r, m[1] + r) for m in (c + d * w * s for s in np.linspace(-0.5, 0.5, 5))]
    pesos = oc.pesos(quadros)
    for j, (c, extra) in enumerate(opcoes):
        v = sum(pesos[5 * j:5 * j + 5], 0.0) + extra
        if melhor is None or v < melhor[0]:
            melhor = (v, c)
    _v, c = melhor
    f.texto(N_MARCA, texto, tuple(c), altura_mm=altura, angulo=math.atan2(d[1], d[0]))
    for s in np.linspace(-0.5, 0.5, max(5, round(w / (altura * f.mm))) if inteira else 5):
        m = c + d * w * s
        r = 0.55 * altura * f.mm
        oc.caixa(m[0] - r, m[1] - r, m[0] + r, m[1] + r)


def meia_largura(v: mc.Peca) -> float:
    return ml._meia_largura(v) / 1000


def trecho_maior(v: mc.Peca) -> tuple:
    """O trecho reto mais comprido da peça, em m."""
    es = [s for c in v.corpos if c.tipo == pd.PERFIL and (s := _eixo(c)) is not None]
    a, b = max(es, key=lambda s: float(np.linalg.norm(s[1] - s[0]))) if es else v.pontas
    return a[:2] / 1000, b[:2] / 1000


# --- a planta das vigas -------------------------------------------------------------------------------------------------------
def planta(o, cena: mc.Cena, n: Nivel, detalhes, torres, ordem: int):
    """`detalhes`: os das ligações; `torres`: as que têm detalhe próprio, com `numero`, `contorno` (m) e `nome`."""
    from estructo.aplicacoes import metalica_ligacoes_lidas as ll
    dela = {id(v) for v in n.vigas}
    nos = [q for q in mc.nos(cena) if any(id(v) in dela for v in (q.apoio, *q.vigas))]
    pilares = {id(p): p for p in cena.pilares if p.caixa[0][2] < n.z - 700 and p.caixa[1][2] > n.z - 600}
    xs = [p[:2] / 1000 for v in n.vigas for p in v.pontas] + [p.T[:2] / 1000 for p in pilares.values()]
    (x0, y0), (x1, y1) = np.min(xs, 0), np.max(xs, 0)
    nome = f"Planta de montagem das vigas - {n.nome}"
    f = _Folha(o.escala(nome, _escala(ESCALAS_DE_PLANTA, (1000 * (x1 - x0), PLANTA_MM[0] - 60), (1000 * (y1 - y0), PLANTA_MM[1] + 65))))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    parafusos = [b for b in cena.parafusos if any(id(p) in dela for p in b.pecas)]
    vigas_e_pilares(f, n.vigas, pilares.values(), n.z, parafusos, oc)
    exs, eys = mv.ortogonais(o.eixos)
    caixa = (float(x0), float(y0), float(x1), float(y1))
    alem = 27.0 * f.mm
    mv.eixos(f, o.eixos, caixa, (alem, alem, alem, alem), oc)
    cotas_dos_eixos(f, [v for v, _n in exs], [v for v, _n in eys], caixa, oc)
    marcados = _circular(f, oc, detalhes, nos, torres, caixa)
    centro = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    for v in sorted(n.vigas, key=lambda v: float(np.linalg.norm(v.pontas[1] - v.pontas[0]))):
        a, b = trecho_maior(v)
        marca_ao_longo(f, oc, cena.na_planta(v.marca), a, b, meia_largura(v), preferir=_para_dentro(a, b, centro))
    etiquetas(f, oc, cena, [(q, q.ponto[:2] / 1000) for q in nos if q.chave not in marcados] +
              [(q, q.ponto[:2] / 1000) for q in ll.na_vista(cena, [*n.vigas, *pilares.values()], lambda q: abs(q.ponto[2] - n.z) < 700)])
    bx0, by0, bx1, _by1 = f.caixa()
    y = by0 - 4.0 * f.mm
    mv.titulo(f, f"PLANTA DE MONTAGEM DAS VIGAS - {n.nome.upper()}", (bx0, y), sob=CF if any(v.marca in cena.contraflechas for v in n.vigas) else "")
    if cena.prefixo:
        w = (_largura(f"* = {cena.prefixo}", 2.5) + 8) * f.mm
        mv.legenda(f, cena.prefixo, (bx1 - w, y + 3.0 * f.mm))
    return _documento(f, nome, MONTAGEM, ordem, pavimento_nome=n.nome)


def etiquetas(f: _Folha, oc, cena: mc.Cena, itens, raio: float = 0.10) -> None:
    """O nome de cada nó (MET.28). `itens`: [(nó, ponto em m da folha)]; os nós que coincidem na vista vão numa etiqueta só."""
    juntos: list[tuple] = []
    for n, p in itens:
        nome = cena.nomes.get(n.chave)
        if nome is None or n.repetido:
            continue
        perto = next((j for j in juntos if math.dist(j[0], p) < JUNTOS_MM * f.mm), None)
        if perto is None:
            juntos.append((tuple(map(float, p)), [nome]))
        elif nome not in perto[1]:
            perto[1].append(nome)
    for p, nomes in juntos:
        mv.etiqueta(f, oc, mn.juntos(nomes), p, raio)


def contraventamentos(edificio) -> dict:
    """{id: a barra} dos contraventamentos lançados: na planta e na elevação sai só o eixo deles, tracejado (Rodrigo, 26/12/2026)."""
    return {b.id: b for b in edificio.barras_metalicas if b.funcao == "Contraventamento"}


def eixos_dos_contraventamentos(pecas, contra: dict) -> list[tuple]:
    """(ponta, ponta), em mm, do eixo de cada barra de `contra`: de nó a nó, ou até onde a caixa da vista cortou a peça. A barra interrompida
    no cruzamento do X são dois pedaços na cena e um eixo só no desenho."""
    por: dict[str, list] = {}
    for p in pecas:
        por.setdefault(p.elemento_id, []).append(p)
    return [_eixo_da_barra(ps, contra[i]) for i, ps in por.items()]


def _eixo_da_barra(pedacos, b) -> tuple:
    inicio, fim = (np.array(q, float) * 1000 for q in (b.inicio, b.fim))
    d = (fim - inicio) / np.linalg.norm(fim - inicio)
    pontas = []                                              # (o ponto, se a peça acaba nele sem ser cortada pela vista)
    for p in pedacos:
        s = (np.vstack([fa for c in p.corpos if c.tipo == pd.PERFIL for fa in c.faces]) - p.T) @ p.R[:, 0]
        pontas += [(p.ponto(onde), abs(onde - da_peca) < CORTADA_MM) for onde, da_peca in ((float(s.min()), p.s0), (float(s.max()), p.s1))]
    perto = float(np.linalg.norm(fim - inicio)) / 4          # a ponta do pedaço no meio do vão não é a do nó
    return tuple(no if inteira and np.linalg.norm(no - q) < perto else q
                 for no, (q, inteira) in ((inicio, min(pontas, key=lambda x: float(x[0] @ d))), (fim, max(pontas, key=lambda x: float(x[0] @ d)))))


def eixo_tracejado(f: _Folha, oc: mv.Ocupado, a, b) -> None:
    """`a` e `b` em mm da vista."""
    mv.reta_tracejada(f, N_PERFIL, tuple(map(float, a)), tuple(map(float, b)), mv.TRACO_LONGO)
    oc.reta(f.p(a), f.p(b))


def _tercas(edificio, barras) -> tuple[list, list]:
    """(x, y) em m das terças de cada direção, medidas em planta no eixo: as posições que a montagem precisa."""
    xs, ys, sao = [], [], {b.id for b in edificio.barras_metalicas if b.funcao == "Terça"}
    for p in barras:
        a, b = (q[:2] / 1000 for q in p.pontas)
        if p.elemento_id in sao or p.nome == "Terça":
            if abs(a[0] - b[0]) < 0.001:
                xs.append(float(a[0]))
            elif abs(a[1] - b[1]) < 0.001:
                ys.append(float(a[1]))
    return xs, ys


def cobertura(o, cena: mc.Cena, ordem: int):
    """As barras em qualquer posição (terças, contraventamentos, vigas de cobertura e tesouras) vistas por cima, com os pilares embaixo."""
    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import metalica_ligacoes_lidas as ll
    barras = [p for p in cena.pecas if p.elemento in (fb.BARRA, fb.TRELICA) and _em_planta(p) > 500 and not _de_parede(p)] + _da_cobertura_lida(cena)
    if not barras:
        return None
    xs = [q[:2] / 1000 for p in barras for q in p.caixa] + [p.T[:2] / 1000 for p in cena.pilares]
    (x0, y0), (x1, y1) = np.min(xs, 0), np.max(xs, 0)
    nome = "Planta da cobertura"
    f = _Folha(o.escala(nome, _escala(ESCALAS_DE_PLANTA, (1000 * (x1 - x0), PLANTA_MM[0] - 60), (1000 * (y1 - y0), PLANTA_MM[1] + 65))))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    contra = contraventamentos(o.edificio)
    # sem as chapas de nó, que saem nos detalhes
    ls = mv.linhas(f, [*(c for p in barras if p.elemento_id not in contra for c in p.corpos if c.tipo == pd.PERFIL), *(p.corpos[0] for p in cena.pilares)], np.zeros(3), mv.X, mv.Y)
    ls = mv.sem_coladas(ls, 0.3 * f.escala, True)
    mv.desenhar(f, ls)
    for a in ls:
        oc.reta(f.p(a.a), f.p(a.b))
    for pontas in eixos_dos_contraventamentos([p for p in barras if p.elemento_id in contra], contra):
        eixo_tracejado(f, oc, *(q[:2] for q in pontas))
    exs, eys = mv.ortogonais(o.eixos)
    caixa = (float(x0), float(y0), float(x1), float(y1))
    tercas = _tercas(o.edificio, barras)
    mv.eixos(f, o.eixos, caixa, (27.0 * f.mm + (FILA_DO_MEIO_MM * f.mm if any(tercas) else 0.0),) * 4, oc)
    cotas_dos_eixos(f, [v for v, _n in exs], [v for v, _n in eys], caixa, oc, meio=tercas)
    # os detalhes antes das marcas, que têm a peça inteira para se acomodar
    daqui = {id(p) for p in barras}
    etiquetas(f, oc, cena, [(n, n.lugar[:2] / 1000) for n in mc.nos(cena) if n.tipo in mc.DAS_BARRAS and any(id(v) in daqui for v in n.vigas)] +
              [(n, n.ponto[:2] / 1000) for n in ll.na_vista(cena, [*barras, *cena.vigas], lambda n: any(id(p) in daqui for p in n.pecas))])
    for p in sorted(barras, key=lambda p: (p.elemento != fb.TRELICA, _em_planta(p))):
        a, b = (q[:2] / 1000 for q in p.pontas)
        if p.elemento_id in contra:
            marca_ao_longo(f, oc, cena.nome(p.marca), a, b, 0.0)
            continue
        # a largura em planta, para a marca ficar ao lado dela
        q = (np.concatenate([fa for c in p.corpos for fa in c.faces]) - p.T) @ np.cross(mv.Z, p.R[:, 0] * (1, 1, 0)) / max(_em_planta(p) / abs(p.s1 - p.s0), 1e-6)
        marca_ao_longo(f, oc, cena.na_planta(p.marca), a, b, float(np.abs(q).max()) / 1000)
    bx0, by0, *_ = f.caixa()
    mv.titulo(f, "PLANTA DA COBERTURA", (bx0, by0 - 4.0 * f.mm), sob=CF if any(p.marca in cena.contraflechas for p in barras) else "")
    return _documento(f, nome, MONTAGEM, ordem)


def _da_cobertura_lida(cena: mc.Cena) -> list:
    """AS.2y: as peças do arquivo que não estão nos planos das paredes: as tesouras, as terças e o que as trava."""
    from shapely.geometry import MultiPoint, Point
    nomeadas = [p for p in cena.pecas if p.nome and p.elemento not in (pd.PILAR, pd.VIGA, ps.CHAPA)]
    if not nomeadas or len(cena.pilares) < 3:
        return []
    dentro = MultiPoint([tuple(p.T[:2]) for p in cena.pilares]).convex_hull.buffer(-DA_PAREDE)
    return [p for p in nomeadas if p.nome in DA_COBERTURA or not _de_parede(p) and dentro.contains(Point(*(sum(p.pontas) / 2)[:2]))]


DA_COBERTURA = ("Terça", "Treliça", "Meio banzo", "Mão francesa")
DA_PAREDE = 400.0                # mm do contorno dos pilares para dentro


def _em_planta(p: mc.Peca) -> float:
    a, b = p.pontas
    return float(np.linalg.norm((b - a)[:2]))


def _de_parede(p: mc.Peca) -> bool:
    """O contraventamento vertical: sobe mais do que uma cobertura e sai na elevação."""
    a, b = p.pontas
    return abs(b[2] - a[2]) > 0.6 * _em_planta(p)


def _para_dentro(a, b, centro) -> float:
    """O lado de baixo do texto, a não ser que a peça esteja em pé: aí, o de dentro."""
    d = b - a
    if d[0] < -1e-6 or abs(d[0]) <= 1e-6 and d[1] < 0:
        d = -d
    if abs(d[0]) > 0.3 * np.linalg.norm(d):
        return -1.0
    return 1.0 if float(np.array([-d[1], d[0]]) @ (centro - (a + b) / 2)) > 0 else -1.0


def cotas_dos_eixos(f: _Folha, xs, ys, caixa, oc, distancias=(12.0, 20.0), meio=((), ())) -> None:
    """Entre os eixos dos quatro lados e o total em cima e à esquerda. `meio`: (x, y) das peças entre os eixos, cotadas em cima e à esquerda antes deles."""
    x0, y0, x1, y1 = caixa
    perto, longe = (d * f.mm for d in distancias)
    for vs_, em_pe, lados, entre in ((xs, False, ((y1, 1.0, True), (y0, -1.0, False)), meio[0]), (ys, True, ((x0, -1.0, True), (x1, 1.0, False)), meio[1])):
        vs_ = _unicos(vs_, 0.001)
        for borda, s, total in lados:
            if total and len(entre):
                mv.corrente(f, _unicos([*vs_, *entre], 0.001), borda + s * perto, em_pe, oc=oc)
                borda += s * FILA_DO_MEIO_MM * f.mm
            if len(vs_) > 1:
                mv.corrente(f, vs_, borda + s * perto, em_pe, oc=oc)
            if total and len(vs_) > 2:
                mv.corrente(f, [vs_[0], vs_[-1]], borda + s * longe, em_pe, oc=oc)


def _circular(f: _Folha, oc, detalhes, nos, torres, caixa) -> set:
    """Cada detalhe marcado uma vez, no nó mais perto do pé da planta, e o contorno das torres. Devolve os nós marcados."""
    from estructo.aplicacoes import metalica_elevacoes as me
    aqui = {n.chave for n in me.fora_das_torres(nos, torres)}
    pe = np.array([(caixa[0] + caixa[2]) / 2 + 0.06 * (caixa[2] - caixa[0]), caixa[1]])
    for t in torres:
        pts = list(t.contorno.exterior.coords)
        tracejar_contorno(f, pts)
        oc.retas += [(*a, *b) for a, b in zip(pts, pts[1:])]
    marcados = []
    for d in detalhes:
        meus = [n for n in d.nos if n.chave in aqui]
        if not meus:
            continue
        n = min(meus, key=lambda n: float(np.linalg.norm(n.ponto[:2] / 1000 - pe)) + 0.02 * float(n.ponto[0] / 1000 < pe[0]))
        r = (3.6 if n.tipo == mc.NO_PILAR else 1.9) * f.mm + 0.10
        c = (float(n.ponto[0]) / 1000, float(n.ponto[1]) / 1000)
        circulo_tracejado(f, c, r)
        oc.caixa(c[0] - r, c[1] - r, c[0] + r, c[1] + r)
        marcados.append((c, r, d, n))
    for c, r, d, _n in marcados:
        mv.chamada_livre(f, oc, [f"{d.nome}{' (TÍP.)' if d.quantidade > 1 else ''}"], c, r, curto=[d.nome])
    for t in torres:
        q = np.array(t.contorno.exterior.coords)[:-1]
        meio = np.array([(caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2])
        fora = np.array(t.contorno.centroid.coords[0]) - meio
        alvo = q[int(np.argmax((q - meio) @ (fora * (0.3, 1.0) if abs(fora[1]) > 1 else fora)))]
        s = fora / (np.linalg.norm(fora) or 1.0)
        mv.chamada_livre(f, oc, [f"DETALHE {t.numero:02d}", f"({t.nome})"], tuple(alvo), 0.0, preferir=(float(s[0]) * 3, float(s[1]) * 3),
                         distancias=(6.0, 9.0, 12.0, 16.0))
    return {n.chave for _c, _r, _d, n in marcados}


def circulo_tracejado(f: _Folha, c, r: float, nivel: int = N_QUADRO) -> None:
    from estructo.desenho import documento as dd
    from estructo.desenho.detalhes_tipicos import Primitiva
    n = max(8, round(2 * math.pi * r / (3.4 * f.mm)))
    for k in range(n):
        f.objetos.append(dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Arco", [c], raio=r, inicio=2 * math.pi * k / n, varredura=1.3 * math.pi / n)))


def tracejar_contorno(f: _Folha, pts, nivel: int = N_QUADRO, padrao=(3.4, 1.4)) -> None:
    """O tracejado que continua pelos vértices da linha."""
    falta, ligado = padrao[0] * f.mm, True
    trecho = [tuple(pts[0])]
    for a, b in zip(pts, pts[1:]):
        a, b = np.array(a), np.array(b)
        n = float(np.linalg.norm(b - a))
        s = 0.0
        while n - s > falta:
            s += falta
            p = tuple(a + (b - a) * s / n)
            if ligado:
                f.prim(nivel, "Polilinha", [*trecho, p])
            trecho, ligado = [p], not ligado
            falta = padrao[0 if ligado else 1] * f.mm
        falta -= n - s
        trecho.append(tuple(b))
    if ligado and len(trecho) > 1:
        f.prim(nivel, "Polilinha", trecho)


