"""CAL.20 (D-2707): todo trecho de momento negativo no meio do vão, separado dos apoios, é dimensionado e armado com
pelo menos a mínima, como o CAD/Vigas do TQS, e o aviso de cobertura usa os critérios com que a viga foi armada.

Caso (V20 da Cobertura do edifício-exemplo: 15 × 60 cm, 14 m, corrida sobre duas vigas rígidas), envoltória digitada por
trechos retos, M (kN·m) em x (m): 0 em 0; 12 em 2; −19,19 em 4,5; 7 em 7; −19,03 em 9,5; 12 em 12; 0 em 14.

Oráculo à mão:
- zeros por semelhança de triângulos: 2 + 2,5·12/31,19 = 2,9618; 4,5 + 2,5·19,19/26,19 = 6,3318;
  7 + 2,5·7/26,03 = 7,6723; 9,5 + 2,5·19,03/31,03 = 11,0332;
- mínima (NBR 6118:2023, 17.3.5.2.1, Tabela 17.3, C30): 0,150 % × 15 × 60 = 1,35 cm²;
- 2 ø8 de porta-estribos = 1,005 cm² < 1,35 cm²: não servem de armadura desse trecho, embora resistam ao momento.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

X = (0.0, 2.0, 4.5, 7.0, 9.5, 12.0, 14.0)
M = (0.0, 12.0, -19.19, 7.0, -19.03, 12.0, 0.0)
ZEROS = (2.9618, 6.3318, 7.6723, 11.0332)
AS_MIN = 1.35
PAR = am.ParametrosArmacao(phi_porta=8.0, bitolas_flexao=(8.0, 10.0, 12.5, 16.0),
                           porta_na_capacidade=True, porta_como_reforco=True, juntar_porta_estribos=True, negativo_escalonado=True)


def _dimensionar(ms=M, tipo=VIGA, desprezivel=0.0):
    ap = (ApoioViga("V4", tipo, -0.075, 0.075), ApoioViga("V7", tipo, 13.925, 14.075))
    ent = VigaEntrada("V20", "V20", 0.15, 0.60, 14.0, ap, (VaoViga(1, 0.075, 13.925, *ap),))
    v = tuple((b - a) / (d - c) for a, b, c, d in zip(ms, ms[1:], X, X[1:]))
    esf = EsforcoViga("V20", DIGITADO, (DiagramaViga("ELU1", ELU, X, ms, (*v, v[-1])),))
    return dm.dimensionar_viga(ent, esf, dm.ParametrosViga(fck=30.0, negativo_desprezivel_apoio_viga=desprezivel))


def _principais_em_cima(arm, x):
    return sum(b.qtd * math.pi * (b.phi / 20.0) ** 2 for b in arm.barras
               if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL and b.s0 <= x <= b.s1)


def test_cada_trecho_negativo_do_vao_tem_a_sua_secao():
    secoes = [(s.rotulo, s.s, s.md) for s in _dimensionar().flexao if s.md < 0.0]
    assert secoes == [("Vão 1 (negativo)", 4.5, pytest.approx(-19.19)), ("Vão 1 (negativo 2)", 9.5, pytest.approx(-19.03))]


def test_os_dois_trechos_levam_a_minima():
    res = _dimensionar()
    arm = am.armar_viga(res, PAR)
    for x in (4.5, 9.5, *(z + d for z, d in zip(ZEROS, (0.01, -0.01, 0.01, -0.01)))):
        assert _principais_em_cima(arm, x) >= AS_MIN, x
    assert not [d for d in am.descobertos(arm.barras, res, PAR) if d[0] == am.SUPERIOR]
    # 0,98 m entre as duas: a ø10 corrida (0,98·0,785 = 0,77) pesa menos que o ø8 de porta-estribos com dois traspasses
    # (0,98 + 2·0,39)·0,503 = 0,88: uma barra só, como no TQS
    assert len([b for b in arm.barras if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL]) == 1
    # a barra passa do ponto de momento nulo: aℓ + ℓb de cada lado, ou segue pela barra vizinha
    lb = am.lb_cm(30.0, 10.0, 500.0, False, res.parametros.crit) / 100.0
    a_l = res.cortante[0].a_l
    for x in (ZEROS[0] - a_l - lb + 0.01, ZEROS[3] + a_l + lb - 0.01):
        assert _principais_em_cima(arm, x) >= AS_MIN


def test_trecho_ligado_ao_apoio_fica_com_a_armadura_do_apoio():
    """Negativo contínuo do apoio até o meio do vão, menor que o do apoio: nada de seção nova no vão. O segundo trecho,
    separado, ganha a dele mesmo sendo menor que o do apoio (antes ficava só com o porta-estribos)."""
    rotulos = {s.rotulo: s.md for s in _dimensionar((-40.0, -5.0, -19.19, 7.0, -12.0, 12.0, 0.0)).flexao if s.md < 0.0}
    assert set(rotulos) == {"Apoio V4", "Vão 1 (negativo)"}
    assert rotulos["Vão 1 (negativo)"] == pytest.approx(-12.0)


def test_bitola_imposta_no_negativo_do_vao_vale_nos_outros_trechos():
    res = _dimensionar()
    arm = am.armar_viga(res, am.ParametrosArmacao(bitolas_impostas=(("Vão 1 (negativo)", 12.5),)))
    assert {b.phi for b in arm.barras if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL} == {12.5}


def test_viga_em_pilares_segue_a_mesma_regra():
    assert len([s for s in _dimensionar(tipo=PILAR).flexao if "(negativo" in s.rotulo]) == 2


def _capacidade(b, h, phi, qtd):
    """MRd que a conferência atribui a `qtd` barras `phi` (mm) em cima, numa seção b × h (m), C30, c = 2 cm, ø5."""
    ap = (ApoioViga("V1", VIGA, -0.05, 0.05), ApoioViga("V2", VIGA, 5.95, 6.05))
    ent = VigaEntrada("V", "V", b, h, 6.0, ap, (VaoViga(1, 0.05, 5.95, *ap),))
    esf = EsforcoViga("V", DIGITADO, (DiagramaViga("ELU1", ELU, (0.0, 3.0, 6.0), (0.0, 4.0, 0.0), (1.3, -1.3, -1.3)),))
    res = dm.dimensionar_viga(ent, esf, dm.ParametrosViga(fck=30.0, cobrimento=0.02))
    n = qtd * phi ** 2 / res.parametros.phi_long ** 2
    return am._cap_equivalente(am.capacidade(res, PAR), am.SUPERIOR, n, (0, 0.0), 3.0)


def test_viga_de_10_cm_conta_as_barras_finas():
    """10 × 75: 2 ø16 não cabem lado a lado (10 − 2·2,5 − 3,2 = 1,8 cm livres) e as barras «resistiam 0,00». A maior bitola
    de que 2 cabem é a ø12,5 (2,5 cm livres): T = 2,4544·50/1,15 = 106,71 kN; x = 106,71/(0,68·10·3/1,4) = 7,323 cm;
    MRd = 106,71·(71,875 − 0,4·7,323) = 73,57 kN·m. 2 ø10 pela área: 73,57·1,5708/2,4544 = 47,09, abaixo do exato de
    2 ø10, 68,30·(72 − 0,4·4,687) = 47,89 (a favor da segurança)."""
    assert _capacidade(0.10, 0.75, 10.0, 2) == pytest.approx(47.09, abs=0.02)


def test_viga_baixa_conta_as_barras_finas_a_favor_da_seguranca():
    """14 × 20: 2 ø16 passam de x/d = 0,45 (0,51). 2 ø8 (1,005 cm²) pela área, sobre 2 ø12,5: MRd de 2 ø12,5 =
    106,71·(16,875 − 0,4·5,227) = 15,78 kN·m, vezes 1,005/2,454 = 6,46; o exato de 2 ø8 é 43,71·(17,1 − 0,857) = 7,10."""
    assert _capacidade(0.14, 0.20, 8.0, 2) == pytest.approx(6.46, abs=0.03)


def test_residuo_da_analise_nao_vira_aviso():
    """0,05 kN·m (menos que a última casa das listagens, 0,01 tf·m) sem barra não é falta; 0,5 kN·m é."""
    for m, avisos in ((-0.05, 0), (-0.5, 1)):
        res = _dimensionar((0.0, 12.0, 20.0, 20.0, 20.0, 12.0, m))
        baixo = [b for b in am.armar_viga(res, PAR).barras if b.face != am.SUPERIOR]
        assert len([a for a in am.cobertura(baixo, res, PAR) if "superior" in a]) == avisos


def test_o_aviso_usa_os_criterios_da_armacao(monkeypatch):
    """O processamento confere a cobertura com os mesmos critérios com que armou (antes, com os de fábrica do motor)."""
    from estructo.vigas import processamento as pr
    from test_fatia_viga_grelha import caso
    proj, ed, ter, v = caso(q=20.0)
    usados, original = [], am.cobertura
    monkeypatch.setattr(am, "cobertura", lambda barras, res, par=None: usados.append(par) or original(barras, res, par))
    assert pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id].ok
    assert usados[-1] == pr.parametros_armacao(proj, ed, v)       # as anteriores são as de dentro do `armar_viga`


def test_trecho_sem_barra_reprova_a_viga(monkeypatch):
    """Nenhuma barra embaixo com 78 kN·m no vão: «Não atende» no resumo e erro VIG-13 na Central. Com as barras do
    detalhamento, nem um nem outro; com barra fina demais (há resistência), só o aviso."""
    from estructo import avisos as av
    from estructo import resultados_grupos as rg
    from estructo.vigas import central, processamento as pr
    from types import SimpleNamespace
    from test_fatia_viga_grelha import caso
    original = am.sem_barra
    for tirar in (False, True):
        monkeypatch.setattr(am, "sem_barra", lambda barras, res, par: original(
            [b for b in barras if not tirar or b.face != am.INFERIOR], res, par))
        proj, ed, ter, v = caso(q=20.0)
        proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
        vp = proc.vigas[v.id]
        (a,), _ = rg._vigas(ed, SimpleNamespace(vigas={ter.id: proc}, erros_vigas={}), {})
        erros = [x for x in central.avisos_de_vigas(proj, ed, [vp.resultado_central(ter.id)]) if x.codigo == "VIG-13"]
        assert bool(vp.sem_barra) == tirar and (a.situacao == rg.NAO_ATENDE) == tirar
        assert [e.gravidade for e in erros] == ([av.ERRO] if tirar else [])
    res, par = vp.dimensionamento, pr.parametros_armacao(proj, ed, v)
    finas = [replace(b, phi=8.0) if b.face == am.INFERIOR else b for b in vp.armacao.barras]
    assert am.cobertura(finas, res, par) and not original(finas, res, par)


def test_trechos_vizinhos_levam_uma_barra_so():
    """Dois negativos a menos de 2·(aℓ + ℓb) um do outro: as barras se encontrariam; sai uma só, corrida, como no TQS."""
    res = _dimensionar((0.0, 12.0, -19.19, 0.5, -19.03, 12.0, 0.0))
    assert len([s for s in res.flexao if "(negativo" in s.rotulo]) == 2
    arm = am.armar_viga(res, PAR)
    longas = [b for b in arm.barras if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL]
    assert len(longas) == 1 and longas[0].s0 < 2.96 and longas[0].s1 > 11.03
    assert not [d for d in am.descobertos(arm.barras, res, PAR) if d[0] == am.SUPERIOR]


def test_trechos_longe_um_do_outro_levam_duas_barras():
    """5,57 m entre os pontos de momento nulo (3 + 2·19/31 = 4,226 e 9 + 2·12/30 = 9,80), 3,5 m entre as barras: ø10 corrida
    3,5·0,785 = 2,75 contra (3,5 + 0,78)·0,503 = 2,15 do porta-estribos. Ficam duas barras, com o porta-estribos entre elas, e um só corte."""
    xs = (0.0, 1.5, 3.0, 5.0, 9.0, 11.0, 12.5, 14.0)
    ap = (ApoioViga("V4", VIGA, -0.075, 0.075), ApoioViga("V7", VIGA, 13.925, 14.075))
    ent = VigaEntrada("V20", "V20", 0.15, 0.60, 14.0, ap, (VaoViga(1, 0.075, 13.925, *ap),))
    ms = (0.0, 12.0, -19.0, 12.0, 12.0, -18.0, 12.0, 0.0)
    v = tuple((b - a) / (d - c) for a, b, c, d in zip(ms, ms[1:], xs, xs[1:]))
    res = dm.dimensionar_viga(ent, EsforcoViga("V20", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, (*v, v[-1])),)),
                              dm.ParametrosViga(fck=30.0))
    arm = am.armar_viga(res, PAR)
    assert len([b for b in arm.barras if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL]) == 2
    assert len(am.cortes(arm, res, PAR)) == 2                     # o do maior negativo e o do positivo


def test_apoio_com_negativo_desprezado_nao_esconde_o_do_vao():
    """O apoio extremo em viga com |Md| = 0,2 < 0,69 kN·m fica sem barra (D-2352), mas o trecho ligado a ele chega a
    −19,19 no vão, menos que os −40 do outro apoio: leva a mínima, 1,35 cm² (revisão independente)."""
    res = _dimensionar((-0.1, -1e-6, -19.19, 10.0, 12.0, 12.0, -40.0), desprezivel=0.69)
    assert [s.rotulo for s in res.flexao if s.md < 0.0] == ["Apoio V7", "Vão 1 (negativo)"]
    assert _principais_em_cima(am.armar_viga(res, PAR), 4.5) >= AS_MIN


def test_barra_juntada_e_escalonada_guarda_a_minima_no_trecho_menor():
    """−90 e −10 kN·m a 5 m um do outro, a barra é uma só; a ponta fina do escalonamento não pode ficar abaixo da
    mínima do trecho menor (revisão independente: ficavam 2 ø8, 1,005 cm²)."""
    res = _dimensionar((0.0, 12.0, -90.0, 2.0, -10.0, 12.0, 0.0))
    assert _principais_em_cima(am.armar_viga(res, PAR), 9.5) >= AS_MIN


def test_ponta_sem_barra_reprova_mesmo_com_barra_no_meio():
    """Com as barras de baixo só de 4 a 10 m, os trechos de fora (até 12 kN·m) não têm nenhuma: a viga não atende."""
    res = _dimensionar()
    barras = [replace(b, s0=4.0, s1=10.0) if b.face == am.INFERIOR else b for b in am.armar_viga(res, PAR).barras]
    assert len([t for t in am.sem_barra(barras, res, PAR) if "inferior" in t]) == 2


def test_vao_sem_negativo_nao_ganha_secao_negativa():
    """VI.11b2c11, OBRA-4: envoltória toda positiva (a viga gira com o vento e o mínimo nos apoios também é positivo), com o
    menor valor, 2,79 kN·m, no meio do vão. Não há tração em cima: sem seção negativa, e a armação não para com erro."""
    res = _dimensionar((8.0, 12.0, 2.79, 7.0, 9.0, 12.0, 8.0))
    assert [s.rotulo for s in res.flexao] == ["Vão 1"]
    assert am.armar_viga(res, PAR).barras
