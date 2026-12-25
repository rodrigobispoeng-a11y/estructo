"""VI.10b3e (D-1664, D-1665): a força das RPUs importadas é a que o EAGLPRO gravou, e o perfil do trecho mais baixo
fica no fundo do trecho.

Oráculos à mão (contas no próprio teste): registros sintéticos do RPU-DAT (nenhuma saída do TQS no repositório).
- perda diferida = 1 − P∞/P(t = 0), média dos pontos; «Pinf» por cabo = força total ÷ cabos (tf → kN × 9,80665);
- m1 = (n/b)·P∞(x)·e(x) com a força do ponto enquanto a RPU não muda; mudada, volta a p·e;
- z do cabo no Estructo = CG do ponto + e + (altura máxima − altura do ponto) (topos alinhados).
"""
from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.modelo import protensao_lajes as pl
from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
from estructo.tqs.rpu_dat import (NUM_VETORES, V_ALTURA, V_EXCENTRICIDADE, V_P0, V_PINF, V_X, V_YCG, RegistroRPU)

TF = 9.80665


def _reg(vetores: dict[int, list[float]], npts: int, *, cabos=2, forca_total=0.0, altura=50.0) -> RegistroRPU:
    vs = tuple(tuple(vetores.get(k, [0.0] * npts)) for k in range(NUM_VETORES))
    return RegistroRPU(0, 1, 501, 1, ((0, 0),) * 4, 1000.0, 30.0, altura, 4, cabos, forca_total, -1, vs)


def _rpu(**kw) -> RegiaoProtensaoUniforme:
    base = dict(nome="RPU 2", pontos=[(0.0, 0.0), (10.0, 0.0)], largura=0.30, numero_cabos=2, cordoalhas_por_cabo=4,
                perfil=[(0.0, 25.0, 0.0), (500.0, 10.0, 0.0), (1000.0, 25.0, 0.0)])
    base.update(kw)
    return RegiaoProtensaoUniforme(**base)


def test_forca_e_perda_gravadas_pelo_tqs():
    """P(t0) = 30, 31, 32 tf e P∞ = 0,89 × P(t0) (26,7; 27,59; 28,48) → perda = 1 − 0,89 = 0,11.
    Força total 24,03 tf, 2 cabos → «Pinf» por cabo = 24,03 × 9,80665 / 2 = 117,8269 kN;
    P∞ por cabo no ponto 2 = 28,48 × 9,80665 / 2 = 139,6467 kN; x = 0, 5, 10 m."""
    from estructo.tqs.importar_rpus import _com_forca_do_tqs
    rpu = _rpu()
    reg = _reg({V_X: [0, 500, 1000], V_P0: [30.0, 31.0, 32.0], V_PINF: [26.7, 27.59, 28.48]}, 3, forca_total=24.03)
    _com_forca_do_tqs(rpu, reg)
    assert rpu.perda_estimada == pytest.approx(0.11, abs=1e-4)
    f = pl.forca_do_tqs(rpu)
    assert f is not None
    assert f["p"] == pytest.approx(24.03 * TF / 2, abs=1e-3) == pytest.approx(117.8269, abs=1e-3)
    assert f["x"] == [0.0, 5.0, 10.0]
    assert f["pinf"][2] == pytest.approx(139.6467, abs=1e-3)


def test_forca_do_tqs_some_quando_a_rpu_muda_e_resiste_ao_arquivo():
    from estructo.tqs.importar_rpus import _com_forca_do_tqs
    rpu = _rpu()
    _com_forca_do_tqs(rpu, _reg({V_X: [0, 1000], V_P0: [30.0, 30.0], V_PINF: [27.0, 27.0]}, 2, forca_total=20.0))
    # gravado e relido (listas no lugar de tuplas): a assinatura continua a mesma
    bruto = json.loads(json.dumps({"pontos": rpu.pontos, "perfil": rpu.perfil}))
    relida = replace(rpu, pontos=[tuple(p) for p in bruto["pontos"]], perfil=[tuple(p) for p in bruto["perfil"]])
    assert pl.forca_do_tqs(relida) is not None
    for mudanca in (dict(numero_cabos=3), dict(cordoalhas_por_cabo=2), dict(largura=0.5),
                    dict(perfil=[(0.0, 25.0, 0.0), (500.0, 8.0, 0.0), (1000.0, 25.0, 0.0)]),
                    dict(pontos=[(0.0, 0.0), (11.0, 0.0)])):
        assert pl.forca_do_tqs(replace(rpu, **mudanca)) is None, mudanca


