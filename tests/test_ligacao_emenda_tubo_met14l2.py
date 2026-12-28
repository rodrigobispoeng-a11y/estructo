"""MET.14l2: emenda de pilar em viga caixão ou tubo retangular (D-4273 e D-4274). Oráculos à mão nas docstrings: equilíbrio entre o contato e as chapas, corte por parafuso,
tensão elástica na solda de topo (NBR 8800:2024, 6.2.5, Tabela 9) e o momento da troca de plano médio."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_emenda_tubo as et
from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import parede_do_tubo as pt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
TQ = "TQ 200 × 8,00"


def _pilar(cima: str = TQ, baixo: str = "", casos: dict | None = None, **k) -> lt.Parametros:
    p = lt.sugerir(lt.EMENDA_PILAR, lt.Barra("Pilar de cima", se.secao(cima), ACO), lt.Barra("Pilar de baixo", se.secao(baixo or cima), ACO), emenda=em.Emenda(**k))
    p.casos = casos or {"C": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0)}
    return p


def _calcular(p: lt.Parametros) -> lm.Resultado:
    g = lt.montar(p)
    g.flambagem = 0
    return lm.calcular(g, rigidez=False)


JEITOS = [{"como": et.CAIXA}, {"como": et.CAIXA, "encostadas": False}, {"como": et.OBRA}, {"como": et.OBRA, "etapa": et.MONTAGEM},
          {"como": et.OBRA, "etapa": et.MONTAGEM, "faces": 4}, {"como": em.CHAPAS}]


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil", ["TQ 150 × 6,30", TQ, "TR 300 × 150 × 12,50"])
@pytest.mark.parametrize("como", JEITOS)
def test_a_medida_de_partida_monta_e_cumpre_as_distancias(perfil, como):
    g = lt.montar(_pilar(perfil, **como))
    lm.malhar(g)
    assert [f"{v.elemento}: {v.conferencia.titulo}" for v in lm._disposicao(g) if not v.conferencia.ok] == []


def test_a_parede_esbelta_sob_a_orelha_nao_atende():
    """NBR 16239, 6.5.1.2: seção compacta. TR 300 × 150 em aço de 345 MPa: t ≥ 300/(1,12·√(200000/345) + 4) = 300/30,97 = 9,69 mm; o de 9,5 não chega."""
    g = lt.montar(_pilar("TR 300 × 150 × 9,50", como=et.OBRA, etapa=et.MONTAGEM))
    v = [v.conferencia for v in lm._disposicao(g) if v.conferencia.titulo == pt.ESBELTEZ]
    assert len(v) == 4 and all(not c.ok and c.rd == pytest.approx(9.69, abs=0.01) for c in v)


def test_o_pilar_fica_em_pe_com_o_de_cima_carregado():
    g = lt.montar(_pilar(como=et.CAIXA))
    cima, baixo = (next(e for e in g.extremos if e.barra == n) for n in ("Pilar de cima", "Pilar de baixo"))
    assert not cima.preso and baixo.preso and cima.origem[2] > 0 > baixo.origem[2]
    direita = np.concatenate(g.peca("Pilar de cima mesa superior").poligonos)
    assert direita[:, 0].mean() == pytest.approx((0.200 - 0.008) / 2, abs=1e-6)
    # as chapas encostam por fora: 100 + 9,5/2 (a de partida: 1,2 · 8 = 9,6, na série 9,5 ou a seguinte)
    chapa = g.peca("Chapa, direita")
    assert chapa.poligonos[0][:, 0].mean() == pytest.approx(0.100 + chapa.t / 2, abs=1e-6)


@pytest.mark.parametrize("cima,baixo,como,texto", [
    ("TQ 150 × 8,00", TQ, {"como": et.CAIXA}, "medidas de fora diferentes"), ("TQ 150 × 8,00", TQ, {"como": et.OBRA}, "medidas de fora diferentes"),
    (TQ, "", {"como": em.TALAS}, "não tem acesso por dentro"), (TQ, "W 200 × 46,1", {"como": em.CHAPAS}, "entre dois tubos retangulares"),
    ("W 200 × 46,1", "", {"como": et.CAIXA}, "da emenda de tubo retangular")])
def test_o_que_a_emenda_de_tubo_recusa(cima, baixo, como, texto):
    p = _pilar(cima, baixo, **como)
    p.emenda.como = como["como"]                            # a medida de partida troca as talas pelas chapas nas faces
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


@pytest.mark.parametrize("mexe,texto", [(lambda p: setattr(p, "placa_y", 190.0), "não cabe com a solda na parte plana"), (lambda p: setattr(p, "cobre", 20.0), "pelo menos 40 mm"),
                                        (lambda p: setattr(p, "furos", lt.Furacao(15.9)), "nas quatro faces")])
def test_o_que_as_chapas_das_faces_recusam(mexe, texto):
    p = _pilar(como=et.CAIXA)
    mexe(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


def test_nas_chapas_de_topo_nao_ha_parafuso_dentro_do_tubo():
    p = _pilar(como=em.CHAPAS)
    p.furos.posicoes = [(-50.0, 0.0), (50.0, 0.0)]
    with pytest.raises(lm.LigacaoInvalida, match="cai dentro do tubo"):
        lt.montar(p)


# --- chapas nas quatro faces ----------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def caixa() -> lm.Resultado:
    return _calcular(_pilar(como=et.CAIXA, casos={"C": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0), "T": (160.0, 0.0, 0.0, 0.0, 0.0, 0.0)}))


def test_na_compressao_o_contato_leva_quase_tudo_igual_nas_quatro_faces(caixa):
    c = caixa.casos[0]
    assert c.fator == pytest.approx(1.0) and 0.90 * 300 < sum(c.encostos.values()) <= 300.5
    assert max(c.encostos.values()) == pytest.approx(min(c.encostos.values()), rel=0.02)


def test_na_tracao_os_parafusos_do_pilar_de_cima_levam_tudo(caixa):
    """160 kN em 16 parafusos iguais, 4 em cada face, num plano de corte: 10 kN em média, e a soma fecha."""
    c = caixa.casos[1]
    cortes = [x.corte for x in c.parafusos.values()]
    assert sum(c.encostos.values()) == 0.0 and len(cortes) == 16
    assert sum(cortes) == pytest.approx(160.0, rel=0.03)


def test_o_cordao_na_parede_do_tubo_nao_ganha_com_o_angulo(caixa):
    """NBR 16239, 6.1.5.5: Rd = 0,6·fw·a·lw/γw2, sem o 1 + 0,5·sen^1,5 θ, também no cordão de baixo, atravessado."""
    s = next(s for s in caixa.ligacao.soldas if s.nome == "Chapa, direita, embaixo")
    v = next(v.conferencia for v in caixa.verificacoes if v.elemento == s.nome and v.caso == "T" and v.conferencia.titulo == "Solda de filete")
    assert v.rd == pytest.approx(0.6 * s.fw * s.garganta * caixa.casos[1].soldas[s.nome].trecho / 1.35 / 1e3)


# --- solda de topo --------------------------------------------------------------------------------------------------------
def _topo(r: lm.Resultado, caso: str) -> dict[str, float]:
    return {v.elemento: v.conferencia.aproveitamento for v in r.verificacoes if v.caso == caso and v.conferencia.item == "6.2.5"}


def test_a_solda_de_topo_com_paredes_iguais_e_a_tensao_do_tubo():
    """N = −300 kN e My = 40 kN·m no TQ 200 × 8: σ = N/A + M/W, sobre 345/1,1 = 313,6 MPa. V = 60 kN, com o raio de 16 mm: na parte plana, de 168 mm (5.4.3.2),
    τ = 60/(2·168·8) = 22,3 MPa, mais que no meio da alma, V·S/(I·2t) ≈ 1,5·60/(2·200·8)·0,8 = 21 MPa."""
    s = se.secao(TQ)
    r = _calcular(_pilar(como=et.OBRA, casos={"NM": (-300.0, 0.0, 0.0, 0.0, 40.0, 0.0), "V": (0.0, 0.0, 60.0, 0.0, 0.0, 0.0)}))
    sigma = (300 / s.area + 40 / s.wx) / 1000
    assert list(_topo(r, "NM").values()) == pytest.approx([sigma / (345 / 1.1)] * 2)
    assert list(_topo(r, "V").values()) == pytest.approx([math.sqrt(3) * 60e3 / (2 * 168 * 8) / (345 / 1.1)] * 2)
    assert r.ok and not r.ligacao.parafusos


TR = "TR 300 × 150 × 12,50"


@pytest.mark.parametrize("esforcos,sigma,tau", [
    ((0.0, 0.0, 0.0, 0.0, 60.0, 0.0), "wx", 0.0), ((0.0, 0.0, 0.0, 0.0, 0.0, 60.0), "wy", 0.0),
    ((0.0, 470.5, 0.0, 0.0, 0.0, 0.0), "", 188.2), ((0.0, 0.0, 400.0, 0.0, 0.0, 0.0), "", 67.1), ((0.0, 0.0, 0.0, 40.0, 0.0, 0.0), "", 40.47)])
def test_a_solda_de_topo_no_tubo_retangular_distingue_os_dois_lados(esforcos, sigma, tau):
    """TR 300 × 150 × 12,5, raio 25: My flete em torno do eixo forte e Mz, do fraco. Vy só pega as paredes de 150: 470,5/(2·100·12,5) = 188,2 MPa, em que a 5.4.3.2 já
    esgota a força (0,6·fy/1,1). Vz pega as de 300: 400/(2·250·12,5) = 64 MPa na parte plana; no meio da alma, com cantos vivos na linha média (287,5 × 137,5):
    S = 137,5·12,5·143,75 + 2·12,5·143,75²/2 = 505.371 mm³, I = 2·12,5·287,5³/12 + 2·137,5·12,5·143,75² = 120,54·10⁶ mm⁴, τ = V·S/(I·25) = 67,1 MPa.
    Mx: Bredt, 40·10⁶/(2·287,5·137,5·12,5) = 40,47 MPa."""
    s = se.secao(TR)
    conta = 60.0 / getattr(s, sigma) / 1000 if sigma else math.sqrt(3) * tau
    a = _topo(_calcular(_pilar(TR, como=et.OBRA, casos={"E": esforcos})), "E")
    assert list(a.values()) == pytest.approx([conta / (345 / 1.1)] * 2, rel=0.02 if esforcos[2] else 1e-3)


def test_a_malha_da_emenda_pronta_confirma_a_tensao():
    """Com N só, a tensão é a mesma em todo o tubo: 300 kN na área da malha, de cantos vivos, 4·(200 − 8)·8 = 6144 mm², dá 48,8 MPa."""
    r = _calcular(_pilar(como=et.OBRA))
    assert float(np.median(r.casos[0].von_mises)) == pytest.approx(300e3 / 6144, rel=0.03)


def test_a_troca_de_espessura_dobra_a_parede():
    """8 sobre 12,5 mm faceados por fora: e = (12,5 − 8)/2 = 2,25 mm. Na parede de 8, com u = σ/fyd, a força n = u·np e o momento n·e = 4·u·(e/t)·mp no plástico
    da chapa, (u/a)² + 4·(u/a)·(2,25/8) = 1. Com N que dá u = 0,4: a² − 0,45·a − 0,16 = 0, a = 0,6837."""
    s = se.secao(TQ)
    n = 0.4 * s.area * 1000 * 345 / 1.1
    a = _topo(_calcular(_pilar(TQ, "TQ 200 × 12,50", {"N": (-n, 0.0, 0.0, 0.0, 0.0, 0.0)}, como=et.OBRA)), "N")
    assert a["Pilar de cima"] == pytest.approx(0.6837, abs=1e-3)
    assert a["Pilar de baixo"] < a["Pilar de cima"]


# --- as orelhas -----------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def orelhas() -> lm.Resultado:
    return _calcular(_pilar(como=et.OBRA, etapa=et.MONTAGEM, casos={"C": (-20.0, 0.0, 0.0, 0.0, 0.0, 0.0), "M": (0.0, 0.0, 0.0, 0.0, 3.0, 0.0)}))


def _por_orelha(r: lm.Resultado, caso: int) -> dict[str, np.ndarray]:
    return {n: sum(x.no_furo[n] for x in r.casos[caso].parafusos.values() if n in x.no_furo) for n in (p.nome for p in r.ligacao.pecas if p.nome.startswith("Orelha em cima"))}


def test_as_orelhas_levam_todo_o_peso_antes_da_solda(orelhas):
    """20 kN em duas orelhas iguais: 10 kN em cada uma, ao longo do pilar."""
    assert {n: round(abs(float(f[2])), 1) for n, f in _por_orelha(orelhas, 0).items()} == {n: pytest.approx(10.0, abs=0.3) for n in _por_orelha(orelhas, 0)}


def test_o_momento_vira_binario_entre_as_orelhas(orelhas):
    """My = 3 kN·m. Os centros dos grupos de parafusos estão a 100 + a de cada lado do eixo, com a a linha dos furos: a força de cada orelha fica entre 3/(2·(100 + a)) e
    3/0,200, o braço até a face, porque as chapas também levam momento."""
    a = orelhas.ligacao
    linha = max(abs(float(b.centro[0])) for b in a.parafusos)
    f = [abs(float(x[2])) for x in _por_orelha(orelhas, 1).values()]
    assert f[0] == pytest.approx(f[1], rel=0.02) and 0.85 * 3 / (2 * linha) < f[0] < 3 / 0.200


def test_a_parede_do_tubo_sob_a_orelha_se_confere(orelhas):
    """O momento da orelha na parede é o da força dos parafusos em volta do meio da solda. Com 10 kN na linha dos furos, a `a` da face, não passa de 10·a."""
    v = [v.conferencia for v in orelhas.verificacoes if v.conferencia.titulo == pt.FLEXAO and v.caso == "C"]
    linha = max(abs(float(b.centro[0])) for b in orelhas.ligacao.parafusos) - 0.100
    m = [next(x.valor for x in c.passos if x.simbolo == "M") for c in v]
    assert len(v) == 4 and all(0.02 * linha < x < 10.3 * linha for x in m)


def test_os_dois_filetes_da_orelha_levam_o_momento_que_a_dobra():
    """Vy = 20 kN atravessado às duas orelhas: 10 kN em cada, no plano do meio da emenda. Cada orelha dobra em torno do pé, e o momento vira um par de forças nos dois
    filetes, a t + a (9,5 + 3,5 = 13 mm) um do outro. Só com a força ao longo da face, os cordões de 130 mm teriam 10/2/130 = 0,038 kN/mm; o par soma muito mais."""
    r = _calcular(_pilar(como=et.OBRA, etapa=et.MONTAGEM, casos={"V": (0.0, 20.0, 0.0, 0.0, 0.0, 0.0)}))
    pior = max(x.forca / x.trecho for n, x in r.casos[0].soldas.items() if n.startswith("Orelha"))
    assert pior > 5 * 10 / 2 / 130


@pytest.mark.parametrize("escolha,faces", [({"nas_mesas": False}, {"frente", "trás"}), ({"faces": 4}, {"frente", "trás", "direita", "esquerda"})])
def test_o_momento_no_outro_eixo_vai_as_orelhas_da_frente_e_de_tras(escolha, faces):
    """Mz = 3 kN·m no TR 300 × 150: o braço até as orelhas das paredes da frente e de trás é meio lado de 150 mais a linha dos furos."""
    r = _calcular(_pilar(TR, como=et.OBRA, etapa=et.MONTAGEM, casos={"M": (0.0, 0.0, 0.0, 0.0, 0.0, 3.0)}, **escolha))
    f = {n.split(", ")[1]: float(x[2]) for n, x in _por_orelha(r, 0).items()}
    linha = max(abs(float(b.centro[1])) for b in r.ligacao.parafusos)
    assert set(f) == faces and f["frente"] == pytest.approx(-f["trás"], rel=0.02)
    assert (0.85 if len(faces) == 2 else 0.5) * 3 / (2 * linha) < abs(f["frente"]) < 3 / 0.150


def test_o_corte_livre_encurta_o_trecho_soldado_da_parede():
    g = lt.montar(_pilar(como=et.OBRA, etapa=et.MONTAGEM))
    q, nome = g.da_norma[0], "Orelha em cima, direita"
    inteiro = q.soldado(g, nome)[0]
    g.soldas = [replace(s, b=s.a + 0.7 * (s.b - s.a)) if s.de == nome else s for s in g.soldas]
    assert inteiro == pytest.approx(1000 * np.ptp(g.peca(nome).poligonos[0][:, 2])) and q._parede(g, nome).comprimento == pytest.approx(0.7 * inteiro)


def test_a_orelha_sem_cordao_nenhum_e_recusada():
    g = lt.montar(_pilar(como=et.OBRA, etapa=et.MONTAGEM))
    nome = "Orelha em cima, direita"
    g.soldas = [s for s in g.soldas if s.de != nome]
    with pytest.raises(lm.LigacaoInvalida, match="tirou toda a solda"):
        g.da_norma[0].soldado(g, nome)


@pytest.mark.parametrize("campo,valor,texto", [("recuo", 2.0, "pelo menos 20 mm"), ("recuo", -5.0, "pelo menos 20 mm"), ("faces", 3, "nas quatro"), ("largura_chapa", 25.0, "para caber o parafuso")])
def test_o_que_as_orelhas_recusam(campo, valor, texto):
    p = _pilar(como=et.OBRA, etapa=et.MONTAGEM)
    setattr(p if campo == "largura_chapa" else p.emenda, campo, valor)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


# --- arquivo --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("como", JEITOS)
def test_guarda_e_le_de_volta(como):
    p = _pilar(**como)
    assert lgd.ler(lgd.guardar(p)) == p


def test_a_emenda_ja_guardada_nao_muda_de_assinatura():
    p = lt.sugerir(lt.EMENDA_PILAR, lt.Barra("a", se.secao("W 200 × 46,1"), ACO), lt.Barra("b", se.secao("W 200 × 46,1"), ACO), emenda=em.Emenda())
    assert set(lgd.guardar(p)["emenda"]) == {"como", "mesas", "t_dentro", "encostadas", "alinhado", "alma", "barra"}
