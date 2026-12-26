"""IU.F13 (05/12/2026, interface fluida): a estabilidade global parte do pórtico carregado e transferido que o global
ou o visualizador de esforços já resolveram (`PorticoResolvido.transferido`), em vez de refazer as grelhas. Otimização
que não muda nenhum valor; oráculo de cada teste: `estabilidade.do_edificio` como antes (pórtico gerado, carregado e
transferido na hora), feito no próprio teste e comparado bit a bit (pickle do relatório)."""
import pickle

import pytest


@pytest.fixture(autouse=True)
def _limpo():
    from estructo import execucao_global as eg
    eg.esquecer_porticos()
    yield
    eg.esquecer_porticos()


def _com_laje():
    from test_fatia_laje import caso                # planta com laje sobre vigas e pilares: há grelha a transferir
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    return proj, ed


def _com_vento():
    from test_estabilidade_alfa import _balanco     # pilar em balanço com vento a 0°
    return _balanco()


@pytest.mark.parametrize("modelo", [_com_laje, _com_vento])
def test_mesmo_relatorio_pelo_portico_guardado(modelo, monkeypatch):
    from estructo import execucao_global as eg
    from estructo.analitico import estabilidade as es
    from estructo.analitico import transferencia
    proj, ed = modelo()
    oraculo = pickle.dumps(es.do_edificio(proj, ed))
    transferido = eg.portico_transferido(proj, ed, processos=1)
    assert transferido is not None and transferido[1] is None
    antes = pickle.dumps(transferido)
    monkeypatch.setattr(transferencia, "transferir_edificio", lambda *a, **k: pytest.fail("transferiu de novo"))
    assert pickle.dumps(es.do_edificio(proj, ed, transferido)) == oraculo
    assert pickle.dumps(transferido) == antes                    # o pórtico guardado não muda
    # a segunda vez vem do pórtico guardado, sem resolver nada
    assert eg.portico_transferido(proj, ed, processos=1) is transferido


def test_falha_da_transferencia_vira_o_mesmo_aviso(monkeypatch):
    from estructo import execucao_global as eg
    from estructo.analitico import estabilidade as es
    from estructo.analitico import transferencia

    def falhar(*a, **k):
        raise ValueError("grelha sem apoio")
    monkeypatch.setattr(transferencia, "transferir_edificio", falhar)
    proj, ed = _com_laje()
    oraculo = es.do_edificio(proj, ed)
    transferido = eg.portico_transferido(proj, ed, processos=1)
    assert transferido[1] == "grelha sem apoio"
    rel = es.do_edificio(proj, ed, transferido)
    assert pickle.dumps(rel) == pickle.dumps(oraculo)
    assert any("estabilidade sem a transferência das grelhas (grelha sem apoio)" in a for a in rel.avisos)


def test_portico_que_nao_monta_refaz_na_estabilidade(monkeypatch):
    from estructo import execucao_global as eg

    def nao_monta(*a, **k):
        raise ValueError("o pórtico não monta (pilar solto)")
    monkeypatch.setattr(eg, "portico_para_consulta", nao_monta)
    proj, ed = _com_laje()
    assert eg.portico_transferido(proj, ed, processos=1) is None
