"""P.12c-escada4: o cálculo da escada lisa ligado ao detalhamento do modelo (`aplicacoes.escada_lisa_dimensionamento`,
D-891 item 9).

O motor (`escada_lisa_calculo`) tem os oráculos dele em test_calculadora_escada_p12c.py e
test_escada_negativo_pontas_p12c.py. Aqui o oráculo é o mapeamento da rotina de escadas do Eng. Rodrigo (lisa.lsp 1.9,
`esc:dim-lance` e `esc:escolher`), refeito à mão:

- `esc:escolher(As, fi0, smin, smax)`: a primeira bitola ≥ fi0 com s = mín(smax; 2,5·⌊(100·π·(φ/20)²/As)/2,5⌋) ≥ smin;
- E1 do edifício-modelo: h = 12 cm, b = 1,20 m, c = 2,5 cm, C30, espelho 18 e piso 28 (1/cos α = √(1 + (18/28)²) =
  1,188808), lance de 4,20 m em projeção, V6 com eixo em s = 0 e V7 com eixo em s = (4,425 + 4,575)/2 = 4,50 m:
  vão 4,20 m de lance + 0,30 m de patamar no topo, as duas pontas articuladas (apoiadas);
- ρmín = 0,15 % (C30, Tabela 17.3): As,mín = 0,15 %·12·100 = 1,80 cm²/m; negativo apoiado 0,67·1,80 = 1,206 cm²/m:
  ø6,3: 100·0,311725/1,206 = 25,85 → mín(20; 25) = 20 ≥ 10 → ø6,3 C/20 (smax = mín(20; 2·12) = 20);
- principal (As do motor 10,465 cm²/m): ø8: 50,27/10,465 = 4,80 → 2,5 < 10; ø10: 78,54/10,465 = 7,50 → 7,5 < 10;
  ø12,5: 122,72/10,465 = 11,73 → 10 → ø12,5 C/10 (As,ef = 12,272 cm²/m);
- distribuição: máx(0,2·12,272; 0,9; 0,5·1,80) = 2,4544: ø5: 19,635/2,4544 = 8,0 → 7,5 < 10; ø6,3: 31,17/2,4544 =
  12,70 → 12,5 → ø6,3 C/12,5;
- quantidades da rotina, q = 1 + ⌈(b − 2c)/s⌉ = 1 + ⌈115/s⌉: N1 C/10 → 13; negativa C/20 → 7;
- ℓb (9.4.2.4, boa aderência, C30): fbd = 2,25·0,7·0,3·30^(2/3)/1,4 = 3,25861 MPa; ø6,3: 6,3/4·434,78/3,25861 =
  210,1 mm ≥ 25ø = 157,5 → 22 cm (para cima, como a rotina);
- armação de partida (lance sem apoios no corte): vão = lance = 4,20 m, negativa até 0,15·ℓ desenvolvido =
  0,15·4,20·1,188808 = 0,748949 m → reto 74,9 cm, no lugar de 1/4 do vão (0,25·4,20·1,188808 = 124,8 cm).
"""
import copy
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import escada_lisa_calculo as ec
from estructo.aplicacoes import escada_lisa_dimensionamento as edim
from estructo.aplicacoes.escada_apoios import ApoioNoCorte
from estructo.modelo.elementos import CargaAplicada

U = math.sqrt(1 + (18 / 28) ** 2)


@pytest.fixture(scope="module")
def modelo():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    # oráculo à mão com h = 12 cm; a E1 do modelo tem 17 cm desde a P.12c-escada5 (29/11/2026)
    pav.escadas[0].espessura = 0.12
    return e, pav, pav.escadas[0]


@pytest.mark.parametrize("as_, fi0, smax, esperado", [
    (10.465, 8.0, 20.0, (12.5, 0.10)),
    (1.206, 6.3, 20.0, (6.3, 0.20)),
    (2.4544, 5.0, 30.0, (6.3, 0.125)),
    (3.35, 8.0, 20.0, (8.0, 0.15)),          # ø8: 50,27/3,35 = 15,005 → 15
    (60.0, 8.0, 20.0, None),                 # ø20: 314,16/60 = 5,2 → 5 < 10: nenhuma
])
def test_escolher_da_rotina(as_, fi0, smax, esperado):
    assert edim.escolher(as_, fi0, 10.0, smax) == esperado


