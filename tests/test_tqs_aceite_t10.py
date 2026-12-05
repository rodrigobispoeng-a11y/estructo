"""T.10: números do aceite do G11T (`estructo.tqs.aceite`).

Dados sintéticos: o edifício de `test_tqs_sapatas` (pilares P1 e P12, sapatas S1 e S12 na Fundacao) com a S1 do
desenho do TQS (`DADOS_S1`: N1 9 ø10 C = 138, N2 9 ø10 C = 147) e a tabela da listagem `test_tqs_tabela_ferros.LST`.
Nenhum arquivo do TQS no repositório. Oráculos à mão, em cada teste.
"""
from __future__ import annotations

import pytest
from test_tqs_tabela_ferros import LST, _sapata_s1

from estructo.modelo import Obra, Projeto
from estructo.tqs import aceite as ac
from estructo.tqs import tabela_ferros as tf
from estructo.tqs.formas_dxf import ConferenciaForma, Diferenca, PlantaConferida

TABELA_S1 = [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] for t in tf.ler_tabela(LST)["S1"]]


def _com_detalhes(tabela, resumo=None):
    from estructo.aplicacoes import detalhar as dtl
    e = _sapata_s1(tabela)
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    if resumo is not None:
        s1.armadura_tqs["resumo"] = resumo
    proj = Projeto(obra=Obra("x"), edificios=[e])
    e.documentos, _ = dtl.gerar(proj, e, ("sapatas",), None, None, None, {}, {})
    return e


def test_cobertura_por_tipo():
    e = _sapata_s1(TABELA_S1)
    s12 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S12")
    s12.desenho_tqs = {"origem": "TQS", "arquivo": "S12.DXF"}           # a S12 entrou como desenho (T.8)
    p12 = next(p for p in e.pilares if p.nome == "P12")
    p12.armadura_tqs = {"origem": "TQS", "leitor": "dxf", "ferros": []}  # P12 promovido a ferros pelo DXF
    cob = ac.cobertura(e)
    # oráculo à mão: sapatas S1 (DWG) e S12 (reserva) → 1 de 2 na reserva = 50 %; pilares P1 (sem) e P12 (DXF)
    s, p = cob["sapata"], cob["pilar"]
    assert (s.total, s.dwg, s.dxf_ferros, s.reserva, s.sem) == (2, 1, 0, 1, [])
    assert s.fracao_reserva == pytest.approx(0.5)
    assert (p.total, p.dwg, p.dxf_ferros, p.reserva, p.sem) == (2, 0, 1, 0, ["P1"])
    assert p.fracao_reserva == 0.0
    assert cob["viga"].total == 0 and cob["laje"].total == 0     # sem vigas e sem lajes no edifício
    assert s.sem_detalhe == [] and p.sem_detalhe == []            # sem detalhes gravados: nada a cobrar


def test_lido_e_sem_detalhe():
    # a S1 com a armadura do TQS e os detalhes gerados; tirando o detalhe da S1, ela fica «lida e sem detalhe»
    e = _com_detalhes(TABELA_S1)
    assert ac.cobertura(e)["sapata"].sem_detalhe == []
    e.documentos = [d for d in e.documentos if d.nome.split(" ")[0] != "S1"]
    assert e.documentos                                   # o da S12 fica
    assert ac.cobertura(e)["sapata"].sem_detalhe == ["S1 (Fundacao)"]


def test_posicoes_iguais_a_tabela():
    e = _com_detalhes(TABELA_S1, {"peso": 16.0, "prancha": "003", "elementos": ["S1"],
                                  "bitolas": [["50A", 10.0, 26, 16.0]]})
    pos, sem = ac.posicoes(e)
    assert sem == []
    (s1,) = pos
    # oráculo: a tabela da S1 tem 2 linhas (N1 e N2), as duas iguais ao desenho
    assert (s1.nome, s1.posicoes, s1.divergentes) == ("S1", 2, 0)
    # peso do desenho: (9·1,38 + 9·1,47) m × 0,617 kg/m (ø10, NBR 7480 Tabela B.1) = 25,65 m × 0,617 = 15,83 kg
    assert s1.peso_desenho == pytest.approx(25.65 * 0.617, abs=0.05)
    assert s1.peso_confere is True                               # |16 − 15,83| ≤ 1 kgf


def test_posicoes_divergentes_contadas_por_marca():
    # N1 com 10 barras, N2 em ø12,5 e um N3 que o desenho não tem: três marcas divergentes de três linhas
    e = _com_detalhes([["50A", 1, 10.0, 10, 138, 1380], ["50A", 2, 12.5, 9, 150, 1350], ["50A", 3, 8.0, 4, 100, 400]])
    (s1,), _ = ac.posicoes(e)
    assert (s1.posicoes, s1.divergentes) == (3, 3)
    assert s1.peso_tqs is None and s1.peso_confere is None


def test_resumo_da_prancha_por_bitola():
    resumo = {"peso": 16.0, "prancha": "003", "elementos": ["S1"], "bitolas": [["50A", 10.0, 26, 16.0]]}
    e = _com_detalhes(TABELA_S1, resumo)
    linhas, incompletas = ac.pranchas(e)
    assert incompletas == []
    (b,) = linhas
    # tolerância D-797 do ø10: máx(1; 0,5 + 0,5 × 0,617) = 1 kgf
    assert (b.prancha, b.aco, b.bitola, b.peso_tqs, b.tolerancia) == ("003", "50A", 10.0, 16.0, pytest.approx(1.0))
    assert b.confere
    # a prancha com um elemento que não veio fica sem conferência
    e2 = _com_detalhes(TABELA_S1, {**resumo, "elementos": ["S1", "S9"]})
    assert ac.pranchas(e2) == ([], ["003: faltam S9"])


