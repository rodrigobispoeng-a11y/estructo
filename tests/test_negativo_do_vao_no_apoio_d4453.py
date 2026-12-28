"""VI.11j15 e VI.11j16 (D-4453): negativo do vão na zona do apoio, junção de barras iguais, ℓb no degrau do topo e cobertura
com a seção de cada trecho.

Oráculos à mão (NBR 6118:2023), fora do motor:

1. Efetiva junto do degrau (14.6.2.3, Figura 14.4, 1:2): 14/45 até s = 2 m e 14/80 depois. Em 2,30 m: 45 + 30/2 = 60 cm; em 2,70 m
   já são 80 cm (45 + 70/2). No degrau, 45 cm. Mudança dentro de um pilar: altura inteira logo na face.
2. MRd de 3 ø20 em cima (9,42 cm²) em 14/80, C40, c = 3 cm, estribo ø5. ah,mín = máx(2,0; 2,0; 1,2·1,9 = 2,28) = 2,28 cm; largura livre
   14 − 2·3,5 = 7,0 cm: cabem 2 (2·2,0 + 2,28 = 6,28), e a 3ª fica na 2ª camada, 4 cm abaixo (2,0 + ø). d = 80 − 4,5 − 4/3 = 74,17 cm. F =
   9,425·43,478 = 409,8 kN; 0,8x = 409,8/(0,85·2,857·14) = 12,05 cm; MRd = 409,8·(0,7417 − 0,0603) = 279 kN·m, acima dos 242,62 da
   V114 da OBRA-3. Em 14/45 as mesmas barras resistem 409,8·(0,3917 − 0,0603) = 136 kN·m: era essa a conta que dava o aviso falso.
3. ø12,5 na boa aderência, C25: fctd = 0,7·0,3·25^(2/3)/1,4 = 1,282 MPa; fbd = 2,25·1,282 = 2,885; ℓb = 12,5/4·434,8/2,885 = 471 mm. Topo
   16 cm mais baixo à direita (14/50 e 14/30): a barra baixa reta fica, no trecho de 50 cm, a 50 − 16 − 3 − 0,5 − 0,625 = 29,9 cm da face
   inferior, até 30 cm (9.3.1): boa aderência. Entrando 47,1 cm, está ancorada inteira na face."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _res(ent, xs, ms, fck=25.0, **k):
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    return dm.dimensionar_viga(ent, esf, replace(dm.ParametrosViga(fck=fck, cobrimento=0.03), negativo_por_lado=True, **k))


def _barra(qtd, phi, s0, s1, ge=0.0, gd=0.0, desc="negativo de P2 (longo)", mrd=30.0):
    return am.BarraViga(am.SUPERIOR, qtd, phi, s0, s1, ge, gd, desc, mrd, am.PRINCIPAL)


def _area(barras, x):
    return sum(b.qtd * math.pi * (b.phi / 10) ** 2 / 4 for b in barras
               if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL and b.s0 <= x <= b.s1)


def _dois_vaos(b, h, secoes=(), desniveis=()):
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.8, 5.2), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.8, ap[0], ap[1]), VaoViga(2, 5.2, 9.9, ap[1], ap[2]))
    return VigaEntrada("V1", "V1", b, h, 10.0, ap, vaos, secoes=secoes, desniveis=desniveis)


# ------------------------------------------------ VI.11j15: o caso da V142 da OBRA-2
def _v142():
    """Um vão de 21,75 m entre duas vigas, 14/35, com um só trecho de Md < 0 de 15 m até o apoio da direita e o pico no vão."""
    ap = (ApoioViga("V130", VIGA, -0.07, 0.07), ApoioViga("V101", VIGA, 21.68, 21.82))
    ent = VigaEntrada("V142", "V142", 0.14, 0.35, 21.75, ap, (VaoViga(1, 0.07, 21.68, ap[0], ap[1]),))
    return _res(ent, (0.0, 6.0, 12.7, 15.0, 17.0, 19.9, 21.75), (0.0, 12.0, 29.7, 0.0, -62.3, -13.8, -13.8))


@pytest.mark.parametrize("escalonado", [False, True])
def test_um_negativo_so_na_zona_do_vao_e_do_apoio(escalonado):
    res = _v142()
    arm = am.armar_viga(res, am.ParametrosArmacao(negativo_escalonado=escalonado, bitolas_flexao=(10.0, 12.5, 16.0, 20.0)))
    pede = {s.rotulo: s.resultado.as_adotada for s in res.flexao}
    assert am.falta_no_apoio(arm.barras, res) == ()
    assert _area(arm.barras, 21.68) >= pede["Apoio V101"] - 0.01
    pico = _area(arm.barras, 17.0)
    assert pede["Vão 1 (negativo)"] - 0.01 <= pico < pede["Vão 1 (negativo)"] + pede["Apoio V101"]        # antes, as duas somadas
    assert not [b for b in arm.barras if b.descricao.startswith("negativo de V101")]


def test_barras_iguais_nao_se_juntam_se_o_apoio_perde_a_minima():
    """14/50, C25, no P2 com Md = −8: a mínima é 0,15 % de 14·50 = 1,05 cm². 2 + 2 ø8 (2,01 cm²) sobrepostas no apoio cobrem;
    juntas numa barra só ficam 2 ø8 = 1,01 cm², abaixo da mínima, mesmo com o momento coberto."""
    res = _res(_dois_vaos(0.14, 0.50), (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0), (0.0, 8.0, -7.0, -8.0, -7.0, 8.0, 0.0))
    par = am.ParametrosArmacao()
    esq, dir_ = _barra(2, 8.0, 3.0, 6.5, mrd=9.0), _barra(2, 8.0, 3.5, 7.0, desc="negativo do vão 2 (longo)", mrd=9.0)
    barras = [esq, dir_]
    am._juntar_longos(barras, [], res, par)
    assert barras == [esq, dir_]
    # com ø10 a junta tem 1,57 cm² e a regra da D-1735 segue valendo
    barras = [replace(esq, phi=10.0), replace(dir_, phi=10.0)]
    am._juntar_longos(barras, [], res, par)
    assert [(b.qtd, b.phi, b.s0, b.s1) for b in barras] == [(2, 10.0, 3.0, 7.0)]


@pytest.mark.parametrize("muda", [dict(qtd=1), dict(s0=4.0)])
def test_negativo_do_vao_menor_ou_mais_curto_nao_tira_o_do_apoio(muda):
    dele, nova = _barra(2, 10.0, 3.0, 7.0), _barra(2, 12.5, 2.0, 8.0, desc="negativo do vão 2 (longo)")
    barras = [dele, nova]
    am._tirar_negativo_repetido(barras, nova, ["P2"], [], [])
    assert barras == [nova]
    menor = replace(nova, **muda)
    barras = [dele, menor]
    am._tirar_negativo_repetido(barras, menor, ["P2"], [], [])
    assert barras == [dele, menor]


# ------------------------------------------------ VI.11j15: o caso da V149 da OBRA-2
def _topo_baixo():
    return _dois_vaos(0.14, 0.50, ((0.0, 0.14, 0.50), (5.2, 0.14, 0.30)), ((0.0, 0.0), (5.2, 0.16)))


def test_barra_baixa_no_degrau_do_topo_tem_boa_aderencia():
    res = _res(_topo_baixo(), (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0), (0.0, 8.0, -15.0, -19.0, -15.0, 8.0, 0.0))
    lb = 12.5 / 4 * (500 / 1.15) / (2.25 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4) / 1000
    assert lb == pytest.approx(0.471, abs=1e-3)
    baixa = _barra(2, 12.5, 5.2 - lb, 9.0, desc=f"negativo de P2 (longo) {am.DEGRAU_DO_TOPO}")
    lb_face = am._lb_porta(res)
    assert am._fracao_principal(baixa, 5.2, lb_face) == pytest.approx(1.0, abs=2e-3)
    # sem a marca do corte vale a pior posição, junto do topo do trecho de 50 cm: má aderência, ℓb/0,7
    assert am._fracao_principal(replace(baixa, descricao="negativo de P2 (longo)"), 5.2, lb_face) == pytest.approx(0.7, abs=2e-3)


def test_barra_baixa_no_trecho_alto_conta_com_o_braco_dela():
    """Peça baixa inteira no trecho de 50 cm (s = 4,5 m): d = 50 − 16 − 4,125 = 29,875 cm. 2 ø12,5: F = 106,7 kN, 0,8x = 106,7/(0,85·1,786·14)
    = 5,02 cm, MRd = 106,7·(0,29875 − 0,0251) = 29,2 kN·m. A do trecho alto, cortada no degrau, tem d = 45,875 cm: 46,3 kN·m."""
    res = _res(_topo_baixo(), (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0), (0.0, 8.0, -15.0, -19.0, -15.0, 8.0, 0.0))
    cap, fator, x = am.capacidade(res), am._fator_da_altura(res, final=True), 4.5
    baixa = _barra(2, 12.5, 3.0, 9.0, desc=f"negativo {am.DEGRAU_DO_TOPO}")
    alta = _barra(2, 12.5, 2.0, 5.17, gd=30.0, desc=f"negativo {am.DEGRAU_DO_TOPO}")
    # a conta por fração de barras fica um pouco abaixo do exato (D-726), nunca acima
    for b, mrd in ((baixa, 29.2), (alta, 46.3)):
        n = am._n_equivalente([b], am.SUPERIOR, x, res.parametros.phi_long, fator=fator)
        assert 0.90 * mrd <= am._cap_equivalente(cap, am.SUPERIOR, n, (0, 0.0), x) <= mrd + 0.1


# ------------------------------------------------ VI.11j16: a seção de cada trecho
def test_secao_efetiva_abre_1_para_2_no_degrau():
    ent = _dois_vaos(0.14, 0.80, ((0.0, 0.14, 0.45), (2.0, 0.14, 0.80)))
    for s, h in ((1.0, 0.45), (2.0, 0.45), (2.3, 0.60), (2.7, 0.80), (4.8, 0.80)):
        assert ent.secao_efetiva(s) == pytest.approx((0.14, h))
    assert am.secao_no_ponto(ent, 2.316) == pytest.approx((14.0, 60.5))         # 60,8 a cada 0,5 cm, para baixo
    assert am.secao_no_ponto(ent, None) == pytest.approx((14.0, 45.0))
    largura = _dois_vaos(0.14, 0.50, ((0.0, 0.14, 0.50), (2.0, 0.30, 0.50)))
    assert largura.secao_efetiva(2.1) == pytest.approx((0.19, 0.50))
    no_pilar = _dois_vaos(0.14, 0.50, ((0.0, 0.14, 0.50), (5.2, 0.14, 1.00)))
    assert no_pilar.secao_efetiva(5.21) == pytest.approx((0.14, 1.00))
    assert am.secao_no_ponto(no_pilar, 5.0) == pytest.approx((14.0, 50.0))      # entre as faces, a menor (D-411)


def test_topo_e_fundo_que_descem_juntos_no_vao():
    """20/60 com o topo em 0 até 3 m, depois 20/50 com o topo 20 cm abaixo: fundos em 60 e 70 cm; o comum vai de 20 a 60, 40 cm no
    degrau, e abre para cima à esquerda. Em 2,80 m: 40 + 20/2 = 50 cm. 4 ø12,5 embaixo (4,909 cm², F = 213,4 kN), numa camada só:
    d = 50 − 4,125 = 45,875; 0,8x = 213,4/(0,85·1,786·20) = 7,03: MRd = 213,4·(0,45875 − 0,0351) = 90,4 kN·m (o teto)."""
    ent = _dois_vaos(0.20, 0.60, ((0.0, 0.20, 0.60), (3.0, 0.20, 0.50)), ((0.0, 0.0), (3.0, 0.20)))
    for s, topo, fundo in ((1.0, 0.0, 0.60), (2.8, 0.10, 0.60), (3.0, 0.20, 0.60), (3.1, 0.20, 0.65), (4.0, 0.20, 0.70)):
        assert ent.faces_efetivas(s) == pytest.approx((0.20, topo, fundo))
    res = _res(ent, (0.0, 2.5, 5.0, 7.5, 10.0), (0.0, 30.0, -40.0, 30.0, 0.0))
    b = replace(_barra(4, 12.5, 0.0, 2.95, desc="positivo do vão 1 (até os apoios)"), face=am.INFERIOR)
    n = am._n_equivalente([b], am.INFERIOR, 2.8, res.parametros.phi_long, fator=am._fator_da_altura(res, True))
    assert 0.90 * 90.4 <= am._cap_equivalente(am.capacidade(res), am.INFERIOR, n, (0, 0.0), 2.8) <= 90.5


def test_degrau_de_altura_e_topo_perto_do_pilar_e_acusado():
    """20/40 com o topo em 0 até 4,70 m e 20/60 com o topo 20 cm abaixo: no degrau só há 20 cm de concreto comum. 2 ø16 a 4,3 cm: F =
    174,8 kN, 0,8x = 5,76, d = 15,7: MRd = 174,8·(0,157 − 0,0288) = 22,4 kN·m para 45 no P2. Tem que haver aviso."""
    ent = _dois_vaos(0.20, 0.40, ((0.0, 0.20, 0.40), (4.7, 0.20, 0.60)), ((0.0, 0.0), (4.7, 0.20)))
    assert ent.secao_efetiva(4.7)[1] == pytest.approx(0.20)
    res = _res(ent, (0.0, 2.5, 5.0, 7.5, 10.0), (0.0, 24.0, -45.0, 24.0, 0.0))
    arm = am.armar_viga(res, am.ParametrosArmacao())
    assert any(f == am.SUPERIOR and a <= 4.72 <= b for f, a, b, *_r in am.descobertos(arm.barras, res, am.ParametrosArmacao(), final=True))
    assert any("Armadura superior insuficiente" in a for a in arm.avisos)


def test_degrau_entre_duas_secoes_da_analise_e_conferido():
    """O mesmo degrau em 4,60 m com a análise só em 0, 2,5, 4,5, 5,0...: a envoltória tem de ser lida também no degrau."""
    ent = _dois_vaos(0.20, 0.40, ((0.0, 0.20, 0.40), (4.6, 0.20, 0.60)), ((0.0, 0.0), (4.6, 0.20)))
    pts = am._com_os_degraus(ent, (0.0, 4.5, 5.0, 10.0), (0.0, -20.0, -45.0, 0.0))
    # também as faces dos apoios
    assert [round(x, 3) for x, _y in pts] == [0.0, 0.1, 4.5, 4.6, 4.6, 4.8, 5.0, 5.2, 9.9, 10.0]
    assert pts[3][1] == pytest.approx(-25.0, abs=0.01)                          # −20 − 25·0,1/0,5
    no_apoio = _dois_vaos(0.20, 0.40, ((0.0, 0.20, 0.40), (4.8, 0.20, 0.60)))
    assert len(am._com_os_degraus(no_apoio, (0.0, 10.0), (0.0, 0.0))) == 2


@pytest.mark.parametrize("comum, onde", [(0.0, 5.25), (0.05, 5.25), (0.10, 5.25), (0.10, 7.0), (0.0, 7.0)])
def test_degrau_quase_sem_concreto_comum_nao_atende(comum, onde):
    """20/50 dos dois lados, com o topo descendo 50 cm menos o concreto comum. Com 10 cm, mesmo o aço no fundo (d = 10 − 4,1 = 5,9 cm) e o
    maior x/d (0,45) dão 0,85·1,786·20·0,8·0,45·5,9·(5,9 − 0,18·5,9)/100 = 3,1 kN·m. A viga é calculada e não atende."""
    ent = _dois_vaos(0.20, 0.50, ((0.0, 0.20, 0.50), (onde, 0.20, 0.50)), ((0.0, 0.0), (onde, 0.50 - comum)))
    xs = tuple(i * 0.25 for i in range(41))
    ms = tuple(7.5 * x * (5 - x) - 9 * x if x <= 5 else 7.5 * (x - 5) * (10 - x) - 9 * (10 - x) for x in xs)
    res = _res(ent, xs, ms)
    arm = am.armar_viga(res, am.ParametrosArmacao())
    assert any("concreto comum" in t for t in am.sem_barra(arm.barras, res))
    if onde == 5.25:
        assert any("concreto comum" in a for a in res.avisos)


def test_barra_reta_segue_no_trecho_largo_nas_camadas_do_estreito():
    """14/40 que passa a 40/40 em 3 m, 4 ø16 retos embaixo, em 3,60 m (40 cm de largura): as barras vêm em 2 + 2 do trecho de 14, com o
    centro (1,6 + 2,0)/2 = 1,8 cm acima da 1ª camada. F = 349,7 kN, 0,8x = 5,76, d = 40 − 4,3 − 1,8 = 33,9: 349,7·(0,339 − 0,0288) =
    108,5 kN·m; numa camada só seriam 114,8."""
    ent = _dois_vaos(0.14, 0.40, ((0.0, 0.14, 0.40), (3.0, 0.40, 0.40)))
    res = _res(ent, (0.0, 2.5, 5.0, 7.5, 10.0), (0.0, 30.0, -40.0, 30.0, 0.0))
    b = replace(_barra(4, 16.0, 0.0, 9.0, desc="positivo do vão 1 (até os apoios)"), face=am.INFERIOR)
    n = am._n_equivalente([b], am.INFERIOR, 3.6, res.parametros.phi_long, fator=am._fator_da_altura(res, True))
    assert 0.90 * 108.5 <= am._cap_equivalente(am.capacidade(res), am.INFERIOR, n, (0, 0.0), 3.6) <= 108.6


def test_altura_que_muda_longe_do_pilar_nao_da_aviso_falso():
    """A V114 da OBRA-3 em pequeno: 3 ø20 sobre o P2, com 80 cm nas duas faces."""
    ent = _dois_vaos(0.14, 0.80, ((0.0, 0.14, 0.45), (2.0, 0.14, 0.80)))
    res = _res(ent, (0.0, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0), (0.0, 10.0, 5.0, 0.0, -242.62, 0.0, 0.0), fck=40.0)
    par, x = am.ParametrosArmacao(), 4.7
    barras = [_barra(3, 20.0, 1.0, 9.0, mrd=90.0)]
    f = 3 * math.pi * 50 / 1.15
    y = f / (0.85 * 4.0 / 1.4 * 14)
    mao = {h: f * (h - 4.5 - 4 / 3 - y / 2) / 100 for h in (80, 45)}
    assert mao[80] == pytest.approx(279, abs=1) and mao[45] == pytest.approx(136, abs=1)
    n = 3 * 20 ** 2 / res.parametros.phi_long ** 2
    mrd = am._cap_equivalente(am.capacidade(res, par), am.SUPERIOR, n, (0, 0.0), x)
    assert 242.62 < mrd == pytest.approx(mao[80], rel=0.03)
    faltas = [d for d in am.descobertos(barras, res, par, final=True) if d[0] == am.SUPERIOR]
    assert not [d for d in faltas if d[1] < 5.2 and d[2] > 4.8]


def test_viga_de_secao_unica_nao_muda():
    ent = _dois_vaos(0.14, 0.50)
    res = _res(ent, (0.0, 2.5, 5.0, 7.5, 10.0), (0.0, 30.0, -60.0, 30.0, 0.0))
    assert am._fator_da_altura(res) is None and am._fator_da_altura(res, final=True) is None
    assert not hasattr(am._lb_porta(res), "das_pontas")
    cap = am.capacidade(res)
    assert cap(am.SUPERIOR, 3, (0, 0.0), 4.0) == cap(am.SUPERIOR, 3, (0, 0.0))
