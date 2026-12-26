"""L.7c3 (29/11/2026, D-495 item 4, D-496): barras de baixo adicionais contra colapso progressivo sobre o pilar interno
da laje lisa maciça, completando só o As,ccp que falta.

Oráculos à mão, sem o código do Estructo (NBR 6118:2023; fck 30 MPa, CA-50):

ℓb (9.4.2.4, boa aderência, η1 = 2,25, η2 = η3 = 1): fctd = 0,7·0,3·30^(2/3)/1,4 = 1,44829 MPa;
fbd = 2,25·1,44829 = 3,25865 MPa; fyd = 500/1,15 = 434,783 MPa; ℓb = φ/4·fyd/fbd = 33,356·φ (≥ 25φ).
  ø8: 266,85 mm; ø10: 333,56; ø12,5: 416,95; ø16: 533,70; ø20: 667,12.
Comprimento = pilar + 2·(2d + ℓb), cm inteiros para cima (19.5.4: além do C′).
Espaçamento livre mínimo ah = máx(20; φ; 1,2·19 = 22,8) = 22,8 mm até ø20 (18.3.2.2).
Massa = Σ n·As,φ·C·7850 kg/m³.

Caso 1, P7 do Piso 1 do edifício de teste (pilar 30 × 30, interno: 2 faces por direção; já cruzam 3 ø8 por face;
d = 14,7 cm; falta = 18,0 − 6,03 = 11,97 cm²). Cada barra conta 2·As,φ:
  ø8  (0,50265): N = ⌈11,97/1,00531⌉ = 12 → 6 + 6; C = 30 + 2·(29,4 + 26,685) = 142,17 → 143; massa = 12·0,50265e-4·
      1,43·7850 = 6,771 kg; cabe: 9 barras, 9·8 + 8·22,8 = 254,4 ≤ 300 mm.
  ø10 (0,78540): N = ⌈11,97/1,57080⌉ = 8 → 4 + 4; C = 30 + 2·(29,4 + 33,356) = 155,51 → 156; massa = 8·0,7854e-4·
      1,56·7850 = 7,695 kg.
  ø12,5 (1,22718): N = ⌈4,877⌉ = 5 → 3 + 2; C = 30 + 2·(29,4 + 41,695) = 172,19 → 173; massa = 5·1,22718e-4·1,73·
      7850 = 8,333 kg.
  ø16 (2,01062): N = ⌈2,977⌉ = 3 → 2 + 1; C = 30 + 2·(29,4 + 53,370) = 195,54 → 196; massa = 3·2,01062e-4·1,96·7850 =
      9,281 kg.
  ø20 (3,14159): N = 2 → 1 + 1; C = 30 + 2·(29,4 + 66,712) = 222,22 → 223; massa = 2·3,14159e-4·2,23·7850 = 10,999 kg.
  Menor massa: ø8, 6 + 6, C = 143, As adicional = 12·1,00531 = 12,064 cm² ≥ 11,97 (e 10 barras dariam 10,05 < 11,97).

Caso 2, pilar 20 × 20 (já cruzam 2 ø8 por face, d = 15 cm, falta = 12,0 cm²):
  ø8: N = ⌈11,94⌉ = 12 → 6 + 6: 8 barras na face, 8·8 + 7·22,8 = 223,6 > 200 mm: não cabe.
  ø10: N = ⌈7,64⌉ = 8 → 4 + 4: 6 barras, 6·10 + 5·22,8 = 174 ≤ 200: cabe; C = 20 + 2·(30 + 33,356) = 146,71 → 147;
      massa = 8·0,7854e-4·1,47·7850 = 7,251 kg.
  ø12,5: N = ⌈4,889⌉ = 5 → 3 + 2: 5 barras, 5·12,5 + 4·22,8 = 153,7: cabe; C = 20 + 2·(30 + 41,695) = 163,39 → 164;
      massa = 5·1,22718e-4·1,64·7850 = 7,899 kg. Vale ø10, 4 + 4, C = 147.

Caso 3: nada falta → nenhuma barra.
"""
from __future__ import annotations

