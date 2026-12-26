"""Os cálices das fundações do edifício pré-moldado, só a geometria (PRE.14b, D-3620): o que o 3D, o IFC, os quantitativos, os cortes e a
planta mostram, com as mesmas medidas que `aplicacoes.calices_do_modelo` dimensiona. Sem Qt; m.

O cálice não tem medida própria no modelo (D-2973): o furo é o comprimento embutido do pilar mais o enchimento embaixo dele, e o colarinho,
o desnível do topo da fundação."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import calice as ca
from estructo.modelo.pre_moldado import _criterio, e_pre_moldado

Ponto = tuple[float, float]


@dataclass(frozen=True)
class CaliceNaPlanta:
    pilar_id: str
    centro: Ponto
    angulo: float                   # rad, do pilar
    dados: ca.DadosCalice           # só a geometria; as cargas são as de fábrica

    def _retangulo(self, a: float, b: float) -> tuple[Ponto, ...]:
        c, s = math.cos(self.angulo), math.sin(self.angulo)
        return tuple((self.centro[0] + c * u - s * v, self.centro[1] + s * u + c * v)
                     for u, v in ((-a / 2, -b / 2), (a / 2, -b / 2), (a / 2, b / 2), (-a / 2, b / 2)))

    @property
    def colarinho(self) -> tuple[Ponto, ...]:
        """O contorno de fora das paredes na planta, anti-horário."""
        return self._retangulo(self.dados.ext_x, self.dados.ext_y)

    @property
    def furo(self) -> tuple[Ponto, ...]:
        return self._retangulo(self.dados.furo_x, self.dados.furo_y)

    @property
    def pilar(self) -> tuple[Ponto, ...]:
        return self._retangulo(self.dados.hx, self.dados.hy)


def nos_eixos(p, centro, angulo: float) -> Ponto:
    c, s = math.cos(angulo), math.sin(angulo)
    x, y = p[0] - centro[0], p[1] - centro[1]
    return c * x + s * y, -s * x + c * y


def secao(edificio, pilar, pavimento_id: str) -> tuple[Ponto, float, float]:
    """(centro na planta, hx, hy nos eixos do pilar); ValueError na seção que não é retangular."""
    from estructo.modelo.blocos import secao_do_pilar
    contorno = [nos_eixos(p, (0.0, 0.0), pilar.angulo) for p in secao_do_pilar(edificio, pilar, pavimento_id)]
    xs, ys = sorted(x for x, _ in contorno), sorted(y for _, y in contorno)
    if len(contorno) != 4 or max(xs[1] - xs[0], xs[3] - xs[2], ys[1] - ys[0], ys[3] - ys[2]) > 1e-6:
        raise ValueError("o cálice é calculado só para o pilar retangular")
    cx, cy = (xs[0] + xs[3]) / 2, (ys[0] + ys[3]) / 2
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    return (c * cx - s * cy, s * cx + c * cy), xs[3] - xs[0], ys[3] - ys[0]


def na_planta(edificio, pavimento_id: str, pilar, fundacao, criterios=()) -> CaliceNaPlanta:
    """ValueError com o motivo quando o modelo não dá um cálice."""
    from estructo.modelo.elementos import nome_exibido
    if not pilar.altura_fundacao:
        raise ValueError("informe o comprimento embutido no campo «Altura da fundação» do pilar")
    centro, hx, hy = secao(edificio, pilar, pavimento_id)
    if fundacao.desnivel_topo < 0:
        raise ValueError(f"o topo da fundação está {ca.texto(-100 * fundacao.desnivel_topo)} cm acima do nível da planta: rebaixe a fundação")

    def v(chave: str):
        return _criterio("pre_moldados_calice_" + chave, edificio, criterios)
    return CaliceNaPlanta(pilar.id, centro, float(pilar.angulo), ca.DadosCalice(
        nome=nome_exibido(pilar), hx=hx, hy=hy, lemb=float(pilar.altura_fundacao), interface=pilar.calice_interface or str(v("interface")),
        parede=float(pilar.calice_parede or v("parede")), folga=float(v("folga")), colarinho=float(fundacao.desnivel_topo), altura=float(fundacao.altura)))


def da_fundacao(edificio, pavimento_id: str, fundacao, criterios=()) -> tuple[CaliceNaPlanta, ...]:
    """Os cálices do bloco ou da sapata. Fica de fora o que o dimensionamento recusa (pilar inclinado, seção que não é retangular, sem
    comprimento embutido) e o furo que não deixa concreto embaixo: a fundação segue maciça."""
    from estructo.modelo.pecas_pre_moldadas import _pre_moldada
    if not e_pre_moldado(edificio) or not fundacao.pilares:
        return ()
    saida = []
    for p in edificio.pilares:
        if p.id not in fundacao.pilares or p.nasce_pavimento_id != pavimento_id or not _pre_moldada(p) or p.inclinado:
            continue
        if p.estaca_broca or p.apoio_na_planta or p.ficticio:
            continue
        try:
            calice = na_planta(edificio, pavimento_id, p, fundacao, criterios)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if calice.dados.fundo > 1e-6:
            saida.append(calice)
    return tuple(saida)


def plataforma(edificio, pavimento_id: str, sapata, calices) -> tuple[float, float, float, float] | None:
    """`sapatas.plataforma` levada até a face do colarinho: a rampa da sapata chanfrada começa nele (D-2973)."""
    from estructo.modelo import sapatas as sm
    plano = sm.plataforma(edificio, pavimento_id, sapata)
    if plano is None or not calices:
        return plano
    u0, u1, v0, v1 = plano
    cantos = [sm.para_local(sapata, q) for c in calices for q in c.colarinho]
    b0, b1, c0, c1 = sm._caixa(sapata.contorno)
    return (max(min(u0, *(u for u, _ in cantos)), b0), min(max(u1, *(u for u, _ in cantos)), b1),
            max(min(v0, *(v for _, v in cantos)), c0), min(max(v1, *(v for _, v in cantos)), c1))
