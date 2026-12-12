"""D-2078 (OBRA-7, BE49/BE59: 2 estacas ø40 em linha em x = ±0,5, bloco 170 × 70 × 80, pilar 70 × 40 com 6 ø16 e
Mx grande): a força horizontal que as estacas verticais não absorvem ia às cabeças das estacas; com a do topo ela
forma um binário Vy·(z_topo − z_estaca) no plano y–z, que duas estacas em y = 0 não equilibram com bielas só
comprimidas (o momento Mx já vai às vigas de travamento, D-210). Terceira tentativa: Vx e Vy às vigas de travamento no
topo, fora da treliça.

Oráculo de estática: na treliça que resolve não há força horizontal nas estacas (Fx = Fy = 0 nos nós das estacas) e
as reações verticais das estacas somam N (equilíbrio vertical, 328 kN), com resíduo ~0."""
from dataclasses import replace

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import calculo as ck
from estructo.fundacoes.blocos.cargas import Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo.pilares import contrato as pc

N = 328.0


def _caso():
    pos = [(x, y) for x in (-0.304, 0.0, 0.304) for y in (-0.154, 0.154)]
    sec = SecaoConcreto.retangular(Concreto(40), 0.7, 0.4, [Barra(x, y, 16.0) for x, y in pos])
    est = (Estaca("E1", -0.5, 0.0, 0.4), Estaca("E2", 0.5, 0.0, 0.4))
    b = Bloco("B", ((-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)), 0.8, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.7, 0.4)),), embutimento=0.1, fck=40)
    arr = {"P1": pc.arranque_da_secao("P1", 0.0, sec, 0.0, 0.0, 0.0, gama_n=1.2)}
    car = Carregamento("ELU", {"P1": Esforcos(N=N, Vx=-48.6, Vy=-64.1, Mx=151.8, My=2.8, T=-8.8)},
                       com_peso_proprio=False)
    return b, arr, car


def test_sem_a_d2078_nao_fecha_e_com_ela_fecha():
    b, arr, car = _caso()
    crit = parametros()
    with pytest.raises(ForaDoDominio):
        bt.resolver(bt.montar(b, car, crit.reacoes()(b, car), arranques=arr, diretas=True, **crit.trelica(b)), b)
    c = ck.calcular_bloco(b, [Combinacao("ELU", "ELU", (), car, True)], replace(crit, gama_n=1.0),
                          arranques=arr).combinacoes[0]
    assert c.erro is None or "bielas" not in c.erro
    assert any("D-2078" in a for a in c.trelica.avisos)
    m = c.trelica.modelo
    estacas = [n for n in m.nos if n.tipo == "estaca"]
    assert all(abs(n.forca[0]) < 1e-9 and abs(n.forca[1]) < 1e-9 for n in estacas)
    assert sum(n.forca[2] for n in estacas) == pytest.approx(N, rel=1e-6)
    assert c.trelica.residuo < 1e-6


def test_bloco_que_fecha_nao_muda():
    b, arr, car = _caso()
    leve = replace(car, esforcos={"P1": Esforcos(N=N, Vx=-5.0, Vy=-5.0)})
    c = ck.calcular_bloco(b, [Combinacao("ELU", "ELU", (), leve, True)], replace(parametros(), gama_n=1.0),
                          arranques=arr).combinacoes[0]
    assert not any("D-2078" in a for a in c.trelica.avisos)
