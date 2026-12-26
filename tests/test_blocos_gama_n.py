"""Q.5j4 (D-704, decisão de 29/11/2026): coeficiente adicional γn = 1,2 nos esforços de dimensionamento dos blocos,
como o TQS faz para «elementos especiais». Critério `blocos_gama_n`, padrão 1,2.

Oráculo: a treliça é linear nas cargas (equilíbrio de nós, sem não linearidade), então cada força de barra com γn é
γn vezes a força sem γn; as reações da envoltória (geotecnia, cargas características e de cálculo sem γn) não mudam.
Conta à mão: 4 estacas a ±0,60 m, pilar 50 × 50 no centro, Nd = 1400 kN → 350 kN por estaca sem γn; com γn = 1,2
cada estaca puxa 420 kN na treliça e os tirantes crescem 20 %.
"""
from dataclasses import replace

import pytest

from estructo.criterios.catalogo import fundacoes
from estructo.fundacoes.blocos import calculo as cl
from estructo.fundacoes.blocos.cargas import CARACTERISTICA, ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros

CANTOS = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
CONTORNO = ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95))


def _bloco():
    return Bloco("B", CONTORNO, 0.80, tuple(Estaca(f"E{i}", x, y, 0.40, adm_compressao=400.0)
                                            for i, (x, y) in enumerate(CANTOS, 1)),
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.50)),), embutimento=0.05)


def _combs():
    def c(nome, fin, n):
        return Combinacao(nome, fin, (), Carregamento(nome, {"P1": Esforcos(N=n)}, com_peso_proprio=False), False)
    return [c("C1", CARACTERISTICA, 1000.0), c("U1", ELU, 1400.0)]


def test_padrao_do_criterio_e_1_2():
    assert parametros().gama_n == 1.2
    (d,) = [x for x in fundacoes.CRITERIOS if x.chave == "blocos_gama_n"]
    assert d.padrao == 1.2


def test_forcas_da_trelica_crescem_gama_n():
    sem = cl.calcular_bloco(_bloco(), _combs(), replace(parametros(), gama_n=1.0))
    com = cl.calcular_bloco(_bloco(), _combs(), replace(parametros(), gama_n=1.2))
    t0, t1 = sem.combinacoes[0].trelica, com.combinacoes[0].trelica
    assert t0 is not None and t1 is not None and len(t0.barras) == len(t1.barras)
    for b0, b1 in zip(t0.barras, t1.barras):
        assert b1.forca == pytest.approx(1.2 * b0.forca, rel=1e-9, abs=1e-9)
        assert b1.as_nec == pytest.approx(1.2 * b0.as_nec, rel=1e-9, abs=1e-12)
    # a envoltória das estacas (geotecnia) fica sem γn: 1400/4 = 350 kN e taxa 1000/4/400 = 0,625
    for r in (sem, com):
        e1 = r.envoltoria.estaca("E1")
        assert (e1.r_max, e1.taxa) == pytest.approx((350.0, 0.625))


def test_gama_n_1_nao_muda_o_carregamento():
    carga = Carregamento("U1", {"P1": Esforcos(N=1400.0)}, com_peso_proprio=False)
    assert cl.com_gama_n(carga, 1.0) is carga
    assert cl.com_gama_n(carga, 1.2).esforcos["P1"].N == pytest.approx(1680.0)