def test_dados_de_calculo_da_e1(modelo):
    e, pav, esc = modelo
    d = ea.dados_da_escada(e, pav, esc, el.ParametrosEscada())
    dc = edim.dados_de_calculo(esc, d.apoios, d.cobrimento, d.fck)
    assert (dc.vao, dc.patamar, dc.lado_patamar) == (pytest.approx(4.20), pytest.approx(0.30), "topo")
    assert (dc.h, dc.largura, dc.espelho, dc.piso) == pytest.approx((0.12, 1.20, 0.18, 0.28))
    assert (dc.revestimento, dc.acidental, dc.fck, dc.cobrimento) == (1.0, 3.0, 30.0, 0.025)
    assert dc.psi2 == 0.4                       # acidental padrão de acesso público (Tabela 11.2; esc:calc da rotina)
    assert (dc.vinculo_pe, dc.vinculo_topo) == ("apoiado", "apoiado")


def test_cargas_e_vinculos_do_modelo(modelo):
    e, pav, esc = modelo
    d = ea.dados_da_escada(e, pav, esc, el.ParametrosEscada())
    outra = copy.deepcopy(esc)
    outra.cargas = [CargaAplicada("Permanente", 1.5), CargaAplicada("Permanente", 0.5), CargaAplicada("Variável", 2.5)]
    outra.apoios = [replace(outra.apoios[0], ligacao="Engastada"), outra.apoios[1]]
    dc = edim.dados_de_calculo(outra, d.apoios, d.cobrimento, d.fck)
    assert (dc.revestimento, dc.acidental, dc.psi2) == (2.0, 2.5, 0.3)
    assert (dc.vinculo_pe, dc.vinculo_topo) == ("engastado", "apoiado")


def test_sobra_nas_duas_pontas_vai_a_um_patamar():
    """Eixo do pé em s = −0,10 e do topo em s = L + 0,30: patamar de 0,30 no topo e os 0,10 do pé somados ao lance
    (carga do lance, maior: CONSERVADOR)."""
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    esc = next(p for p in e.pavimentos if p.escadas).escadas[0]
    L = 4.2
    apoios = (ApoioNoCorte("Viga", "VA", "Início", -0.20, 0.0, 0.0, 0.5),
              ApoioNoCorte("Viga", "VB", "Fim", L + 0.20, L + 0.40, 2.88, 0.5))
    dc = edim.dados_de_calculo(esc, apoios, 0.025, 30.0)
    assert (dc.vao, dc.patamar, dc.lado_patamar) == (pytest.approx(4.30), pytest.approx(0.30), "topo")


def test_parametros_da_e1_pela_rotina(modelo):
    e, pav, esc = modelo
    d = ea.dados_da_escada(e, pav, esc)
    p = d.parametros
    assert p.calculado
    assert (p.bitola_principal, p.espacamento_principal) == (12.5, 0.10)
    assert (p.bitola_distribuicao, p.espacamento_distribuicao) == (6.3, 0.125)
    assert (p.bitola_negativa, p.espacamento_negativa) == (6.3, 0.20)
    assert (p.bitola_reforco, p.espacamento_reforco) == (6.3, 0.20)          # fr, sr = fn, sn (esc:dim-lance)
    assert p.extensao_negativa == pytest.approx(0.15 * (4.2 * U + 0.30), abs=1e-4)
    arm = el.armar(d.escada, d.cobrimento, p, d.apoios, d.fck)
    q = {x.familia: (x.bitola, x.quantidade) for x in arm.pecas}
    assert q["inferior"] == (12.5, 13) and q["negativa"] == (6.3, 7)
    neg = arm.peca("negativa")
    assert neg.trechos_cm[2] == el.lb_cm(30.0, 6.3) == 22.0                     # ancoragem da rotina, ℓb do ø6,3


