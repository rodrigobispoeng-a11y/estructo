"""P.7d: relação e resumo do aço da prancha (D-265, sem renumerar).

Oráculo à mão. Folha com S1 e S2 (comprimentos declarados, cm):
- S1: N1 8 ø10 C=250 → 2000 cm; N2 10 ø8 C=180 → 1800 cm.
- S2: N1 6 ø10 C=300 → 1800 cm.
Resumo (50A), massa linear da NBR 7480: ρ π ø²/4 com ρ = 7850 kg/m³:
- ø10: 0,61654 kg/m; (20 + 18) m × 0,61654 × 1,075 = 25,186 kgf;
- ø8: 0,39458 kg/m; 18 m × 0,39458 × 1,075 = 7,635 kgf (acréscimo de 7,5 %, D-06).
Desenho no A1: a coluna de notas começa em x = 651; a tabela de ferros mede 134 mm; o canto fica em
651 − 5 − 134 = 512, e o título do primeiro elemento a 584 − 5 − 3 = 576.
"""
from __future__ import annotations

import math

import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import relacao_prancha as rp
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_folha_p7a import _projeto


def _ferro(marca, bitola, qtd, c):
    return dd.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.0), (c / 100.0, 0.0)], bitola=bitola, marca=marca,
                                        quantidade=qtd, comprimento_cm=c))


def _doc(nome, ferros):
    linha = dd.ObjetoDesenho(primitiva=dt.Primitiva("Linha", [(0.0, 0.0), (2.0, 1.0)]))
    return dd.DocumentoDesenho(tipo="armadura_fundacao", nome=nome, escala=50, objetos=[linha, *ferros])


def _montar():
    projeto, ed, folha, hist = _projeto()
    s1 = _doc("Sapata S1", [_ferro(1, 10.0, 8, 250), _ferro(2, 8.0, 10, 180)])
    s2 = _doc("Sapata S2", [_ferro(1, 10.0, 6, 300)])
    for d in (s1, s2):
        hist.executar(fl.documento_no_projeto(ed, d))
    hist.executar(fl.inserir_vista(ed, folha.id, s2.id))           # S2 entra primeiro na folha
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    # S1 duas vezes: conta uma. Desde 26/11/2026 o comando recusa o desenho repetido; a vista dupla fica só como num
    # arquivo antigo, posta direto na lista
    import dataclasses
    from estructo.modelo.emissao import _novo_id
    v = next(x for x in ed.vistas_folha if x.documento_id == s1.id)
    ed.vistas_folha.append(dataclasses.replace(v, id=_novo_id(), escala=25))
    return ed, folha


def test_relacao_por_elemento_sem_renumerar():
    ed, folha = _montar()
    blocos = rp.relacao(ed, folha.id)
    assert [b.titulo for b in blocos] == ["SAPATA S2", "SAPATA S1"]
    assert [(l.pos, l.bitola, l.quantidade, l.comprimento_unit_cm, l.comprimento_total_cm) for l in blocos[1].linhas] \
        == [(1, "10", 8, 250, 2000), (2, "8", 10, 180, 1800)]
    assert [(l.pos, l.quantidade, l.comprimento_total_cm) for l in blocos[0].linhas] == [(1, 6, 1800)]


def test_resumo_da_prancha_com_acrescimo():
    ed, folha = _montar()
    r = rp.resumo(ed, folha.id)
    m10, m8 = 7850 * math.pi * 0.010 ** 2 / 4, 7850 * math.pi * 0.008 ** 2 / 4
    assert m10 == pytest.approx(0.61654, abs=1e-5) and m8 == pytest.approx(0.39458, abs=1e-5)
    linhas = {l.bitola: (l.comprimento_m, l.peso_kgf) for l in r.linhas}
    assert linhas["10"] == pytest.approx((38.0, 38.0 * m10 * 1.075)) and linhas["10"][1] == pytest.approx(25.186, abs=1e-3)
    assert linhas["8"] == pytest.approx((18.0, 18.0 * m8 * 1.075)) and linhas["8"][1] == pytest.approx(7.635, abs=1e-3)
    r2 = rp.resumo(ed, folha.id, CriteriosPranchas(acrescimo_peso=10.0))
    assert {l.bitola: l.peso_kgf for l in r2.linhas}["8"] == pytest.approx(18.0 * m8 * 1.10)


def test_criterios_tiram_a_relacao():
    ed, folha = _montar()
    assert rp.relacao(ed, folha.id, CriteriosPranchas(so_resumo=True)) == []
    assert rp.relacao(ed, folha.id, CriteriosPranchas(relacao_por_prancha=False)) == []
    assert rp.resumo(ed, folha.id, CriteriosPranchas(so_resumo=True)) is not None


