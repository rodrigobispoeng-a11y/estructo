"""VI.11e3t: o modelo-padrão do furo na borda da laje (`--furo-borda`) vai ao TQS sem aviso e tem os casos que ele existe
para medir."""
import pytest

from estructo.tqs import ida
from tools.obra_padrao_lajes_tqs import FUROS_BORDA, FUROS_BORDA_LOCAIS, projeto_lajes
from tools.tqs_ponte import montar_no_tqs as mt


@pytest.fixture(scope="module")
def projeto():
    return projeto_lajes(furo_borda=True)


def _caixa(c):
    return min(q[0] for q in c), min(q[1] for q in c), max(q[0] for q in c), max(q[1] for q in c)


def test_ida_sem_aviso_e_com_todos_os_furos(projeto):
    pk = ida.pacote(projeto.edificios[0], projeto)
    ops, avisos = mt.plano(pk)
    assert pk["avisos"] == [] and avisos == []
    assert sum(op[0] == "furo" for op in ops) == sum(len(f) for f in FUROS_BORDA.values()) == 19


def test_furo_encosta_na_viga_ou_fica_a_20_cm():
    for furos in FUROS_BORDA_LOCAIS.values():
        for c in furos.values():
            x0, y0, x1, y1 = _caixa(c)
            folga = min(x0 - 0.075, y0 - 0.075, 4.925 - x1, 4.925 - y1)
            assert folga == pytest.approx(0.0, abs=1e-9) or folga == pytest.approx(0.20)


@pytest.mark.parametrize("piso", [1, 2])
def test_nenhuma_peca_dentro_do_furo(projeto, piso):
    pav = projeto.edificios[0].pavimentos[piso]
    for laje in pav.lajes:
        forma = laje.nervura.forma
        if piso == 1:
            mx = my = forma.vazio_inferior_x / 2
        else:
            mx, my = (0.30, 0.24) if laje.nervura.angulo == 0.0 else (0.24, 0.30)
        for c in laje.furos:
            x0, y0, x1, y1 = _caixa(c)
            assert not any(v.centro[0] + mx > x0 + 1e-6 and v.centro[0] - mx < x1 - 1e-6
                           and v.centro[1] + my > y0 + 1e-6 and v.centro[1] - my < y1 - 1e-6
                           for v in laje.nervura.vazios)
