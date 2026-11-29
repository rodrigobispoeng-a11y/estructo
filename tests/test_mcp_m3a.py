"""M.3a (D-870): a IA processa o edifício pelo servidor MCP sem tela e lê o resumo dos resultados.

Não há conta nova: `processar` só chama o processamento global (`estructo.execucao_global`). O oráculo é o próprio
processamento de cada frente chamado sozinho (pilares e sapatas, validados com os oráculos à mão nos testes das
fatias de pilares e de sapatas), conferido elemento a elemento contra o resumo que a IA recebe.
"""
from __future__ import annotations

import pytest
from test_andamento_global import _caso

from estructo import processamento as prc
from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from tests.test_mcp_m2a import _esquemas, _rodar


def _sessao(proj, nivel=ss.NIVEL_LEITURA):
    return ss.Sessao(proj, nivel=nivel, cliente="Claude")


def test_processar_no_nivel_leitura_bate_com_os_processamentos_das_frentes():
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.pilares import processamento as pp
    proj, ed = _caso()
    sozinho_pil, sozinho_sap = pp.processar(proj, ed), ps.processar(proj, ed)
    antes = (proj.revisao, prc.assinaturas(ed, proj.criterios))
    sessao = _sessao(proj)
    (r, erro), = _rodar(criar_servidor(sessao), ("processar", {}))
    assert not erro, r
    assert r["ok"] and r["erros"] == {} and r["edificio_id"] == ed.id
    assert r["passos"] == ["portico", "vigas", "pilares", "sapatas"]          # o edifício não tem blocos
    pilares = {p["id"]: p for p in r["pilares"]}
    assert set(pilares) == set(sozinho_pil.pilares)
    for pid, p in sozinho_pil.pilares.items():
        assert (pilares[pid]["nome"], pilares[pid]["ok"], pilares[pid]["lances"]) == (p.nome, p.ok, len(p.lances))
    sapatas = {s["id"]: s for s in r["sapatas"]}
    assert {k: v["ok"] for k, v in sapatas.items()} == {k: s.ok for k, s in sozinho_sap.sapatas.items()}
    assert r["contagem"]["pilares"] == {"total": len(sozinho_pil.pilares),
                                        "atendem": sum(p.ok for p in sozinho_pil.pilares.values())}
    assert r["contagem"]["vigas"]["total"] == sum(len(p.vigas) for p in ed.pavimentos)
    # não mexe no modelo e fica no registro da IA
    assert (proj.revisao, prc.assinaturas(ed, proj.criterios)) == antes
    linha = proj.registro_ia[-1]
    assert (linha["ferramenta"], linha["resultado"], linha["nivel"]) == ("processar", ss.EXECUTADA, ss.NIVEL_LEITURA)


def test_resultados_guardados_e_desatualizados_depois_de_mudar_o_modelo():
    proj, ed = _caso()
    sessao = _sessao(proj, ss.NIVEL_EXECUCAO)
    servidor = criar_servidor(sessao)
    (sem, erro), = _rodar(servidor, ("resultados_processamento", {}))
    assert erro and "ainda não foi processado" in sem
    (_r, erro1), (lido, erro2) = _rodar(servidor, ("processar", {"grupos": ["portico", "pilares"]}),
                                        ("resultados_processamento", {}))
    assert not erro1 and not erro2
    assert lido["grupos"] == ["grelhas", "portico", "pilares"] and lido["desatualizado"] is False   # sempre entram
    assert lido["plantas_alteradas"] == [] and lido["passos"] == ["portico", "vigas", "pilares"]
    terreo = next(p for p in ed.pavimentos if p.nome == "Térreo")
    (feito, erro3), (depois, erro4) = _rodar(servidor, ("criar_viga", {"pavimento_id": terreo.id,
                                                                       "pontos": [[40.0, 40.0], [44.0, 40.0]]}),
                                             ("resultados_processamento", {}))
    assert not erro3 and feito["resultado"] == ss.EXECUTADA and not erro4
    assert depois["desatualizado"] is True and depois["plantas_alteradas"] == ["Térreo"]


def test_grupos_invalidos_recusados_e_registrados():
    proj, _ed = _caso()
    (r, erro), = _rodar(criar_servidor(_sessao(proj)), ("processar", {"grupos": ["pilares", "escadas"]}))
    assert erro and "grupos desconhecidos: escadas" in r
    assert proj.registro_ia[-1]["resultado"] == ss.RECUSADA_VALIDACAO


def test_anotacoes_e_catalogo():
    from estructo.aplicacao.catalogo import CATALOGO, PROCESSAMENTO
    assert CATALOGO["processar"].nivel == PROCESSAMENTO and not CATALOGO["processar"].desfaz
    proj, _ed = _caso()
    t = _esquemas(criar_servidor(_sessao(proj)))["processar"]
    assert t.annotations.read_only_hint is True and t.annotations.idempotent_hint is False
    assert t.annotations.destructive_hint is False


def test_com_tela_o_processamento_nao_roda_na_linha_da_interface():
    pytest.importorskip("PySide6")
    from estructo.modelo.comandos import ComandoRecusado
    from estructo_ui.mcp_sessao import _processar_com_tela
    rodou = []
    with pytest.raises(ComandoRecusado, match="M.3b"):
        _processar_com_tela(lambda: rodou.append(1))
    assert rodou == []
