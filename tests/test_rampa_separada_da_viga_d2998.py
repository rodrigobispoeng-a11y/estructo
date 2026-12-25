"""D-2998 (VI.11h5): viga inclinada (rampa) no mesmo eixo de uma viga plana.

Oráculo: FOR0005M.GRE do TQS V26 da OBRA-8 (só no material privado), Tipo 1. A V8004 (25 × 50, DFS 0 a 1,71 m) corre sob a V204
(25 × 90, DFS −0,70): cada uma tem os seus nós e os seus apoios nos pilares, e o único nó comum é o do topo da rampa, em que as
alturas se encontram. A L8005 (rampa) apoia nas inclinadas, a L201 (plana) na V204.

Caso à mão: eixo y = 3, x de 0 a 6. VP plana 20 × 60 (0 a −0,60 m). VR1 20 × 50 desce de 0 em x = 6 a 1,80 m em x = 0: o topo dela
passa do fundo da VP (0,60) em x = 4. VR2 igual em y = 6, sem viga plana embaixo. L1 plana (y de 0 a 3) e LR, a da rampa (y de 3
a 6). Encontros da VR1 com a VP: x = 6 (0 m, tocam) e x = 0 (1,80 m, não tocam)."""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _gerar, _pilar


def _caso(separa=1.0, dfs_fim=1.80):
    ed = Edificio("Rampa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (6.5, 0.0), (0.0, 3.0), (6.5, 3.0), (0.0, 6.0), (6.5, 6.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, h, pts, fim in (("V1", 0.5, [(0.0, 0.0), (6.5, 0.0)], None), ("VP", 0.6, [(0.0, 3.0), (6.5, 3.0)], None),
                              ("VT", 0.5, [(6.0, 0.0), (6.0, 6.0)], None),
                              ("VR1", 0.5, [(6.0, 3.0), (0.0, 3.0)], dfs_fim), ("VR2", 0.5, [(6.0, 6.0), (0.0, 6.0)], dfs_fim)):
        cob.vigas.append(el.Viga(nome, b=0.20, h=h, pontos=pts, dfs_fim=fim))
    for nome, y0 in (("L1", 0.0), ("LR", 3.0)):
        cob.lajes.append(el.Laje(nome, contorno=[(0.0, y0), (6.0, y0), (6.0, y0 + 3.0), (0.0, y0 + 3.0)], espessura=0.12))
    proj.criterios.append(Criterio("grelha_rampa_separada_da_viga", separa, "edifício", ed.id))
    return proj, ed, cob


def _nos(s, elemento):
    return {n for b in s.barras if b.tipo in ("grelha_viga", "grelha_laje") and b.origem
            and b.origem[0].elemento_id == elemento.id for n in (b.no_i, b.no_j)}


def test_cada_laje_na_viga_do_seu_nivel():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    _v1, vp, _vt, vr1, _vr2 = (_nos(s, v) for v in cob.vigas)
    l1, lr = (_nos(s, x) for x in cob.lajes)
    assert not vp & vr1
    assert len(l1 & vp) > 5 and len(lr & vr1) > 5
    assert not l1 & vr1 and not lr & vp


def test_so_o_topo_da_rampa_liga_as_duas():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    vp, vr1 = _nos(s, cob.vigas[1]), _nos(s, cob.vigas[3])
    x, y = ({n.id: getattr(n, k) for n in s.nos} for k in ("x", "y"))
    elos = [(b.no_i, b.no_j) for b in s.barras if b.tipo == "elo_rigido" and len({b.no_i, b.no_j} & vp) == 1
            and len({b.no_i, b.no_j} & vr1) == 1]
    assert [x[a] for a, _b in elos] == pytest.approx([6.0])
    de_p3 = [v.no for v in s.vinculos if v.origem[0].elemento_id == ed.pilares[2].id]
    assert len(set(de_p3) & vp) == len(set(de_p3) & vr1) == 1      # um apoio de cada viga
    # os outros são das linhas da L1 e da LR que chegam ao P3: lajes diferentes, cada uma acaba na sua face (D-3171)
    assert sorted(y[n] for n in set(de_p3) - vp - vr1) == pytest.approx([2.9, 3.1])


@pytest.mark.parametrize("separa,dfs_fim", [(0.0, 1.80), (1.0, 0.0)])
def test_sem_o_criterio_ou_sem_desnivel_os_nos_sao_comuns(separa, dfs_fim):
    proj, ed, cob = _caso(separa, dfs_fim)
    s = _gerar(proj, ed, cob)
    assert len(_nos(s, cob.vigas[1]) & _nos(s, cob.vigas[3])) > 5


def test_criterio_no_catalogo_como_o_tqs_por_padrao():
    d = cr.POR_CHAVE["grelha_rampa_separada_da_viga"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)
