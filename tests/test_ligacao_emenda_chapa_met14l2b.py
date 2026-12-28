"""MET.14l2b: a chapa divisória entre dois pilares (D-4275) e a emenda de duas cantoneiras com chapa no meio (D-4276). Oráculos à mão nas docstrings: equilíbrio entre os
contatos, as talas e as cantoneiras das almas, área de contato, divisão da força pelos parafusos em corte duplo e escoamento da chapa."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.aco import ligacao_emenda_chapa as ec
from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO, A36 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0), lm.Aco("ASTM A36", 250.0, 400.0)
PEQUENO, L = "W 150 × 22,5", 'L 3" × 5/16"'


def _pilar(cima: str = PEQUENO, baixo: str = "", casos: dict | None = None, t: float = 25.0, **k) -> lt.Parametros:
    p = lt.sugerir(lt.EMENDA_PILAR, lt.Barra("Pilar de cima", se.secao(cima), ACO), lt.Barra("Pilar de baixo", se.secao(baixo or cima), ACO), emenda=em.Emenda(divisoria=t, **k))
    p.casos = casos or {"C": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0)}
    return p


def _duas(perfil: str = L, casos: dict | None = None, **k) -> lt.Parametros:
    p = lt.sugerir(lt.EMENDA_L, lt.Barra("Barra", se.secao(perfil), A36), emenda=em.Emenda(barra=ec.L_MEIO, **k))
    p.casos = casos or {"T": (200.0,)}
    return p


def _calcular(p: lt.Parametros) -> lm.Resultado:
    g = lt.montar(p)
    g.flambagem = 0
    return lm.calcular(g, rigidez=False)


def _reprovadas(p: lt.Parametros) -> list[str]:
    g = lt.montar(p)
    lm.malhar(g)
    return [f"{v.elemento}: {v.conferencia.titulo}" for v in lm._disposicao(g) if not v.conferencia.ok]


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("cima,baixo,alinhado", [
    *((c, b, a) for c, b in (("W 250 × 73,0", ""), ("W 310 × 38,7", "W 310 × 52,0"), ("W 610 × 125,0", ""), (PEQUENO, "W 150 × 37,1")) for a in (em.EIXO, em.DIREITA)),
    ("W 310 × 52,0", "W 360 × 44,6", em.EIXO)])
def test_a_medida_de_partida_com_divisoria_monta_e_cumpre_as_distancias(cima, baixo, alinhado):
    assert _reprovadas(_pilar(cima, baixo, alinhado=alinhado)) == []


@pytest.mark.parametrize("perfil", [L, 'L 2.1/2" × 1/4"', 'L 4" × 3/8"', 'L 6" × 1/2"'])
@pytest.mark.parametrize("na_livre", [False, True])
def test_a_medida_de_partida_das_duas_cantoneiras_monta_e_cumpre_as_distancias(perfil, na_livre):
    assert _reprovadas(_duas(perfil, na_livre=na_livre)) == []


def test_a_divisoria_afasta_as_pontas_pela_espessura_dela():
    """Chapa de 25 mm: o pilar de cima começa em +12,5 mm e o de baixo acaba em −12,5; as cantoneiras de 6,3 encostam nela, com o meio da aba a 12,5 + 3,15 = 15,65 mm."""
    g = lt.montar(_pilar())
    z = lambda nome: np.concatenate(g.peca(nome).poligonos)[:, 2]
    assert z("Pilar de cima alma").min() == pytest.approx(0.0125) and z("Pilar de baixo alma").max() == pytest.approx(-0.0125)
    assert z("Aba na divisória, em cima, esq.") == pytest.approx(0.01565) and z("Aba na divisória, embaixo, dir.") == pytest.approx(-0.01565)
    assert len(g.encostos) == 6 and {b.pecas[1] for b in g.parafusos if b.nome.startswith("D")} == {ec.DIVISORIA}


@pytest.mark.parametrize("mexe,texto", [
    (lambda p: setattr(p.emenda, "encostadas", False), "se encostam nela"), (lambda p: setattr(p.emenda, "mesas", em.DUPLAS), "só as de fora"),
    (lambda p: setattr(p.emenda, "alma", False), "precisa das cantoneiras"), (lambda p: setattr(p, "placa_x", 200.0), "não cabe entre as talas"),
    (lambda p: setattr(p, "placa_y", 100.0), "cobrir as pontas"), (lambda p: setattr(p, "altura_chapa", 140.0), "parte reta"),
    (lambda p: setattr(p.emenda, "gabarito", 150.0), "não cabem na aba"), (lambda p: setattr(p.emenda, "gabarito", 30.0), "dobra da cantoneira"),
    (lambda p: setattr(p, "largura_chapa", 12.0), "dobro da espessura"), (lambda p: setattr(p.emenda, "divisoria", -5.0), "pelo menos 6 mm"),
    (lambda p: setattr(p.emenda, "como", em.CHAPAS), "com talas nas mesas")])
def test_o_que_a_divisoria_recusa(mexe, texto):
    p = _pilar()
    mexe(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


def test_o_calco_de_35_mm_num_lado_so_continua_recusado():
    """W 310 × 52,0 (317 mm) sobre W 360 × 44,6 (352): 35 mm, acima dos 19 de 6.5.7.2."""
    with pytest.raises(lm.LigacaoInvalida, match="calços passariam de 19 mm"):
        lt.montar(_pilar("W 310 × 52,0", "W 360 × 44,6", alinhado=em.DIREITA))


@pytest.mark.parametrize("mexe,texto", [
    (lambda p: setattr(p, "folga", 0.0), "pelo menos 1 mm"), (lambda p: setattr(p, "furos", lt.Furacao(19.05)), "não tem parafusos"),
    (lambda p: setattr(p, "furos_mesa", lt.Furacao(19.05)), "das abas livres não tem parafusos"), (lambda p: setattr(p.emenda, "sobe", 10.0), "não pode passar da quina")])
def test_o_que_as_duas_cantoneiras_recusam(mexe, texto):
    p = _duas(na_livre=True)
    mexe(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


def test_a_chapa_no_meio_pede_dois_parafusos_de_cada_lado():
    p = _duas()
    p.furos.posicoes = p.furos.posicoes[:1]
    with pytest.raises(lm.LigacaoInvalida, match="pelo menos dois parafusos"):
        lt.montar(p)


def test_a_aba_de_44_mm_so_se_emenda_sem_a_chapa_de_cima():
    """Linha a 25 mm da quina e 19 de borda mínima somam 44 mm: cabem na aba de 44,45, não na chapa do meio, que com a de cima acaba a 40."""
    assert _reprovadas(_duas('L 1.3/4" × 3/16"')) == []
    with pytest.raises(lm.LigacaoInvalida, match="sem a chapa nas abas livres"):
        _duas('L 1.3/4" × 3/16"', na_livre=True)


def test_as_chapas_de_topo_nao_levam_divisoria():
    assert _pilar(como=em.CHAPAS).emenda.divisoria == 0.0


# --- a divisória ----------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def divisoria() -> lm.Resultado:
    return _calcular(_pilar(casos={"C": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0), "T": (120.0, 0.0, 0.0, 0.0, 0.0, 0.0), "M": (-60.0, 0.0, 0.0, 0.0, 15.0, 0.0)}))


def _nos_contatos(c: lm.ResultadoCaso, onde: str) -> float:
    return sum(v for k, v in c.encostos.items() if f", {onde}, " in k)


def test_a_compressao_passa_pelos_dois_contatos_da_chapa(divisoria):
    """300 kN: de 90 a 100 % passam por contato em cima da chapa, e os mesmos embaixo, já que ela só tem as cantoneiras para trocar força com as almas."""
    c = divisoria.casos[0]
    assert 0.90 * 300 < _nos_contatos(c, "em cima") <= 300.5
    assert _nos_contatos(c, "embaixo") == pytest.approx(_nos_contatos(c, "em cima"), rel=0.01)


def test_a_area_de_contato_e_a_da_secao_sem_as_concordancias(divisoria):
    """W 150 × 22,5: mesas de 152 × 6,6 e alma de 5,8 × (152 − 13,2) mm: 2·1003,2 + 805,0 = 2.811 mm² em cada face da chapa. Rd de uma mesa: 1,8·1003,2·345/1,35 = 461 kN."""
    area = sum(q.area for q in divisoria.ligacao.encostos if ", em cima, " in q.nome)
    assert area == pytest.approx(2811, rel=0.002)
    rd = [v.conferencia.rd for v in divisoria.verificacoes if v.conferencia.item == "6.6.2" and v.caso == "C" and v.elemento == "Pilar de cima mesa direita"]
    assert rd == pytest.approx([461.5, 461.5][:len(rd)], rel=0.01) and rd


def test_na_tracao_a_chapa_se_solta_e_a_forca_vai_as_talas_e_cantoneiras(divisoria):
    """120 kN: em cima, os parafusos das mesas (corte simples) e os da alma (dois planos) somam a força toda; os que atravessam a divisória puxam pelo menos
    o que veio pelas almas: a alavanca das abas só acrescenta."""
    c, g = divisoria.casos[1], divisoria.ligacao
    assert _nos_contatos(c, "em cima") == _nos_contatos(c, "embaixo") == 0.0
    mesas, almas = (sum(c.parafusos[b.nome].corte * (len(b.pecas) - 1) for b in g.parafusos if b.nome[0] == q and b.centro[2] > 0) for q in "MA")
    assert mesas + almas == pytest.approx(120.0, rel=0.03) and almas > 5.0
    assert sum(c.parafusos[b.nome].tracao for b in g.parafusos if b.nome[0] == "D") > 0.98 * almas


def test_o_momento_comprime_uma_mesa_na_chapa_e_puxa_a_tala_da_outra(divisoria):
    """N = −60 kN e My = +15 kN·m, com 152 − 6,6 = 145,4 mm entre os meios das mesas: na direita, tração de até 15/0,1454 − 30 = 73 kN na tala; na esquerda, contato de até
    15/0,1454 + 30 = 133 kN. A tala está fora da mesa, com braço um pouco maior, e as cantoneiras das almas levam o resto."""
    c, g = divisoria.casos[2], divisoria.ligacao
    direita = sum(c.parafusos[b.nome].corte for b in g.parafusos if b.nome[0] == "M" and b.centro[2] > 0 and b.centro[0] > 0)
    assert c.encostos["Contato, em cima, mesa direita"] == 0.0 and 0.55 * 73 < direita < 1.02 * 73
    assert 0.75 * 133 < c.encostos["Contato, em cima, mesa esquerda"] < 1.02 * 133


def test_o_cortante_passa_pelas_cantoneiras_e_pelas_talas():
    """Vz = 40 kN sem compressão. Cada par de cantoneiras só troca força nessa direção pelos parafusos: o que a alma de cima dá a ele nos A vai à divisória nos D e, embaixo,
    faz o caminho contrário. As talas, presas às mesas, levam o resto por flexão, e por isso os D levam menos que os 40 kN."""
    r = _calcular(_pilar(casos={"V": (0.0, 0.0, 40.0, 0.0, 0.0, 0.0)}))
    c, g = r.casos[0], r.ligacao

    def nas(aba: str, onde: str) -> np.ndarray:
        return sum(f for b in g.parafusos for n, f in c.parafusos[b.nome].no_furo.items() if n.startswith(f"Aba {aba}, {onde}"))
    cima, baixo = (nas("na alma", onde) for onde in ("em cima", "embaixo"))
    assert nas("na divisória", "em cima")[0] == pytest.approx(-cima[0], rel=0.02)
    assert nas("na divisória", "embaixo")[0] == pytest.approx(-baixo[0], rel=0.02) and cima[0] == pytest.approx(-baixo[0], rel=0.02)
    assert 4.0 < abs(cima[0]) < 40.0 and abs(cima[1]) < 0.5 and r.ok


@pytest.mark.parametrize("t,de,ate", [(25.0, 100.0, 200.0), (6.3, 14.0, 56.0)])
def test_as_mesas_desencontradas_fletem_a_chapa(t, de, ate):
    """W 310 × 52,0 sobre W 360 × 44,6: o meio da mesa de cima fica a 317/2 − 13,2/2 = 151,9 mm do eixo e o da de baixo a 352/2 − 9,8/2 = 171,1: 19 mm. Para ir de uma à
    outra, a força flete a tira de 171 mm da chapa, que, com uma charneira em cada mesa, leva até 2·Mpl/0,019. De 6,3 mm: Mpl = 171·6,3²/4·345/1,1 = 0,53 kN·m, 56 kN, dos
    quais ela usa pelo menos um quarto; o resto dos 600 kN tem de descer pela alma. De 25 mm: 8,4 kN·m e 880 kN, que não limitam: a mesa de baixo leva mais de metade dos 200 kN da de cima."""
    r = _calcular(_pilar("W 310 × 52,0", "W 360 × 44,6", {"C": (-600.0, 0.0, 0.0, 0.0, 0.0, 0.0)}, t))
    c = r.casos[0].encostos
    assert all(de < c[f"Contato, embaixo, mesa {lado}"] < ate for lado in ("direita", "esquerda"))
    assert 0.90 * 600 < _nos_contatos(r.casos[0], "embaixo") <= 601


# --- as duas cantoneiras --------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def duas() -> lm.Resultado:
    return _calcular(_duas(casos={"T": (200.0,), "C": (-200.0,)}))


@pytest.mark.parametrize("caso", [0, 1])
def test_a_forca_das_duas_cantoneiras_vai_em_corte_duplo(duas, caso):
    """200 kN no par, com 3 parafusos de cada lado: em cada um, dois planos com 200/6 = 33,3 kN no mínimo. O centro de gravidade fica a 45 − yg = 22 mm da linha dos furos: o
    momento de 4,4 kN·m vai aos parafusos dos extremos, a 120 mm um do outro: 4,4/0,12/2 = 18,3 kN por plano, de través."""
    c, g = duas.casos[caso], duas.ligacao
    deste = [b for b in g.parafusos if b.centro[0] > 0]
    assert len(deste) == 3 and all(len(b.pecas) == 3 for b in deste)
    ao_longo = [abs(float(c.parafusos[b.nome].no_furo[ec.NO_MEIO][0])) for b in deste]
    assert sum(ao_longo) == pytest.approx(200.0, rel=0.01)
    assert all(33.0 <= c.parafusos[b.nome].corte < np.hypot(200 / 6 * 1.1, 18.3) for b in deste)


@pytest.mark.parametrize("sobe,e", [(35.0, 3.0), (15.0, 23.0)])
def test_a_chapa_no_meio_escoa_no_vao_entre_as_pontas(sobe, e):
    """Chapa de 120 × 8 mm em A36, com fy/γa1 = 227,3 MPa: Npl = 960·227,3 = 218,2 kN e Mpl = 8·120²/4·227,3 = 6,55 kN·m. A quina fica a yg = 22,0 mm do eixo da força, e o
    meio da chapa, a 60 − `sobe` da quina: com 35 mm, a 3,0 mm do eixo; com 15, a 23,0. Na seção retangular toda plástica, (N/Npl)² + N·e/Mpl = 1. Quase centrada, N = 207 kN;
    desviada, N = 150 kN. A barra tem 2·1.150 mm² e não escoa antes."""
    s, p = se.secao(L), _duas(casos={"T": (400.0,)})
    p.t_chapa, p.aco_chapa, p.emenda.sobe = 8.0, A36, sobe
    assert p.altura_chapa == pytest.approx(120.0) and 60 - sobe - 1000 * s.yg == pytest.approx(e, abs=0.15)
    npl, mpl = 120 * 8 * 250 / 1.1 / 1e3, 8 * 120 ** 2 / 4 * 250 / 1.1 / 1e6
    b = e / 1000 / mpl
    n = (-b + np.sqrt(b * b + 4 / npl ** 2)) * npl ** 2 / 2
    assert 400 * _calcular(p).casos[0].fator == pytest.approx(n, rel=0.07)


def test_a_chapa_das_abas_livres_divide_a_forca():
    """Quatro cantoneiras de 76 mm nas abas: 200 kN em 2 parafusos do meio, em corte duplo, e 4 das abas livres, em corte simples: os oito planos, iguais, levam 25 kN cada."""
    r = _calcular(_duas(na_livre=True))
    c, g = r.casos[0], r.ligacao
    planos = {b.nome: c.parafusos[b.nome].corte for b in g.parafusos if b.centro[0] > 0}
    meio, livres = (sum(v for k, v in planos.items() if k[0] == q) for q in "ML")
    assert 2 * meio + livres == pytest.approx(200.0, rel=0.03)
    assert all(v == pytest.approx(25.0, rel=0.15) for v in planos.values())
    # presas pelas duas abas, Ct = 1 e um furo em cada aba: furo-padrão de 19,05 + 1,5 e mais 2 = 22,55 mm (5.2.4.1). An = 2·1148 −
    # 4·7,94·22,55 = 1.580 mm²; Rd = 1580·400/1,35 = 468 kN
    assert list(_da_norma(r, ec.SECAO_LIQUIDA).values()) == pytest.approx([468.1] * 2, rel=0.005)
    leva = {v.elemento: v.conferencia.sd for v in r.verificacoes if v.conferencia.titulo == ec.CHAPA_TRACIONADA}
    assert sum(leva.values()) == pytest.approx(200.0, rel=0.02) and set(leva) == {ec.NO_MEIO, ec.NAS_LIVRES}


def _da_norma(r: lm.Resultado, titulo: str) -> dict[str, float]:
    return {v.elemento: v.conferencia.rd for v in r.verificacoes if v.conferencia.titulo == titulo}


def test_a_secao_liquida_das_cantoneiras_reprova_o_que_a_malha_quase_passa():
    """Duas L 3" × 5/16" (1.148 mm² cada, xg = 22 mm) em A572 Gr. 50, com 6 parafusos de 19,05 a cada 60 mm: An = 2·1148 − 2·7,94·(19,05 + 1,5 + 2) = 1.938 mm²,
    ℓc = 300 mm, Ct = 1 − 22/300 = 0,927 (5.2.5 c) e Nt,Rd = 0,927·1938·450/1,35 = 599 kN. Com 650 kN não atende, e a malha ainda leva mais de 99 % da carga."""
    p = _duas(casos={"T": (650.0,)})
    p.viga.aco, p.t_chapa, p.furos.classe = ACO, 31.5, "ASTM A490"
    p.furos.posicoes = [(35.0 + 60 * i, p.furos.posicoes[0][1]) for i in range(6)]
    r = _calcular(p)
    rd = _da_norma(r, ec.SECAO_LIQUIDA)
    assert len(rd) == 2 and list(rd.values()) == pytest.approx([598.7] * 2, rel=0.005)
    assert not r.ok and r.casos[0].fator > 0.99


def test_as_chapas_tracionadas_se_conferem_no_furo():
    """Sem a chapa de cima, a do meio leva os 200 kN: 120 × 19 mm em A36: Ag = 2.280 mm², Ae = (120 − 22,55)·19 = 1.852, abaixo de 0,85·Ag = 1.938; Rd = min(2280·250/1,1;
    1852·400/1,35) = min(518; 549) = 518 kN. Na compressão nada disso se confere."""
    p = _duas(casos={"T": (200.0,), "C": (-200.0,)})
    p.aco_chapa, p.t_chapa = A36, 19.0
    v = [v for v in _calcular(p).verificacoes if v.conferencia.titulo in (ec.CHAPA_TRACIONADA, ec.SECAO_LIQUIDA)]
    assert {x.caso for x in v} == {"T"}
    da_chapa = next(x.conferencia for x in v if x.elemento == ec.NO_MEIO)
    assert da_chapa.sd == pytest.approx(200.0, rel=0.01) and da_chapa.rd == pytest.approx(518.2, rel=0.001)


@pytest.mark.parametrize("na_livre,rd", [(False, 1958.0), (True, 1900.0)])
def test_a_secao_liquida_desconta_todas_as_linhas_de_furos(na_livre, rd):
    """Duas L 6" × 1/2" (152,4 × 12,7; 3.709 mm² e xg = 42,8 mm cada) em A572 Gr. 50, com duas linhas de 19,05 na aba da chapa, a 58 e 116 mm da quina, e 10 por linha a cada
    75 mm: An = 2·3709 − 4·22,55·12,7 = 6.272 mm²; ℓc = 675 mm; Ct = 1 − 42,8/675 = 0,937; Rd = 0,937·6272·450/1,35 = 1.958 kN. Com uma linha em cada aba livre, mais dois
    furos e Ct = 1: An = 7.418 − 6·286,4 = 5.700 mm² e 1.900 kN. A chapa do meio, de 150 × 25 em A572: Ae = (150 − 45,1)·25 = 2.622 mm², 874 kN."""
    p = _duas('L 6" × 1/2"', {"T": (100.0,)}, na_livre=na_livre)
    p.viga.aco, p.t_chapa, p.altura_chapa, p.emenda.sobe = ACO, 25.0, 150.0, 0.0
    p.furos = lt.Furacao(19.05, posicoes=[(40.0 + 75 * i, z) for i in range(10) for z in (58.0, 116.0)])
    p.furos_mesa = lt.Furacao(19.05, posicoes=[(77.5 + 75 * i, 85.0) for i in range(3)]) if na_livre else p.furos_mesa
    g = lt.montar(p)
    f = {b.nome: lm.EsforcoParafuso(0.0, 0.0, {}, {n: np.zeros(3) for n in b.pecas}) for b in g.parafusos}
    c = type("Caso", (), {"caso": "T", "parafusos": f})()
    v = {(x.titulo, nome): x for _, nome, x in g.da_norma[0].verificar(g, c)}
    assert v[ec.SECAO_LIQUIDA, "Barra aba na chapa, esq."].rd == pytest.approx(rd, rel=2e-3)
    assert v[ec.CHAPA_TRACIONADA, ec.NO_MEIO].rd == pytest.approx(874.0, rel=2e-3)


# --- arquivo --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("p", [_pilar(), _duas(), _duas(na_livre=True)], ids=["divisoria", "duas", "abas livres"])
def test_guarda_e_le_de_volta(p):
    assert lgd.ler(lgd.guardar(p)) == p


def test_a_assinatura_das_emendas_ja_guardadas_nao_muda():
    p = lt.sugerir(lt.EMENDA_L, lt.Barra("Barra", se.secao(L), A36), emenda=em.Emenda())
    p.casos = {"T": (100.0,)}
    assert set(lgd.guardar(p)["emenda"]) == {"como", "mesas", "t_dentro", "encostadas", "alinhado", "alma", "barra"}