def test_m1_usa_a_forca_do_ponto_do_tqs():
    """n = 2 cabos, b = 0,30 m, e = −0,10 m constante; P∞ por cabo 100 kN em x = 0 e 120 kN em x = 10 m:
    em s = 5 m P∞ = 110 → m1 = 2/0,30 × 110 × (−0,10) = −73,333 kN·m/m; em s = 10, 2/0,3 × 120 × (−0,1) = −80.
    Sem a força do TQS (RPU mudada), m1 = p·e = 700 × (−0,10) = −70."""
    from estructo.lajes.hiperestatico import momento_isostatico
    rpu = _rpu()
    rpu.forca_tqs = {"p": 110.0, "x": [0.0, 10.0], "pinf": [100.0, 120.0]}
    rpu.forca_tqs["assinatura"] = pl.assinatura_da_forca(rpu)
    ev = SimpleNamespace(estacoes=[0.0, 5.0, 10.0], n_adotado=2, largura=0.30, p_por_metro=700.0,
                         excentricidade=lambda s: -0.10,
                         cabo=SimpleNamespace(z=lambda x: 25.0 - 15.0 * (1.0 - abs(x - 500.0) / 500.0)))   # as retas do perfil
    s, m1 = momento_isostatico(ev, rpu)
    assert m1 == pytest.approx([-2 / 0.3 * 100 * 0.1, -73.3333, -80.0], abs=1e-3)
    _, m1b = momento_isostatico(ev, replace(rpu, numero_cabos=3))
    assert m1b == pytest.approx([-70.0] * 3)


def test_perfil_no_trecho_mais_baixo_sobe_a_diferenca_de_altura():
    """Trecho de 50 cm (CG 25) e de 30 cm (CG 15), topos alinhados: o fundo do trecho de 30 fica 20 cm acima do de
    50, de onde o Estructo mede z. e = −21 cm no de 50 → z = 25 − 21 = 4; e = −11 no de 30 → z = 15 − 11 + 20 = 24;
    e = +7,86 no de 30 → z = 15 + 7,86 + 20 = 42,86 (OBRA-3 Superior RPU 2; antes 4 e 22,86, abaixo do fundo do
    trecho)."""
    from estructo.tqs.importar_rpus import _perfil
    reg = _reg({V_X: [0, 250, 550, 800], V_EXCENTRICIDADE: [0.0, -21.0, 7.86, -11.0],
                V_YCG: [25.0, 25.0, 15.0, 15.0], V_ALTURA: [50.0, 50.0, 30.0, 30.0]}, 4)
    zs = [p[1] for p in _perfil(reg)]
    assert zs == pytest.approx([25.0, 4.0, 42.86, 24.0])
    # altura única: z = CG + e, como antes
    reg1 = _reg({V_X: [0, 500], V_EXCENTRICIDADE: [0.0, -5.0], V_YCG: [10.0, 10.0], V_ALTURA: [20.0, 20.0]}, 2)
    assert [p[1] for p in _perfil(reg1)] == pytest.approx([10.0, 5.0])


def test_trecho_de_viga_diferente_da_laje_entra_mesmo_com_outra_altura():
    """RPU sobre a viga 30 × 30 (OBRA-3 Superior RPU 2): o TQS grava 50 cm até 5,27 m e 30 cm depois; a laje sob o
    eixo tem 16 cm. Os dois trechos diferem da laje e entram (antes só o de 50, a altura do registro; o de 30 ficava
    com a laje de 16 cm do corte e o cabo era empurrado para o topo)."""
    from estructo.tqs.importar_rpus import altura_da_rpu

    class _R:
        altura = 50.0
        x = (0, 500, 554, 1000)

        def vetor(self, i):
            return (50, 50, 30, 30) if i == V_ALTURA else ()

    pav = SimpleNamespace(lajes=[SimpleNamespace(contorno=[(0, -5), (20, -5), (20, 5), (0, 5)], espessura=0.16)])
    rpu = _rpu()
    altura_da_rpu(rpu, _R(), pav)
    assert rpu.alturas == [(0.0, 5.27, 0.5), (5.27, 10.0, 0.3)]


