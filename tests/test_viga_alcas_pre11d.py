"""PRE.11d (24/12/2026, D-2970): a posição das alças da viga pré-moldada e o tombamento lateral no içamento.

Oráculos: Mast, «Lateral Stability of Long Prestressed Concrete Beams, Part 2», PCI Journal, jan.–fev. 1993, apêndice B (viga PCI BT-72
de 136 ft suspensa), integração numérica da flecha e contas à mão.
"""
import math

import pytest
from test_viga_etapas_pre11a import CAPA
from test_viga_peca_armadura_pre16c import _edificio, _pecas, _textos
from test_viga_peca_unica_pre16c import _dados

from estructo import memoria as me
from estructo.aplicacoes import detalhar, memorias
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.geometria import vista_3d_peca as v3
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.pilares import peca_unica as pu
from estructo.vigas import peca_icamento as pi
from estructo.vigas import peca_unica as pv

POL, PE, KIP = 0.0254, 0.3048, 4.4482216


def _retangulo(b, h):
    return pv.secao_da_peca(((0.0, 0.0), (b, 0.0), (b, h), (0.0, h)), "")


def _armada(b, h, comprimento, fracao, **outros):
    base = dict(vao=comprimento, peso=25.0 * b * h, alca=fracao * comprimento, dentes=(None, None), fck_saque=20.0, fck_levantamento=28.0)
    return pv.armar(_dados(_retangulo(b, h), q=60.0 * b * h, **{**base, **outros}))


# --- método ------------------------------------------------------------------------------------------
def test_viga_suspensa_do_artigo_de_mast():
    """BT-72: w = 0,8256 kip/ft, L = 136 ft, alças a 9 ft, Ec = 4613 ksi, Iy = 37634 pol⁴: z0 = 10,86 pol; parte da curvatura 0,419; com
    ei = 0,607 pol e yr = 34,18 pol, θi = 0,01775. Na ruína, z0' = 14,92 pol e θ' = 0,1495: segurança 1,80."""
    ei = 4613 * 37634 * KIP * POL ** 2
    z0 = pi.flecha_lateral(0.8256 * KIP / PE, 136 * PE, 9 * PE, ei)
    assert z0 / POL == pytest.approx(10.86, rel=0.003)
    assert pi.parte_da_curvatura(136.0, 9.0) == pytest.approx(0.419, abs=5e-4)
    assert pi.Tombamento(34.18, 0.0, 0.607, 0.1).inclinacao == pytest.approx(0.01775, rel=2e-3)
    assert pi.Tombamento(34.18, 14.92, 0.607, 0.1495).fs == pytest.approx(1.80, abs=0.005)


def test_flecha_lateral_por_integracao():
    """A flecha média da peça de 12 m com balanços de 2,4 m, integrada do momento em 6000 pedaços, medida da reta das alças."""
    q, L, a, ei, n = 3.0, 12.0, 2.4, 5000.0, 6000
    dx = L / n
    giro = y = 0.0
    ys = [0.0]
    for k in range(n):
        x = (k + 0.5) * dx
        m = -q * x * x / 2 + (q * L / 2 * (x - a) if x > a else 0.0) + (q * L / 2 * (x - (L - a)) if x > L - a else 0.0)
        y += giro * dx - m / ei * dx * dx / 2
        giro -= m / ei * dx
        ys.append(y)
    i, j = round(a / dx), round((L - a) / dx)
    media = sum(v - ys[i] - (ys[j] - ys[i]) * (k - i) / (j - i) for k, v in enumerate(ys)) / len(ys)
    assert pi.flecha_lateral(q, L, a, ei) == pytest.approx(media, rel=2e-3)


def test_equilibrio_e_peca_que_tomba():
    """θ = ei/(yr − z0) = 2/(30 − 10) = 0,1; na inclinação do equilíbrio a segurança é 1. Com z0 maior que yr, a peça tomba."""
    t = pi.Tombamento(0.30, 0.10, 0.02, 0.1)
    assert t.inclinacao == pytest.approx(0.1) and t.fs == pytest.approx(1.0)
    assert math.isinf(pi.Tombamento(0.30, 0.31, 0.02, 0.2).inclinacao) and pi.Tombamento(0.30, 0.31, 0.02, 0.2).fs < 1.0


