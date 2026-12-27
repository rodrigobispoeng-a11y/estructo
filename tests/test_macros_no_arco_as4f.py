"""AS.4f: terças, contraventamento da cobertura, correntes e mãos-francesas automáticos sobre vigas em arco (D-3507). O arco tem corda de 12 m e flecha
de 1,80 m: R = (36 + 3,24)/3,6 = 10,9 m e o centro a 9,10 m abaixo da corda. As posições e as faixas de carga são contas de círculo feitas aqui."""
from __future__ import annotations

import math

import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import curvar_perfis as cp
from tests.test_macros_metalicas_met20d import H, PASSO, _das, _galpao, _por

R, VAO = 10.9, 12.0
MEIO = math.asin(6.0 / R)                        # rad: do meio à ponta


def _cobertura(flecha=1.8, invertidas=(), porticos=4):
    p, e = _galpao()
    for j in range(porticos):
        a, b = (0.0, j * PASSO, H), (VAO, j * PASSO, H)
        a, b = (b, a) if j in invertidas else (a, b)
        e.barras_metalicas.append(bm.BarraMetalica(f"VC{j + 1}", inicio=a, fim=b, perfil="W 310 × 38,7", funcao="Viga de cobertura", flecha=flecha))
    return p, e, [b for b in e.barras_metalicas if b.funcao == "Viga de cobertura"]


def _angulo(p) -> float:
    """Do meio do arco, no plano xz."""
    return math.atan2(p[0] - 6.0, p[2] - (H - 9.1))


def _no_arco(p) -> bool:
    return math.hypot(p[0] - 6.0, p[2] - (H - 9.1)) == pytest.approx(R, abs=1e-6)


@pytest.mark.parametrize("invertidas", [(), (0,), (0, 2)])
def test_tercas_igualmente_espacadas_no_arco(invertidas):
    _p, e, vigas = _cobertura(invertidas=invertidas)
    t = _das(e, _por(e, cj.TERCAS, base=[vigas[0].id], posicao=cj.ESPACAMENTO, espacamento=1.6, permanente=0.1, variavel=0.25))
    # 2 · 10,9 · asen(6/10,9) = 12,708 m: 8 partes de 1,588 m, 9 terças em cada um dos três vãos
    L = 2 * R * MEIO
    assert L == pytest.approx(12.708, abs=1e-3) and len(t) == 27
    fila = sorted((b for k, b in t.items() if k.endswith(".1")), key=lambda b: b.inicio[0])
    for k, b in enumerate(fila):
        a = -MEIO + 2 * MEIO * k / 8
        assert _no_arco(b.inicio) and _angulo(b.inicio) == pytest.approx(a, abs=1e-7)
        assert b.inicio[0] == pytest.approx(b.fim[0]) and abs(b.inicio[1] - b.fim[1]) == pytest.approx(PASSO)
        altura = bm.eixos_locais(b.inicio, b.fim, b.angulo)[2]                    # o perfil no esquadro do arco
        assert altura == pytest.approx((math.sin(a), 0.0, math.cos(a)), abs=1e-6)
        a0, a1 = max(-MEIO, a - MEIO / 8), min(MEIO, a + MEIO / 8)
        assert b.carga_permanente == pytest.approx(0.1 * R * (a1 - a0), abs=2e-6)
        assert b.carga_variavel == pytest.approx(0.25 * R * (math.sin(a1) - math.sin(a0)), abs=2e-6)
    assert sum(b.carga_variavel for b in fila) == pytest.approx(0.25 * VAO, abs=1e-5)


def test_a_viga_reta_do_mesmo_lugar_nao_faz_portico_com_a_curva():
    _p, e, vigas = _cobertura()
    vigas[3].flecha = 0.0
    assert len(cj.porticos(e.barras_metalicas, [vigas[0].id]).posicoes) == 3


def test_contraventamento_nos_pilares_e_no_arco():
    _p, e, vigas = _cobertura()
    g = cj.porticos(e.barras_metalicas, [vigas[0].id], [(1.0, 0.0), (11.0, 0.0)])
    assert g.apoios[0] == pytest.approx((R * (MEIO - math.asin(5 / R)), R * (MEIO + math.asin(5 / R))))
    b = _das(e, _por(e, cj.COBERTURA, base=[vigas[0].id], paineis=4, escoras=True, vaos=cj.EXTREMOS))
    assert all(_no_arco(p) for x in b.values() for p in (x.inicio, x.fim))
    # em quatro partes iguais do arco
    angulos = sorted({round(_angulo(p), 6) for x in b.values() for p in (x.inicio, x.fim)})
    assert angulos == pytest.approx([-MEIO, -MEIO / 2, 0.0, MEIO / 2, MEIO], abs=1e-5)