def test_desenho_no_canto_da_prancha_de_armadura_e_a_esquerda_das_notas_nas_outras():
    ed, folha = _montar()
    d = rp.desenho(ed, folha)
    textos = [t.texto for t in d.textos]
    # modelo do escritório (tabela_aco): uma tabela de 110 mm com o título de cada elemento. Prancha de armadura
    # (pedido de 14/11/2026 04h13 UTC): canto de cima à direita, borda direita a 5 mm da moldura (831 − 5 = 826),
    # esquerda em 826 − 110 = 716; topo 5 mm abaixo da moldura (584 − 5 = 579)
    assert "SAPATA S2" in textos and "RESUMO DE AÇO" in textos and "2000" in textos
    c = rp.caixa(d)
    assert c[0] == pytest.approx(716.0) and c[2] == pytest.approx(826.0) and c[3] == pytest.approx(579.0)
    # pedido de 15/11/2026 01h34 Cuiabá: na armação as notas ficam só 60 mm acima do carimbo (topo 190, D-346); a
    # tabela, no alto, fica fora delas (antes ocupava a coluna das notas até o topo e por isso não «cabia»)
    papel = fl.papel_da_folha(folha)
    assert fl.cabe_relacao(c, papel) and c[1] > papel.reservas["notas"][3]
    # outra folha (fôrmas): à esquerda da coluna de notas, 651 − 5 = 646 e 646 − 110 = 536
    folha.conteudo = "Formas"
    c = rp.caixa(rp.desenho(ed, folha))
    assert c[0] == pytest.approx(536.0) and c[2] == pytest.approx(646.0) and c[3] == pytest.approx(579.0)


def test_folha_sem_ferro():
    projeto, ed, folha, hist = _projeto()
    assert rp.relacao(ed, folha.id) == [] and rp.resumo(ed, folha.id) is None and rp.desenho(ed, folha) is None


def test_tabela_dupla_sem_cobrir_as_notas(monkeypatch):
    """Tabela dupla (Eng. Rodrigo, 05/12/2026: «apague o campo de observações nesse caso, ou gere uma tabela dupla»,
    com o exemplo P1…P20). Oráculo à mão, A1 da prancha de armadura: topo 579, OBSERVAÇÕES até 271 → piso 271 + 5 = 276;
    30 elementos de 3 posições (4,38 + 3 × 3,5 = 14,88 mm cada; cabeçalho 13,12); resumo de 2 bitolas de um aço:
    4,38 + 8,75 + 2 × 3,5 + 4,38 = 24,51, com a separação 34,51 → coluna de até 579 − 276 − 34,51 = 268,49 mm →
    (268,49 − 13,12) / 14,88 = 17,2 → 17 elementos na 1ª coluna e 13 na 2ª; duas colunas de 110 encostadas: esquerda em
    826 − 220 = 606; o resumo centrado (606 + 55 = 661 a 771) com o topo em 579 − (13,12 + 17 × 14,88 + 10) = 302,92 e
    o fundo em 278,41, acima das observações."""
    ed, folha = _montar()
    um = rp.relacao(ed, folha.id)[1]                       # SAPATA S1: 2 posições; mais uma linha igual → 3
    linhas = list(um.linhas) + [um.linhas[0]]
    import dataclasses
    blocos = [dataclasses.replace(um, titulo=f"SAPATA S{k}", linhas=linhas) for k in range(1, 31)]
    monkeypatch.setattr(rp, "relacao", lambda *a, **k: blocos)
    d = rp.desenho(ed, folha)
    c = rp.caixa(d)
    papel = fl.papel_da_folha(folha)
    assert papel.reservas["notas"][3] == pytest.approx(271.0)
    assert c[0] == pytest.approx(606.0) and c[2] == pytest.approx(826.0) and c[3] == pytest.approx(579.0)
    assert c[1] > papel.reservas["notas"][3]
    textos = {t.texto: t for t in d.textos}
    assert [t.texto for t in d.textos].count("COMPRIMENTO") == 2
    assert textos["SAPATA S17"].pontos[0][0] < 716.0 < textos["SAPATA S18"].pontos[0][0]
    resumo = [l for l in d.linhas if any(abs(q[1] - 302.92) < 0.02 for q in l.pontos)]
    xs = [q[0] for l in resumo for q in l.pontos]
    assert min(xs) == pytest.approx(661.0) and max(xs) == pytest.approx(771.0)
    assert c[1] == pytest.approx(278.41, abs=0.02)
