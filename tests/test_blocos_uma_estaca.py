"""Q.9e2: bloco sobre uma estaca (`fundacoes.blocos.uma_estaca`), D-250.

Oráculo: cálculo manual passo a passo pelas regras da D-250 (deduzidas da prancha 005 do escritório, 70 × 70 cm,
estaca ø40, cobrimento 3 cm):
- h = 55: N1 de lado 70 − 2·3 = 64; ø6.3 → ganchos 2·(5 + 5·0,63) = 16,3 → 16; C = 4·64 + 16 = 272;
  C/15 → ⌊(55 − 10)/15⌋ + 1 = 4 estribos ("4 N1 ø6.3 C/15 C=272" do B35 da prancha);
  N3: altura 55 − 11 = 44, largura 70 − 8 = 62, C = 2·(62 + 44) + 23 = 235; N2: altura 42, C = 2·(62 + 42) + 23 = 231.
- h = 50: N3 39; N2 37 (a prancha mostra 38 no BB5: divergência registrada na D-250, pergunta 2); ø5 → ganchos
  2·(5 + 2,5) = 15, C = 256 + 15 = 271; C/25 → ⌊40/25⌋ + 1 = 2.
- Fendilhamento (Mörsch, T = 0,25·Nd·(1 − a/b); NBR 6118, 21.2), Nd = 1000 kN, pilar 14 × 30, bloco 70:
  Tx = 250·(1 − 14/70) = 200 kN; Ty = 250·(1 − 30/70) = 142,857 kN; fyd = 50/1,15 = 43,478 kN/cm²;
  As = 200/43,478 = 4,600 cm². h = 55: ø5 C/10 dá 5·2·0,19635 = 1,96; ø6.3 C/10 dá 5·2·0,31172 = 3,12; ø8 C/25,
  C/20, C/15 dão 2,01, 3,02, 4,02; ø8 C/10 dá 5·2·0,50265 = 5,027 ≥ 4,600 → ø8 C/10, 5 estribos.
- Nd = 0 → mínimo construtivo ø5 C/25 (2 estribos em h = 55).
- ø10 C/10 em h = 55 dá 5·2·0,7854 = 7,854 cm² → 341,5 kN; Nd = 10 000 kN pede T = 2000 kN → fora do domínio.
"""
import pytest

from estructo.desenho import ferros
from estructo.fundacoes.blocos import uma_estaca as ue
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio

QUADRADO = ((-0.35, -0.35), (0.35, -0.35), (0.35, 0.35), (-0.35, 0.35))


def _bloco(h=0.55, pilar=(0.14, 0.30), estacas=None):
    est = estacas or (Estaca("E1", 0.0, 0.0, 0.40),)
    return Bloco("B35", QUADRADO, h, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(*pilar)),),
                 embutimento=0.05, cobrimento=0.03)


def test_ganchos_e_quantidade():
    # ø5 a ø8 pela 005; ø10 = 23 pelo BE4 do escritório (22/11/2026: 5 N1 ø10 C=279 = 4·64 + 23; D-436)
    assert [ue.ganchos_n1(p) for p in (5.0, 6.3, 8.0, 10.0)] == [15, 16, 18, 23]
    assert ue.n_estribos(55, 15) == 4
    assert ue.n_estribos(55, 20) == 3
    assert ue.n_estribos(50, 25) == 2


def test_fendilhamento_manual():
    f = ue.fendilhamento(_bloco(), 1000.0)
    assert f.tx == pytest.approx(200.0)
    assert f.ty == pytest.approx(142.857, abs=1e-3)
    assert f.as_nec == pytest.approx(4.600, abs=1e-3)
    assert (f.bitola, f.espacamento, f.quantidade) == (8.0, 10, 5)
    assert f.as_adotada == pytest.approx(5.027, abs=1e-3)


def test_minimo_construtivo():
    f = ue.fendilhamento(_bloco(), 0.0)
    assert (f.bitola, f.espacamento, f.quantidade) == (5.0, 25, 2)


def test_fora_do_dominio():
    with pytest.raises(ForaDoDominio):
        ue.fendilhamento(_bloco(), 10000.0)
    with pytest.raises(ForaDoDominio):
        ue.fendilhamento(_bloco(), -10.0)
    with pytest.raises(ForaDoDominio):
        ue.armar(_bloco(estacas=(Estaca("E1", -0.1, 0, 0.3), Estaca("E2", 0.1, 0, 0.3))), 100.0)


def _pecas(arm):
    return {p.marca: p for p in arm.pecas}


