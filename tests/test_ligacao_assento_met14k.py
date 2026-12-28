"""MET.14k: viga apoiada em assento no pilar e viga por cima do apoio (D-3357 a D-3359). Oráculos à mão nas docstrings: equilíbrio, charneira plástica da aba do assento,
binário dos dois cordões da chapa e a geometria do que encosta em quê."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import concordancia
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = "W 310 × 38,7", "W 250 × 73,0"
A = ass.Assento
ARRANJOS = {
    "cantoneira parafusada": (lt.ASSENTO, A(), lt.MESA), "cantoneira soldada": (lt.ASSENTO, A(soldada=True, trava=ass.SOLDADA), lt.MESA),
    "cantoneira na alma": (lt.ASSENTO, A(), lt.ALMA), "console": (lt.ASSENTO, A(como=ass.CONSOLE), lt.MESA),
    "console de duas nervuras": (lt.ASSENTO, A(como=ass.CONSOLE, nervuras=2, enrijecedor=1), lt.MESA), "console em I": (lt.ASSENTO, A(como=ass.CONSOLE, mesa_baixo=1), lt.MESA),
    "chapa grossa": (lt.ASSENTO, A(como=ass.CHAPA), lt.MESA), "chapa entre as mesas": (lt.ASSENTO, A(como=ass.CHAPA, nas_mesas=True), lt.ALMA),
    "topo do pilar": (lt.SOBRE, A(enrijecedor=1), lt.NO_TOPO), "topo do pilar girado": (lt.SOBRE, A(girado=True, segue=False, enrijecedor=1), lt.NO_TOPO),
    "sobre outra viga": (lt.SOBRE, A(), lt.NA_MESA_DA_VIGA), "sobre outra viga, com calço": (lt.SOBRE, A(calco=True, enrijecedor=1), lt.NA_MESA_DA_VIGA)}


def _b(perfil: str, nome: str) -> lt.Barra:
    return lt.Barra(nome, se.secao(perfil), ACO)


def _p(qual: str, *caso, viga: str = VIGA, pilar: str = PILAR, **k) -> lt.Parametros:
    tipo, q, apoio = ARRANJOS[qual]
    p = lt.sugerir(tipo, _b(viga, "Viga"), _b(pilar, "Pilar"), apoio=apoio, assento=replace(q, **k))
    seis = caso[:6] or (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)
    p.casos = {"A": (*seis, *(caso[6:] or (0.0,) * 3)) if tipo == lt.SOBRE and p.assento.segue else seis}
    return p


def _calcular(p: lt.Parametros, media: float | None = None) -> lm.Resultado:
    g = lt.montar(p)
    g.flambagem = 0
    for s in g.soldas:
        s.media = media or s.media
    return lm.calcular(g, rigidez=False)


def _presos(r: lm.Resultado, em: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """kN e kN·m das reações do apoio, no ponto `em`."""
    f = r.casos[0].reacoes.reshape(-1, 6)
    return f[:, :3].sum(axis=0), (np.cross(r.nos - em, f[:, :3]) + f[:, 3:]).sum(axis=0)


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("qual,viga,pilar", [(q, *b) for q in ARRANJOS for b in ((VIGA, PILAR), ("W 150 × 18,0", "HP 200 × 53,0"), ("W 530 × 66,0", "W 310 × 97,0"))
                                             if not (q.endswith("na alma") and b[0] == "W 530 × 66,0")])      # a W 530 não cabe entre as mesas do pilar
def test_a_medida_de_partida_monta_e_cumpre_as_distancias(qual, viga, pilar):
    g = lt.montar(_p(qual, viga=viga, pilar=pilar))
    lm.malhar(g)
    assert [f"{v.elemento}: {v.conferencia.titulo}" for v in lm._disposicao(g) if not v.conferencia.ok] == []


@pytest.mark.parametrize("qual", ["cantoneira parafusada", "console", "chapa grossa", "topo do pilar", "sobre outra viga, com calço"])
def test_o_assento_encosta_por_baixo_da_viga(qual):
    """A face de cima do assento (meio da chapa + t/2) fica na de baixo da viga: z = −310/2 = −155 mm."""
    p = _p(qual)
    g = lt.montar(p)
    de, para = g.contatos[0] if p.tipo == lt.SOBRE else next(c for c in g.contatos if c[0] == "Viga mesa inferior")
    assert de == "Viga mesa inferior"
    z = {float(round(c[2], 9)) for a in g.peca(para).poligonos for c in a}
    assert len(z) == 1 and z.pop() + g.peca(para).t / 2 == pytest.approx(-0.155, abs=1e-6)


def test_o_ponto_da_reacao():
    """Cantoneira: meio do contato, de 10 a 127 mm da face, 68,5 mm. Console: 0,8 da projeção, 0,8·100 = 80 mm, como no assento enrijecido do AISC."""
    assert ass.apoio_x(_p("cantoneira parafusada")) == pytest.approx((10 + 127) / 2)
    assert ass.apoio_x(_p("console")) == pytest.approx(80)


# --- o equilíbrio -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("qual,e", [("cantoneira soldada", 68.5), ("console", 80.0), ("chapa grossa", 45.0)])
def test_o_pilar_recebe_a_reacao_no_ponto_de_apoio(qual, e):
    """40 kN para baixo, abaixo do que cada assento leva sozinho, a `e` da face da mesa (253/2 = 126,5 mm do eixo): o pilar devolve 40 kN e, na face, 40·e. O sinal:
    r × F = e·X × 40·Z = −40e·Y, e a reação, o contrário."""
    p = _p(qual, 0, 0, -40, 0, 0, 0)
    f, m = _presos(_calcular(p), np.array([p.pilar.secao.h / 2, 0.0, 0.0]))
    assert f == pytest.approx([0, 0, 40], abs=0.05)
    assert abs(m[1]) == pytest.approx(40 * e / 1000, abs=0.02)
    assert abs(m[0]) < 0.02 and abs(m[2]) < 0.02


def test_a_viga_que_segue_soma_as_duas_reacoes():
    """60 kN de um lado e 40 do outro, com 25 kN·m de momento de cada lado: o apoio recebe 100 kN, e os momentos se anulam pela viga."""
    r = _calcular(_p("sobre outra viga", 0, 0, -60, 0, 25, 0, 0, -40, 25))
    f, m = _presos(r, np.zeros(3))
    assert f == pytest.approx([0, 0, 100], abs=0.05) and np.abs(m).max() < 0.05
    assert r.casos[0].contato == pytest.approx(100, rel=0.05)


def test_o_momento_que_sobra_vai_para_o_topo_do_pilar():
    """Os lados com 25 e 15 kN·m: sobram 10 kN·m, que a tampa leva ao pilar."""
    f, m = _presos(_calcular(_p("topo do pilar", 0, 0, -60, 0, 25, 0, 0, -60, 15)), np.zeros(3))
    assert f == pytest.approx([0, 0, 120], abs=0.05) and abs(m[1]) == pytest.approx(10, abs=0.05)


def test_o_arrancamento_passa_pelos_parafusos():
    """20 kN para cima de cada lado, sobre outra viga: quatro parafusos, 40/4 = 10 kN em cada um, mais o que a alavanca da mesa soma."""
    r = _calcular(_p("sobre outra viga", 0, 0, 20, 0, 0, 0, 0, 20, 0))
    t = [b.tracao for b in r.casos[0].parafusos.values()]
    assert len(t) == 4 and max(t) == pytest.approx(min(t), rel=0.02)
    assert sum(t) - r.casos[0].contato == pytest.approx(40, rel=0.01)


# --- a resistência ----------------------------------------------------------------------------------------------------------
def test_a_aba_do_assento_dobra_na_charneira():
    """Cantoneira soldada pelas bordas, L 127 × 16, 160 mm, sem trava. Mp = 345/1,1·160·16²/4 = 3,21 kN·m. Com a reação a 68,5 mm da face, a charneira na quina, no meio da
    outra aba (68,5 − 8 = 60,5 mm), dá 53,1 kN; no fim do raio de concordância de 11 mm, como no AISC Manual, parte 10 (68,5 − 16 − 11 = 41,5 mm), 77,4 kN. O modelo não tem
    o raio, então o limite fica entre as duas, perto da primeira."""
    mp = 345 / 1.1 * 160 * 16**2 / 4 / 1e6
    r = _calcular(_p("cantoneira soldada", 0, 0, -110, 0, 0, 0, trava=ass.SEM))
    limite = 110 * r.casos[0].fator
    assert mp / 0.0605 == pytest.approx(53.1, abs=0.1) and mp / 0.0415 == pytest.approx(77.4, abs=0.2)
    assert mp / 0.0605 < limite < 1.12 * mp / 0.0605
    assert not r.ok


def test_os_dois_cordoes_da_chapa_grossa_formam_o_binario():
    """Chapa de 37,5 mm com 100 kN a 45 mm da face, sem trava: cada cordão leva 100/2 = 50 kN em pé e, deitados, 4,5 kN·m
    entre os meios das gargantas, 37,5 + 6/√2 = 41,7 mm: 108 kN. √(50² + 108²) = 119 kN."""
    r = _calcular(_p("chapa grossa", 0, 0, -100, 0, 0, 0, trava=ass.SEM), media=1.0)
    for onde in ("por baixo", "por cima"):
        assert r.casos[0].soldas[f"{ass.CHAPA_DO_ASSENTO}, no pilar, {onde}"].forca == pytest.approx(119, rel=0.02)


def test_a_viga_apoiada_nao_tem_rigidez_de_ligacao():
    r = lm.calcular(lt.montar(_p("sobre outra viga", 0, 0, -60, 0, 25, 0, 0, -60, 25)))
    assert not r.casos[0].rigidez


# --- o que não se monta -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("qual,muda,porque", [
    ("cantoneira parafusada", dict(projecao=45.0), "menos de 40 mm"), ("chapa grossa", {}, "cordão de cima"), ("console", dict(nervuras=3), "uma nervura ou duas"),
    ("topo do pilar girado", dict(sobra=20.0), "acaba antes dos parafusos")])
def test_o_que_nao_se_monta_diz_por_que(qual, muda, porque):
    p = _p(qual)
    p = replace(p, folga=5.0 if qual == "chapa grossa" else p.folga, assento=replace(p.assento, **muda))
    with pytest.raises(lm.LigacaoInvalida, match=porque):
        lt.montar(p)


def test_sem_os_esforcos_do_outro_lado_ele_esta_descarregado():
    p = _p("topo do pilar")
    p.casos = {"A": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    assert [e.esforcos["A"][2] for e in lt.montar(p).extremos if not e.preso] == [-60.0, 0.0]


# --- guardar, ajustar e o 3D da estrutura -----------------------------------------------------------------------------------
@pytest.mark.parametrize("qual", ARRANJOS)
def test_a_ligacao_guardada_volta_igual(qual):
    p = _p(qual)
    volta = lgd.ler(lgd.guardar(p))
    assert volta.assento == p.assento and volta.furos == p.furos and volta.furos_mesa.posicoes == p.furos_mesa.posicoes and volta.casos == p.casos


def test_os_raios_das_cantoneiras_vao_ao_3d():
    raios = concordancia.da_ligacao(_p("cantoneira parafusada"))
    assert {ass.ASSENTO, ass.TRAVA} <= set(raios)


def test_o_ajuste_engrossa_a_aba_que_dobra():
    """130 kN na cantoneira de 16 mm, que dobra perto de 57: M cresce com t², 16·√(130/57) ≈ 24 mm. Passa sem mexer nas outras medidas da viga."""
    a = aj.ajustar(_p("cantoneira soldada", 0, 0, -130, 0, 0, 0, trava=ass.SEM), 5.0, 6.0)
    assert a.ok, a.motivo
    assert a.parametros.t_chapa == pytest.approx(25.0, abs=3)
    assert ass.ASSENTO in {m.o_que for m in a.mudancas}


def test_a_viga_sobre_o_apoio_ainda_nao_se_importa():
    """O assento se importa desde a MET.14k3; a viga sobre o apoio espera o nó dela no projeto (MET.14k5)."""
    with pytest.raises(il.NaoVaiAo3D, match="ainda não tem macro"):
        il.parametros(_p("topo do pilar"))
    assert il.parametros(_p("cantoneira parafusada"))["projecao"] == _p("cantoneira parafusada").assento.projecao


def test_o_cordao_de_cima_afasta_a_viga():
    """`com_folga` leva os furos, o assento e o enrijecedor juntos: o apoio na viga não muda."""
    p = _p("chapa grossa")
    q = ass.com_folga(p, p.folga + 5)
    assert q.assento.projecao - q.folga == p.assento.projecao - p.folga and q.furos.posicoes[0][0] == p.furos.posicoes[0][0] + 5
    assert math.isclose(ass.apoio_x(q), ass.apoio_x(p) + 5)


@pytest.mark.parametrize("trava", [ass.PARAFUSADA, ass.SOLDADA])
def test_a_trava_nao_conta_na_resistencia(trava):
    """De partida o assento resiste sozinho: o limite com a trava é o mesmo de quem não a tem, e ela não leva força (AISC Manual, parte 10). Marcada, passa a ajudar."""
    limite = lambda **k: _calcular(_p("cantoneira soldada", 0, 0, -110, 0, 0, 0, **k))  # noqa: E731
    so, com, conta = limite(trava=ass.SEM), limite(trava=trava), limite(trava=trava, trava_conta=True)
    assert com.casos[0].fator == pytest.approx(so.casos[0].fator, rel=0.03)
    assert conta.casos[0].fator > 1.3 * so.casos[0].fator
    parafusos, soldas = ({n: f for n, f in getattr(r.casos[0], q).items() if n in de} for r, q, de in (
        (com, "parafusos", [b.nome for b in com.ligacao.parafusos if set(b.pecas) & set(com.ligacao.sem_carga)]),
        (com, "soldas", [s.nome for s in com.ligacao.soldas if s.de in com.ligacao.sem_carga])))
    assert parafusos or soldas
    assert max([max(f.tracao, f.corte) for f in parafusos.values()] + [f.forca for f in soldas.values()]) < 0.5


def test_a_trava_que_acompanha_a_folga_tem_aba_comercial():
    for trava in (ass.PARAFUSADA, ass.SOLDADA):
        q = ass.com_folga(_p("chapa grossa", trava=trava), 25)
        assert q.assento.trava_aba in lt.ABAS_COMERCIAIS
        lm.malhar(lt.montar(q))


@pytest.mark.parametrize("viga,pilar", [("W 610 × 101,0", "W 310 × 97,0"), ("HP 250 × 62,0", "W 310 × 97,0")])
def test_a_trava_soldada_aceita_a_perna_sugerida(viga, pilar):
    """Na borda da cantoneira a perna vai até t − 1,5 mm (6.2.6.2.2)."""
    p = _p("console", viga=viga, pilar=pilar, trava=ass.SOLDADA)
    assert math.sqrt(2) * p.solda_alma <= p.assento.trava_t - 1.5 + 0.05
