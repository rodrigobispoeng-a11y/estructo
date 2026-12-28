"""AS.9u7: a flecha de lado e o movimento no alto da borda dos vãos, com a força horizontal em serviço (D-4045).

Oráculos à mão no piso de `test_forca_na_borda_dos_vaos_as9u6`: 1 kN/m sem γ a 1,4495 m do eixo do W 410 × 38,8, T1 de 2 m toda carregada e B1 de 6 m carregada dos 2 aos 4 m."""
import math

import pytest

from estructo.aco import forca_na_borda as fb
from estructo.aco import lista_de_perfis as lp
from estructo.aco import torcao_barras as tb
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import Criterio
from tests.test_aberturas_cobertura_as9d import VAO, _cantos, _com_vao
from tests.test_forca_na_borda_dos_vaos_as9u6 import BRACO, GUARDA, W, _k, _piso
from tests.test_ligacao_requadro_as9u import _verificador
from tests.test_macros_metalicas_met20d import _das

E_ACO = 200e6                                # kN/m²


@pytest.fixture(scope="module")
def piso():
    p, e, a = _piso(**GUARDA)
    v, b = _verificador(p, e), _das(e, a)
    return p, v, {n: _k(v, b[n].id) for n in b}


def _de(v, k: int, nome: str, perfil: str = ""):
    return next((q for q in v.peca(k, perfil).verificacoes if q.nome == nome), None)


def test_flecha_de_lado_a_mao(piso):
    """T1: 5 q L⁴/(384 E Iy), com L = 2 m. B1: q em 2c = 2 m no meio de L = 6 m; no meio, q/(E Iy) · (L³·2c/48 − L·(2c)³/96 + (2c)⁴/384), da integração da linha elástica."""
    _p, v, k = piso
    ei = E_ACO * secao(W).iy
    t1, b1 = (_de(v, k[n], fb.FLECHA_DE_LADO) for n in ("T1", "B1"))
    assert t1.solicitante == pytest.approx(5 * 2 ** 4 / (384 * ei) * 1e3, rel=0.01)
    assert b1.solicitante == pytest.approx((6 ** 3 * 2 / 48 - 6 * 2 ** 3 / 96 + 2 ** 4 / 384) / ei * 1e3, rel=0.01)
    assert b1.resistente == pytest.approx(6000 / 350) and b1.ok


def test_o_corrimao_se_move_pela_flecha_e_pelo_giro(piso):
    """Garfo nas pontas: φ no meio = t/GJ · (L²/8 − (1 − 1/cosh(λL/2))/λ²). O corrimão está a 1,4495 m do eixo; o movimento de T1 passa de 2000/250 = 8 mm."""
    _p, v, k = piso
    s, t, comprimento = secao(W), BRACO, 2.0
    lam = math.sqrt(tb.G * s.j / (tb.E * s.cw))
    giro = t / (1e3 * tb.G * s.j) * (comprimento ** 2 / 8 - (1 - 1 / math.cosh(lam * comprimento / 2)) / lam ** 2)
    alto = _de(v, k["T1"], fb.NO_ALTO)
    assert alto.solicitante == pytest.approx(_de(v, k["T1"], fb.FLECHA_DE_LADO).solicitante + giro * BRACO * 1e3, rel=0.01)
    assert alto.resistente == pytest.approx(8.0) and not alto.ok and fb.SE_MOVE in v.peca(k["T1"]).avisos


def test_no_tubo_o_giro_e_o_de_saint_venant(piso):
    """TQ 200 × 6,30 em T1, de meia altura 0,10 m: braço 1,35, φ = t L²/(8 GJ). A flecha de lado acompanha a inércia do perfil novo."""
    _p, v, k = piso
    s = secao("TQ 200 × 6,30")
    alto, lado = (_de(v, k["T1"], nome, "TQ 200 × 6,30") for nome in (fb.NO_ALTO, fb.FLECHA_DE_LADO))
    flecha = 5 * 2 ** 4 / (384 * E_ACO * s.iy)
    assert lado is None or lado.solicitante == pytest.approx(flecha * 1e3, rel=0.01)
    assert alto.solicitante == pytest.approx((flecha + 1.35 * 1.35 * 2 ** 2 / (8 * 1e3 * tb.G * s.j)) * 1e3, rel=0.02) and alto.ok


def test_as_vizinhas_tem_a_flecha_mas_nao_o_alto_da_borda(piso):
    _p, v, _k_ = piso
    k = next(k for k, q in enumerate(v.pecas) if q.rotulo == "M6")
    assert _de(v, k, fb.FLECHA_DE_LADO) is not None and _de(v, k, fb.NO_ALTO) is None


