"""D-1546 (OBRA-1, 10/12/2026): nas folhas de vigas, o que vem depois de um detalhe que não coube ainda entra nos vãos
da folha (a entrega 015 põe a V107 ao lado da V104), e isso só fica quando poupa folha. Pilares seguem a regra de
08/12 (depois do que não coube, nenhum volta ao vão)."""
from types import SimpleNamespace

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import montagem as mt
from estructo.desenho.folha import CONTEUDO_DA_PASTA


def _sem_comandos(monkeypatch):
    from estructo.modelo import comandos as cm
    monkeypatch.setattr(cm, "aplicar", lambda e, d: None)
    monkeypatch.setattr(cm, "reverter", lambda e, d: None)
    monkeypatch.setattr(cm, "_juntar", lambda t, e, f: f)
    monkeypatch.setattr("estructo.desenho.tarja_igualado.fora_do_projeto", lambda d: False)
    monkeypatch.setattr("estructo.desenho.detalhe3d_folha.e_detalhe_bim_salvo", lambda d: False)


def test_preenchendo_os_vaos_o_seguinte_entra(monkeypatch):
    docs = [SimpleNamespace(id=f"d{k}", nome=f"V{k}", escala=50, aplicacao={}) for k in (1, 2, 3, 4)]
    ed = SimpleNamespace(id="e", folhas=[SimpleNamespace(id="f")], vistas_folha=[], documentos=docs)
    cabe = {"d1": True, "d2": False, "d3": True, "d4": True}
    monkeypatch.setattr(mt, "_tentar", lambda e, f, d, c, v=True: (SimpleNamespace(), d.escala) if cabe[d.id] else None)
    _sem_comandos(monkeypatch)
    assert mt.montar(ed, ["f"]).nao_couberam == ["d2", "d3", "d4"]
    assert mt.montar(ed, ["f"], preencher_vaos=True).nao_couberam == ["d2"]


def _resultado(novas, resto=()):
    return ad.ResultadoPuxar([object()] * novas, None, list(resto), {})


def test_so_fica_quando_poupa_folha_e_so_nas_vigas(monkeypatch):
    chamadas = []

    def puxar(ed, folha_id, ids, criterios=None, max_folhas=20, preencher_vaos=False):
        chamadas.append(preencher_vaos)
        return _resultado(1 if preencher_vaos else 2)

    monkeypatch.setattr(ad, "_puxar_com_continuacao", puxar)
    vigas = SimpleNamespace(id="f", conteudo=CONTEUDO_DA_PASTA["vigas"])
    pilares = SimpleNamespace(id="f", conteudo=CONTEUDO_DA_PASTA["pilares"])
    assert len(ad.puxar_com_continuacao(SimpleNamespace(folhas=[vigas]), "f", []).novas) == 1
    assert chamadas == [False, True]
    chamadas.clear()
    assert len(ad.puxar_com_continuacao(SimpleNamespace(folhas=[pilares]), "f", []).novas) == 2
    assert chamadas == [False]


def test_sem_ganho_fica_a_ordem_crescente(monkeypatch):
    monkeypatch.setattr(ad, "_puxar_com_continuacao",
                        lambda ed, f, ids, criterios=None, max_folhas=20, preencher_vaos=False:
                        _resultado(2, ["x"] if preencher_vaos else []))
    vigas = SimpleNamespace(id="f", conteudo=CONTEUDO_DA_PASTA["vigas"])
    r = ad.puxar_com_continuacao(SimpleNamespace(folhas=[vigas]), "f", [])
    assert r.nao_couberam == []