import pytest

from estructo.lajes import colapso as cl

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("faixas_d444")


BITOLAS = (8.0, 10.0, 12.5, 16.0, 20.0)


@pytest.mark.norma("NBR 6118", "19.5.4")
def test_p7_menor_massa_e_oito_barras_de_cada_lado():
    s = cl.barras_contra_colapso(11.97, 0.30, 0.30, 2, 2, (3, 8.0), (3, 8.0), 0.147, 30.0, BITOLAS)
    assert (s.bitola, s.nx, s.ny, s.cx, s.cy) == (8.0, 6, 6, 143, 143)
    assert s.area == pytest.approx(12.064, abs=1e-3)
    assert s.massa == pytest.approx(6.771, abs=1e-2)


@pytest.mark.norma("NBR 6118", "9.4.2.4")
def test_comprimentos_e_massas_das_outras_bitolas_a_mao():
    esperado = {10.0: (4, 4, 156, 7.695), 12.5: (3, 2, 173, 8.333), 16.0: (2, 1, 196, 9.281),
                20.0: (1, 1, 223, 10.999)}
    for phi, (nx, ny, c, m) in esperado.items():
        s = cl.barras_contra_colapso(11.97, 0.30, 0.30, 2, 2, (3, 8.0), (3, 8.0), 0.147, 30.0, (phi,))
        assert (s.nx, s.ny, s.cx, s.cy) == (nx, ny, c, c), phi
        assert s.massa == pytest.approx(m, abs=1e-2), phi


@pytest.mark.norma("NBR 6118", "18.3.2.2")
def test_face_estreita_recusa_a_bitola_que_nao_cabe():
    assert cl.barras_contra_colapso(12.0, 0.20, 0.20, 2, 2, (2, 8.0), (2, 8.0), 0.15, 30.0, (8.0,)) is None
    s = cl.barras_contra_colapso(12.0, 0.20, 0.20, 2, 2, (2, 8.0), (2, 8.0), 0.15, 30.0, BITOLAS)
    assert (s.bitola, s.nx, s.ny, s.cx) == (10.0, 4, 4, 147)
    assert s.massa == pytest.approx(7.251, abs=1e-2)


@pytest.mark.norma("NBR 6118", "19.5.4")
def test_maximo_de_tres_barras_por_direcao_sobe_a_bitola():
    """Pedido do Eng. Rodrigo (30/11/2026): «aumente a bitola para diminuir o número de barras». No caso 1 (P7),
    com no máximo 3 barras por direção: ø8 (6 + 6) e ø10 (4 + 4) ficam de fora; ø12,5 (3 + 2, 8,333 kg), ø16 (2 + 1,
    9,281 kg) e ø20 (1 + 1, 10,999 kg) entram; vale a menor massa, ø12,5 3 + 2 C=173 (As = 5·2,45437 = 12,27 cm²).
    Sem bitola dentro do limite, vale a de menos barras."""
    s = cl.barras_contra_colapso(11.97, 0.30, 0.30, 2, 2, (3, 8.0), (3, 8.0), 0.147, 30.0, BITOLAS,
                                 max_por_direcao=3)
    assert (s.bitola, s.nx, s.ny, s.cx) == (12.5, 3, 2, 173)
    assert s.area == pytest.approx(12.272, abs=1e-3)
    s = cl.barras_contra_colapso(11.97, 0.30, 0.30, 2, 2, (3, 8.0), (3, 8.0), 0.147, 30.0, (8.0, 10.0),
                                 max_por_direcao=3)
    assert (s.bitola, s.nx, s.ny) == (10.0, 4, 4)


