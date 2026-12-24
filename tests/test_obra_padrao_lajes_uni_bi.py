"""VI.11e3r: o modelo-padrão do apoio de unidirecional com bidirecional (`--uni-bi`) vai ao TQS sem aviso e tem os apoios que
existe para medir."""
from estructo.tqs import ida
from tools.obra_padrao_lajes_tqs import projeto_lajes
from tools.tqs_ponte import montar_no_tqs as mt


def test_ida_sem_aviso():
    proj = projeto_lajes(uni_bi=True)
    pk = ida.pacote(proj.edificios[0], proj)
    _ops, avisos = mt.plano(pk)
    assert pk["avisos"] == [] and avisos == []


def test_unidirecionais_alternam_com_bidirecionais_da_mesma_altura():
    for piso in projeto_lajes(uni_bi=True).edificios[0].pavimentos[1:3]:
        assert {lj.nome: (lj.nervura.forma.tipo, lj.nervura.angulo) for lj in piso.lajes if lj.nervura.forma.tipo == "unidirecional"} == {
            "L1": ("unidirecional", 0.0), "L3": ("unidirecional", 90.0), "L5": ("unidirecional", 0.0)}
        assert {round(lj.espessura, 6) for lj in piso.lajes} == {0.30}
        assert all(lj.nervura.vazios for lj in piso.lajes)
