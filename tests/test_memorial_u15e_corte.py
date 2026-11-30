"""U.15e (29/11/2026): corte esquemático do edifício como figura na descrição do edifício do memorial, no traçado do
corte dos Dados do edifício (três vãos, quatro pilares de 0,50 m, laje de 0,40 m, os tipos de topo reduzidos ao vão
central, a fundação sob a base pelo tipo do edifício). Esquema dos dados: as cotas são as do modelo.

Oráculos à mão, sem o código:
- Caso A (o de `test_memorial_m2_descritivo`): Fundação 0, Térreo 3, Tipo 6 (pé-direito 3, 4 repetições: 6, 9, 12,
  15), Barrilete 18, com sapatas.
  - 7 ocorrências; a mais baixa é a Fundação, então a base fica na cota 0 (linha de 0 a 18 m).
  - 6 lajes (Térreo a Barrilete), cada uma de z − 0,40 a z; a do Barrilete reduzida ao vão central, de 4,50 a 13,50.
  - pilares: 5 faixas com 4 pilares e a do Barrilete com 2, duas linhas por pilar: (5·4 + 2)·2 = 44, mais a base = 45
    linhas. Entre o Tipo 4 (15) e o Barrilete (18), o pilar de 4,50 vai de 15 a 18 − 0,40 = 17,60.
  - 4 sapatas centradas nos eixos 0,25, 4,75, 13,25 e 17,75, com o fundo em −0,60.
  - textos: faixa de 3 m; escala ≈ 90 mm/(18,5 + (9·1,55 + 2 + 6·1,55 + 2)/e) → e ≈ 3,3 mm/m e a faixa tem ≈ 9,9 mm
    ≥ 4,5 mm: todos os 7 nomes e níveis («0,00», «+3,00» … «+18,00») e os 6 pés-direitos «h = 3,00 m».
- Caso B: Térreo 0 e Tipo 3 com 60 repetições (3 a 180): 61 ocorrências; base = 0 − 0,40 − 1,00 = −1,40, sem fundação
  desenhada; altura do desenho 180 − (−1,40 − 2,10) = 183,5 m; lado maior 180 mm → 0,98 mm/m e a faixa de 3 m tem
  2,9 mm < 4,5 mm: só a primeira e a última repetição de cada pavimento (Térreo, «Tipo 1» e «Tipo 60»; o «Tipo 30»
  não) e sem o pé-direito no vão central; o «Tipo 1» fica a 2,9 mm do Térreo (< 3,0 mm) e sai: Térreo e «Tipo 60».
- Caso A com sapatas: a sapata do pilar da esquerda vai a 0,25 − 1,60 = −1,35 m, então os nomes ficam em −1,85 m (meio
  metro fora dela) e os níveis em 17,75 + 1,60 + 0,50 = 19,85 m.
"""
from __future__ import annotations

import pytest

from estructo import memoria as me
from estructo.aplicacoes import memorial_descritivo as md
from estructo.modelo import Edificio, Pavimento, Projeto


def _caso_a():
    ed = Edificio("Ed. Teste", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Térreo"),
        Pavimento("Tipo", 6.0, 3.0, "Tipo", 4), Pavimento("Barrilete", 18.0, 3.0, "Barrilete")])
    ed.fundacao = "Sapatas"
    return ed


def _caso_b():
    return Edificio("Ed. Alto", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 0.0, "Térreo"), Pavimento("Tipo", 3.0, 3.0, "Tipo", 60)])


@pytest.fixture(scope="module")
def corte_a():
    return md.corte_esquematico(_caso_a())


def test_lajes_pilares_e_fundacao(corte_a):
    f = corte_a
    lajes = [p for p in f.poligonos if len(p) == 4 and abs(max(y for _x, y in p) - min(y for _x, y in p) - 0.4) < 1e-9
             and max(y for _x, y in p) > 0]
    assert sorted(max(y for _x, y in p) for p in lajes) == [3.0, 6.0, 9.0, 12.0, 15.0, 18.0]
    barrilete = next(p for p in lajes if max(y for _x, y in p) == 18.0)
    assert sorted({x for x, _y in barrilete}) == [4.5, 13.5]
    assert len(f.linhas) == 45
    assert (0.0, 0.0, 18.0, 0.0) in f.linhas
    assert (4.5, 15.0, 4.5, pytest.approx(17.6)) in f.linhas
    sapatas = [p for p in f.poligonos if len(p) == 6]
    assert [round((min(x for x, _ in p) + max(x for x, _ in p)) / 2, 4) for p in sapatas] == [0.25, 4.75, 13.25, 17.75]
    assert all(min(y for _x, y in p) == pytest.approx(-0.6) for p in sapatas)


def test_nomes_niveis_e_pe_direito(corte_a):
    textos = [t[2] for t in corte_a.textos]
    assert [t for t in textos if t.startswith("Tipo")] == ["Tipo 1", "Tipo 2", "Tipo 3", "Tipo 4"]
    assert {"Fundação", "Térreo", "Barrilete"} <= set(textos)
    assert [t for t in textos if t[0] in "+0"] == ["0,00", "+3,00", "+6,00", "+9,00", "+12,00", "+15,00", "+18,00"]
    assert textos.count("h = 3,00 m") == 6
    assert corte_a.legenda.startswith("Corte esquemático: 7 pavimentos")
    assert {round(t[0], 6) for t in corte_a.textos if t[3] == "esquerda"} == {-1.85}
    assert {round(t[0], 6) for t in corte_a.textos if t[2].startswith(("+", "0"))} == {19.85}


def test_edificio_alto_so_primeira_e_ultima_repeticao():
    f = md.corte_esquematico(_caso_b())
    nomes = [t[2] for t in f.textos if t[3] == "esquerda"]
    assert nomes == ["Térreo", "Tipo 60"]
    assert not [t for t in f.textos if t[2].startswith("h =")]
    assert f.largura_mm == 180.0
    assert not [p for p in f.poligonos if len(p) == 6]           # «Não definido»: sem fundação desenhada


def test_na_descricao_do_edificio_e_no_pdf(tmp_path):
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from tests.test_saida_folha_p7f import _conteudo_pdf
    for ed in (_caso_a(), _caso_b()):
        proj = Projeto(edificios=[ed])
        sec = md.descricao_do_edificio(proj, ed)
        assert any(isinstance(b, me.Figura) and b.legenda.startswith("Corte esquemático") for b in sec.blocos)
        caminho = tmp_path / f"{ed.nome}.pdf"
        mp.gerar_pdf(proj, ed, em.Folha("M", em.CONTEUDO_MEMORIAL, "A4"), [], caminho, mp.INTERMEDIARIO)
        assert "Corte esquemático" in _conteudo_pdf(caminho).decode("cp1252", errors="replace")
