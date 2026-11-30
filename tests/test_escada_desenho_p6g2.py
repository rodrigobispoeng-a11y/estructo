"""P.6g2: documento de armação da escada lisa (`aplicacoes.escada_desenho`) no padrão do escritório.

Oráculo: o arranjo da E1 conferido à mão em `test_escada_lisa_p6g1` (N1 8 ø 8 C/15 C=508, N2 2 × 8 ø 8 C/15 C=139,
N3 39 ø 6.3 C=115) e a regra das chamadas do formato do escritório (Q.9b): "qtd N<marca> ø <bitola> C/<s> C=<cm>",
com a faixa; sem faixa, sem o espaçamento.
"""
import pytest

from estructo.aplicacoes import escada_desenho as ed
from estructo.aplicacoes import escada_lisa as el
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, texto_chamada


def _e1():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    esc = next(s for p in e.pavimentos for s in p.escadas)
    # oráculo à mão com h = 12 cm; a E1 do modelo tem 17 cm desde a P.12c-escada5 (29/11/2026)
    esc.espessura = 0.12
    return esc


@pytest.fixture(scope="module")
def doc():
    e = _e1()
    return ed.documento(e, el.armar(e, 0.025))


def test_tipo_e_titulos(doc):
    assert doc.tipo == "armadura_escada" and doc.nome == "E1" and doc.escala == 25
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    for t in ("E1", "(ESCALA 1:25)", "PLANTA", "Corte A-A", "SOBE"):
        assert t in textos


def test_chamadas_dos_ferros(doc):
    chamadas = [texto_chamada(o.ferro, formato=FORMATO_ESCRITORIO) for o in doc.objetos if o.ferro is not None]
    assert chamadas == ["8 N1 ø 8 C/15 C=508", "8 N2 ø 8 C/15 C=139", "8 N2 ø 8 C/15 C=139", "39 N3 ø 6.3 C=115"]


def test_tabela_soma_as_duas_negativas(doc):
    linhas = {p.marca: p for p in rf.posicoes(doc, "E1")}
    assert (linhas[1].quantidade, linhas[2].quantidade, linhas[3].quantidade) == (8, 16, 39)
    assert [a.codigo for a in rf.conferir(doc) if a.codigo in ("MARCA-DIVERGENTE", "ESPACAMENTO-DIVERGENTE")] == []


def test_faixas_na_largura(doc):
    """As faixas ficam na largura do lance menos os cobrimentos (1,20 − 2 × 0,025 = 1,15 m), em x fixo."""
    for o in doc.objetos:
        if o.ferro is not None and o.ferro.faixa is not None:
            (x0, y0), (x1, y1) = o.ferro.faixa[:2]
            assert x0 == pytest.approx(x1) and abs(y1 - y0) == pytest.approx(1.15)


def test_corte_tem_as_n3(doc):
    """Pontos das N3 no corte: 25 sobre a N1 e 7 sob cada N2 (oráculo da P.6g1), dois círculos por barra."""
    circulos = [o for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"
                and o.nivel == ed.N_CIRCULO]
    assert len(circulos) == 39


def test_prancha_de_escadas_e_de_armacao():
    """A prancha de escada do escritório leva tabela e resumo de aço: é de armação (sem a linha de escala no
    carimbo, tabela no canto, só marcada pelos detalhes)."""
    from estructo.desenho.folha import e_armadura
    assert e_armadura("Escadas e reservatórios") and e_armadura("Armação de vigas") and not e_armadura("Formas")


def test_dobras_inclinadas_como_a_referencia(doc):
    """D-352, item 7 (fidelidade à prancha de escada do escritório): as dobras da N1 e das N2 são paralelas ao lance,
    tg α = espelho / piso = 18/28; a N3 continua reta na horizontal."""
    tg = 0.18 / 0.28
    for o in doc.objetos:
        if o.ferro is None:
            continue
        (xa, ya), (xb, yb) = o.ferro.pontos[1:3] if len(o.ferro.pontos) == 4 else o.ferro.pontos
        if o.ferro.marca in (1, 2):
            assert (yb - ya) / (xb - xa) == pytest.approx(tg, rel=1e-9)
        else:
            assert yb == pytest.approx(ya)


def test_faixa_da_distribuicao_no_corte(doc):
    """Rotina de escadas do Eng. Rodrigo (lisa.lsp, 23/11/2026): a faixa da N3 paralela abaixo do fundo do lance, a 4,2 t
    (t = 2 mm × 25 = 0,05 m → 0,21 m), com o rótulo «N3 ø 6.3 C/20» e as setas abertas nas duas pontas; a dobra da N3
    embaixo de tudo, centrada no corte."""
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    rot = [a for a in textos if a.texto.startswith("N3 ø 6.3 C/")]
    assert len(rot) == 1 and rot[0].angulo != 0.0                    # paralelo ao lance
    linhas = [o.primitiva for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"
              and o.nivel == ed.N_COTA]
    import math
    from estructo.desenho.ferro_desenho import SETA_FAIXA_MM
    setas = [q for q in linhas if math.dist(*q.pontos) == pytest.approx(SETA_FAIXA_MM * 0.025, rel=1e-6)]
    assert len(setas) == 4
    # a faixa: a linha mais longa do nível, paralela ao rótulo
    faixa = max(linhas, key=lambda q: math.dist(*q.pontos))
    (xa, ya), (xb, yb) = faixa.pontos
    assert math.atan2(yb - ya, xb - xa) == pytest.approx(rot[0].angulo, abs=1e-9)