def test_na_cobertura_a_parede_se_move_no_topo_dela():
    """Parede de 0,80 m: a força age a 0,40 da mesa e o movimento é lido a 0,80 + 0,10 do eixo da terça. Limite de lado L/250, o das terças."""
    p, e, _t, c = _com_vao(VAO, borda_esquerda=cj.PAREDE, parede_altura=0.8, parede="Drywall")
    e.vento.v0 = 40.0
    v = _verificador(p, e)
    k = _k(v, _das(e, c)["T1"].id)
    x = v._estacoes[k][1]
    alto, lado = _de(v, k, fb.NO_ALTO), v.na_borda._flecha_de_lado(k)[0]
    assert alto.solicitante == pytest.approx((lado + 0.9 * v.na_borda._giro(k, v.pecas[k], x)).max() * 1e3, rel=1e-6)
    # sem γ, 1,4: a parte que passa de uma metade à outra é antimétrica e não move o meio, que fica com a da força uniforme; a terça a 10 % tira 1 % (cos² α)
    forca, ei = v.na_borda._partes[0].forcas[0].sum() / 1.4, E_ACO * secao(v.pecas[k].perfil).iy
    assert lado[len(x) // 2] == pytest.approx(5 / 384 * forca * 2 ** 3 / ei / 1.01, rel=0.006)


def test_sem_forca_ou_com_o_piso_segurando_nada_aparece():
    for valores in ({"guarda_horizontal": 0.0}, {"piso_segura": True}):
        p, e, _a = _piso(**GUARDA, **valores)
        assert not {q.nome for x in _verificador(p, e).resultado().perfis for q in x.verificacoes} & {fb.FLECHA_DE_LADO, fb.NO_ALTO}


def test_na_lista_de_perfis_conta_como_flecha(piso):
    from estructo.modelo import perfis_metalicos as pf
    _p, v, k = piso
    linha = lp._do_perfil(v, [k["T1"]], pf.perfil(W))
    assert linha.flecha == pytest.approx(_de(v, k["T1"], fb.NO_ALTO).aproveitamento) and linha.resistencia < 1


def test_o_limite_e_criterio():
    p, e, a = _piso(**GUARDA)
    p.criterios[:] = [c for c in p.criterios if c.chave != "metalicas_movimento_na_borda"] + [Criterio("metalicas_movimento_na_borda", 125.0, "edifício", e.id)]
    v = _verificador(p, e)
    assert _de(v, _k(v, _das(e, a)["T1"].id), fb.NO_ALTO).resistente == pytest.approx(16.0)


def test_o_barrote_que_sobe_com_a_agua_usa_a_altura_no_mesmo_ponto():
    """O barrote de 3 m sobe 0,30 m; o corrimão sobe com ele e fica a 1,10 + 0,10 do eixo em toda parte."""
    p, e, _t, c = _com_vao(VAO, borda_baixo=cj.GUARDA_CORPO_NA_BORDA)
    v = _verificador(p, e)
    ident = _das(e, c)["B1"].id
    k = _k(v, ident) if v.na_borda.na_peca(ident) else _k(v, _das(e, c)["B2"].id)
    x = v._estacoes[k][1]
    movimento = v.na_borda._flecha_de_lado(k)[0] + 1.20 * v.na_borda._giro(k, v.pecas[k], x)
    assert _de(v, k, fb.NO_ALTO).solicitante == pytest.approx(movimento.max() * 1e3, rel=1e-3)


def test_na_terca_com_transpasse_cada_vao_tem_o_limite_dele():
    """Três vãos de 5 m numa peça só: 5000/250 = 20 mm, e não 15000/250 = 60. A flecha de lado é a da mesma terça contínua com as pontas emendadas, a menos de 30 %."""
    def da_terca(apoio):
        p, e, _t, _c = _com_vao(_cantos(1.5, 4.5, 6.5, 8.5), tercas={"apoio": apoio}, **GUARDA)
        v = _verificador(p, e)
        ks = [k for k, q in enumerate(v.pecas) if v.na_borda.na_peca(q.elemento.id) and q.tipo == "Terça" and q.rotulo.startswith("TR1-2")]
        return v, max((_de(v, k, fb.FLECHA_DE_LADO) for k in ks), key=lambda q: q.aproveitamento), max((_de(v, k, fb.NO_ALTO) for k in ks), key=lambda q: q.aproveitamento)
    v, lado, alto = da_terca(cj.COM_TRANSPASSE)
    assert any(q.continua is not None for q in v.pecas) and (lado.resistente, alto.resistente) == pytest.approx((20.0, 20.0))
    _v, da_outra, _alto = da_terca(cj.CONTINUAS)
    assert lado.solicitante == pytest.approx(da_outra.solicitante, rel=0.3)
