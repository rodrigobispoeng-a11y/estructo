"""D-3153 (VI.11f4l): a mesa de baixo da viga invertida na flexão, no negativo e na armadura mínima.

Oráculos: os M[-]Min, M[+]Min e As do RELGER do TQS (OBRA-3, OBRA-11 e OBRA-13) e contas à mão. No RELGER, o M mínimo é
característico: Mmin = 0,8·W0·fctk,sup/1,4, com W0 da seção bruta com as duas mesas e fck = 300 kgf/cm² (29,42 MPa) ou 400.
"""
import math

import pytest

from estructo.normas import materiais_6118 as pm6118
from estructo.vigas import dimensionamento as dm
from estructo.vigas import els, fissuracao
from estructo.vigas import flexao as fx
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_mesa_inferior_d3151 import _modelo
from test_portico_espacial import _secao

TF_CM = 9.80665                                                  # kN·cm


@pytest.mark.parametrize("b, h, sup, inf, m_neg, m_pos", [       # cm; tf·cm
    (10, 75, None, (39.55, 16), 272.6, 511.0),                   # V301 da OBRA-3, vão 1: ℓ = 11,82, 0,1·0,25·ℓ de um lado
    (10, 75, None, None, 203.6, 203.6),                          # V322, biapoiada: retangular
    (19, 50, None, (26.34, 16), 186.4, 216.6),                   # V901, vão 2: ℓ = 3,67, 0,1·0,20·ℓ
    (19, 50, None, (163.8, 16), 259.1, None),                    # V901, balanço de 3,62 m: 0,1·2·ℓ dos dois lados
    (14, 75, (99.0, 10), (99.0, 15), 1348.5, None),              # V206 da OBRA-13, balanço, com mesa em cima e embaixo
    (14, 75, (46.0, 10), (24.8, 15), 619.6, 508.6),              # V207, vão 1
    (14, 75, None, (24.8, 15), 325.1, None),                     # V207, no apoio extremo (sem a mesa de cima)
])
def test_momento_minimo_do_relger(b, h, sup, inf, m_neg, m_pos):
    sec = fx.secao(b, h, *(sup or (None, None)), inf=inf)
    fctk = 1.3 * fx.anc.fctm(pm6118.fck_kgf_tqs(30.0)) / 10.0
    for positivo, m in ((False, m_neg), (True, m_pos)):
        if m is not None:
            assert 0.8 * sec.w0(positivo) * fctk / 1.4 / TF_CM == pytest.approx(m, rel=0.012)


@pytest.mark.parametrize("b, h, inf, as_min", [                  # cm; cm²
    (10, 75, (40, 16), 1.83), (10, 75, (22, 16), 1.41),          # V301 da OBRA-3: vão e balanço
    (19, 50, (26, 16), 1.60), (19, 50, (48, 16), 2.12),          # V901: vão 2 e balanço da direita
    (20, 30, (42, 15), 1.39),                                    # V115 da OBRA-11
])
def test_taxa_minima_absoluta_conta_a_mesa_de_baixo(b, h, inf, as_min):
    """0,15 % de bw·h + abas de baixo (17.3.5.2.1): na V301, 0,0015·(750 + 30·16) = 1,845 cm² (RELGER 1,83)."""
    r = fx.dimensionar(b, h, 4.0, 30.0, -1.0, inf=inf)
    assert r.as_min == pytest.approx(0.0015 * (b * h + (inf[0] - b) * inf[1])) == pytest.approx(as_min, abs=0.02)