def test_negativo_do_topo_maior_sobe_a_principal(modelo):
    """`esc:dim-lance`: a principal cobre o negativo do topo; com As do topo maior, ela é escolhida para ele."""
    e, pav, esc = modelo
    d = ea.dados_da_escada(e, pav, esc, el.ParametrosEscada())
    r = ec.calcular(edim.dados_de_calculo(esc, d.apoios, d.cobrimento, d.fck))
    topo = r.negativos["topo"]
    r.negativos["topo"] = replace(topo, camada=replace(topo.camada, as_calc=15.0))
    p = edim.parametros_da_rotina(r)
    # ø12,5: 122,72/15 = 8,18 → 7,5 < 10; ø16: 201,06/15 = 13,4 → 12,5
    assert (p.bitola_principal, p.espacamento_principal) == (16.0, 0.125)


def test_avisos_do_calculo_da_e1(modelo):
    e, pav, esc = modelo
    av = ea.avisos_do_calculo(e, pav, esc)
    assert any("flecha" in a for a in av)                       # h = 12 cm num vão de 4,50 m
    assert any("sem carga lançada" in a for a in av)
    assert any("negativo do pé" in a and "ℓb = 22 cm" in a for a in av)
    assert any("negativo do topo" in a and "não tem barra em cima" in a for a in av)
    _docs, avisos = el.documentos(e, pav)
    assert set(av) <= set(avisos)


def test_reconciliacao_refaz_o_calculo_e_mantem_o_manual(modelo):
    e, pav, esc = modelo
    calc = ea.dados_da_escada(e, pav, esc).parametros
    outra = copy.deepcopy(esc)
    outra.espessura = 0.15
    pav2 = copy.copy(pav)
    novo = ea.dados_da_escada(e, pav2, outra, calc).parametros
    # h = 15: As,mín = 0,15 %·15·100 = 2,25 cm²/m; o negativo apoiado 0,67·2,25 = 1,5075 → ø6,3: 31,17/1,5075 =
    # 20,7 → mín(20; 30) = 20: ø6,3 C/20 de novo; a principal muda (motor, d maior)
    assert novo.calculado and novo != calc
    assert (novo.bitola_negativa, novo.espacamento_negativa) == (6.3, 0.20)
    manual = replace(calc, espacamento_principal=0.15, calculado=False)
    assert ea.dados_da_escada(e, pav2, outra, manual).parametros == manual


def test_partida_usa_a_extensao_calculada(modelo):
    _e, _pav, esc = modelo
    sem = copy.deepcopy(esc)
    sem.apoios = []
    dim = edim.dimensionar(sem, (), 0.025, 30.0)
    assert dim.dados.vao == pytest.approx(4.2) and dim.dados.patamar == 0.0
    assert dim.parametros.extensao_negativa == pytest.approx(0.748949, abs=1e-4)
    arm = el.armar(sem, 0.025, dim.parametros)
    assert arm.peca("negativa").reto_cm == pytest.approx(74.9)
    assert el.armar(sem, 0.025).peca("negativa").reto_cm == pytest.approx(124.8)    # 1/4 do vão, o arranjo antigo


def test_fora_do_calculo(modelo):
    _e, _pav, esc = modelo
    assert edim.dimensionar(replace(copy.deepcopy(esc), tipo="Plissada"), (), 0.025, 30.0) is None
    assert edim.dimensionar(replace(copy.deepcopy(esc), patamar_altura=0.18 * 8), (), 0.025, 30.0) is None


def test_motor_que_recusa_fica_na_partida_com_aviso(modelo):
    """Revisão: h = 8 cm e q = 15 kN/m² não cabem com armadura simples. ID.2 (D-1291): o motor levanta `NaoCabe` e a
    escada é impossível de dimensionar (`recusa`; o «Detalhar elementos» põe o detalhe com a tarja, sem a partida ø8
    C/15); os dados do editor seguem com a partida e a Central diz o motivo."""
    e, pav, esc = modelo
    ruim = copy.deepcopy(esc)
    ruim.espessura = 0.08
    ruim.cargas = [CargaAplicada("Variável", 15.0)]
    dim = edim.dimensionar(ruim, ea.dados_da_escada(e, pav, esc, el.ParametrosEscada()).apoios, 0.025, 30.0)
    assert dim.resultado is None and dim.parametros is None
    assert dim.recusa and "não cabe" in dim.recusa and any("não cabe" in a for a in dim.avisos)
    pav.escadas[0] = ruim
    try:
        assert ea.dados_da_escada(e, pav, ruim).parametros == el.ParametrosEscada()
        assert any("não cabe" in a for a in ea.avisos_do_calculo(e, pav, ruim))
        docs, _av = el.documentos(e, pav)
        assert [d.aplicacao["tipo"] for d in docs] == ["impossivel_dimensionar"]
    finally:
        pav.escadas[0] = esc


