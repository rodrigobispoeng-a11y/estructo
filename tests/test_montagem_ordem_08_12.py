"""OBRA-3 R02, folha 006 (Eng. Rodrigo, 08/12/2026): os detalhes em ordem crescente, da esquerda para a direita e de
cima para baixo; depois de um que não coube, os seguintes não preenchem vãos da folha (vão todos para a continuação)."""
from types import SimpleNamespace

from estructo.desenho import montagem as mt


def test_depois_do_que_nao_coube_nenhum_volta_ao_vao(monkeypatch):
    docs = [SimpleNamespace(id=f"d{k}", nome=f"P{k}", escala=50, aplicacao={}) for k in (1, 2, 3, 4)]
    ed = SimpleNamespace(id="e", folhas=[SimpleNamespace(id="f")], vistas_folha=[], documentos=docs)
    cabe = {"d1": True, "d2": False, "d3": True, "d4": True}           # o d3 caberia no vão que sobrou
    monkeypatch.setattr(mt, "_tentar", lambda e, f, d, c: (SimpleNamespace(), d.escala) if cabe[d.id] else None)
    from estructo.modelo import comandos as cm
    monkeypatch.setattr(cm, "aplicar", lambda e, d: None)
    monkeypatch.setattr(cm, "reverter", lambda e, d: None)
    monkeypatch.setattr(cm, "_juntar", lambda t, e, f: f)
    monkeypatch.setattr("estructo.desenho.tarja_igualado.fora_do_projeto", lambda d: False)
    monkeypatch.setattr("estructo.desenho.detalhe3d_folha.e_detalhe_bim_salvo", lambda d: False)
    r = mt.montar(ed, ["f"])
    assert r.nao_couberam == ["d2", "d3", "d4"] and len(r.diferenca) == 1
