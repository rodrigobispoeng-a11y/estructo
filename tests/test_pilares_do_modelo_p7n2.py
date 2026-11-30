"""P.7n2: prancha de pilares do edifício-modelo (armação de partida sem esforços, D-353).

Oráculos à mão (NBR 6118:2023, cabeçalho de `aplicacoes.pilares_do_modelo`):
- 20 × 40, c = 3 cm: φ10 → φt 5, eixo do canto a d = 3 + 0,5 + 0,5 = 4 cm; faces de 12 e 32 cm ≤ 40 cm → 2 × 2 = 4
  barras, As = 4 × 0,785 = 3,14 cm² < 0,4 % × 800 = 3,20 cm² (17.3.5.3.1) → φ12,5: d = 4,125 cm, 4 barras,
  As = 4,91 cm² ≥ 3,20; s = min(20, 20, 12 × 1,25 = 15) = 15 cm (18.4.3);
- 20 × 50: φ10, face de 50 − 8 = 42 cm > 40 → 3 barras nela, 6 barras, As = 4,71 ≥ 4,00 cm²; s = min(20, 20, 12) = 12;
- 30 × 60: φ10 dá 6 barras e 4,71 < 7,20 cm²; φ12,5: face 60 − 8,25 = 51,75 > 40 → 3, 6 barras, 7,36 ≥ 7,20 cm²;
  s = min(20, 30, 15) = 15;
- ℓb (9.4.2.4), fck 30, CA-50, boa aderência: fctd = 0,7 × 0,3 × 30^(2/3) / 1,4 = 1,448 MPa; fbd = 2,25 × 1,448 =
  3,259 MPa; ℓb = φ/4 × 434,8 / 3,259 = 33,4 φ → φ10: 33,4 cm → 35; φ12,5: 41,7 cm → 45 (de 5 em 5 cm).
"""
import pytest

from estructo.aplicacoes import pilares_do_modelo as pm


@pytest.mark.parametrize("b, h, esperado", [
    (0.20, 0.40, (12.5, 2, 2, 5.0, 0.15)),
    (0.20, 0.50, (10.0, 2, 3, 5.0, 0.12)),
    (0.30, 0.60, (12.5, 2, 3, 5.0, 0.15)),
])
def test_arranjo_de_partida(b, h, esperado):
    phi, nx, ny, phi_t, s = pm.arranjo_de_partida(b, h, 0.03)
    assert (phi, nx, ny, phi_t) == esperado[:4] and s == pytest.approx(esperado[4])


def test_estribo_minimo():
    """18.4.3: φt ≥ 5 mm e ≥ φℓ/4 (φ25 → 6,25 → 6,3; φ32 → 8)."""
    assert [pm.estribo_minimo(p) for p in (10.0, 20.0, 25.0, 32.0)] == [5.0, 5.0, 6.3, 8.0]


def test_prolongamento_de_partida():
    assert pm.prolongamento_de_partida(30.0, 10.0) == pytest.approx(0.35)
    assert pm.prolongamento_de_partida(30.0, 12.5) == pytest.approx(0.45)


def test_prancha_de_partida_do_edificio_modelo():
    """Os 12 pilares do edifício-modelo, os iguais num detalhe só (mesmos lances, arranjo, posições e fundação), sem aviso:
    P6, P7, P10 e P11 diminuem de seção na Cobertura (U.13e2a). «3X» ao lado do título do P1=P4=P9. P8 e P12 à parte
    desde o detalhamento padrão dos blocos (15/11/2026: B2 de seis estacas e B3 de uma, alturas diferentes)."""
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    docs, avisos = pm.documentos(e, detalhe={"igualar": True})       # critério «igualar pilares iguais» ligado
    # modelo DET-PILARES (15/11/2026): a prumada a 1:35 passa da altura útil da A1 e se divide em trechos de lances
    esperado = [(f"{n} Lances {t}", k) for n, k, u in (("P1=P4=P9", 3, 8), ("P2", 1, 8), ("P3=P5", 2, 8),
                                                        ("P6=P7", 2, 9), ("P8", 1, 8), ("P10=P11", 2, 9), ("P12", 1, 8))
                for t in ("1 - 6", f"7 - {u}")]
    assert [(d.nome, d.multiplicador) for d in docs] == esperado
    assert avisos == []
    textos = [o.anotacao.texto for o in docs[0].objetos if o.anotacao is not None]
    assert "3X" in textos
    # padrão do critério (desligado, Eng. Rodrigo 19/11/2026): um detalhe por pilar, sem multiplicador
    sep, _ = pm.documentos(e)
    assert sorted({d.nome.split(" ")[0] for d in sep}) == sorted(f"P{i}" for i in range(1, 13))
    assert all(d.multiplicador == 1 for d in sep)


def test_com_o_dimensionamento_usa_o_arranjo_do_modelo():
    """Modelo de dois lances do U.13b (30 × 14, 4 φ10 c/12, C25, sem fundação lançada → arranque reto da D-581).
    Prolongamento da partida, ℓb,nec do φ10 em C25: fctd = 0,21 × 25^(2/3) / 1,4 = 1,282 MPa; fbd = 2,886 MPa;
    ℓb = 10/4 × 434,8 / 2,886 = 376,6 mm → 40 cm. Longitudinais: Térreo 300 + 40 (traspasse, 40φ) = 340; Cobertura
    sem lance acima, morre no nível menos o cobrimento (D-309, Eng. Rodrigo, 19/11/2026): ⌊300 − 2,5⌋ = 297."""
    from tests.test_pilar_armacao_modelo import _modelo, _resultado
    ed, p, fund, ter, es = _modelo()
    res = {(p.id, fund.id): _resultado([(600.0, 0.0, 0.0)]), (p.id, ter.id): _resultado([(600.0, 0.0, 0.0)])}
    lances, arranjos, nivel_base, cob, arm = pm.armar_dimensionado(ed, p, res, es)
    assert arranjos == [(2, 2), (2, 2)] and nivel_base == "Fundação" and cob == pytest.approx(0.025)
    longs = [(x.comprimento_cm, x.quantidade) for x in arm.posicoes if x.tipo == "longitudinal"]
    assert longs == [(340, 4), (297, 4)]
    # sem bloco ou sapata embaixo (pedido do Eng. Rodrigo de 26/11/2026, D-581; antes saía sem arranque): arranque reto
    # de ℓb,nec = 40 cm (o mesmo do prolongamento acima), sem gancho, e o traspasse de 40 cm no pé do Térreo
    # (arranque separado, pé-direito 3,00 > 2,00 m): C = 40 + 40 = 80
    assert arm.embutimento_arranque == pytest.approx(0.40) and arm.gancho_arranque_cm == 0
    assert [(x.comprimento_cm, x.quantidade) for x in arm.posicoes if x.tipo == "arranque"] == [(80, 4)]
    (doc,), avisos = pm.documentos(ed, res, es)
    assert doc.nome == "P1" and avisos == ["P1: sem bloco ou sapata lançados embaixo: arranque reto de 40 cm (D-581); "
                                           "ancoragem no elemento de apoio não verificada"]


def test_sem_dimensionamento_do_pilar_vai_a_partida_com_aviso():
    from tests.test_pilar_armacao_modelo import _modelo
    ed, _p, _f, _t, es = _modelo()
    (doc,), avisos = pm.documentos(ed, {}, es)
    assert doc.nome == "P1" and len(avisos) == 2 and "vai a de partida (D-353)" in avisos[0]
    assert "arranque reto" in avisos[1] and "(D-581)" in avisos[1]