def test_negativo_comprime_a_mesa_de_baixo():
    """Balanço da V110 da OBRA-13: 19 × 30, mesa de 58 × 15 embaixo, M = 5,84 tf·m, d = 24,6 cm (x/d = 0,15 e As = 7,70 cm²).
    À mão, com fcd = 21,0 MPa: Md = 80,18 kN·m; Rc = 0,85·2,101·58·y = 103,6·y; 8018 = 103,6·y·(24,6 − y/2) → y = 3,37 cm;
    Rc = 349 kN; fyd = 42,64 kN/cm² → As = 8,19 cm² com d = 24,6. Sem a mesa (19 cm), x/d passaria de 0,45 e a
    armadura é dupla (14.6.4.3): y = 0,8·0,45·24,6 = 8,856 cm; Rc = 300,6 kN; M1 = 300,6·(24,6 − 4,428) = 6064 kN·cm;
    As = (300,6 + (8018 − 6064)/(24,6 − 5,4))/42,64 = 9,44 cm²."""
    fck, fyk = pm6118.fck_kgf_tqs(30.0), pm6118.fyk_kgf_tqs(500.0)
    mk = -5.84 * 100 * TF_CM
    com, sem = fx.dimensionar(19, 30, 5.4, fck, mk, fyk, inf=(58, 15)), fx.dimensionar(19, 30, 5.4, fck, mk, fyk)
    y = 24.6 * (1 - math.sqrt(1 - 2 * 8018 / (0.85 * fck / 14 * 58 * 24.6 ** 2)))
    assert com.as_calc == pytest.approx(0.85 * fck / 14 * 58 * y / (fyk / 11.5), rel=1e-3)
    assert com.x_d == pytest.approx(y / 0.8 / 24.6, rel=1e-3) and sem.as_calc == pytest.approx(9.44, abs=0.01)
    assert fx.dimensionar(19, 30, 5.4, fck, -mk, fyk, inf=(58, 15)).as_calc == pytest.approx(sem.as_calc)      # no positivo, tracionada


def test_negativo_com_a_de_baixo_e_o_positivo_da_viga_virada():
    arm = els.Armadura(8.0, 45.0, 0.0, 0.0, 16.0, 5.0)
    baixo, cima = fx.secao(20, 50, inf=(60, 10)), fx.secao(20, 50, 60, 10)
    assert baixo.inercia == pytest.approx(cima.inercia) and baixo.y_cg == pytest.approx(50 - cima.y_cg)
    a, b = els.estadio2(baixo, False, 8.0, arm.as_t, arm.d), els.estadio2(cima, True, 8.0, arm.as_t, arm.d)
    assert (a.x, a.i) == pytest.approx((b.x, b.i))
    assert els.momento_fissuracao(baixo, False, 2.0) == pytest.approx(els.momento_fissuracao(cima, True, 2.0))
    camadas, conc, aco = [fx.Camada(8.0, 45.0)], fx.concreto(30.0), fx.aco(500.0)
    assert fx.verificar(baixo, camadas, conc, aco, positivo=False).mrd == pytest.approx(fx.verificar(cima, camadas, conc, aco).mrd)


def _entrada(inf=(0.30, 0.20)):
    """V1 20 × 50 invertida: vão de 6 m e balanço de 1,5 m, com a mesa de baixo de cada trecho (m, de um lado, 10 cm de espessura)."""
    p1, p2 = ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1)
    mesas = ((0.0, 6.0, inf[0], 0.10, 0.0, 0.10), (6.0, 7.5, inf[1], 0.10, 0.0, 0.10)) if inf else ()
    return VigaEntrada("V1", "V1", 0.20, 0.50, 7.5, (p1, p2), (VaoViga(1, 0.1, 5.9, p1, p2), VaoViga(2, 6.1, 7.5, p2, None)), mesas_inf=mesas)


def _dimensionada(inf, m=-100.0):
    xs = [i / 64 for i in range(481)]
    ms = [m * x / 6.0 if x <= 6.0 else m * ((7.5 - x) / 1.5) ** 2 for x in xs]
    vs = [m / 6.0 if x <= 6.0 else -2 * m * (7.5 - x) / 1.5 ** 2 for x in xs]
    return dm.dimensionar_viga(_entrada(inf), EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs)),)),
                               dm.ParametrosViga(fck=25.0, negativo_por_lado=True))


def test_junto_do_balanco_cada_lado_tem_a_sua_secao_e_o_vao_leva_as_barras_do_balanco():
    """D-3153 (V110 e V206 da OBRA-13): o lado do balanço usa a mesa dele; o do vão, a dele, mas nunca com menos As que o balanço."""
    for inf in ((0.30, 0.0), (0.0, 0.30), (0.30, 0.20)):
        res = _dimensionada(inf)
        lados = {x.rotulo: x.resultado for x in res.flexao_lados}
        vao, balanco = lados["Apoio P2 (esq.)"], lados["Apoio P2 (dir.)"]
        assert balanco.sec.abas_inf == pytest.approx(100 * inf[1])
        assert vao.as_adotada >= balanco.as_adotada
        geral = next(x for x in res.flexao if x.rotulo == "Apoio P2").resultado
        assert geral.as_adotada == pytest.approx(max(vao.as_adotada, balanco.as_adotada))


