"""M.7 (28/11/2026): o memorial a partir da janela de Relatórios, por grupo e por elemento, com o aviso do grupo ainda
não conferido (R.1b: a emissão avisa sem bloquear; o memorial faz o mesmo).

Conferência à mão: o caso de `test_fatia_sapata` tem as sapatas S1 e S2; o memorial do grupo «sapatas» traz as duas,
o do elemento só a escolhida; com o grupo registrado no processamento (assinatura «a1») e sem aceite, o aviso nomeia
«Sapatas»; com o aceite da mesma assinatura, nenhum aviso; com o aceite de outra assinatura (o resultado mudou), o
aviso volta.
"""
from __future__ import annotations

import pytest

from estructo.modelo.registro_processamento import RegistroProcessamento


@pytest.fixture(scope="module")
def sapatas():
    from test_fatia_sapata import _caso

    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _caso()
    return proj, ed, ps.processar(proj, ed)


def test_memorias_do_grupo_e_do_elemento(sapatas):
    from estructo.aplicacoes import memorias as mm
    _proj, ed, proc = sapatas
    procs = {"sapatas": proc}
    grupo = mm.memorias_do_grupo(ed, procs, "sapatas")
    assert [m.elemento for m in grupo] == ["Sapata S1", "Sapata S2"]
    s2 = grupo[1].elemento_id
    assert [m.elemento for m in mm.memorias_do_grupo(ed, procs, "sapatas", elemento_id=s2)] == ["Sapata S2"]
    assert mm.memorias_do_grupo(ed, procs, "blocos") == []
    assert {mm.chave_do_grupo(m) for m in grupo} == {"sapatas"}


def test_aviso_do_grupo_nao_conferido(sapatas):
    from estructo.aplicacoes import memorias as mm
    _proj, ed, proc = sapatas
    ms = mm.memorias_do_grupo(ed, {"sapatas": proc}, "sapatas")
    reg = RegistroProcessamento(revisao=1, grupos_processados={"sapatas": "a1", "vigas": "b2"})
    avisos = mm.avisos_de_conferencia(reg, ms)
    assert len(avisos) == 1 and "Sapatas" in avisos[0] and "Vigas" not in avisos[0]   # só os grupos do memorial
    reg.conferencias = {"sapatas": {"assinatura": "a1", "data": "28/11/2026"}}
    assert mm.avisos_de_conferencia(reg, ms) == []
    reg.conferencias = {"sapatas": {"assinatura": "velha", "data": "27/11/2026"}}
    assert "mudou" in mm.avisos_de_conferencia(reg, ms)[0]
    assert mm.avisos_de_conferencia(None, ms) == []                 # sem registro, nada a avisar


def test_pdf_do_relatorio_com_o_aviso(sapatas, tmp_path):
    from estructo.desenho import emitir
    from tests.test_saida_folha_p7f import _conteudo_pdf
    proj, ed, proc = sapatas
    ed.processamento = RegistroProcessamento(revisao=1, grupos_processados={"sapatas": "a1"})
    caminho = tmp_path / "grupo.pdf"
    avisos = emitir.memorial_do_relatorio(proj, ed, "sapatas", caminho, {"sapatas": proc})
    assert caminho.exists() and any("não conferido" in a for a in avisos)
    import re
    texto = re.sub(rb"\\([0-7]{3})", lambda x: bytes([int(x.group(1), 8)]), _conteudo_pdf(caminho)).decode(
        "cp1252", errors="replace")
    assert "Sapata S1" in texto and "Sapata S2" in texto
    vazio = tmp_path / "nada.pdf"
    avisos = emitir.memorial_do_relatorio(proj, ed, "blocos", vazio, {"sapatas": proc})
    assert not vazio.exists() and any("Nenhum" in a for a in avisos)


def test_links_de_memorial_nas_paginas():
    """O cabeçalho de cada grupo e a barra do pilar e da viga levam à ação «memorial» (a janela grava o PDF)."""
    from types import SimpleNamespace

    from estructo import relatorios_resultados as rr
    from estructo import resultados_grupos as rgp
    cab = rr._cabecalho_grupo(SimpleNamespace(registro=None), rgp.GrupoConferido("sapatas", ()))
    assert "acao:memorial/sapatas" in cab
    assert "acao:memorial/pilares/P1" in rr.barra_do_memorial("pilares", "P1")