def test_m1_da_rpu_importada_usa_retas_entre_os_pontos_do_cabo():
    """D-2595 («ENGAST» do FOR0003M.GRE do EST-OP-PROTENDIDAS-19V, TQS V26): e(x) em retas entre os pontos da tabela.
    CG a 10 cm do fundo, 3 cabos em 1,50 m, P∞ = 200 kN; pontos (0; 10), (4; 6), (6; 14), (10; 10) cm e curva do cabo 1 cm fora da
    reta nos meios. Em s = 2 m a reta dá z = 8 → e = −0,02 → m1 = 3/1,5 × 200 × (−0,02) = −8; em s = 5, z = 10 → 0; no
    ponto s = 6, fora das estações da elevação, e = +0,04 → +16. RPU mudada: a curva, p·e = 400 × (−0,03) = −12 em s = 2."""
    from estructo.lajes.hiperestatico import momento_isostatico
    rpu = _rpu(largura=1.5, numero_cabos=3, perfil=[(0.0, 10.0, 0.0), (400.0, 6.0, 0.0), (600.0, 14.0, 0.0), (1000.0, 10.0, 0.0)])
    rpu.forca_tqs = {"p": 200.0, "x": [0.0, 10.0], "pinf": [200.0, 200.0]}
    rpu.forca_tqs["assinatura"] = pl.assinatura_da_forca(rpu)
    curva = {0.0: 10.0, 2.0: 7.0, 5.0: 11.0, 6.0: 14.0, 10.0: 10.0}                # cm
    ev = SimpleNamespace(estacoes=[0.0, 2.0, 5.0, 10.0], n_adotado=3, largura=1.5, p_por_metro=400.0,
                         excentricidade=lambda s: (curva[s] - 10.0) / 100.0 if s in curva else (6.0 - 10.0) / 100.0,
                         cabo=SimpleNamespace(z=lambda x: curva.get(x / 100.0, 6.0)))
    s, m1 = momento_isostatico(ev, rpu)
    assert s == [0.0, 2.0, 4.0, 5.0, 6.0, 10.0]
    assert m1 == pytest.approx([0.0, -8.0, -16.0, 0.0, 16.0, 0.0], abs=1e-9)
    _, da_curva = momento_isostatico(ev, replace(rpu, numero_cabos=4))
    assert da_curva[1] == pytest.approx(-12.0)


def test_m1_da_rpu_importada_usa_a_excentricidade_do_tqs():
    """D-2999 («ENGAST» do FOR0006M.GRE do Tipo 2 da OBRA-8, TQS V26): RPU de laje nervurada com o CG do TQS a 14,17 cm (T, mesa
    de 12) e a seção do Estructo com o CG a 11. O cabo sai no CG do TQS, e = 0, e o P·e da ancoragem é nulo. À mão, 2 cabos em
    1,60 m, P∞ = 200 kN: e = −0,05 m em s = 5 → m1 = 2/1,6 × 200 × (−0,05) = −12,5; em s = 2,5, −6,25."""
    from estructo.lajes.hiperestatico import momento_isostatico
    rpu = _rpu(largura=1.6, numero_cabos=2, perfil=[(0.0, 14.17, 0.0), (500.0, 9.17, 0.0), (1000.0, 14.17, 0.0)])
    rpu.forca_tqs = {"p": 200.0, "x": [0.0, 5.0, 10.0], "pinf": [200.0] * 3, "e": [0.0, -0.05, 0.0]}
    rpu.forca_tqs["assinatura"] = pl.assinatura_da_forca(rpu)
    ev = SimpleNamespace(estacoes=[0.0, 2.5, 10.0], n_adotado=2, largura=1.6, p_por_metro=250.0,
                         excentricidade=lambda s: 0.0317, cabo=SimpleNamespace(z=lambda x: 14.17))
    s, m1 = momento_isostatico(ev, rpu)
    assert s == [0.0, 2.5, 5.0, 10.0]
    assert m1 == pytest.approx([0.0, -6.25, -12.5, 0.0], abs=1e-9)
    _, mudada = momento_isostatico(ev, replace(rpu, numero_cabos=3))
    assert mudada[0] == pytest.approx(250.0 * 0.0317)