def test_correntes_nas_duas_aguas_do_arco():
    _p, e, vigas = _cobertura(porticos=2)
    t = _por(e, cj.TERCAS, base=[vigas[0].id], posicao=cj.ESPACAMENTO, espacamento=1.6)
    b = _das(e, _por(e, cj.CORRENTES, base=[next(iter(t.barras.values()))], linhas=1))
    assert {k[2] for k in b if k[0] == "E"} == {"A", "B"}                         # a escora da cumeeira em cada água
    retas = [x for k, x in b.items() if k[0] in "CE"]
    assert len(retas) == 8 and all(_no_arco(p) and p[1] == pytest.approx(PASSO / 2) for x in retas for p in (x.inicio, x.fim))


def test_mao_francesa_vai_a_mesa_de_baixo_pelo_raio():
    _p, e, vigas = _cobertura(invertidas=(0,))
    _por(e, cj.TERCAS, base=[vigas[0].id], posicao=cj.ESPACAMENTO, espacamento=1.6)
    b = _das(e, _por(e, cj.MAOS, base=[vigas[0].id], cada=2))
    # 1ª, 3ª, 5ª, 7ª e 9ª terças; um lado nos dois pórticos das pontas, dois nos outros
    assert len(b) == 5 * (1 + 2 + 2 + 1)
    for x in b.values():
        assert _no_arco(x.inicio)
        assert math.hypot(x.fim[0] - 6.0, x.fim[2] - (H - 9.1)) == pytest.approx(R - 0.155, abs=1e-6)
        assert _angulo(x.fim) == pytest.approx(_angulo(x.inicio), abs=1e-6)


def test_curvar_a_viga_leva_as_macros_junto_e_o_desfazer_volta():
    p, e, vigas = _cobertura(flecha=0.0)
    h = cm.Historico(p)
    for tipo, k in ((cj.TERCAS, dict(posicao=cj.ESPACAMENTO, espacamento=1.6)), (cj.COBERTURA, dict(paineis=4)), (cj.MAOS, {})):
        c = cj.ConjuntoMetalico(cj.proximo_nome(e, tipo), tipo, [], base=[vigas[0].id], parametros=k)
        h.executar(cj.lancar(e, c))
    antes = [(b.id, b.inicio, b.fim) for b in e.barras_metalicas]
    h.executar(cp.curvar(e, [v.id for v in vigas], flecha=1.8))
    das = {c.tipo: _das(e, c) for c in e.conjuntos_metalicos}
    assert all(_no_arco(q) for t in (cj.TERCAS, cj.COBERTURA) for b in das[t].values() for q in (b.inicio, b.fim))
    assert all(_no_arco(b.inicio) for b in das[cj.MAOS].values())
    assert len(das[cj.TERCAS]) == 27
    h.executar(cp.curvar(e, [v.id for v in vigas], flecha=0.0))
    assert all(q[2] == pytest.approx(H) for b in _das(e, e.conjuntos_metalicos[0]).values() for q in (b.inicio, b.fim))
    h.desfazer()
    h.desfazer()
    assert [(b.id, b.inicio, b.fim) for b in e.barras_metalicas] == antes


def test_curvar_um_portico_so_ou_para_o_lado_recusa_com_motivo():
    _p, e, vigas = _cobertura(flecha=0.0, porticos=2)
    _por(e, cj.TERCAS, base=[vigas[0].id], posicao=cj.ESPACAMENTO, espacamento=1.6)
    with pytest.raises(cm.ComandoRecusado, match="dois pórticos paralelos"):
        cp.curvar(e, [vigas[0].id], flecha=1.0)
    with pytest.raises(cm.ComandoRecusado, match="fora do plano do pórtico"):
        cp.curvar(e, [v.id for v in vigas], flecha=1.0, curva_para=bm.DIREITA)


def test_oitao_sobe_ate_o_arco():
    _p, e, vigas = _cobertura()
    b = _das(e, _por(e, cj.FECHAMENTO, pontos=[(0.0, 0.0, 0.0), (VAO, 0.0, 0.0), (VAO, 0.0, H), (0.0, 0.0, H)], vao_maximo=3.0, espacamento=0.9, linhas=0))
    topos = {round(x.fim[0], 3): x.fim[2] for k, x in b.items() if k.startswith("M")}
    assert topos[3.0] == pytest.approx(H - 9.1 + math.sqrt(R * R - 9.0), abs=2e-3)   # 1 mm da linha que o desenha
    assert max(x.inicio[2] for k, x in b.items() if k[0] == "L") > H


def test_arco_com_as_macros_se_calcula_e_fica_travado():
    p, e, vigas = _cobertura()
    base = [vigas[0].id]
    _por(e, cj.TERCAS, base=base, posicao=cj.ESPACAMENTO, espacamento=1.6, perfil="W 150 × 13,0")
    _por(e, cj.COBERTURA, base=base, paineis=8)
    soltas = {q.elemento_id: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    _por(e, cj.MAOS, base=base, cada=1)
    s = pdm.portico_resolvido(p, e)
    assert not [d for d in s[0].diagnosticos if d.gravidade == "erro"]
    r = {q.elemento_id: q for q in ve.verificar(p, e, s).perfis}
    L = 2 * R * MEIO
    assert soltas[vigas[1].id].destravado == pytest.approx(L, abs=0.02) and r[vigas[1].id].destravado == pytest.approx(L / 8, abs=0.02)
