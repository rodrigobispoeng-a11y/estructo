"""P.6h3: detalhe padrão da cortina de estacas (corte típico, estacas pelo FundaCalc, viga de coroamento pelo detalhador
de vigas, pedido do Eng. Rodrigo de 27/11/2026).

Conferência à mão, caso do P.6h2 (`test_cortina_p6h2._caso`: planta na cota 0,00, H = 6,00, viga 80×75, estacas ø60
justapostas C/60 numa linha de 6 m, critérios padrão do app com γ 1,4 na ficha):
- níveis: topo +0,00; fundo da escavação 0,00 − 6,00 = −6,00; arrasamento 0,00 − 0,75 = −0,75; pé = −(6,00 + ficha);
- viga de coroamento de b/2 antes da 1ª estaca a b/2 depois da última: 6,00 + 0,80 = 6,80 m; barras de cobrimento a
  cobrimento (c = 5 cm): 6,80 − 0,10 = 6,70 m → C = 670;
- 11 estacas (6,00 / 0,60 + 1) são os 11 apoios da elevação, com a largura ø60 cada;
- estribo de 4 ramos (D-406 das vigas): 2 estribos iguais por posição → quantidade = 2 × posições do motor.
"""
import pytest

from estructo.aplicacoes import cortina_desenho as cd
from estructo.fundacoes.cortinas import dimensionamento as dc
from test_cortina_p6h2 import _caso, _gama_na_ficha


def _docs(**k):
    proj, ed, c = _caso(**k)
    _gama_na_ficha(proj, ed)
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    return r, cd.documentos_da_cortina(c, r, 0.0)


def _textos(doc):
    return [t for o in doc.objetos if o.anotacao is not None for t in [getattr(o.anotacao, "texto", None)] if t]


def test_tres_documentos_por_trecho():
    r, docs = _docs()
    assert [d.nome for d in docs] == ["CE1 CORTE", "CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"]
    assert [d.aplicacao["cortina"]["parte"] for d in docs] == ["corte", "estaca", "viga"]
    assert docs[0].aplicacao["tipo"] == "cortina"
    assert docs[1].aplicacao["tipo"] == "estaca"
    assert docs[2].aplicacao["tipo"] == "viga" and docs[2].tipo == "armadura_viga"


def test_corte_com_os_niveis_absolutos():
    r, docs = _docs()
    t = r.trechos[0]
    tx = _textos(docs[0])
    assert "+0,00" in tx and "-6,00" in tx
    assert f"{-(6.0 + t.ficha):.2f}".replace(".", ",") in tx
    assert "600" in tx                                     # H em cm


def test_estaca_arrasada_no_fundo_da_viga():
    r, docs = _docs()
    tx = _textos(docs[1])
    assert "DA VIGA" in tx and "-0,75m" in tx
    assert "ARRANQUE 40Ø = 65 cm NA VIGA" in tx            # 40 × 1,6 = 64 → 65 (múltiplo de 5)


def test_viga_de_coroamento_pelo_detalhador_de_vigas():
    r, docs = _docs()
    app = docs[2].aplicacao
    assert len(app["apoios_elevacao"]) == 11
    assert all(a["s1"] - a["s0"] == pytest.approx(0.60) for a in app["apoios_elevacao"])
    assert app["comprimento_elevacao"] == pytest.approx(6.80)
    pos = {p["marca"]: p for p in app["posicoes"]}
    assert all(p["elemento"] == "CE1-VC" for p in pos.values())
    assert (pos[1]["face"], pos[1]["quantidade"], pos[1]["bitola_mm"], pos[1]["comprimento_cm"]) == ("sup", 5, 16.0, 670)
    assert (pos[2]["face"], pos[2]["quantidade"], pos[2]["comprimento_cm"]) == ("inf", 5, 670)
    est = next(p for p in r.trechos[0].detalhe["posicoes"] if p.get("papel") == "viga_estribo")
    assert pos[3]["quantidade"] == 2 * int(est["quantidade"]) and pos[3]["bitola_mm"] == 8.0
    assert pos[4]["quantidade"] == 8 and pos[4]["bitola_mm"] == 12.5


def test_espacada_tambem_detalha():
    r, docs = _docs(tipologia="Espaçada", espacamento=1.20)
    app = docs[2].aplicacao
    assert len(app["apoios_elevacao"]) == r.trechos[0].n_estacas == 6
