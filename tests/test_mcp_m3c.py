"""M.3c: a IA lê a mesma tabela das telas «Resultados de …» do último `processar`, com forças em tf.

Sem conta nova: as linhas vêm das funções `linha`/`linhas_resultados` de cada frente (as da tela). O oráculo é a
tabela da própria frente chamada sozinha, com a conversão kN → tf feita à mão pelo fator da gravidade padrão
(1 tf = 9,80665 kN, `estructo.unidades`, 3ª CGPM).
"""
from __future__ import annotations

import pytest
from test_andamento_global import _caso

from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from tests.test_mcp_m2a import _rodar

G = 9.80665


@pytest.fixture(scope="module")
def processado():
    proj, ed = _caso()
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_LEITURA, cliente="Claude")
    servidor = criar_servidor(sessao)
    (r, erro), = _rodar(servidor, ("processar", {}))
    assert not erro, r
    return proj, ed, servidor


def test_tabela_de_pilares_em_tf(processado):
    from estructo.pilares import processamento as pp
    proj, ed, servidor = processado
    sozinho = pp.processar(proj, ed)
    (t, erro), = _rodar(servidor, ("tabela_resultados", {"tipo": "pilares"}))
    assert not erro, t
    esperadas = pp.linhas(sozinho)
    assert len(t["linhas"]) == len(esperadas) > 0
    assert "Nd máx (tf)" in t["colunas"] and "Mxd máx (tf·m)" in t["colunas"]
    for lido, ln in zip(t["linhas"], esperadas, strict=True):
        assert (lido["Pilar"], lido["Lance (topo)"], lido["Armadura"], lido["Situação"]) == (ln[0], ln[1], ln[6], ln[11])
        if ln[3] is not None:
            assert lido["Nd máx (tf)"] == pytest.approx(ln[3] / G)
            assert lido["Myd máx (tf·m)"] == pytest.approx(ln[5] / G)


def test_tabela_de_vigas_igual_a_da_tela_em_tf(processado):
    from estructo.vigas import processamento as pv
    proj, ed, servidor = processado
    (t, erro), = _rodar(servidor, ("tabela_resultados", {"tipo": "vigas"}))
    assert not erro, t
    assert t["colunas"][0] == "Pavimento" and t["linhas"]
    com_md = [ln for ln in t["linhas"] if ln["Md"]]
    assert com_md and all(ln["Md"].endswith(" tf·m") for ln in com_md)
    assert all(ln["VSd"].endswith(" tf") for ln in com_md if ln["VSd"])
    # a tela em kN dá o mesmo Md dividido por g
    v = com_md[0]
    pav = next(p for p in ed.pavimentos if p.nome == v["Pavimento"])
    # D-379: a frente chamada sozinha com o pórtico do edifício (vigas pelos esforços do pórtico, como o TQS)
    from estructo.aplicacoes import pilares_do_modelo as pm
    grelha = pv.processar_pavimento(proj, ed, pav.id, portico=pm.portico_resolvido(proj, ed, "teste"))
    em_kn = next(ln for ln in pv.linhas_resultados(grelha) if (ln[0], ln[1]) == (v["Viga"], v["Seção"]))
    num = lambda texto: float(texto.split()[0].replace(".", "").replace(",", "."))  # noqa: E731
    assert num(v["Md"]) == pytest.approx(num(em_kn[2]) / G, abs=0.006)
    assert v["As adot. (cm²)"] == em_kn[4]


def test_sapatas_e_elemento_pelo_id(processado):
    proj, ed, servidor = processado
    sapata = ed.pavimentos[0].sapatas[0]
    pilar = ed.pilares[0]
    (s, e1), (p, e2), (nada, e3), (tipo, e4) = _rodar(
        servidor, ("resultado_elemento", {"id": sapata.id}), ("resultado_elemento", {"id": pilar.id}),
        ("resultado_elemento", {"id": "nao-existe"}), ("tabela_resultados", {"tipo": "escadas"}))
    assert not e1 and s["tipo"] == "sapatas" and len(s["linhas"]) == 1
    assert s["linhas"][0]["Sapata"] == sapata.nome and s["linhas"][0]["Nk máx (tf)"] > 0
    assert not e2 and p["tipo"] == "pilares" and {ln["Pilar"] for ln in p["linhas"]} == {pilar.nome}
    assert len(p["linhas"]) == len(pilar.lances)
    assert e3 and "sem resultado" in nada
    assert e4 and "tipo: use" in tipo


def test_sem_processar_recusa():
    proj, _ed = _caso()
    (r, erro), = _rodar(criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_LEITURA)), ("tabela_resultados",
                                                                                   {"tipo": "pilares"}))
    assert erro and "ainda não foi processado" in r
