"""D-2590 (VI.11b2c4): bloco baixo de 4 estacas muito carregado, com a biela até a estaca vizinha logo abaixo de
tg θ = 0,57.

Oráculo (conta à mão): 4 estacas em x, y = ±0,60 m, bloco de 1,90 × 1,90 × 0,75 m, pilar 0,40 × 0,55, d' = 0,0625 m.
Com N = 8500 kN o espraiamento para no limite x = h/2 = 0,375 m (D-706): z = d − x/2 = 0,6875 − 0,1875 = 0,50 m.
Só com N, o nó de cada quarto do pilar fica em (0,10; 0,1375). A distância h e tg θ = z/h até cada estaca:
- a do canto do nó:   h = √(0,50² + 0,4625²) = 0,681 m, tg θ = 0,734;
- a vizinha em x:     h = √(0,70² + 0,4625²) = 0,839 m, tg θ = 0,596;
- a vizinha em y:     h = √(0,50² + 0,7375²) = 0,891 m, tg θ = 0,561;
- a oposta:           h = √(0,70² + 0,7375²) = 1,017 m, tg θ = 0,492.
As duas últimas ficam fora da faixa da 22.3.1 (0,57) e acima de tg 25° = 0,466: sem elas nenhum nó passa carga de um
lado ao outro em y, e o Mx não tem caminho.
Reações do bloco rígido com Mx: N/4 ± Mx/(4·0,60), Mx > 0 comprimindo o lado −y.
"""
import math
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import calculo
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo.tqs.edificio_pasta import criterios_do_tqs

N, MX = 8500.0, 60.0


def _bloco(altura=0.75) -> Bloco:
    c = 0.95
    return Bloco(id="B1", contorno=((-c, -c), (c, -c), (c, c), (-c, c)), altura=altura, embutimento=0.05, cobrimento=0.05,
                 fck=30.0, estacas=tuple(Estaca(f"E{k}", x, y, 0.40) for k, (x, y) in enumerate(
                     ((-0.6, 0.6), (0.6, 0.6), (-0.6, -0.6), (0.6, -0.6)), start=1)),
                 pilares=(PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.55)),))


def _resolver(bloco, mx=MX, n=N, crit=None):
    crit = crit or replace(parametros(), bielas_rasas=True)
    carga = Carregamento("C", {"P1": Esforcos(N=n, Mx=mx)}, com_peso_proprio=False)
    return calculo._trelica(bloco, carga, crit.reacoes()(bloco, carga), None, crit, crit.solucao_trelica)


def test_sem_as_bielas_rasas_nao_ha_caminho():
    bloco, crit = _bloco(), parametros()
    carga = Carregamento("C", {"P1": Esforcos(N=N, Mx=MX)}, com_peso_proprio=False)
    reac = crit.reacoes()(bloco, carga)
    for diretas in (False, True):
        with pytest.raises(ForaDoDominio):
            bt.resolver(bt.montar(bloco, carga, reac, diretas=diretas, **crit.trelica(bloco)), bloco, "elástica")


def test_trelica_fecha_com_as_reacoes_da_conta_a_mao():
    res = _resolver(_bloco())
    chega = {}
    for b in res.barras:
        i, j = res.modelo.nos[b.barra.i], res.modelo.nos[b.barra.j]
        if b.barra.tipo == "biela" and i.tipo == "pilar":
            assert b.forca <= 1e-6
            assert b.theta >= 25.0
            chega[j.dono] = chega.get(j.dono, 0.0) - b.forca * math.sin(math.radians(b.theta))
    for e, sinal in (("E1", -1), ("E2", -1), ("E3", 1), ("E4", 1)):
        assert chega[e] == pytest.approx(N / 4 + sinal * MX / (4 * 0.60), abs=0.01)
    assert any("D-2590" in a for a in res.avisos)


def test_angulo_da_conta_a_mao_sem_momento():
    """Só com N a treliça já fechava com as bielas da faixa (canto e vizinha em x): nada muda."""
    res = _resolver(_bloco(), mx=0.0)
    assert not any("D-2590" in a for a in res.avisos)
    tgs = {round(math.tan(math.radians(b.theta)), 3) for b in res.barras if b.barra.tipo == "biela"}
    assert tgs == {0.734, 0.596}


def test_bloco_mais_alto_nao_muda():
    """Com 1,20 m de altura todas as bielas do lado cabem na faixa: a tentativa nova não entra."""
    assert not any("D-2590" in a for a in _resolver(_bloco(1.20)).avisos)


def test_desligado_por_padrao_e_ligado_na_obra_do_tqs():
    """O padrão segue a recusa da D-247 (e a subida da altura automática, D-428); o importador do TQS liga."""
    assert parametros().bielas_rasas is False
    with pytest.raises(ForaDoDominio):
        _resolver(_bloco(), crit=parametros())
    pav = SimpleNamespace(blocos=[object()])
    ed = SimpleNamespace(criterios_modelo=None, pasta=Path("pasta-que-nao-existe"))
    ligados = [c for c in criterios_do_tqs(ed, SimpleNamespace(id="E", pavimentos=[pav]))
               if c.chave == "blocos_bielas_rasas"]
    assert [(c.valor, c.escopo) for c in ligados] == [(True, "edifício")]
    pav.blocos = []
    assert not any(c.chave == "blocos_bielas_rasas"
                   for c in criterios_do_tqs(ed, SimpleNamespace(id="E", pavimentos=[pav])))