def test_pecas_h55():
    arm, f = ue.armar(_bloco(pilar=(0.14, 0.14)), 400.0)
    # T = 0,25·400·(1 − 0,2) = 80 kN → As = 1,840 cm²; ø5 C/25, C/20, C/15 dão 0,785, 1,178,
    # 1,571; ø5 C/10 = 1,963 ≥ 1,840 → ø5 C/10.
    assert f.as_nec == pytest.approx(1.840, abs=1e-3)
    assert (f.bitola, f.espacamento) == (5.0, 10)
    p = _pecas(arm)
    assert p[1].trechos == (64, 64, 64, 64, 15) and p[1].comprimento_cm == 271 and p[1].quantidade == 5
    assert p[2].trechos == (62, 42, 62, 42, 23) and p[2].comprimento_cm == 231 and p[2].quantidade == 3
    assert p[3].trechos == (62, 44, 62, 44, 23) and p[3].comprimento_cm == 235 and p[3].bitola == 10.0


def test_chamada_n1_do_b35():
    # Nd = 500, pilar 14 × 14: T = 100 kN, As = 2,300 cm²; ø5 C/10 = 1,963 não; ø6.3 C/25 (2) = 1,247, C/20 (3)
    # = 1,870 não; C/15 (4) = 2,494 ≥ 2,300 → ø6.3 C/15, a chamada do B35 da prancha.
    arm, f = ue.armar(_bloco(pilar=(0.14, 0.14)), 500.0)
    pos = {p.marca: p for p in arm.posicoes()}
    assert ferros.chamada(pos[1]) == "4  N1  ø 6.3  C/15  C=272"


def test_pecas_h50():
    arm, _ = ue.armar(_bloco(h=0.50), 0.0)
    p = _pecas(arm)
    assert p[1].comprimento_cm == 271 and p[1].quantidade == 2 and p[1].espacamento_cm == 25
    assert p[3].trechos[1] == 39 and p[2].trechos[1] == 37


def test_meio_centimetro_arredonda_para_cima():
    # Bloco 72,5 × 72,5, cobrimento 3: lado do N1 = 72,5 − 6 = 66,5 → 67 (meio para cima, como armacao._mais_proximo);
    # N2/N3: largura 72,5 − 8 = 64,5 → 65.
    m = 0.3625
    b = Bloco("B", ((-m, -m), (m, -m), (m, m), (-m, m)), 0.55, (Estaca("E1", 0.0, 0.0, 0.40),),
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.14, 0.14)),), embutimento=0.05, cobrimento=0.03)
    p = _pecas(ue.armar(b, 0.0)[0])
    assert p[1].trechos[0] == 67 and p[2].trechos[0] == 65


def test_be4_do_escritorio():
    """Oráculo: o BE4 do modelo do escritório (bloco-01-estaca.dxf, privado/REF-BLOCOS, 22/11/2026): bloco 70 × 70,
    h = 70, c = 3, estaca ø40, pilar 50 × 25 → 5 N1 ø10 C/15 C=279 (64 × 64), 3 N2 ø10 C=259 (61 × 57) e 3 N3 ø10
    C=263 (61 × 59). Carga escolhida para o N1 sair ø10 C/15, conta à mão (Mörsch, D-250):
    Nd = 2000 kN; Ty = 0,25·2000·(1 − 25/70) = 321,43 kN; As = 321,43/(50/1,15) = 7,393 cm²;
    ø8 C/10 dá 7·2·0,503 = 7,04 < 7,393; ø10 C/25 (3) 4,71, C/20 (4) 6,28, C/15 (5) 7,854 ≥ 7,393 → ø10 C/15, n = 5.
    Largura dos verticais (D-436): 70 − 2·3 − 2·1,0 − 1,0 = 61; alturas 70 − 11 = 59 e 59 − 2 = 57;
    comprimentos 4·64 + 23 = 279, 2·(61 + 57) + 23 = 259, 2·(61 + 59) + 23 = 263."""
    b = _bloco(h=0.70, pilar=(0.50, 0.25))
    arm, f = ue.armar(b, 2000.0)
    assert f.ty == pytest.approx(321.4286, abs=1e-3)
    assert f.as_nec == pytest.approx(7.3929, abs=1e-3)
    assert (f.bitola, f.espacamento, f.quantidade) == (10.0, 15, 5)
    pecas = {p.familia: (p.bitola, p.quantidade, p.trechos[:2], p.comprimento_cm) for p in arm.pecas}
    assert pecas == {"estribo horizontal": (10.0, 5, (64, 64), 279), "estribo vertical x": (10.0, 3, (61, 57), 259),
                     "estribo vertical y": (10.0, 3, (61, 59), 263)}
