"""D-3126 (VI.11h6): «Dist min para intersec prox a ponta de barra» do TQS (CRITGRE.DAT, 5 cm). A linha da laje que termina numa viga passa sem
nó pelas linhas a até 5 cm do eixo da viga; a que segue do outro lado guarda o nó (.GRE das OBRA-7 e OBRA-8, só no material privado).

Caso à mão: laje de 4,00 × 2,50 m sobre quatro vigas, malha de 50 cm com a primeira linha paralela à V1 a `d` do eixo dela (na nervurada, a linha
que passa pelo pilar cai aí). As transversais x = 0,5 … 3,5 são sete e terminam na V1."""
import pytest

from estructo import criterios as cr
from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _caso, _de_tipo, _direcao, _gerar


@pytest.fixture(autouse=True)
def _linha_perto_da_viga(monkeypatch):
    """Na maciça a linha a menos de 5 cm do contorno sai (D-97); aqui ela fica, como a da faixa do pilar na nervurada."""
    antes = grelha._longe_dos_lados
    monkeypatch.setattr(grelha, "_longe_dos_lados", lambda p0, d, iv, lados, _dmin, *a: antes(p0, d, iv, lados, 0.0, *a))


def _grelha(d, criterio=None, dos_dois_lados=False):
    proj, ed, cob, _laje = _caso(0.5, plastifica=False)
    cob.vigas[0].b = 0.04                                  # a linha a `d` fica fora da faixa da V1
    proj.criterios.append(Criterio("grelha_origem_y", d, "edifício", ed.id))
    if criterio is not None:
        proj.criterios.append(Criterio("grelha_cruzamento_junto_viga_sem_no", criterio, "edifício", ed.id))
    if dos_dois_lados:
        cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(0.0, -2.5), (4.0, -2.5), (4.0, 0.0), (0.0, 0.0)], espessura=0.12))
        cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(0.0, -2.5), (4.0, -2.5)]))
        cob.vigas.append(el.Viga("V6", b=0.20, h=0.50, pontos=[(0.0, -2.5), (0.0, 0.0)]))
        cob.vigas.append(el.Viga("V7", b=0.20, h=0.50, pontos=[(4.0, -2.5), (4.0, 0.0)]))
    s = _gerar(proj, ed, cob)
    return s


def _ligados(s, d):
    """Cruzamentos em y = d, x = 0,5 … 3,5: quantos nós juntam barras das duas direções."""
    por_no = {}
    for b in _de_tipo(s, "grelha_laje"):
        for n in (b.no_i, b.no_j):
            por_no.setdefault(n, set()).add(_direcao(s, b))
    return sum(1 for n in s.nos if abs(n.y - d) < 1e-6 and 0.4 < n.x < 3.6 and por_no.get(n.id) == {"x", "y"})


@pytest.mark.parametrize("d,criterio,ligados", [(0.03, None, 0), (0.05, None, 0), (0.06, None, 7), (0.03, 0.0, 7)])
def test_so_os_cruzamentos_a_ate_5_cm_ficam_sem_no(d, criterio, ligados):
    s = _grelha(d, criterio)
    assert s.erros == []
    assert _ligados(s, d) == ligados


def test_as_duas_linhas_continuam_inteiras():
    """Nenhuma barra some: o mesmo comprimento de laje com e sem o critério, e a transversal ainda chega à viga."""
    com, sem = _grelha(0.03), _grelha(0.03, 0.0)

    def comprimento(s):
        nos = {n.id: n for n in s.nos}
        return sum(abs(nos[b.no_i].x - nos[b.no_j].x) + abs(nos[b.no_i].y - nos[b.no_j].y) for b in _de_tipo(s, "grelha_laje"))
    assert comprimento(com) == pytest.approx(comprimento(sem))
    assert len(com.nos) == len(sem.nos) + 7


def test_criterio_no_catalogo_como_o_tqs_por_padrao():
    d = cr.POR_CHAVE["grelha_cruzamento_junto_viga_sem_no"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_a_linha_que_segue_do_outro_lado_da_viga_guarda_o_no():
    s = _grelha(0.03, dos_dois_lados=True)
    assert s.erros == []
    assert _ligados(s, 0.03) == 7
