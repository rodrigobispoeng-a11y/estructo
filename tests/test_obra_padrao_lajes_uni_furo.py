"""VI.11e3h: o modelo-padrão da unidirecional com furo e capitel (`--uni-furo`) vai ao TQS sem aviso e tem os casos que ele
existe para medir."""
from estructo.tqs import ida
from tools.obra_padrao_lajes_tqs import CAPITEIS_UNI, FUROS_TRELICADA_UM_LADO, FUROS_UNI, projeto_lajes
from tools.tqs_ponte import montar_no_tqs as mt


def _caixa(c):
    return min(q[0] for q in c), min(q[1] for q in c), max(q[0] for q in c), max(q[1] for q in c)


def test_ida_sem_aviso_com_furos_e_capiteis():
    proj = projeto_lajes(uni_furo=True)
    pk = ida.pacote(proj.edificios[0], proj)
    ops, avisos = mt.plano(pk)
    assert pk["avisos"] == [] and avisos == []
    assert [op[1:3] for op in ops if op[0] == "capitel"] == [("Piso 1", "L3"), ("Piso 1", "L6")]
    assert sum(op[0] == "furo" for op in ops) == len(FUROS_UNI) + len(FUROS_TRELICADA_UM_LADO) + 1    # e o da Cobertura


def test_pecas_fora_dos_furos_e_dos_capiteis():
    piso = projeto_lajes(uni_furo=True).edificios[0].pavimentos[1]
    for laje in piso.lajes:
        mx, my = (0.30, 0.24) if laje.nervura.angulo == 0.0 else (0.24, 0.30)       # meia peça de 60 × 48
        for c in [*laje.furos, *laje.nervura.capiteis]:
            x0, y0, x1, y1 = _caixa(c)
            assert not any(v.centro[0] + mx > x0 + 1e-6 and v.centro[0] - mx < x1 - 1e-6
                           and v.centro[1] + my > y0 + 1e-6 and v.centro[1] - my < y1 - 1e-6
                           for v in laje.nervura.vazios)
    assert sum(bool(lj.nervura.capiteis) for lj in piso.lajes) == len(CAPITEIS_UNI)


def test_furo_da_trelicada_corta_a_vigota_e_uma_fileira_so():
    """L5, vigotas em x: a de y 7,71 (alma de 7,665 a 7,755) entre as fileiras 7,335–7,665 e 7,755–8,085; o furo de 7,68 a
    8,08 pega a alma e só a segunda fileira."""
    _x0, y0, _x1, y1 = _caixa(FUROS_TRELICADA_UM_LADO[(5.0, 5.0)])
    assert 7.665 < y0 < 7.71 < y1 < 8.085
