"""EM.28 (23/12/2026): a folha de fôrmas, a mais demorada, entra na fila dos processos antes das de armação mesmo com a
simbologia do template (que o refazer da emissão não troca), e a legenda dos detalhes típicos fica lida antes do clique.

Oráculo: a regra do EM.16 (primeiro as folhas que refazem os próprios desenhos no processo).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import emitir as emt
from estructo.desenho import planta_folha as plf
from tests.test_processos_prontos_em26 import em_spawn  # noqa: F401


def _doc(ident, tipo):
    return SimpleNamespace(id=ident, tipo=tipo, aplicacao={"tipo": plf.APLICACAO}, pavimento_id="p")


@pytest.mark.parametrize("tipo, espera", [(plf.TIPO_SIMBOLOGIA, False), (plf.TIPO_PLANTA_CARGAS, False),
                                          (plf.TIPO_NOTAS, True), (plf.TIPO_CORTE, True)])
def test_so_espera_o_refazer_daqui_o_que_ele_troca(monkeypatch, tipo, espera):
    docs = [_doc("planta", plf.TIPO_PLANTA), _doc("outro", tipo)]
    monkeypatch.setattr(emt, "_leves_da_folha", lambda e, f: docs)
    assert emt._leva_desenho_da_tela(None, None, frozenset({"planta"}), {}) is espera


def test_legenda_lida_com_a_janela_aberta(tmp_path, em_spawn, monkeypatch):  # noqa: F811
    caminho = tmp_path / ("b" + dt.EXTENSAO)
    legenda = {"175": {"camada": "EIXO", "cor": 3, "tipo_linha": "ESTILO_TQS_0003"}}
    dt.gravar(dt.BibliotecaDetalhes(camadas=legenda), caminho)
    dt.definir_biblioteca_do_escritorio(caminho)
    folhas = [SimpleNamespace(id=str(k)) for k in range(4)]
    edificio = SimpleNamespace(folhas=folhas, documentos=[SimpleNamespace(tipo="detalhe_tipico")])
    monkeypatch.setattr(emt, "_vai_ao_processo", lambda f, e: True)
    prontos = emt.processos_prontos(edificio, 2)
    try:
        assert prontos.executor() is not None                # espera a linha que abre os processos
        monkeypatch.setattr(dt.json, "loads", lambda *_: pytest.fail("a legenda foi lida de novo"))
        assert dt.legenda_do_escritorio() == legenda
    finally:
        prontos.fechar()
        dt.definir_biblioteca_do_escritorio(None)