def test_tombamento_da_peca_a_mao():
    """0,15 × 0,60 × 14 m, alças a 0,875 m: q = 1,5 × 2,25 = 3,375 kN/m; Iy = 0,6 × 0,15³/12; Ecs do fck 20 = 0,85 × 5600·√20 = 21287 MPa;
    ei = 14/1000 × [(12,25/14)² − 1/3] + 0,015 = 0,02105 m."""
    i = _armada(0.15, 0.60, 14.0, 0.0625).icamento
    rigidez = 0.5 * 21287e3 * 0.6 * 0.15 ** 3 / 12
    z0 = 3.375 / (12 * rigidez * 14) * (12.25 ** 5 / 10 - 0.875 ** 2 * 12.25 ** 3 + 3 * 0.875 ** 4 * 12.25 + 1.2 * 0.875 ** 5)
    assert i.lateral.altura == pytest.approx(0.30) and i.fck == 20.0
    assert i.lateral.flecha == pytest.approx(z0, rel=1e-3)
    assert i.lateral.excentricidade == pytest.approx(0.02105, abs=1e-5)
    assert i.msd[1] == pytest.approx(1.95 * 2.25 * (14 ** 2 / 8 - 14 * 0.875 / 2))
    assert 0.0 < i.lateral.maxima < pi.INCLINACAO_MAXIMA            # a flexão de lado limita antes dos 0,2 rad


def test_aviso_com_a_posicao_que_atende():
    r = _armada(0.15, 0.60, 14.0, 0.0625)
    i = r.icamento
    (aviso,) = [a for a in r.avisos if "tombamento" in a]
    assert not i.atende and not i.dispensa and f"alças a {i.outra * 100:.0f} cm das pontas, atende" in aviso
    boa = _armada(0.15, 0.60, 14.0, i.outra / 14.0)
    assert boa.icamento.atende and not any("tombamento" in a for a in boa.avisos)
    assert not _armada(0.15, 0.60, 14.0, (i.outra - 0.05) / 14.0).icamento.atende          # a mais perto da escolhida


def test_alcas_longe_demais_das_pontas_tambem_tombam():
    """A 40 % das pontas, o vão entre as alças é curto (2,8 m), mas os balanços de 5,6 m pedem a conta: 11,2/0,15 = 75."""
    r = _armada(0.15, 0.60, 14.0, 0.40)
    i = r.icamento
    (aviso,) = [a for a in r.avisos if "tombamento" in a]
    assert not i.atende and not i.dispensa and "L/bf = 75" in aviso
    assert i.outra < 5.6 and _armada(0.15, 0.60, 14.0, i.outra / 14.0).icamento.atende


def test_inclinacao_maxima_e_seguranca_a_mao():
    """0,15 × 0,60 × 14 m, alças a 0,875 m. A inclinação que esgota a seção: M/MRd + θ·M/MRd,lado = 1, na alça e no meio. O MRd de lado sai do
    equilíbrio das barras com o bloco de 0,85·fcd em 0,60 m de altura, com as barras de cada face no centro delas."""
    r = _armada(0.15, 0.60, 14.0, 0.0625)
    i, fcd = r.icamento, 0.85 * 20e3 / 1.4
    barras = [(b.x / 100, math.pi * b.phi ** 2 / 4e6) for a in (r.baixo, r.cima) for b in a.barras]

    def forca(d, x):                                    # kN, tração negativa; encurtamento de 3,5 ‰ ou aço a 10 ‰
        curvatura = min(0.0035 / x, 0.010 / (max(p for p, _a in barras) - x))
        return max(-500 / 1.15, min(500 / 1.15, 210e3 * curvatura * (x - d))) * 1e3 - (fcd if d < 0.8 * x else 0.0)

    def resultante(x):
        return 0.60 * 0.8 * x * fcd + sum(a * forca(d, x) for d, a in barras)
    x = min((k * 1e-6 for k in range(5000, 120000, 5)), key=lambda x: abs(resultante(x)))
    de_lado = 0.60 * 0.8 * x * fcd * (0.075 - 0.4 * x) + sum(a * forca(d, x) * (0.075 - d) for d, a in barras)
    m = [1.5 * 2.25 * v for v in (0.875 ** 2 / 2, 14 ** 2 / 8 - 14 * 0.875 / 2)]
    maxima = min((1 - v / mr) * de_lado / v for v, mr in zip(m, i.mrd))
    assert i.lateral.maxima == pytest.approx(maxima, rel=2e-3)
    assert i.lateral.fs == pytest.approx(0.30 * maxima / (i.lateral.flecha * maxima + 0.02105), rel=2e-3)