def test_formas_e_relatorio():
    conf = ConferenciaForma([Diferenca("viga", "V1", "face 3 mm fora"), Diferenca("viga", "V2", "ponta 5 mm"),
                             Diferenca("pilar", "P1", "seção")], {"pilar": 10, "viga": 12})
    fp = ac.formas([PlantaConferida("TERREO", "p1", "FOR0004.DXF", conf), PlantaConferida("ATICO", "p2", erro="sem FOR")])
    assert fp[0].diferencas == {"viga": 2, "pilar": 1} and fp[1].erro == "sem FOR"
    e = _com_detalhes(TABELA_S1)
    pos, sem = ac.posicoes(e)
    texto = ac.relatorio("Teste", fp, ac.cobertura(e), pos, sem, [], [], {"Tempo": "1 s"})
    assert "Total de diferenças de fôrma: **3**" in texto
    assert "| Sapatas | 2 | 1 | 0 | 0 | 1 | 0,0 % | 0 |" in texto
    assert "1 elemento(s) com tabela: **1** sem divergência; 2 posições, **0** divergente(s)" in texto
    assert "- Tempo: 1 s" in texto


def test_pilar_que_nao_se_desenha_vira_aviso_sem_derrubar_os_outros(monkeypatch):
    """Achado do aceite no Guilherme-Anna: um pilar com a armadura do TQS sem estribo num lance derrubava o Detalhar
    do edifício inteiro (ValueError do `pilar_detalhe`). Agora o pilar fica sem detalhe, com aviso, e os outros saem."""
    from test_tqs_blocos_ldf import _edificio

    from estructo.aplicacoes import pilar_detalhe as pdt
    from estructo.aplicacoes import pilares_do_modelo as pm
    original = pdt.documentos

    def falha_no_p12(nome, *a, **k):
        if nome == "PB":
            raise ValueError("sem posição estribo no lance Tipo")
        return original(nome, *a, **k)
    monkeypatch.setattr(pdt, "documentos", falha_no_p12)
    e, _ = _edificio()
    docs, avisos = pm.documentos(e)
    # oráculo: o edifício de `test_tqs_blocos_ldf` tem PA e PB; sem a falha saem os dois
    assert {d.nome.split(" ")[0] for d in docs} == {"PA"}
    assert "PB: detalhe não desenhado, a armadura não se desenha (sem posição estribo no lance Tipo)" in avisos


def test_viga_do_tqs_sai_mesmo_com_a_grelha_que_nao_resolve(monkeypatch):
    """T.10b: no Rangel, na Yara e no Ronaldo, a grelha de um pavimento que não resolve (mecanismo) deixava sem detalhe
    as vigas com a armadura do TQS. Caso: a V1 de `test_tqs_armadura_vigas` (N1 2 ø10 C = 544, N2 2 ø12,5, N3 34
    estribos ø5, N4 2 grampos ø8; oráculo à mão naquele teste). Com a grelha forçada a falhar, o detalhe sai com as
    mesmas posições do caminho normal e a viga fica com o erro de cálculo (sem conferência do Estructo)."""
    from test_fatia_viga_grelha import caso
    from test_tqs_armadura_vigas import DADOS

    from estructo.aplicacoes import vigas_do_modelo as vm
    from estructo.desenho import relacao_ferros as rfr
    from estructo.vigas import processamento as pr
    proj, ed, ter, v = caso(q=20.0)
    v.armadura_tqs = DADOS
    normal, _ = vm.documentos(proj, ed, servico=False)

    def falha(*_a, **_k):
        raise RuntimeError("pivô quase nulo na fatoração")
    monkeypatch.setattr(pr, "processar_pavimento", falha)
    sem, avisos = vm.documentos(proj, ed, servico=False)
    assert [d.nome for d in sem] == [d.nome for d in normal] == ["V1"]
    chave = lambda d: sorted((p.marca, p.quantidade, p.bitola_mm, p.comprimento_cm) for p in rfr.posicoes(d))  # noqa: E731
    assert chave(sem[0]) == chave(normal[0])
    assert {p.marca for p in rfr.posicoes(sem[0])} == {1, 2, 3, 4}
    assert any("grelha não resolvida" in a for a in avisos)
    assert any("sem a conferência do cálculo (T.10b)" in a for a in avisos)


def test_viga_do_tqs_sem_esforcos_tem_corte_no_meio_do_vao():
    """T.10b (Eng. Rodrigo, 05/12/2026: «por que as vigas ficaram sem os cortes?»): sem esforços não há seção de cálculo;
    o corte sai no meio de cada vão (a V1 tem um vão, s = 2,50 m), com as barras que passam ali e o estribo N3. Conta à
    mão pelos ferros do `DADOS`: N1 vai de −0,07 a 5,07 m (passa); N2, negativo, de 3,00 a 5,07 m (não passa)."""
    from test_fatia_viga_grelha import caso
    from test_tqs_armadura_vigas import DADOS

    from estructo.vigas import armacao as am
    from estructo.vigas import processamento as pr
    proj, ed, ter, v = caso(q=20.0)
    v.armadura_tqs = DADOS
    vp = pr.viga_do_tqs_sem_esforcos(proj, ed, ter, v, "grelha não resolvida")
    cortes = am.cortes(vp.armacao, vp.dimensionamento)
    vao = vp.entrada.vaos[0]
    assert [(c.secao, c.estribo) for c in cortes] == [("Vão 1", 3)]
    assert cortes[0].s == pytest.approx(0.5 * (vao.s0 + vao.s1))
    assert {b.marca for b in cortes[0].barras} == {1}