def test_nada_falta_nenhuma_barra():
    assert cl.barras_contra_colapso(0.0, 0.30, 0.30, 2, 2, (3, 8.0), (3, 8.0), 0.147, 30.0, BITOLAS) is None
    assert cl.barras_contra_colapso(-1.0, 0.30, 0.30, 2, 2, (3, 8.0), (3, 8.0), 0.147, 30.0, BITOLAS) is None


# --- no modelo: Piso 1 do edifício de teste do TQS (laje lisa maciça de 20 cm, P7, P8 e P9 internos) ---------------
@pytest.fixture(scope="module")
def piso1():
    from estructo.lajes import processamento as lpr
    from estructo.puncao import do_modelo as pdm
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(horizontais=False)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res, _avisos = pdm.processar_pavimento(proj, ed, pav.id)
    lp = next(iter(lpr.processar_pavimento(proj, ed, pav.id).lajes.values()))
    return {r.nome: r for r in res}, lp


@pytest.mark.norma("NBR 6118", "19.5.4")
def test_piso1_colapso_atende_sem_sobrar_barra(piso1):
    """Cada pilar passa a atender o colapso e nenhuma barra adicional sobra: tirar o par mais fraco (uma barra de uma
    direção, 2 faces) deixaria As,ccp abaixo do necessário."""
    import math
    res, _lp = piso1
    assert sorted(res) == ["P7", "P8", "P9"]
    for nome, pp in res.items():
        col = pp.resultado.colapso
        adic = [(n, phi) for face, n, phi in col.barras if "adicional" in face]
        assert adic, nome
        assert col.ok, nome
        phi = adic[0][1]
        par = 2 * math.pi * (phi / 10.0) ** 2 / 4.0
        assert col.as_det - par < col.as_nec, nome
        # as adicionais das duas direções diferem no máximo de uma barra (D-496 item 2)
        lj = pp.entrada.laje
        assert lj.adic_x and lj.adic_y and abs(lj.adic_x[0] - lj.adic_y[0]) <= 1, nome
        assert not any(e.startswith("Colapso progressivo") for e in pp.erros), nome


def test_piso1_posicoes_das_barras_sobre_o_pilar(piso1):
    """As adicionais são barras de baixo, retas, sobre o pilar: atravessam o pilar centradas nele e vão além do C′
    (2d da face) mais ℓb; distribuídas só dentro da largura do pilar."""
    from estructo.puncao import do_modelo as pdm
    res, lp = piso1
    ccp = [p for p in lp.armacao.posicoes if p.papel == cl.PAPEL]
    assert len(ccp) == 6                                           # 3 pilares × 2 direções
    for p in ccp:
        assert p.face == "inferior" and p.trechos[0] == 0 and p.trechos[2] == 0
        (f,) = p.faixas
        nome = f.chave.split(":")[1]
        pp = res[nome]
        x0, x1, y0, y1 = pdm._caixa([tuple(q) for q in pp.entrada.pilar.vertices]) if hasattr(
            pp.entrada.pilar, "vertices") else (pp.centro[0] - 0.15, pp.centro[0] + 0.15, pp.centro[1] - 0.15,
                                                 pp.centro[1] + 0.15)
        (u0, u1), (t0, t1) = ((x0, x1), (y0, y1)) if p.direcao == "x" else ((y0, y1), (x0, x1))
        k, j = (0, 1) if p.direcao == "x" else (1, 0)
        a, b = sorted((f.eixo[0][k], f.eixo[1][k]))
        d = (pp.entrada.laje.dx + pp.entrada.laje.dy) / 200.0
        lb = 33.356 * p.bitola / 1000.0
        assert a <= u0 - 2 * d - lb + 1e-3 and b >= u1 + 2 * d + lb - 1e-3
        assert (a + b) / 2 == pytest.approx((u0 + u1) / 2, abs=0.006)
        assert t0 < f.inicio[j] < f.fim[j] < t1 or f.quantidade == 1
        assert pp.entrada.laje.adic_x[0] if p.direcao == "x" else pp.entrada.laje.adic_y[0]
