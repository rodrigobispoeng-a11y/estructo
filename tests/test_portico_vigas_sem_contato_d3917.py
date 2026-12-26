"""D-3917 (VI.11j5, 26/12/2026): vigas que se cruzam em planta com folga na altura não se ligam no pórtico.

Oráculo do TQS V25: FOR*.POR da OBRA-6 e da OBRA-15 (só no material privado): as vigas rebaixadas que passam sob outra não têm
nó comum com ela (folga de 0,90 m ou mais); as V102 e V137 da OBRA-2, a 0,13 m, têm. O limite de 0,50 m fica entre as duas. O elo rígido entre as duas prendia a de baixo na de cima.

À mão: VA 20 × 50 com o topo no piso, de 0 a −0,50 m. VB 20 × 40, com DFS 1,40, vai de −1,40 a −1,80: folga de 0,90 m. Com DFS
0,63 a folga é de 0,13 m; com 0,50 o topo dela encosta no fundo da VA."""
import pytest

from estructo import criterios as cr
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar


def _ligadas(dfs, criterio=1.0, apoio=False, ponta=False, do_tqs=False):
    ed = Edificio("D-3917", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 3.0), (6.0, 3.0), (3.0, 0.0), (3.0, 6.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    va = el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 3.0), (6.0, 3.0)])
    vb = el.Viga("VB", b=0.20, h=0.40, pontos=[(3.0, 0.0), (3.0, 3.0 if ponta else 6.0)], dfs=dfs)
    if apoio:
        vb.apoios = [va.id]
    piso.vigas += [va, vb]
    proj = Projeto(edificios=[ed], criterios=[Criterio("portico_vigas_sem_contato_soltas", criterio, "edifício", ed.id),
                                              Criterio("vigas_canto_desenhado_liga", 0.0 if do_tqs else 1.0, "edifício", ed.id)])
    s = portico.gerar(proj, ed)
    assert not s.erros
    nos = {v.id: {n for b in s.barras if b.origem and b.origem[0].elemento_id == v.id for n in (b.no_i, b.no_j)
                  if abs(s.no(n).x - 3.0) < 1e-6 and abs(s.no(n).y - 3.0) < 1e-6} for v in (va, vb)}
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} & nos[va.id] and {b.no_i, b.no_j} & nos[vb.id]]
    return bool(nos[va.id] & nos[vb.id] or elos)


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_vigas_sem_contato_soltas"].padrao == 1.0


@pytest.mark.parametrize("dfs, ligadas", [(0.0, True), (0.50, True), (0.63, True), (0.99, True), (1.01, False), (1.40, False)])
def test_ligam_so_quando_se_tocam(dfs, ligadas):
    assert _ligadas(dfs) is ligadas


def test_sem_o_criterio_ligam_como_antes():
    assert _ligadas(1.40, criterio=0.0)


def test_apoio_declarado_mantem_a_ligacao():
    assert _ligadas(1.40, apoio=True)


def test_ponta_sem_pilar_apoia_no_lancamento_e_so_o_ldf_a_solta():
    """A ponta da VB no eixo da VA, sem pilar: no Estructo o T é apoio, e solta ela não teria outro; no LDF o apoio vem escrito."""
    assert _ligadas(1.40, ponta=True)
    assert not _ligadas(1.40, ponta=True, do_tqs=True)
    assert _ligadas(1.40, ponta=True, do_tqs=True, apoio=True)
