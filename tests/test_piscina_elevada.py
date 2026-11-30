"""PS.6a: piscina elevada, cascas sobre as vigas e pilares (pedido do Eng. Rodrigo, 28/11/2026 17h19; D-834).

Piscina quadrada de prova: lajes de fundo 4,00 × 4,00 m (de −2,00 a 2,00), h = 0,25, topo na cota 0; paredes de
t = 0,20 com eixo em x = ±1,90 e y = ±1,90, topo 1,20; água interna até 1,10 (face interna em ±1,80). Apoios: quatro
vigas pelos eixos das paredes (de canto a canto) e, num segundo caso, também um pilar no centro.

Contas à mão (o modelo em cascas pela superfície média, ADR-0012: a parede vai da superfície média da laje, −0,125,
ao topo, 1,20, e de eixo a eixo, 3,80):
- PP: laje 25·4,00·4,00·0,25 = 100,0 kN; paredes 25·0,20·1,325·(4·3,80) = 100,7 kN; total 200,7 kN;
- AGUA: 10·3,60·3,60·1,10 = 142,56 kN (a água pesa sobre a área interna, até o nível);
- sem solo: nenhum empuxo, nenhuma mola; a soma das reações verticais é a carga (equilíbrio) e, pela simetria, cada
  viga leva 1/4; com o pilar no centro, ele leva parte e a soma continua a mesma.
"""
import pytest

from estructo.piscinas import analise as an

X = 1.9


def _elevada(pilar=False):
    zb = -0.125
    paredes = (an.ParedeCalc("PA1", (-X, -X), (X, -X), zb, 1.2, 0.2), an.ParedeCalc("PA2", (X, -X), (X, X), zb, 1.2, 0.2),
               an.ParedeCalc("PA3", (X, X), (-X, X), zb, 1.2, 0.2), an.ParedeCalc("PA4", (-X, X), (-X, -X), zb, 1.2, 0.2))
    lajes = (an.LajeCalc("LF1", ((-2.0, -2.0), (2.0, -2.0), (2.0, 2.0), (-2.0, 2.0)), 0.0, 0.25),)
    interno = ((-1.8, -1.8), (1.8, -1.8), (1.8, 1.8), (-1.8, 1.8))
    apoios = (an.ApoioCalc("V1", "viga", ((-X, -X), (X, -X))), an.ApoioCalc("V2", "viga", ((X, -X), (X, X))),
              an.ApoioCalc("V3", "viga", ((-X, X), (X, X))), an.ApoioCalc("V4", "viga", ((-X, -X), (-X, X))))
    if pilar:
        apoios += (an.ApoioCalc("P1", "pilar", ((0.0, 0.0),)),)
    solo = an.SoloCalc(cota_terreno=-10.0, kv=1e4)
    return an.EntradaPiscina(paredes, lajes, interno, 1.1, solo, fck=30.0, malha=0.25, apoios=apoios)


@pytest.fixture(scope="module")
def res():
    return an.analisar(_elevada())


def test_sem_solo_so_peso_e_agua(res):
    assert set(res.casos) == {"PP", "AGUA"}
    assert [(c.nome, c.tipo) for c in res.combinacoes][:2] == [("Vazia", "ELU"), ("Cheia", "ELU")]
    assert res.malha.nos_base == [] or all(c.kv == 0 for c in an._cascas_do_caso(res.entrada, res.malha, "PP"))


def test_reacoes_fecham_a_carga_a_mao(res):
    pp = res.combinar(an.Combinacao("pp", "ELS-CAR", {"PP": 1.0}))
    agua = res.combinar(an.Combinacao("agua", "ELS-CAR", {"AGUA": 1.0}))
    assert pp.reacoes[:, 2].sum() == pytest.approx(100.0 + 100.7, rel=1e-4)
    assert agua.reacoes[:, 2].sum() == pytest.approx(142.56, rel=1e-4)
    assert abs(pp.reacoes[:, :2].sum()) < 1e-6 * 200.7


def test_cada_viga_leva_um_quarto(res):
    r = res.reacoes_por_apoio(an.Combinacao("pp", "ELS-CAR", {"PP": 1.0, "AGUA": 1.0}))
    total = 200.7 + 142.56
    for nome in ("V1", "V2", "V3", "V4"):
        assert r[nome] == pytest.approx(total / 4, rel=1e-3)


def test_pilar_central_divide_a_carga():
    r = an.analisar(_elevada(pilar=True))
    re = r.reacoes_por_apoio(an.Combinacao("c", "ELS-CAR", {"PP": 1.0, "AGUA": 1.0}))
    assert sum(re.values()) == pytest.approx(200.7 + 142.56, rel=1e-3)
    assert re["P1"] > 0.05 * (200.7 + 142.56)
    assert re["V1"] < (200.7 + 142.56) / 4


