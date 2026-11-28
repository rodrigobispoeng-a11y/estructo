"""PS.5i: planta de fôrmas da piscina, cotada e com níveis (pedido do Eng. Rodrigo, 28/11/2026 17h18 Cuiabá), conferida
à mão na prainha de `test_piscina_prainha` (LF1 de x = −2,20 a 0,10, topo 0; LF2 de 0,10 a 2,20, topo 0,60; perímetro
PA1 com eixos em x = ±2,10 e y = ±1,10, t = 20 cm; degrau PA2 em x = 0; topo das paredes 1,20).

Contas à mão:
- faces das paredes em x: −2,20 | −2,00 (PA1.4) · −0,10 | 0,10 (PA2) · 2,00 | 2,20 (PA1.2): cadeia 20 / 190 / 20 / 190 / 20
  e total 440 (cm);
- faces em y: −1,20 | −1,00 (PA1.1) · 1,00 | 1,20 (PA1.3): cadeia 20 / 200 / 20 e total 240;
- a parede externa é contínua (pedido das 17h45): um título por parede lançada (PA1.1, não PA1.1a e PA1.1b), com a
  maior altura; a parede que divide a prainha (PA2) pontilhada entre as faces internas (17h46), de y = −1,00 a 1,00, nas
  faces x = ±0,10; a face em x = 0,10 é a borda das lajes (LF1 e LF2) e sai cheia (17h50: «essa linha é contínua»),
  só a de x = −0,10 sai pontilhada; as outras bordas dos fundos correm sob as paredes externas e somem;
- títulos «nome espessura/altura», altura do topo da parede à face inferior da laje em que ela nasce: sobre a LF1
  1,20 − (0 − 0,25) = 1,45 → 20/145; sobre a LF2 1,20 − (0,60 − 0,25) = 0,85 → 20/85; PA2 (nasce na LF1, topo 0,60)
  0,60 + 0,25 = 0,85 → 20/85;
- níveis: FUNDO ±0,00 (LF1) e +0,60 (LF2); N.A. de cada bacia; TOPO DAS PAREDES +1,20 (o topo do degrau, 0,60, é o
  fundo da LF2 e não entra);
- cortes: os A-A e B-B automáticos, cada letra nas duas pontas.
"""
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_prainha import _prainha

from estructo.aplicacoes import piscina_forma_desenho as pfo
from estructo.aplicacoes import piscina_fundo_desenho as pf
from estructo.piscinas import processamento as pp


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]


def test_nivel_formatado():
    assert [pfo.nivel(z) for z in (1.2, -0.25, 0.0, 0.004, 0.6)] == ["+1,20", "−0,25", "±0,00", "±0,00", "+0,60"]


def test_planta_de_formas_da_prainha_a_mao():
    calc = pp.calcular(None, *_prainha())
    doc = pfo.documento(calc)
    t = _textos(doc)
    assert doc.tipo == "forma_piscina" and doc.escala == 25 and doc.pasta == "contencoes"
    # a parede externa é contínua (17h45): PA1.1a e PA1.1b levam um título só, com a altura do trecho mais fundo
    assert [x for x in t if x.startswith("PA")] == ["PA1.1 20/145", "PA1.2 20/85", "PA1.3 20/145", "PA1.4 20/145",
                                                   "PA2 20/85"]
    i = t.index("PA2 20/85") + 1
    assert t[i:i + 6] == ["20", "190", "20", "190", "20", "440"]
    assert t[i + 6:i + 10] == ["20", "200", "20", "240"]
    zw = pfo.nivel(calc.entrada.nivel_agua)
    assert ["FUNDO ±0,00", f"N.A. {zw}", "FUNDO +0,60", f"N.A. {zw}"] == [x for x in t if x.startswith(("FUNDO", "N.A."))]
    assert "TOPO DAS PAREDES +1,20" in t
    assert t.count("A") == 2 and t.count("B") == 2
    assert "PISCINA PIS1 - FÔRMA" in t and "(ESCALA 1:25)" in t


def test_cortes_escolhidos_marcados_na_forma():
    e, pav, pis = _prainha()
    pis.cortes = [{"nome": "C", "p0": [-2.5, 0.5], "p1": [2.5, 0.5]}]
    t = _textos(pfo.documento(pp.calcular(None, e, pav, pis)))
    assert t.count("C") == 2 and "A" not in t and "B" not in t


def test_textos_nao_se_tocam():
    doc = pfo.documento(pp.calcular(None, *_prainha()))
    assert pf._colisoes(doc.objetos, doc.escala, 0.0) == 0


def test_parede_externa_continua_e_degrau_pontilhado():
    doc = pfo.documento(pp.calcular(None, *_prainha()))
    # a borda das lajes em x = 0,10 (LF1 e LF2, sobre a face da PA2) é linha cheia (17h50), de y = −1,00 a 1,00
    cheias = [o.primitiva.pontos for o in doc.objetos if o.nivel == pfo.N_FORMA]
    assert cheias and all({round(p[0], 6) for p in ln} == {0.1} for ln in cheias)
    assert min(p[1] for ln in cheias for p in ln) == pytest.approx(-1.0, abs=0.003)
    assert max(p[1] for ln in cheias for p in ln) == pytest.approx(1.0, abs=0.003)
    tracos = [o.primitiva.pontos for o in doc.objetos if o.nivel == pfo.N_DEGRAU]
    assert len(tracos) > 20                                    # em traços, não uma linha só
    xs = sorted({round(p[0], 6) for tr in tracos for p in tr})
    ys = [p[1] for tr in tracos for p in tr]
    assert xs == [-0.1] and min(ys) >= -1.0 - 1e-6 and max(ys) <= 1.0 + 1e-6
    secao = [o for o in doc.objetos if o.nivel == pfo.N_SECAO]
    assert len(secao) == 2                                     # o anel das paredes externas: contorno e furo