def test_flecha_com_es_em_kn_por_cm2():
    """Correção do P.12c-escada4: o motor das vigas (`vigas.els.flecha`) recebe Es em kN/cm²; com 210 000 o αe saía
    78,2 em vez de 7,82 e a flecha ficava 2,4 vezes menor (a rotina de escadas, `esc:calc`, dá a mesma conta abaixo).
    Oráculo [C] à mão, ℓ = 4,00 m sem patamar, h = 12 cm, espelho 17,5, piso 28, C30, revestimento 1,0, q = 3,0,
    ψ2 = 0,3, principal do motor ø10 C/10 (As = 7,853982 cm²/m, d = 9,0 cm):
    cos α = 28/√(28² + 17,5²) = 0,847998; hm = 12/0,847998 + 17,5/2 = 22,900972 cm; g = 25·0,22900972 + 1 =
    6,725243; qqp = 6,725243 + 0,3·3 = 7,625243 kN/m²; Mqp = 7,625243·4²/8 = 15,250486 kN·m = 1525,0486 kN·cm;
    Ecs = (0,8 + 0,2·30/80)·5600·√30 = 26 838,41 MPa = 2683,8405 kN/cm²; αe = 21 000/2683,8405 = 7,824608;
    fctm = 0,3·30^(2/3) = 2,896468 MPa; Ic = 100·12³/12 = 14 400 cm⁴; Mr = 1,5·0,2896468·14 400/6 = 1042,7285 kN·cm;
    xII = (−αe·As + √((αe·As)² + 2·100·αe·As·d))/100 = 2,767681 cm; III = 100·xII³/3 + αe·As·(d − xII)² = 3093,683 cm⁴;
    Ieq = (Mr/Ma)³·Ic + (1 − (Mr/Ma)³)·III = 6707,648 cm⁴; ai = 5/48·Mqp·ℓ²/(Ecs·Ieq) = 1,411905 cm;
    ξ(1) = 0,68·0,996·1^0,32 = 0,67728; αf = 2 − 0,67728 = 1,32272; at = 1,411905·2,32272 = 3,279460 cm > ℓ/250 = 1,60."""
    r = ec.calcular(ec.DadosEscadaLisa(vao=4.0))
    assert (r.principal.bitola, r.principal.espacamento) == (10.0, 0.10)
    assert r.flecha.e2.ae == pytest.approx(7.824608, rel=1e-6)
    assert r.flecha.ai == pytest.approx(1.411905, rel=1e-5)
    assert r.flecha.ai * (1 + r.flecha.alpha_f) == pytest.approx(3.279460, rel=1e-5)
    assert not r.flecha_ok


def test_e1_do_modelo_com_17_cm_atende_a_flecha():
    """P.12c-escada5 (Eng. Rodrigo, 29/11/2026): a E1 do edifício-modelo tem h = 17 cm porque com 12 cm a flecha total
    passa de ℓ/250. Conferência: flecha total = aᵢ·(1 + αf) ≤ ℓ/250 = 450/250 = 1,80 cm (17.3.2.1, Tabela 13.3)."""
    from tools.exemplo_3d import projeto_exemplo
    from estructo.aplicacoes import escada_apoios as eap
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    esc = pav.escadas[0]
    assert esc.espessura == pytest.approx(0.17)
    apoios, _ = eap.apoios_no_corte(e, pav, esc)
    dim = edim.dimensionar(esc, apoios, el.cobrimento_da_escada(e), float(e.fck_do_pavimento(pav)))
    f = dim.resultado.flecha
    assert f.lim == pytest.approx(450 / 250)
    assert f.ai * (1 + f.alpha_f) <= f.lim
    assert not any("flecha" in a for a in ea.avisos_do_calculo(e, pav, esc))
