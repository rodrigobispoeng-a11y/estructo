"""PRE.23u (D-4212): na laje π sem capa, as barras que saem da ponta da mesa do painel e passam a força da junta para a cinta. Sem Qt.

A π não tem junta grauteada para uma barra de obra, como a alveolar. As barras vão na fôrma do painel, retas no meio da mesa, e acabam retas na cinta:
- a mesma conta da ponta do alveolar (D-4210): atrito-cisalhamento na face da ponta, As = v·b/(µ·fyd), com v da junta mais carregada do piso, b, a largura do
  painel, e µ = 0,6 (NBR 9062:2017, 7.3);
- na mesa, ancoragem reta de lb; na cinta, a que a tensão da barra pede (NBR 6118:2023, 9.4.2.5): mais barras, cada uma com menos
  tensão, quando a cinta é estreita. Sem gancho: no meio de uma mesa de 4 a 6 cm ele não tem os 3φ de cobrimento que dariam α = 0,7, e não encurta nada.
A peça é uma só nos lugares em que se repete: vale a pior força e a cinta mais estreita. As da ponta esquerda se afastam `DESVIO` para um lado e as da direita para o
outro, e as de dois painéis alinhados não se encontram; girada de meia volta, a peça fica igual. Nos painéis desencontrados, cada lugar é conferido contra as barras
de todos os outros, em todos os pavimentos em que a peça entra.

Unidades: m, kN e MPa; bitola em mm; área em cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

from estructo.concreto import ancoragem as anc
from estructo.geometria import secao_pi
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.modelo import alveolares as al

PHI = 10.0                           # mm: a mesa tem de 4 a 6 cm
MINIMO, MAXIMO = 2, 10               # barras em cada ponta
DESVIO = 0.04                        # m, para cada lado
ENTRE = 0.15                         # m, entre duas da mesma ponta
DA_BORDA = 0.25                      # m, da borda comprida do painel: perto das pernas do primeiro conector
FOLGA = 0.03                         # m, entre os eixos de duas barras: 2 cm de concreto
DA_NERVURA = 0.03                    # m, da face da nervura: as barras de cima dela ficam na mesa
PASSO = 0.01                         # m, dos lugares tentados
RETAS = 4                            # comprimentos tentados na cinta, dos que ela deixa


@dataclass(frozen=True)
class Esperas:
    """As barras de cada ponta de uma peça."""
    peca: str
    necessaria: float                # cm², em cada ponta
    n: int = 0
    lugares: tuple = ()              # m, da borda da mesa, sem o desvio; simétricos
    na_mesa: float = 0.0             # m
    na_cinta: float = 0.0            # m, da ponta do painel ao fim da barra
    motivo: str = ""                 # por que não há

    @property
    def adotada(self) -> float:
        return self.n * da._area(PHI)  # noqa: SLF001

    @property
    def comprimento(self) -> float:
        """De corte, pelo eixo, em cm inteiros."""
        return round(self.na_mesa + self.na_cinta, 2)


@dataclass(frozen=True)
class _Ponta:
    """Uma das pontas de um painel no piso. `largura`: a do painel, em coordenadas de y de 0 a ela."""
    painel: Polygon                  # girado: x ao longo dele
    lado: float                      # −1 à esquerda, 1 à direita
    cinta: object                    # girada também
    postes: object
    angulo: float
    pav_id: str = ""

    def fim(self, y: float) -> float | None:
        """x da ponta do painel em `y`; None se um recorte a tira do lugar."""
        x0, y0, x1, _y1 = self.painel.bounds
        g = self.painel.intersection(LineString([(x0 - 1.0, y0 + y), (x1 + 1.0, y0 + y)]))
        if g.is_empty:
            return None
        x = g.bounds[2] if self.lado > 0.0 else g.bounds[0]
        return x if abs(x - (x1 if self.lado > 0.0 else x0)) < 1e-3 else None

    def y(self, lugar: float) -> float:
        return lugar - self.lado * DESVIO

    def livre(self, y: float) -> float | None:
        """m de cinta em frente à ponta, já sem o cobrimento; None onde há recorte ou pilar."""
        x = self.fim(y)
        if x is None:
            return None
        y0 = self.painel.bounds[1] + y
        alcance = LineString([(x, y0), (x + self.lado * (anc.lb(20.0, PHI) / 1000.0 + da.COBRIMENTO), y0)])
        if alcance.buffer(ENTRE, cap_style=2).intersects(self.postes):
            return None
        g = alcance.intersection(self.cinta)
        return max((q.length for q in getattr(g, "geoms", [g]) if q.length and abs(q.bounds[0 if self.lado > 0.0 else 2] - x) < 5e-3), default=0.0) - da.COBRIMENTO

    def barra(self, y: float, na_mesa: float, na_cinta: float) -> LineString:
        """No piso, de dentro da mesa para fora."""
        x, y0 = self.fim(y), self.painel.bounds[1] + y
        return al._girado(LineString([(x - self.lado * na_mesa, y0), (x + self.lado * na_cinta, y0)]), -self.angulo)  # noqa: SLF001


def do_edificio(projeto, edificio, diafragmas) -> dict[str, Esperas]:
    """{nome da peça: as esperas dela}, das que entram em laje sem capa num piso em que o vento passa pela cinta."""
    from estructo.lajes import diafragma_cinta as dc
    from estructo.lajes import paineis_pi as lpi
    com_pi = [pav for pav in edificio.pavimentos if any(x.contorno and al.e_laje_pi(x) for x in pav.lajes)]
    forca = {pav.id: max((d.junta if da.com_capa(pav) is False else d.junta_sem_capa for d in diafragmas or () if d.pavimento_id == pav.id and not d.motivo), default=0.0)
             for pav in com_pi if not da.com_capa(pav)}
    if not any(v > 0.0 for v in forca.values()):
        return {}
    pisos: dict[str, tuple] = {}
    for pav in com_pi:                                        # a peça leva as barras também aos pisos sem força: têm de caber lá
        piso = dg.Piso(edificio, pav, 1)
        pilares = dg.secoes_dos_pilares(edificio, [i.cota for i in edificio.instancias_de(pav.id)])
        postes = unary_union([p.buffer(da.COBRIMENTO) for p in pilares.values()]) if pilares else Polygon()
        pisos[pav.id] = forca.get(pav.id, 0.0), dc._cinta(piso).buffer(2e-3), postes, {x.id: x for x in piso.lajes}, piso.fck  # noqa: SLF001
    saida, postas = {}, {}
    for peca in lpi.pecas(edificio, projeto.criterios):
        pontas, v, fck = [], 0.0, math.inf
        for pav_id, vez, laje_id, i in peca.posicao.ocorrencias:
            if vez != 1:
                continue
            do_piso, cinta, postes, lajes, fck_piso = pisos[pav_id]
            v, fck = max(v, do_piso if float(lajes[laje_id].nervura.capa) <= 0.0 else 0.0), min(fck, fck_piso)
            pontas += _pontas(lajes[laje_id], i, cinta, postes, pav_id)
        if v > 0.0:
            saida[peca.nome] = x = _da_peca(peca, v, fck, pontas, postas)
            for pav_id, linhas in _no_edificio(pontas, x.lugares, x).items():
                postas.setdefault(pav_id, []).extend(linhas)
    return saida


def _pontas(laje, i: int, cinta, postes, pav_id: str = "") -> list[_Ponta]:
    angulo = float(laje.nervura.angulo)
    painel, c, p = (al._girado(g, angulo) for g in (Polygon(laje.nervura.paineis[i].contorno), cinta, postes))  # noqa: SLF001
    return [_Ponta(painel, lado, c, p, angulo, pav_id) for lado in (-1.0, 1.0)]


def _no_edificio(pontas, lugares, x: Esperas) -> dict[str, list]:
    """{id do pavimento: as barras de `lugares` em todos os painéis iguais}."""
    saida: dict[str, list] = {}
    for p in pontas:
        saida.setdefault(p.pav_id, []).extend(p.barra(p.y(y), x.na_mesa, x.na_cinta) for y in lugares)
    return saida


def _da_peca(peca, v: float, fck: float, pontas, postas: dict) -> Esperas:
    from estructo.lajes import diafragma_cinta as dc
    largura = peca.posicao.largura
    nec = dc.as_da_ponta(v, largura)
    if peca.armado is None:
        return Esperas(peca.nome, nec, motivo="o painel não está dimensionado")
    if nec > MAXIMO * da._area(PHI):  # noqa: SLF001
        return Esperas(peca.nome, nec, motivo=f"a força pede mais que {MAXIMO} ø 10 em cada ponta: preveja a capa")
    na_mesa = da._para_cima(anc.lb(peca.armado.dados.fck, PHI) / 1000.0)  # noqa: SLF001
    livres = {y: x for y in _candidatos(peca, na_mesa) if (x := _livre(pontas, y, largura)) is not None}
    if not livres:
        return Esperas(peca.nome, nec, motivo="não há lugar para as barras entre as nervuras, os conectores e os pilares")
    lb, porque = da._para_cima(anc.lb(fck, PHI) / 1000.0), ""  # noqa: SLF001
    minimo = anc.lb_nec(fck, PHI, 0.0) / 1000.0
    retas = sorted({r for x in livres.values() if (r := min(lb, math.floor(x * 100.0 + 1e-6) / 100.0)) >= minimo - 1e-9}, reverse=True)[:RETAS]
    choques = {r: _Choque(pontas, Esperas(peca.nome, nec, 0, (), na_mesa, r), largura, postas) for r in retas}
    for n in range(max(math.ceil(nec / da._area(PHI) - 1e-9), MINIMO), MAXIMO + 1):  # noqa: SLF001
        pede = anc.lb_nec(fck, PHI, nec / (n * da._area(PHI))) / 1000.0  # noqa: SLF001
        for reta in (r for r in retas if r >= pede - 1e-9):
            lugares = _espalhar({y for y, x in livres.items() if x >= reta - 1e-9}, n, largura, choques[reta])
            if lugares is not None:
                return Esperas(peca.nome, nec, n, tuple(lugares), na_mesa, reta)
            porque = (f"as {n} barras ø 10 batem nas do painel em frente: alinhe os painéis dos dois lados da viga ou diminua a entrada deles nela" if choques[reta].houve
                      else f"as {n} barras ø 10 não cabem na mesa, entre as nervuras, os conectores e os pilares")
    return Esperas(peca.nome, nec, motivo=porque or "a barra não ancora na cinta: diminua a entrada do painel na viga")


class _Choque:
    """Se as barras de um lugar, em todos os painéis iguais, encostam nas de outro, nas delas mesmas ou nas das peças já resolvidas."""

    def __init__(self, pontas, barras: Esperas, largura: float, postas: dict):
        self.pontas, self.barras, self.largura, self.houve = pontas, barras, largura, False
        self.postas = {k: STRtree(v) for k, v in postas.items() if v}
        self.lidas: dict = {}

    def _de(self, y: float) -> tuple:
        if y not in self.lidas:
            linhas = _no_edificio(self.pontas, sorted({y, round(self.largura - y, 3)}), self.barras)
            arvores = {k: STRtree(v) for k, v in linhas.items()}
            so = any(arvores[k].query(v, "dwithin", FOLGA - 1e-6).shape[1] > len(v) or (k in self.postas and self.postas[k].query(v, "dwithin", FOLGA - 1e-6).size)
                     for k, v in linhas.items())
            self.lidas[y] = linhas, arvores, so
        return self.lidas[y]

    def __call__(self, y: float, outros) -> bool:
        linhas, _arvores, bate = self._de(y)
        bate = bate or any(self._de(q)[1][k].query(v, "dwithin", FOLGA - 1e-6).size for q in outros for k, v in linhas.items())
        self.houve = self.houve or bate
        return bate


def _candidatos(peca, na_mesa: float) -> list[float]:
    """m, da borda até o meio da mesa, fora das nervuras e das pernas dos conectores, com o desvio para os dois lados."""
    from estructo.lajes import junta_pi as jp
    largura, comprimento = peca.posicao.largura, peca.posicao.comprimento
    secao = secao_pi.ler(peca.posicao.secao.contorno).cortada(largura)
    afasta = secao.b_cima / 2.0 + DA_NERVURA + PHI / 2000.0 + DESVIO
    ys = [round(DA_BORDA + DESVIO + k * PASSO, 3) for k in range(int((largura / 2.0 - DA_BORDA - DESVIO) / PASSO + 1e-6) + 1)]
    ys = [y for y in ys if all(abs(y - e) >= afasta - 1e-9 for e in secao.nervuras)]
    conector = peca.armado.conector
    if conector is None or peca.conectores is None:
        return ys
    pernas = MultiLineString([q for x, y, d in peca.conectores.lugares for q in jp.pernas(x, y, d, conector.ancoragem)])

    def longe(y: float) -> bool:
        return pernas.is_empty or all(LineString([(0.0, q + DESVIO), (na_mesa, q + DESVIO)]).distance(pernas) >= FOLGA - 1e-6
                                      and LineString([(comprimento - na_mesa, q - DESVIO), (comprimento, q - DESVIO)]).distance(pernas) >= FOLGA - 1e-6
                                      for q in (y, largura - y))
    return [y for y in ys if longe(y)]


def _livre(pontas, y: float, largura: float) -> float | None:
    """m de cinta para a barra em `y` e a simétrica dela, em todas as pontas; None se uma não tem lugar."""
    todas = [p.livre(p.y(q)) for p in pontas for q in {y, round(largura - y, 3)}]
    return None if None in todas else min(todas)


def _espalhar(livres, n: int, largura: float, choque) -> list[float] | None:
    """`n` lugares simétricos, os mais perto de dividir a largura por igual, sem que uma barra bata em outra."""
    meio = round(largura / 2.0, 3)
    metade = [meio] if n % 2 else []
    if n % 2 and (meio not in livres or choque(meio, ())):
        return None
    for k in range(n // 2):
        alvo = largura * (k + 0.5) / n
        perto = next((y for y in sorted(livres, key=lambda y, alvo=alvo: (abs(y - alvo), y))
                      if y != meio and largura - 2.0 * y >= ENTRE - 1e-9 and all(abs(y - q) >= ENTRE - 1e-9 for q in metade) and not choque(y, metade)), None)
        if perto is None:
            return None
        metade.append(perto)
    return sorted({*metade, *(round(largura - y, 3) for y in metade)})


def no_piso(edificio, pav, piso, esperas: dict[str, Esperas]) -> tuple[list, list[str]]:
    """(As `BarraDaPonta` dos painéis π do `piso`, avisos)."""
    from estructo.modelo import pecas_alveolares as pal
    saida, porque = [], {}
    nomes = pal.nomes(edificio, pav.id)
    for laje in piso.lajes:
        if not al.e_laje_pi(laje):
            continue
        for i, nome in enumerate(nomes[laje.id]):
            x = esperas.get(nome)
            if x is None:
                continue
            if x.motivo:
                porque.setdefault(x.motivo, []).append(nome)
                continue
            for p in _pontas(laje, i, Polygon(), Polygon()):
                for lugar in x.lugares:
                    y = p.y(lugar)
                    a, b = (tuple(round(c, 4) for c in q) for q in p.barra(y, x.na_mesa, x.na_cinta).coords)
                    saida.append(da.BarraDaPonta(laje.id, a, b, PHI, x.necessaria / x.n, x.na_mesa, x.na_cinta, peca=nome, n=x.n))
    return saida, [f"{', '.join(sorted(set(nomes)))}: a ponta do painel DUPLO T fica sem as barras que passam a força da junta para a cinta, {m}" for m, nomes in porque.items()]
