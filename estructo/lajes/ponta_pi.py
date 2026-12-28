"""PRE.23u (D-4212): na laje π sem capa, as barras que saem da ponta da mesa do painel e passam a força da junta para a cinta. Sem Qt.

A π não tem junta grauteada para uma barra de obra, como a alveolar. As barras vão na fôrma do painel, retas no meio da mesa, e acabam na cinta, com gancho deitado
quando a largura dela não dá a ancoragem reta:
- a mesma conta da ponta do alveolar (D-4210): atrito-cisalhamento na face da ponta, As = v·b/(µ·fyd), com v da junta mais carregada do piso, b, a largura do
  painel, e µ = 0,6 (NBR 9062:2017, 7.3);
- na mesa, ancoragem reta de lb; na cinta, a que a tensão da barra pede (NBR 6118:2023, 9.4.2.5), com α = 0,7 no gancho.
A peça é uma só nos lugares em que se repete: vale a pior força e a cinta mais estreita. As da ponta esquerda se afastam `DESVIO` para um lado e as da direita para o
outro, e as de dois painéis em frente não se encontram; girada de meia volta, a peça fica igual.

Unidades: m, kN e MPa; bitola em mm; área em cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from estructo.concreto import ancoragem as anc
from estructo.geometria import secao_pi
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.modelo import alveolares as al

PHI = 10.0                           # mm: a mesa tem de 4 a 6 cm
MINIMO, MAXIMO = 2, 10               # barras em cada ponta
DESVIO = 0.04                        # m, para cada lado
ENTRE = 0.15                         # m, entre duas da mesma ponta: o gancho de uma não chega à outra
DA_BORDA = 0.25                      # m, da borda comprida do painel: fora das pernas do primeiro conector
DA_NERVURA = 0.03                    # m, da face da nervura: as barras de cima dela ficam na mesa
PASSO = 0.01                         # m, dos lugares tentados


@dataclass(frozen=True)
class Esperas:
    """As barras de cada ponta de uma peça."""
    peca: str
    necessaria: float                # cm², em cada ponta
    n: int = 0
    lugares: tuple = ()              # m, da borda da mesa, sem o desvio; simétricos
    na_mesa: float = 0.0             # m
    na_cinta: float = 0.0            # m, da ponta do painel ao fim da barra
    dobra: float = 0.0               # m, a perna deitada, pelo eixo; 0: reta
    motivo: str = ""                 # por que não há

    @property
    def adotada(self) -> float:
        return self.n * da._area(PHI)  # noqa: SLF001

    @property
    def comprimento(self) -> float:
        """De corte, pelo eixo, em cm inteiros."""
        return da.BarraDaPonta("", (0.0, 0.0), (self.na_mesa + self.na_cinta, 0.0), PHI, 0.0, self.na_mesa, self.na_cinta,
                               (self.na_mesa + self.na_cinta, self.dobra) if self.dobra else ()).comprimento


@dataclass(frozen=True)
class _Ponta:
    """Uma das pontas de um painel no piso. `largura`: a do painel, em coordenadas de y de 0 a ela."""
    painel: Polygon                  # girado: x ao longo dele
    lado: float                      # −1 à esquerda, 1 à direita
    cinta: object                    # girada também
    postes: object
    angulo: float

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


def do_edificio(projeto, edificio, diafragmas) -> dict[str, Esperas]:
    """{nome da peça: as esperas dela}, das que entram em laje sem capa num piso em que o vento passa pela cinta."""
    from estructo.lajes import diafragma_cinta as dc
    from estructo.lajes import paineis_pi as lpi
    pisos: dict[str, tuple] = {}
    for pav in edificio.pavimentos:
        v = max((d.junta for d in diafragmas or () if d.pavimento_id == pav.id and not d.motivo), default=0.0)
        if v > 0.0 and da.com_capa(pav) is False and any(al.e_laje_pi(x) for x in pav.lajes):
            piso = dg.Piso(edificio, pav, 1)
            pilares = dg.secoes_dos_pilares(edificio, [i.cota for i in edificio.instancias_de(pav.id)])
            postes = unary_union([p.buffer(da.COBRIMENTO) for p in pilares.values()]) if pilares else Polygon()
            pisos[pav.id] = v, dc._cinta(piso).buffer(2e-3), postes, {x.id: x for x in piso.lajes}, piso.fck  # noqa: SLF001
    saida = {}
    for peca in lpi.pecas(edificio, projeto.criterios) if pisos else ():
        pontas, v, fck = [], 0.0, math.inf
        for pav_id, vez, laje_id, i in peca.posicao.ocorrencias:
            if vez != 1 or pav_id not in pisos:
                continue
            do_piso, cinta, postes, lajes, fck_piso = pisos[pav_id]
            v, fck = max(v, do_piso), min(fck, fck_piso)
            pontas += _pontas(lajes[laje_id], i, cinta, postes)
        if pontas:
            saida[peca.nome] = _da_peca(peca, v, fck, pontas)
    return saida


def _pontas(laje, i: int, cinta, postes) -> list[_Ponta]:
    angulo = float(laje.nervura.angulo)
    painel, c, p = (al._girado(g, angulo) for g in (Polygon(laje.nervura.paineis[i].contorno), cinta, postes))  # noqa: SLF001
    return [_Ponta(painel, lado, c, p, angulo) for lado in (-1.0, 1.0)]


def _da_peca(peca, v: float, fck: float, pontas) -> Esperas:
    from estructo.lajes import diafragma_cinta as dc
    largura = peca.posicao.largura
    nec = dc.as_da_ponta(v, largura)
    if peca.armado is None:
        return Esperas(peca.nome, nec, motivo="o painel não está dimensionado")
    livres = {y: x for y in _candidatos(peca) if (x := _livre(pontas, y, largura)) is not None}
    if not livres:
        return Esperas(peca.nome, nec, motivo="não há lugar para as barras entre as nervuras e os pilares")
    na_mesa = da._para_cima(anc.lb(peca.armado.dados.fck, PHI) / 1000.0)  # noqa: SLF001
    lb, porque = da._para_cima(anc.lb(fck, PHI) / 1000.0), ""  # noqa: SLF001
    if nec > MAXIMO * da._area(PHI):  # noqa: SLF001
        return Esperas(peca.nome, nec, motivo=f"a força pede mais que {MAXIMO} ø 10 em cada ponta: preveja a capa")
    for n in range(max(math.ceil(nec / da._area(PHI) - 1e-9), MINIMO), MAXIMO + 1):  # noqa: SLF001
        lugares = _espalhar(livres, n, largura)
        if lugares is None:
            porque = porque or f"as {n} barras ø 10 não cabem na mesa, entre as nervuras e os pilares"
            break
        reta = min(lb, math.floor(min(livres[min(y, round(largura - y, 3))] for y in lugares) * 100.0 + 1e-6) / 100.0)
        gancho = reta < lb - 1e-9
        if reta >= anc.lb_nec(fck, PHI, nec / (n * da._area(PHI)), alfa=0.7 if gancho else 1.0) / 1000.0 - 1e-9:  # noqa: SLF001
            dobra = (dc.PONTA_DO_GANCHO + da.RAIO_DA_DOBRA) * PHI / 1000.0 if gancho else 0.0
            return Esperas(peca.nome, nec, n, tuple(lugares), na_mesa, reta, dobra)
        porque = "a barra não ancora na cinta: diminua a entrada do painel na viga"
    return Esperas(peca.nome, nec, motivo=porque)


def _candidatos(peca) -> list[float]:
    """m, da borda até o meio da mesa, fora das nervuras com o desvio para os dois lados."""
    largura, secao = peca.posicao.largura, secao_pi.ler(peca.posicao.secao.contorno).cortada(peca.posicao.largura)
    afasta = secao.b_cima / 2.0 + DA_NERVURA + PHI / 2000.0 + DESVIO
    ys = [round(DA_BORDA + DESVIO + k * PASSO, 3) for k in range(int((largura / 2.0 - DA_BORDA - DESVIO) / PASSO + 1e-6) + 1)]
    return [y for y in ys if all(abs(y - e) >= afasta - 1e-9 for e in secao.nervuras)]


def _livre(pontas, y: float, largura: float) -> float | None:
    """m de cinta para a barra em `y` e a simétrica dela, em todas as pontas; None se uma não tem lugar."""
    todas = [p.livre(p.y(q)) for p in pontas for q in {y, round(largura - y, 3)}]
    return None if None in todas else min(todas)


def _espalhar(livres, n: int, largura: float) -> list[float] | None:
    """`n` lugares simétricos, os mais perto de dividir a largura por igual."""
    metade = []
    for k in range(n // 2):
        alvo = largura * (k + 0.5) / n
        perto = min((y for y in livres if all(abs(y - q) >= ENTRE - 1e-9 for q in metade) and largura - 2.0 * y >= ENTRE * (2 if n % 2 else 1) - 1e-9),
                    key=lambda y: (abs(y - alvo), y), default=None)
        if perto is None:
            return None
        metade.append(perto)
    if n % 2 and round(largura / 2.0, 3) not in livres:
        return None
    return sorted([*metade, *([round(largura / 2.0, 3)] if n % 2 else []), *(round(largura - y, 3) for y in metade)])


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
                    fim, y0 = p.fim(y), p.painel.bounds[1] + y
                    a, b = (fim - p.lado * x.na_mesa, y0), (fim + p.lado * x.na_cinta, y0)
                    pontos = [a, b, *([(b[0], y0 - p.lado * x.dobra)] if x.dobra else [])]
                    a, b, *gancho = (tuple(round(c, 4) for c in al._girado(LineString([q, q]), -p.angulo).coords[0]) for q in pontos)  # noqa: SLF001
                    saida.append(da.BarraDaPonta(laje.id, a, b, PHI, x.necessaria / x.n, x.na_mesa, x.na_cinta, *gancho, peca=nome, n=x.n))
    return saida, [f"{', '.join(sorted(set(nomes)))}: a ponta do painel π fica sem as barras que passam a força da junta para a cinta, {m}" for m, nomes in porque.items()]