def test_secao_sem_simetria_flete_de_lado_com_o_peso():
    """Cantoneira de abas 0,30 × 0,10 e 0,40 × 0,10 (por cima): I e produto por retângulos; a flecha lateral do peso vertical usa
    (Iu·Iv − Iuv²)/Iuv e soma na excentricidade."""
    contorno = ((0.0, 0.0), (0.4, 0.0), (0.4, 0.1), (0.1, 0.1), (0.1, 0.4), (0.0, 0.4))
    partes = [(0.4, 0.1, 0.2, 0.05), (0.1, 0.3, 0.05, 0.25)]
    area = sum(b * h for b, h, *_ in partes)
    uc, vc = (sum(p[0] * p[1] * p[k] for p in partes) / area for k in (2, 3))
    iv = sum(b * h ** 3 / 12 + b * h * (v - vc) ** 2 for b, h, _u, v in partes)
    iu = sum(h * b ** 3 / 12 + b * h * (u - uc) ** 2 for b, h, u, _v in partes)
    iuv = sum(b * h * (u - uc) * (v - vc) for b, h, u, v in partes)
    e = 0.5 * 21287e3
    t = pi.tombar(contorno, 10.0, 2.0, 1.75, 20.0, 1.5, 0.0, (50.0, 50.0), 20.0)
    a_mais = pi.flecha_lateral(1.5 * 1.75, 10.0, 2.0, e * (iu * iv - iuv ** 2) / abs(iuv))
    assert a_mais > 1e-6
    assert t.excentricidade == pytest.approx(0.015 + 0.01 * abs(0.6 ** 2 - 1 / 3) + a_mais, rel=1e-4)


def test_unir_recusa_alcas_em_distancias_diferentes():
    from estructo.modelo import comandos as cm
    _p, e = _edificio((0.0, 6.0))
    vigas = e.pavimentos[1].vigas
    vigas[:] = [el.Viga("V1", b=0.2, h=0.6, pontos=[(0.0, 0.0), (6.0, 0.0)], alca_ponta=0.8), el.Viga("V2", b=0.2, h=0.6, pontos=[(6.0, 0.0), (12.0, 0.0)])]
    with pytest.raises(cm.ComandoRecusado, match="alças"):
        cm.unir_vigas(e, vigas[0].id, vigas[1].id)
    vigas[0].alca_ponta, vigas[0].excecoes = None, {"1": {"alca_ponta": 0.8}}     # a distância só numa ocorrência também
    with pytest.raises(cm.ComandoRecusado, match="exceções de peça"):
        cm.unir_vigas(e, vigas[0].id, vigas[1].id)


def test_a_norma_dispensa_a_peca_pouco_esbelta():
    """0,40 × 0,10: o eixo das alças fica a 5 cm do centro e a segurança sai baixa, mas L/bf e L·h/bf² dispensam a conta."""
    i = pi.Icamento(0.8, 4.0, 20.0, (1.0, 1.0), (9.0, 9.0), pi.Tombamento(0.05, 0.001, 0.05, 0.2), 0.0, None)
    assert not i.atende and i.dispensa and pi.avisos(i) == []
    torta = pi.Icamento(0.8, 4.0, 20.0, (1.0, 1.0), (9.0, 9.0), pi.Tombamento(0.05, 0.001, 0.05, 0.2), 0.035, None)
    assert "3,5 cm do centro de gravidade" in pi.avisos(torta)[0]


# --- posição das alças ----------------------------------------------------------------------------------
def _criterio(p, chave, valor):
    next(c for c in p.criterios if c.chave == chave).valor = valor


def test_posicao_das_alcas():
    """Peça de 5,55 m: 20 % = 1,11 m; a que iguala os momentos, a = L·(√2 − 1)/2 = 1,149, vai a 1,15 m; a digitada vale sobre as duas."""
    p, e = _edificio()
    assert pc.alca_da_viga(e, _pecas(e)[0], p.criterios) == (pytest.approx(1.11), "fração dos critérios")
    _criterio(p, "pre_moldados_alca_viga_iguala", True)
    a, _origem = pc.alca_da_viga(e, _pecas(e)[0], p.criterios)
    assert a == pytest.approx(1.15)
    na_alca, no_meio = pu.momentos_no_saque(3.5, 5.55, 5.55 * 0.2071068)
    assert na_alca == pytest.approx(no_meio, rel=1e-5)
    e.pavimentos[1].vigas[0].alca_ponta = 0.60
    assert pc.alca_da_viga(e, _pecas(e)[0], p.criterios) == (0.60, "digitada")