def test_ligacao_mesa_alma_da_aba_de_baixo():
    """18.3.7 no negativo: a mesma força da aba de cima com o momento trocado, q = VSd·(b_aba/bi)/z com o bloco na mesa."""
    r = fx.dimensionar_md(0.20, 0.50, 0.043, 25.0, -100.0, inf=(0.50, 0.10))
    lig = dm.ligacao_mesa_alma(r, 30.0, 100.0, 500.0, dm.ParametrosViga(fck=25.0).crit)
    y = 45.7 * (1 - math.sqrt(1 - 2 * 10000 / (0.85 * 2.5 / 1.4 * 50 * 45.7 ** 2)))
    assert y < 10 and lig.z == pytest.approx(45.7 - y / 2, rel=1e-6)
    assert lig.q == pytest.approx(100 * 0.6 / (45.7 - y / 2), rel=1e-6)


def test_sem_mesa_de_baixo_nada_muda():
    sem, zero = _dimensionada(None), _dimensionada((0.0, 0.0))
    assert [x.resultado.as_adotada for x in sem.flexao] == [x.resultado.as_adotada for x in zero.flexao]
    assert all(x.resultado.sec.abas_inf == 0 for x in zero.flexao)


def test_a_fissuracao_do_negativo_usa_a_mesa_de_baixo():
    sec = fissuracao.secao_fissuracao(_entrada(), 6.0, 20.0, 50.0, False)
    assert (sec.bi, sec.hi) == pytest.approx((40.0, 10.0))       # no apoio, a menor das duas vizinhas


def test_ao_lado_de_trelicada_a_mesa_de_baixo_entra_so_na_flexao():
    """V901 da OBRA-3, vãos 2 a 6: retangular no pórtico, BCi = bw + 0,1·a no RELGER."""
    from estructo.analitico import grelha
    from estructo.vigas import processamento as pr
    proj, ed, cob, va = _modelo(13.0, trelicada=True)
    s = grelha.gerar(proj, ed, cob.id, 1)
    dims = [dict(_secao(s, b).dimensoes) for b in s.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == va.id]
    assert all("b_esq_inf" not in d and "b_dir_inf" not in d for d in dims)
    abas = [m[2] + m[4] for m in pr.mesas_da_viga(s, va.id, inferior=True)]
    assert min(abas) == pytest.approx(0.2, abs=0.01) and max(abas) == pytest.approx(0.1 * 0.25 * 12, rel=0.02)


def test_mesmas_medidas_com_outra_rigidez_nao_dividem_a_secao():
    """Maciça em cima do outro lado (a mesa de baixo conta na rigidez) × nervurada com a capa na mesma altura (só na flexão)."""
    from estructo.analitico import portico
    from estructo.modelo import elementos as el
    iy = {}
    for nervurada in (False, True):
        proj, ed, cob, va = _modelo(13.0)
        lado = [(0.0, 0.0), (13.0, 0.0), (13.0, -2.0), (0.0, -2.0)]
        cob.lajes.append(el.Laje("L2", contorno=lado, espessura=0.10, rebaixo=-0.40) if not nervurada else
                         el.Laje("L2", tipo="Nervurada bidirecional", contorno=lado, espessura=0.30, rebaixo=-0.40, nervura=el.NervuraLaje(el.FormaNervura(altura=0.20), 0.10)))
        s = portico.gerar(proj, ed)
        for b in s.barras_de(va.id):
            if b.origem[0].intervalo:
                x = _secao(s, b)
                iy.setdefault(x.id, set()).add(round(x.iy, 9))
                assert ("b_esq_inf_flexao" in dict(x.dimensoes)) == nervurada
    assert len(iy) == 4 and all(len(v) == 1 for v in iy.values())
