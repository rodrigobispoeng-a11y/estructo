"""D-4081 (VI.11j6, 26/12/2026): só recebe a carga da linha de empuxo o pilar cuja projeção encosta no trecho dela.

Oráculo do TQS V25: caso «Empuxo» do FOR0001.POR da OBRA-9 (só no material privado): numa parede o P19, 0,865 m além da ponta, e noutra
o P26, que acaba 15 mm antes dela, não recebem carga; as larguras dos outros batem com 3 casas.

À mão, pilares 20 × 20 e linha de 0 a 8 m (regra do módulo, D-2274):
- em 0, 4 e 8 com outro em 8,90 (projeção de 8,80 a 9,00): fora ele, 2,1 | 4,0 | 2,1 → 2,0488 | 3,9024 | 2,0488 m; na regra antiga,
  2,1 | 4,0 | 2,0 + 0,45 = 2,45 | 0,45 + 0,1 = 0,55, Σ = 9,1 → 1,8462 | 3,5165 | 2,1538 | 0,4835 m;
- o da ponta em −0,115 acaba 15 mm antes da linha e sai; em −0,10 encosta nela e fica;
- um pilar só, além da ponta: leva a linha inteira, para a carga não se perder."""
import pytest

from estructo import criterios as cr
from estructo.analitico import empuxo_carga as ec
from estructo.analitico import portico
from estructo.modelo import Criterio

from test_empuxo_portico_emp2 import TF, _edificio, _por_pilar


def _larguras(xs, ligado=1.0):
    proj, e = _edificio([([(x, 0, .2, .2) for x in xs], ((8, -.2), (0, -.2)))])
    proj.criterios.append(Criterio("empuxo_pilar_no_trecho", ligado, "edifício", e.id))
    snap = portico.gerar(proj, e)
    tot = _por_pilar(e, snap, ec.cargas_de_empuxo(e, snap))
    return {nome: v[1] / (TF * 3) for nome, v in tot.items()}


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["empuxo_pilar_no_trecho"].padrao == 1.0


def test_pilar_alem_da_ponta_fica_de_fora():
    assert _larguras([0, 4, 8, 8.9]) == pytest.approx({"P1": 8 * 2.1 / 8.2, "P2": 8 * 4 / 8.2, "P3": 8 * 2.1 / 8.2}, rel=1e-6)


def test_regra_antiga_com_todos_os_que_estao_perto():
    assert _larguras([0, 4, 8, 8.9], 0.0) == pytest.approx(
        {"P1": 8 * 2.1 / 9.1, "P2": 8 * 4 / 9.1, "P3": 8 * 2.45 / 9.1, "P4": 8 * .55 / 9.1}, rel=1e-6)


@pytest.mark.parametrize("x, entra", [(-0.115, False), (-0.10, True)])
def test_pilar_que_acaba_antes_da_ponta(x, entra):
    r = _larguras([x, 4, 8])
    assert ("P1" in r) is entra
    assert sum(r.values()) == pytest.approx(8.0, rel=1e-6)


def test_sem_pilar_no_trecho_a_carga_vai_ao_mais_perto():
    assert _larguras([8.5]) == pytest.approx({"P1": 8.0}, rel=1e-6)