def test_digitada_longe_demais_e_invalida():
    p, e = _edificio(alca_ponta=2.60)
    peca = _pecas(e)[0]
    assert pc.alca_da_viga(e, peca, p.criterios)[0] == pytest.approx(0.40 * 5.55)
    assert "PRE-20" in {c for c, _m in pc.avisos(e, p.criterios)}
    e.pavimentos[1].vigas[0].alca_ponta = 0.0
    assert any(x.caminho.endswith("alca_ponta") for x in el.problemas_da_peca(e.pavimentos[1].vigas[0], "v", "V1"))


def test_alca_diferente_separa_as_pecas():
    _p, e = _edificio()
    (a,) = _pecas(e)
    e.pavimentos[1].vigas[0].alca_ponta = 0.60
    (b,) = _pecas(e)
    assert a.forma != b.forma and len(pc.grupos([a, b])) == 2


def test_alca_em_cima_do_centro_de_gravidade():
    """L de 40 × 60 com alma de 20 e aba embaixo de 20 × 20: u do centro = (0,12 × 0,10 + 0,04 × 0,30)/0,16 = 0,15 m da face da alma; a alma
    tem 20 cm e a borda de 5 cm deixa a alça chegar lá."""
    from estructo.geometria import secoes_pecas as sp
    _p, e = _edificio(b=0.40, h=0.60, secao_peca=sp.L_INVERTIDO, peca_alma=0.20, peca_hi=0.20, peca_mi=0.0)
    peca = _pecas(e)[0]
    meio = next(t for t in peca.trechos if t.s0 <= 2.7 <= t.s1)
    centro = v3.centro_de_gravidade(peca)[1]
    da_alma = min(u for u, v in meio.poligono if v > meio.v1 - 1e-6)
    lugar = v3.lugar_da_alca(peca, meio)
    assert da_alma + 0.05 - 1e-9 <= lugar <= da_alma + 0.15 + 1e-9
    assert v3.fora_do_centro(peca, 1.11) == pytest.approx(abs(lugar - centro))
    # a seção simétrica continua com a alça no meio
    _p, r = _edificio()
    (t, *_), peca = _pecas(r)[0].trechos, _pecas(r)[0]
    assert v3.lugar_da_alca(peca, t) == pytest.approx((t.u0 + t.u1) / 2) and v3.fora_do_centro(peca, 1.11) == pytest.approx(0.0, abs=1e-9)


# --- no edifício ----------------------------------------------------------------------------------------
def test_prancha_e_memoria_com_a_alca_digitada():
    p, e = _edificio((0.0, 8.0), 0.30, 0.50, dente_inicio_c=0.0, dente_inicio_h=0.0, dente_fim_c=0.0, dente_fim_h=0.0, alca_ponta=1.25)
    grelhas = {}
    (doc,), _avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    assert "Içamento: alças a 125 cm das pontas" in _textos(doc)
    (peca,) = _pecas(e)
    forma = pd.documento_do_grupo(e, pc.GrupoPecas(peca, [peca]), p.criterios)
    cotas = [o.anotacao for o in forma.objetos if o.anotacao is not None and o.anotacao.tipo != "Texto"]
    assert any(abs(math.dist(c.pontos[0], c.pontos[1]) - 1.25) < 1e-6 for c in cotas if len(c.pontos) > 1)
    (m,) = [x for x in memorias.memorias_de_vigas(e, {"vigas": grelhas}) if "V1" in x.elemento]
    (s,) = [s for s in m.secoes if "alças" in s.titulo]
    assert s.resumo[1][1] == "125,0" and len(s.resumo[0]) == len(s.resumo[1])
    assert {b.situacao for b in s.blocos if isinstance(b, me.Verificacao)} == {me.ATENDE}


def test_com_capa_a_peca_sozinha_e_que_ica():
    """A capa não entra no peso nem na seção do içamento."""
    sem, com = (_armada(0.30, 0.50, 8.0, 0.2, capa=c).icamento for c in (None, CAPA))
    assert com.msd == sem.msd and com.lateral.altura == sem.lateral.altura and com.lateral.flecha == sem.lateral.flecha
