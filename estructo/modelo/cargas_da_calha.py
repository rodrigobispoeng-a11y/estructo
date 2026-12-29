"""A calha cheia na terça do beiral (AS.9p, D-3900). Sem Qt.

Cada suporte entrega à terça o aço e a água da faixa de calha dele, no meio da calha. As forças saem do modelo de agora e não ficam gravadas nas barras: mudou a calha,
a telha ou a terça, elas mudam junto. O aço vai no caso Permanente e a água no Variável, para não aliviar a sucção do vento.

AS.9o (D-3902): na calha entre duas águas, cada suporte se apoia nas terças dos dois lados e o peso se divide entre elas, nos parafusos.

AS.9q (D-3901): com o suporte escorado na longarina, a terça recebe o peso no parafuso, rente à alma, e um empuxo para fora; a longarina, o mesmo empuxo para dentro."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo.calha_central import CalhaCentral
from estructo.modelo.conjuntos_metalicos import _escalar, _soma

NA_LINHA = 0.05              # m, do suporte à linha da terça que o segura


@dataclass(frozen=True)
class CargaDaCalha:
    """Um suporte: as forças para baixo, características, em kN."""
    macro: str
    barra: bm.BarraMetalica
    ponto: tuple[float, float, float]         # o meio da calha, no prumo da força; com a escora, ou entre águas, o parafuso do suporte na terça
    permanente: float
    variavel: float
    fora: tuple[float, float, float]          # da terça para a calha, na horizontal
    empuxo: float = 0.0                       # AS.9q: kN para `fora`, na cota do ponto, por kN de peso
    conjunto: str = ""                        # o id da macro

    @property
    def braco(self) -> float:
        """m na horizontal, do eixo do perfil da terça ao meio da calha."""
        a, _b = bm.eixo_montado(self.barra)
        return _escalar([p - q for p, q in zip(self.ponto, a)], self.fora)

    @property
    def por_kn(self) -> tuple[float, float, float]:
        """A força nos eixos do edifício, com z para baixo, por kN de peso."""
        return self.empuxo * self.fora[0], self.empuxo * self.fora[1], 1.0

    @property
    def altura(self) -> float:
        """m do eixo do perfil da terça, na seção do suporte, ao ponto; para cima é positiva."""
        a, b = bm.eixo_montado(self.barra)
        d = [q - p for p, q in zip(a, b)]
        t = _escalar([p - q for p, q in zip(self.ponto, a)], d) / _escalar(d, d)
        return self.ponto[2] - a[2] - t * d[2]


@dataclass(frozen=True)
class EmpuxoDaCalha:
    """AS.9q: o que um suporte empurra na longarina, em kN característicos."""
    macro: str
    barra: bm.BarraMetalica
    ponto: tuple[float, float, float]         # na face de fora da longarina, na altura do eixo dela
    permanente: float
    variavel: float
    sentido: tuple[float, float, float]       # da calha para dentro do edifício

    @property
    def por_kn(self) -> tuple[float, float, float]:
        return self.sentido[0], self.sentido[1], 0.0


def _na_altura(edificio, calha) -> list[tuple]:
    """[(longarina, começo do eixo dela, meia largura para fora)] da altura em que os suportes desta calha escoram."""
    b, saida = calha.beiral, []
    for barra, (a, _fim), meia in fc.longarinas_da_parede(edificio, b.t, b.fora):
        d = [p - q for p, q in zip(a, b.origem)]
        if abs(d[2] - calha.z_da_longarina) < 0.01 and abs(_escalar(d, b.fora) + meia) <= fc.DO_BEIRAL:
            saida.append((barra, a, meia))
    return saida


def _fora_da_barra(barra, p, t) -> float:
    """m, ao longo de `t`, do ponto à ponta mais perto da barra; zero dentro dela."""
    a, b = sorted(_escalar([x - y for x, y in zip(q, p)], t) for q in bm.eixo_montado(barra))
    return max(a, -b, 0.0)


def _barra_do_suporte(barras, p):
    """A terça cuja linha passa pelo ponto; perto das pontas, onde a calha passa da terça, a última dela."""
    def longe(b) -> tuple[float, float]:
        d = [y - x for x, y in zip(b.inicio, b.fim)]
        t = _escalar([y - x for x, y in zip(b.inicio, p)], d) / _escalar(d, d)
        q, dentro = (_soma(b.inicio, (k, d)) for k in (t, min(max(t, 0.0), 1.0)))
        return math.dist(q, p), math.dist(dentro, p)
    da_linha = [(longe(b)[1], k) for k, b in enumerate(barras) if longe(b)[0] <= NA_LINHA]
    return barras[min(da_linha)[1]] if da_linha else None


def do_edificio(edificio) -> tuple[list[CargaDaCalha], list[tuple[str, str]]]:
    """(as cargas nas terças, [(id da macro, o que não chegou a terça nenhuma)])."""
    cargas, _empuxos, falhas = nas_barras(edificio)
    return cargas, falhas


def nas_barras(edificio) -> tuple[list[CargaDaCalha], list[EmpuxoDaCalha], list[tuple[str, str]]]:
    """(as cargas nas terças, os empuxos nas longarinas, as falhas)."""
    cargas, empuxos, falhas = [], [], []
    tercas = None
    if any(c.tipo == cj.CALHAR for c in edificio.conjuntos_metalicos):
        from estructo.modelo import arremates_da_agua as ada
        sem, das_calhas = ada.sem_lugar(edificio), {c.id for c in edificio.conjuntos_metalicos if c.tipo == cj.CALHAR}
        falhas += [(i, texto.rstrip(".")) for i, texto in sem.items() if i in das_calhas]
    for c in edificio.conjuntos_metalicos:
        if c.tipo != cj.COBRIR or not fc.com_calha(edificio, c):
            continue
        try:
            calhas = fc.calhas_do_telhado(edificio, c)
        except cj.ConjuntoInvalido as erro:
            falhas.append((c.id, f"{c.nome}: {erro}; o peso da calha não entra na análise"))
            continue
        tercas = [b for b in edificio.barras_metalicas if b.funcao == "Terça"] if tercas is None else tercas
        for calha in calhas:
            if isinstance(calha, CalhaCentral):              # AS.9o: o peso se divide entre as duas terças, em cada parafuso
                soltos = 0
                for k, t, aco, agua in calha.nas_tercas():
                    b, (x, z) = calha.lados[k], calha.no_parafuso_de(k)
                    no_eixo = _soma(b.origem, (t, b.t))
                    if (barra := _barra_do_suporte(tercas, no_eixo)) is None:
                        soltos += 1
                        continue
                    cargas.append(CargaDaCalha(c.nome, barra, _soma(no_eixo, (x, b.fora), (z, (0.0, 0.0, 1.0))), aco, agua, b.fora, conjunto=c.id))
                if soltos:
                    falhas.append((c.id, f"{c.nome}: {soltos} apoios da calha entre águas sem terça; o peso deles não entra na análise"))
                continue
            soltos, b = 0, calha.beiral
            x, z = calha.no_parafuso if calha.empuxo else (calha.x_da_forca, 0.0)
            da_parede = _na_altura(edificio, calha) if calha.empuxo else []
            for t, aco, agua in calha.forcas_na_terca():
                no_eixo = _soma(b.origem, (t, b.t))
                barra = _barra_do_suporte(tercas, no_eixo)
                if barra is None:
                    soltos += 1
                    continue
                cargas.append(CargaDaCalha(c.nome, barra, _soma(no_eixo, (x, b.fora), (z, (0.0, 0.0, 1.0))), aco, agua, b.fora, calha.empuxo, c.id))
                if da_parede:
                    longarina, a, meia = min(da_parede, key=lambda q, p=no_eixo: _fora_da_barra(q[0], p, b.t))
                    na_face = _soma(a, (_escalar([p - q for p, q in zip(no_eixo, a)], b.t), b.t), (meia, b.fora))
                    empuxos.append(EmpuxoDaCalha(c.nome, longarina, na_face, calha.empuxo * aco, calha.empuxo * agua, tuple(-k for k in b.fora)))
            if soltos:
                falhas.append((c.id, f"{c.nome}: {soltos} suportes da calha sem terça; o peso deles não entra na análise"))
    return cargas, empuxos, falhas


def assinatura(edificio) -> list:
    """Os números das cargas, para as assinaturas do processamento."""
    cargas, empuxos, _falhas = nas_barras(edificio)
    numeros = [(c.barra.id, *c.ponto, *c.fora, c.permanente, c.variavel, *([c.empuxo] if c.empuxo else ())) for c in cargas]
    numeros += [(c.barra.id, *c.ponto, *c.sentido, c.permanente, c.variavel) for c in empuxos]
    return sorted([ident, *(round(x, 6) for x in resto)] for ident, *resto in numeros)