def test_sem_apoio_sob_o_fundo_recusado():
    e = _elevada()
    longe = (an.ApoioCalc("V9", "viga", ((10.0, 10.0), (12.0, 10.0))),)
    from dataclasses import replace
    with pytest.raises(an.PiscinaInvalida):
        an.analisar(replace(e, apoios=longe))


def _modelo_elevado():
    """A piscina padrão de `test_piscina_ps3_modelo._edificio` (4,00 × 2,00 interna, t = 0,20, h = 0,25, topo 1,20,
    folga 0), marcada como elevada, com quatro vigas pelos eixos das paredes (x = ±2,10, y = ±1,10)."""
    import sys
    sys.path.insert(0, "tests")
    from test_piscina_ps3_modelo import _edificio

    from estructo.modelo.elementos import Viga
    e, pav, pis = _edificio()
    pis.elevada = True
    for nome, pts in (("V1", [(-2.1, -1.1), (2.1, -1.1)]), ("V2", [(2.1, -1.1), (2.1, 1.1)]),
                      ("V3", [(-2.1, 1.1), (2.1, 1.1)]), ("V4", [(-2.1, -1.1), (-2.1, 1.1)])):
        pav.vigas.append(Viga(nome=nome, pontos=pts, b=0.2, h=0.5))
    return e, pav, pis


def test_modelo_elevado_a_mao():
    """Contas à mão: PP = laje 25·4,40·2,40·0,25 = 66,0 kN + paredes 25·0,20·1,325·12,80 (perímetro pelos eixos,
    2·(4,20 + 2,20)) = 84,8 kN → 150,8 kN; água 10·4,00·2,00·1,20 = 96,0 kN; cheia = 246,8 kN. Pela simetria,
    V1 = V3 e V2 = V4; sem tensão no solo nem flutuação no veredito."""
    from estructo.piscinas import processamento as pp
    calc = pp.calcular(None, *_modelo_elevado())
    assert calc.entrada.elevada and calc.entrada.solo.nivel_agua is None
    assert [a.nome for a in calc.entrada.apoios] == ["V1", "V2", "V3", "V4"]
    r = calc.resultado.reacoes_por_apoio(calc.combinacao("Cheia"))
    assert sum(r.values()) == pytest.approx(150.8 + 96.0, rel=1e-3)
    assert r["V1"] == pytest.approx(r["V3"], rel=1e-6) and r["V2"] == pytest.approx(r["V4"], rel=1e-6)
    itens = [v.item for v in calc.verificacoes()]
    assert itens[0] == "Reações nos apoios (cheia, característica)" and not any("solo" in i for i in itens)
    assert calc.elementos_da_base() == []


def test_modelo_elevado_detalha():
    from estructo.aplicacoes import piscina_desenho as pd
    from estructo.aplicacoes import piscina_forma_desenho as pfo
    from estructo.aplicacoes import piscina_fundo_desenho as pf
    from estructo.piscinas import processamento as pp
    calc = pp.calcular(None, *_modelo_elevado())
    assert pd.documento(calc) is not None and pfo.documento(calc) is not None
    assert len(pf.documentos(calc)) == 2


def test_elevada_sem_viga_embaixo_recusada():
    from estructo.piscinas import processamento as pp
    e, pav, pis = _modelo_elevado()
    pav.vigas.clear()
    with pytest.raises(an.PiscinaInvalida, match="sem viga ou pilar"):
        pp.calcular(None, e, pav, pis)


def test_detalhe_mostra_as_vigas_de_apoio():
    """No corte A-A (ao longo de x, pelo meio) a V4 (x = −2,10) e a V2 (x = 2,10) aparecem em seção 20/50 sob o fundo:
    de x = ±2,10 ∓ 0,10 e ± 0,10, do fundo da laje (−0,25) até o topo da laje menos h (0 − 0,50 = −0,50)."""
    from estructo.aplicacoes import piscina_desenho as pd
    from estructo.piscinas import processamento as pp
    calc = pp.calcular(None, *_modelo_elevado())
    textos = [o.anotacao.texto for o in pd.documento(calc).objetos if o.anotacao is not None]
    assert {"V1 20/50", "V2 20/50", "V3 20/50", "V4 20/50"} <= set(textos)
    f = pd.sd._Folha(25)
    pd._corte(f, calc, pd.ar.armar(calc), "x", 0.0)
    secoes = [o.primitiva.pontos for o in f.objetos if o.nivel == pd.N_SECAO and len(o.primitiva.pontos) == 4
              and not o.primitiva.fechada]
    vigas = sorted(tuple((round(x, 6), round(z, 6)) for x, z in p) for p in secoes if min(z for _x, z in p) < -0.4)
    assert vigas == [((-2.2, -0.25), (-2.2, -0.5), (-2.0, -0.5), (-2.0, -0.25)),
                     ((2.0, -0.25), (2.0, -0.5), (2.2, -0.5), (2.2, -0.25))]
