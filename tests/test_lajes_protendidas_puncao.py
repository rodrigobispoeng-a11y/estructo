"""LP.7a: a protensão das lajes na punção (NBR 6118:2023, 19.5.3.2, 19.5.4, 19.5.5 e 20.3.2.6; hipóteses na D-1236).

Oráculo à mão, sem o código do Estructo. Pilar 40 × 30 cm (x × y) centrado em (6; 6) m, laje h = 20 cm, d = 15 cm,
pilar interno. Cabos de uma cordoalha CP190 RB 12,7, P0 = 150 kN, perda estimada da RPU 15 %. Para isolar a
distribuição de σcp e de τPd, os casos abaixo vão SEM perdas imediatas (μ = k = 0, acomodação 0: `SEM_IMEDIATAS`), e
então P∞ = 150 · 0,85 = 127,5 kN; NSd = 0,9 · P∞ = 114,75 kN (γp favorável, 11.7.1). As perdas imediatas até o pilar
(D-1271) têm oráculo próprio em `test_forca_infinita_no_pilar_com_atrito_e_acomodacao`.

Perfil dos cabos (altura do eixo acima do fundo): em V, 16 cm sobre os pilares (0, 6, 12 m) e 4 cm no meio dos vãos
(3 e 9 m): inclinação 12 cm / 300 cm = 0,04; sen α = 0,04/√(1 + 0,04²) = 0,039968.

- RPU em x, largura 1,0 m, 4 cabos em y = 5,90; 5,97; 6,03; 6,10 (todos dentro do pilar).
  Largura do C′ em x: b = 30 + 2·(2·15) = 90 cm; σlocal = 10·4·114,75/(20·90) = 2,55 MPa;
  RPU espalhada: 4·114,75 kN / 1,0 m / 0,20 m = 2295 kN/m² = 2,295 MPa. σcp,x = mín = 2,295 MPa.
- RPU em y, largura 2,0 m, 5 cabos em x = 5,2; 5,6; 6,0; 6,4; 6,8. A até 2d = 30 cm do pilar (x de 5,8 a 6,2):
  5,6 (20 cm), 6,0 (dentro), 6,4 (20 cm). b = 40 + 60 = 100 cm; σlocal = 10·3·114,75/(20·100) = 1,72125 MPa;
  espalhada = 5·114,75/2,0/0,20 = 1434,375 kN/m² = 1,434375 MPa. σcp,y = 1,434375 MPa.
- 19.5.5: a menos de d/2 = 7,5 cm da face: os 4 cabos em x e o de x = 6,0. Cada um cruza o contorno C′ (a 30 cm das
  faces) duas vezes, descendo ao se afastar do pilar (alivia): Σ Pk,inf·sen α = 10·127,5·0,039968 = 50,959 kN.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.modelo.protensao_lajes import CaboLaje, RegiaoProtensaoUniforme
from estructo.puncao import protensao as pt

PILAR = [(5.8, 5.85), (6.2, 5.85), (6.2, 6.15), (5.8, 6.15)]
ALTURAS = [(0.0, 16.0), (0.25, 4.0), (0.5, 16.0), (0.75, 4.0), (1.0, 16.0)]
SEN = 0.04 / math.sqrt(1.0 + 0.04 ** 2)
SEM_IMEDIATAS = (0.0, 0.0, 0.0, 210_000.0)          # (μ, k, acomodação mm, Ep MPa)


def _cabos(rpu, direcao, posicoes):
    saida = []
    for i, v in enumerate(posicoes, start=1):
        pts = [(0.0, v), (12.0, v)] if direcao == "x" else [(v, 0.0), (v, 12.0)]
        saida.append(CaboLaje(nome=f"{rpu.nome}.{i}", rpu_id=rpu.id, pontos=pts, cordoalhas=1, bitola=12.7,
                              forca_p0=150.0, alturas=list(ALTURAS)))
    return saida


def pavimento(y_dentro=(6.0,)):
    rx = RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(0.0, 6.0), (12.0, 6.0)], largura=1.0)
    ry = RegiaoProtensaoUniforme(nome="RPU 2", pontos=[(6.0, 0.0), (6.0, 12.0)], largura=2.0, direcao="Secundária")
    xs = sorted({5.2, 5.6, 6.4, 6.8, *y_dentro})
    cabos = _cabos(rx, "x", (5.90, 5.97, 6.03, 6.10)) + _cabos(ry, "y", xs)
    longe = CaboLaje(nome="avulso", pontos=[(0.0, 9.0), (12.0, 9.0)], forca_p0=150.0, alturas=list(ALTURAS))
    return SimpleNamespace(rpus=[rx, ry], cabos_laje=cabos + [longe])


@pytest.fixture(scope="module")
def prot():
    return pt.protensao_no_pilar(pavimento(), PILAR, 15.0, 20.0, perdas=SEM_IMEDIATAS)


def test_forca_infinita_com_a_perda_estimada_da_rpu():
    pav = pavimento()
    assert pt.forca_infinita(pav.cabos_laje[0], pav.rpus[0]) == pytest.approx(127.5)
    assert pt.forca_infinita(pav.cabos_laje[-1], None) == pytest.approx(127.5)          # avulso: 15 % padrão


def test_forca_infinita_no_pilar_com_atrito_e_acomodacao():
    """D-1271. Oráculo à mão (NBR 6118:2023, 9.6.3.3.2.2 e 9.6.3.3.2.3), cabo RETO de 12 m (sem curvatura: só k),
    uma cordoalha CP190 RB 12,7 (Ap = 1,002 cm², D-1276), P0 = 150 kN no macaco, ativa no início, k = 0,0035/m, δ = 10 mm,
    Ep = 210 000 MPa, perda diferida 15 %; pilar no meio (s = 6 m):
    - atrito: P(x) = 150·e^(−0,0035x); P(6) = 146,8828 kN; P(12) = 143,8305 kN;
    - acomodação: δ·Ep·Ap = 0,010·210·10⁶·1,002·10⁻⁴ = 210,42 kN·m; até w = 12 m a área entre o atrito e o espelho é
      2·[150·(1 − e^(−0,042))/0,0035 − 12·143,8305] = 73,516 kN·m < 210,42: a acomodação passa do cabo todo e a força
      cai por igual de (210,42 − 73,516)/12 = 11,4087 kN além do espelho: P0(6) = 2·143,8305 − 146,8828 − 11,4087 =
      129,3694 kN;
    - P∞(6) = 0,85·129,3694 = 109,9640 kN (diferidas sobre a força de t = 0, como a listagem de perdas do TQS)."""
    rpu = RegiaoProtensaoUniforme(nome="R", pontos=[(0.0, 0.0), (12.0, 0.0)], largura=1.0)
    cabo = CaboLaje(nome="R.1", rpu_id=rpu.id, pontos=[(0.0, 0.0), (12.0, 0.0)], cordoalhas=1, bitola=12.7,
                    forca_p0=150.0, alturas=[(0.0, 10.0), (1.0, 10.0)])
    assert pt.forca_infinita(cabo, rpu, 6.0, (0.08, 0.0035, 10.0, 210_000.0)) == pytest.approx(109.9640, rel=2e-4)
    # sem o ponto, ou sem perdas imediatas: P0·(1 − perda)
    assert pt.forca_infinita(cabo, rpu) == pytest.approx(127.5)
    assert pt.forca_infinita(cabo, rpu, 6.0, SEM_IMEDIATAS) == pytest.approx(127.5)


def test_cabos_a_ate_2d_e_direcao(prot):
    x = sorted(c.nome for c in prot.cabos if c.direcao == "x")
    y = sorted(c.nome for c in prot.cabos if c.direcao == "y")
    assert x == ["RPU 1.1", "RPU 1.2", "RPU 1.3", "RPU 1.4"]
    assert len(y) == 3 and "avulso" not in x + y
    assert prot.largura == {"x": pytest.approx(90.0), "y": pytest.approx(100.0)}


def test_sigma_cp_menor_entre_local_e_rpu_espalhada(prot):
    assert prot.sigma_local["x"] == pytest.approx(2.55, abs=1e-6)
    assert prot.sigma_rpu["x"] == pytest.approx(2.295, abs=1e-6)
    assert prot.sigma_cp["x"] == pytest.approx(2.295, abs=1e-6)
    assert prot.sigma_local["y"] == pytest.approx(1.72125, abs=1e-6)
    assert prot.sigma_rpu["y"] == pytest.approx(1.434375, abs=1e-6)
    assert prot.sigma_cp["y"] == pytest.approx(1.434375, abs=1e-6)


def test_componente_vertical_dos_cabos_a_menos_de_d_sobre_2(prot):
    com = [c for c in prot.cabos if c.cruzamentos]
    assert len(com) == 5 and all(len(c.cruzamentos) == 2 for c in com)
    for c in com:
        for alfa, _ in c.cruzamentos:
            assert alfa == pytest.approx(math.degrees(math.atan(0.04)), abs=1e-3)     # desce ao se afastar: +
    assert prot.p_sen == pytest.approx(10 * 127.5 * SEN, rel=1e-4)                     # 50,959 kN


def test_cabo_que_sobe_ao_se_afastar_agrava():
    """Perfil invertido (4 cm sobre o pilar, 16 cm no meio do vão): o cabo sobe ao sair do pilar e a componente vertical
    empurra a laje para baixo: −P·sen α em cada cruzamento."""
    rx = RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(0.0, 6.0), (12.0, 6.0)], largura=1.0)
    inv = [(f, 20.0 - h) for f, h in ALTURAS]
    cabo = CaboLaje(nome="c", rpu_id=rx.id, pontos=[(0.0, 6.0), (12.0, 6.0)], forca_p0=150.0, alturas=inv)
    pr = pt.protensao_no_pilar(SimpleNamespace(rpus=[rx], cabos_laje=[cabo]), PILAR, 15.0, 20.0, perdas=SEM_IMEDIATAS)
    assert pr.p_sen == pytest.approx(-2 * 127.5 * SEN, rel=1e-4)


def test_borda_livre_tira_2d_daquele_lado():
    pr = pt.protensao_no_pilar(pavimento(), PILAR, 15.0, 20.0, livres=frozenset({"superior"}), perdas=SEM_IMEDIATAS)
    assert pr.largura["x"] == pytest.approx(30.0 + 30.0)          # só o lado de baixo com laje
    assert pr.faces == {"x": 2, "y": 1}


def test_sem_cabos_perto_do_pilar():
    pav = SimpleNamespace(rpus=[], cabos_laje=[CaboLaje(nome="a", pontos=[(0.0, 9.0), (12.0, 9.0)], forca_p0=1.0)])
    assert pt.protensao_no_pilar(pav, PILAR, 15.0, 20.0, perdas=SEM_IMEDIATAS) is None
    assert pt.protensao_no_pilar(SimpleNamespace(rpus=[], cabos_laje=[]), PILAR, 15.0, 20.0, perdas=SEM_IMEDIATAS) is None


def test_colapso_progressivo_pelos_cabos_dentro_do_pilar(prot):
    """20.3.2.6: só com pelo menos 2 cabos em cada direção dentro do pilar. Com 1 em y, nada. Com 2 em y (x = 5,9 e
    6,1, mais os 4 em x): cada cabo cruza 2 faces; Ap·fpyd/fyd = 1,002·(0,9·1900/1,15)/(500/1,15) = 1,002·3,42 =
    3,4268 cm² por face (Ap da D-1276); 6 cabos · 2 faces = 41,12 cm²."""
    fyd = 500.0 / 1.15
    assert prot.as_equivalente(fyd, prot.faces) is None
    pr = pt.protensao_no_pilar(pavimento(y_dentro=(5.9, 6.1)), PILAR, 15.0, 20.0, perdas=SEM_IMEDIATAS)
    assert len(pr.dentro("x")) == 4 and len(pr.dentro("y")) == 2
    assert pr.as_equivalente(fyd, pr.faces) == pytest.approx(6 * 2 * 1.002 * 0.9 * 1900.0 / 500.0, rel=1e-9)


def test_cabo_sem_alturas_fica_sem_componente_vertical_com_aviso():
    pav = pavimento()
    for c in pav.cabos_laje:
        c.alturas = []
    pr = pt.protensao_no_pilar(pav, PILAR, 15.0, 20.0, perdas=SEM_IMEDIATAS)
    assert pr.p_sen == 0.0 and pr.avisos and "19.5.5" in pr.avisos[0]
    assert pr.sigma_cp["x"] == pytest.approx(2.295, abs=1e-6)          # σcp não depende do perfil


def test_pilar_girado_usa_o_sistema_do_pilar():
    """Tudo girado de 90° em torno de (6; 6): os cabos em x viram y no global e voltam a x no sistema do pilar."""
    def g(p):
        return (6.0 - (p[1] - 6.0), 6.0 + (p[0] - 6.0))
    pav = pavimento()
    for c in pav.cabos_laje:
        c.pontos = [g(p) for p in c.pontos]
    pr = pt.protensao_no_pilar(pav, [g(p) for p in PILAR], 15.0, 20.0, angulo=math.pi / 2, centro=(6.0, 6.0), perdas=SEM_IMEDIATAS)
    assert pr.sigma_cp["x"] == pytest.approx(2.295, abs=1e-6)
    assert pr.sigma_cp["y"] == pytest.approx(1.434375, abs=1e-6)


# --- no modelo: do pavimento ao motor do CalcPunc -------------------------------------------------------------------
@pytest.fixture(scope="module")
def modelo():
    """A laje lisa 3 × 3 de test_puncao_do_modelo (pilares 40 × 30, h = 20 cm), só peso próprio, com e sem cabos.
    O d sai do motor (oráculo próprio em test_puncao_do_modelo); a protensão é recalculada aqui à mão com ele."""
    from test_puncao_do_modelo import caso, so_peso_proprio

    from estructo.puncao import do_modelo as dm
    proj, ed, tipo = caso()
    proc = so_peso_proprio(proj, ed, tipo)
    sem = {r.nome: r for r in dm.processar_pavimento(proj, ed, tipo.id, proc)[0]}
    pav = pavimento()
    tipo.rpus, tipo.cabos_laje = pav.rpus, pav.cabos_laje
    from estructo.modelo import Criterio
    for chave, valor in zip(("mu", "k", "acomodacao"), SEM_IMEDIATAS):     # isola σcp e τPd (ver o cabeçalho)
        proj.criterios.append(Criterio(f"lajes_prot_{chave}", valor, "pavimento", tipo.id))
    padrao = {r.nome: r for r in dm.processar_pavimento(proj, ed, tipo.id, proc)[0]}
    proj.criterios.append(Criterio("puncao_protensao", True, "edifício", ed.id))     # NBR (padrão até a D-2240)
    com = {r.nome: r for r in dm.processar_pavimento(proj, ed, tipo.id, proc)[0]}
    return sem, com, padrao


def test_motor_recebe_sigma_cp_e_tau_pd(modelo):
    """19.5.3.2: τRd1 = 0,13·ke·(100ρfck)^(1/3) + 0,10·σcp, σcp = (σcp,x + σcp,y)/2 (os dois acima de 1 MPa);
    19.5.5: τSd,ef = τSd − Σ Pk,inf·sen α/(u·d) no C′. Com d do motor, b = c + 4d e P·sen α como no cabeçalho."""
    sem, com, _padrao = modelo
    r0, r = sem["P5"].resultado, com["P5"].resultado
    d = r.d
    sx = min(10 * 4 * 114.75 / (20.0 * (30.0 + 4 * d)), 2.295)
    sy = min(10 * 3 * 114.75 / (20.0 * (40.0 + 4 * d)), 1.434375)
    assert r.sigma_cp == pytest.approx((sx + sy) / 2.0, abs=1e-6)
    assert r.tau_rd1 == pytest.approx(r0.tau_rd1 + 0.10 * (sx + sy) / 2.0, abs=1e-9)
    assert r.c1.tau_pd == pytest.approx(10.0 * 10 * 127.5 * SEN / (r.c1.u * d), rel=1e-4)
    assert r.c1.tau_sd == pytest.approx(r0.c1.tau_sd - r.c1.tau_pd, rel=1e-9)
    assert com["P5"].protensao is not None and any("D-1236" in a for a in com["P5"].avisos)
    assert sem["P5"].protensao is None


def test_padrao_sem_a_protensao_como_o_tqs_d2240(modelo):
    """D-2240 (Eng. Rodrigo, 13/12/2026; D-1236: a punção automática do TQS não usa a protensão): no padrão, σcp = 0 e
    Σ Pk,inf·sen α = 0, logo τRd1 e τSd iguais aos da laje sem cabos; o aviso diz o critério."""
    sem, _com, padrao = modelo
    r0, r = sem["P5"].resultado, padrao["P5"].resultado
    assert r.sigma_cp == 0.0
    assert r.tau_rd1 == pytest.approx(r0.tau_rd1, rel=1e-12)
    assert r.c1.tau_sd == pytest.approx(r0.c1.tau_sd, rel=1e-12)
    assert any("D-2240" in a for a in padrao["P5"].avisos)


def test_colapso_dispensado_so_com_cabos_suficientes(modelo):
    """P5 tem só 1 cabo em y dentro do pilar: o colapso continua pelas barras, com aviso de 20.3.2.6."""
    _sem, com, _padrao = modelo
    pp = com["P5"]
    assert pp.as_ativa is None and not pp.resultado.colapso.dispensada
    assert any("20.3.2.6" in a for a in pp.avisos)


def test_colapso_dispensado_pelos_cabos_no_modelo():
    """Com 4 cabos em x e 2 em y dentro do P5: 41,12 cm² equivalentes (acima) contra As,ccp = 1,5·FSd/fyd do motor
    (só peso próprio, ordem de 7 cm²): o motor marca a armadura contra o colapso como dispensada (D53) e avisa."""
    from test_puncao_do_modelo import caso, so_peso_proprio

    from estructo.puncao import do_modelo as dm
    proj, ed, tipo = caso()
    proc = so_peso_proprio(proj, ed, tipo)
    pav = pavimento(y_dentro=(5.9, 6.1))
    tipo.rpus, tipo.cabos_laje = pav.rpus, pav.cabos_laje
    pp = {r.nome: r for r in dm.processar_pavimento(proj, ed, tipo.id, proc)[0]}["P5"]
    col = pp.resultado.colapso
    assert pp.as_ativa == pytest.approx(6 * 2 * 1.002 * 0.9 * 1900.0 / 500.0, rel=1e-9)
    assert col.dispensada and col.ok and pp.as_ativa > col.as_nec
    assert pp.entrada.laje.armadura_ativa and any("atendido pelos cabos" in a for a in pp.avisos)


def test_memoria_da_puncao_com_protensao(modelo):
    from estructo.puncao import memoria_puncao as mp
    _sem, com, _padrao = modelo
    m = mp.memoria(com["P5"])
    nomes = [s.titulo for s in m.secoes]
    assert "Protensão da laje" in nomes
    texto = repr(m.secoes)
    assert "19.5.5" in texto and "τPd" in texto
