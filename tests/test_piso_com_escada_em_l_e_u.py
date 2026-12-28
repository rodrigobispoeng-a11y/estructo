"""O piso metálico (AS.6) com o que a escada em L ou em U (AS.11) e o montante na alma do U (AS.5k) trouxeram ao guarda-corpo."""
import pytest

from estructo.aco.conferencia_modelo import conferir
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.macros_guarda_corpo import e_montante
from tests.test_escada_com_giro_as11 import _escada, _mezanino
from tests.test_escada_vies_e_alma_as5k import P4, _quadra
from tests.test_macros_metalicas_met20d import _das, _por


def _corrimaos(e, g) -> list:
    return [b for k, b in _das(e, g).items() if k.endswith("CM")]


def _na_borda_da_escada(e, g) -> float:
    """m do corrimão na borda y = 0."""
    return sum(b.comprimento for b in _corrimaos(e, g) if abs(b.inicio[1]) < 1e-6 and abs(b.fim[1]) < 1e-6)


def test_a_escada_em_u_abre_o_guarda_corpo_do_piso_em_que_chega():
    _p, e = _mezanino()
    piso = _por(e, cj.PISO, [(0.0, 0.0, 3.4), (6.0, 0.0, 3.4), (6.0, 5.0, 3.4), (0.0, 5.0, 3.4)])
    g = _por(e, cj.GUARDA_CORPO, base=[piso.id])
    inteira = _na_borda_da_escada(e, g)
    escada = _escada(e)
    g = next(x for x in e.conjuntos_metalicos if x.id == g.id)
    aberta = _na_borda_da_escada(e, g)
    # a passagem tem a largura entre os eixos das longarinas do segundo lance
    lances = [b for k, b in _das(e, escada).items() if k[:3] in ("2.L",)]
    xs = sorted(b.inicio[0] for b in lances)
    assert inteira > 5.0 and inteira - aberta >= xs[-1] - xs[0] - 0.01
    livres = [(min(b.inicio[0], b.fim[0]), max(b.inicio[0], b.fim[0])) for b in _corrimaos(e, g) if abs(b.inicio[1]) < 1e-6 and abs(b.fim[1]) < 1e-6]
    assert all(q1 <= xs[0] + 0.05 or q0 >= xs[-1] - 0.05 for q0, q1 in livres)


def test_no_piso_o_montante_nao_vai_na_alma():
    _p, e = _mezanino()
    piso = _por(e, cj.PISO, [(0.0, 0.0, 3.4), (6.0, 0.0, 3.4), (6.0, 5.0, 3.4), (0.0, 5.0, 3.4)])
    with pytest.raises(cm.ComandoRecusado, match="lançado no piso, o montante fica em cima da viga"):
        _por(e, cj.GUARDA_CORPO, base=[piso.id], fixacao=cj.NA_ALMA)


def test_montante_na_alma_do_u_com_piso_em_cima_da_viga():
    """O corrimão sobe com o piso, e o rodapé fica do lado de quem usa, sem bater na grade nem nos grampos."""
    _p, e, g = _quadra()
    antes = {round(b.inicio[2], 4) for b in _corrimaos(e, g)}
    piso = _por(e, cj.PISO, [(*q, 3.4) for q in P4])
    g = next(x for x in e.conjuntos_metalicos if x.id == g.id)
    chapa = next(x for x in e.chapas_metalicas if x.id in piso.criadas.values() and x.grade)
    assert {round(b.inicio[2], 4) for b in _corrimaos(e, g)} == {round(z + chapa.espessura / 1000, 4) for z in antes}
    do_guarda, do_piso = ({*c.barras.values(), *c.criadas.values()} for c in (g, piso))
    assert [x.nomes for x in conferir(e) if x.tipo == "Choque" and do_guarda.intersection(x.pecas) and do_piso.intersection(x.pecas)] == []


@pytest.mark.parametrize("desvio", [0.03, -0.03])
def test_volta_fechada_com_o_corrimao_afastado_do_eixo(desvio):
    """Nas quatro vigas o último canto fecha como os outros: 2 × (lados − 2·desvio de cada lado)."""
    _p, e, g = _quadra("W 250 × 32,7", fixacao=cj.EM_CIMA, desvio=desvio)
    vigas = e.pavimentos[1].vigas
    e.conjuntos_metalicos.clear(), e.barras_metalicas.clear(), e.chapas_metalicas.clear(), e.soldas_metalicas.clear(), e.parafusos_metalicos.clear()
    g = _por(e, cj.GUARDA_CORPO, base=[x.id for x in vigas], fixacao=cj.EM_CIMA, desvio=desvio)
    q = _das(e, g)
    lados = [q[f"{k}.CM"] for k in range(1, 5)]
    for a, b in zip(lados, [*lados[1:], lados[0]]):
        assert b.inicio == pytest.approx(a.fim)
    xs, ys = zip(*P4)
    assert sum(b.comprimento for b in lados) == pytest.approx(2 * (max(xs) - min(xs) + max(ys) - min(ys)) - 8 * desvio)
    assert all(e_montante(k) or b.comprimento > 0 for k, b in q.items())
