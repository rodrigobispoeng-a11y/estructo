"""P.6a4d2a: posições da viga alavanca e da sapata de divisa, regras do SapataCalc (desenho_alavanca.armacao_viga).
Oráculos à mão no comentário de cada teste; caso: P1 20 × 40 a f = 5 cm da divisa, P2 30 × 30 a z = 4,00 m, sapata 1
B1 = 1,40 × A1 = 2,60, h1 = 0,60, h0 = 0,25, viga 30 × 80, c = 5 cm, CA-50, fck 25."""
import math

import pytest

from estructo.aplicacoes import alavanca as av


def _dados(**kw):
    base = dict(compativel_sapatacalc=True,  # D-383: regras do SapataCalc (os oráculos abaixo)
                nome="VA1", f=0.05, p1=av.Pilar("P1", 0.20, 0.40), p2=av.Pilar("P2", 0.30, 0.30), z=4.0, B1=1.40,
                A1=2.60, h1=0.60, h0=0.25, bw=0.30, hv=0.80, cobrimento=0.05, aco="50A", fck=25.0, phi_l=16.0,
                n_topo=4, n_fundo=2, pele=av.ArranjoBarras(10.0, 2), costura=2.0e-4, phi_costura=10.0, phi_t=8.0,
                estribos_sapata=av.EstribosTrecho(0.10, 2), estribos_vao=av.EstribosTrecho(0.20, 4),
                principal=av.ArranjoBarras(12.5, 9, 0.15), distribuicao=av.ArranjoBarras(8.0, 17, 0.15))
    base.update(kw)
    return av.AlavancaDados(**base)


def _por_tipo(pos):
    return {p.tipo: p for p in pos}


def test_geometria_e_barras_longitudinais():
    # x_P1 = 0,05 + 0,10 = 0,15; x_P2 = 4,15; xend = 4,15 + 0,15 = 4,30 m. Reta = 430 − 10 = 420
    # topo: perna hv − 2c = 70 → C = 560. Fundo: perna max(8ø + D/2 + ø; 10ø) = max(12,8 + 4 + 1,6; 16) = 18,4
    # (D = 5ø = 8 cm, Tabela 9.1) ≤ 70 → 19; C = 420 + 38 = 458. Pele: 2 por face → 4 × 420
    d = _dados()
    assert (d.x_p1, d.x_p2, d.xend) == pytest.approx((0.15, 4.15, 4.30))
    pos, avisos = av.detalhar(d)
    t = _por_tipo(pos)
    assert [p.nome for p in pos] == [f"N{k}" for k in range(1, 9)]
    assert [p.tipo for p in pos] == ["topo", "fundo", "pele", "costura", "estribo", "grampo", "principal",
                                     "distribuicao"]
    assert (t["topo"].segmentos, t["topo"].comprimento, t["topo"].quantidade) == ([70, 420, 70], 560, 4)
    assert (t["fundo"].segmentos, t["fundo"].comprimento) == ([19, 420, 19], 458)
    assert (t["pele"].quantidade, t["pele"].segmentos) == (4, [420])
    assert t["topo"].rotulo == "4 N1 φ 16 C=560" and avisos == []


def test_costura_com_lb_em_ma_aderencia():
    # As = 2,0 cm²; ø10: 0,7854 cm² → nf = ⌈1,0/0,7854⌉ = 2 por face → 4 barras
    # ℓb (9.4.2.4): fctm = 0,3·25^(2/3) = 2,5649; fctd = 0,7 × 2,5649/1,4 = 1,28247; fbd = 2,25 × 0,7 × 1,28247 =
    # 2,01989 MPa; ℓb = (10/4) × 434,78/2,01989 = 538,1 mm ≥ 25ø → 53,81 cm. C = arred(min(140 + 53,81; 425) − 5) = 189
    t = _por_tipo(av.detalhar(_dados())[0])
    assert av.lb_costura_cm(_dados(), 10.0) == pytest.approx(10 / 4 * 500 / 1.15 / (2.25 * 0.7 * 0.7 * 0.3 * 25 ** (2 / 3)
                                                                                      / 1.4) / 10)
    assert (t["costura"].quantidade, t["costura"].segmentos) == (4, [189])


def test_estribos_dos_dois_trechos_e_grampos():
    # ø8: x0 = 5 + 0,4 = 5,4; L1 = 140 − 5,4 = 134,6 → n1 = ⌈13,46⌉ + 1 = 15, redistribuídos a 134,6/14 = 9,614
    # x1 = 430 − 5 − 0,4 = 424,6; L2 = 284,6 → n2 = ⌈14,23⌉ = 15, a 284,6/15 = 18,973 a partir de B1
    # b = 30 − 10 = 20; h = 80 − 10 = 70; gancho ø8 = 5 + 0,375π × 3,2 = 8,77 → 9; C = 2(20 + 70) + 18 = 198
    # grampos: 15 × 0 + 15 × (4 − 2) = 30, C = 70 + 18 = 88
    t = _por_tipo(av.detalhar(_dados())[0])
    e = t["estribo"]
    assert (e.quantidade, e.segmentos, e.gancho, e.comprimento) == (30, [20, 70], 9, 198)
    assert e.coordenadas[0] == pytest.approx(5.4) and e.coordenadas[14] == pytest.approx(140.0)
    assert e.coordenadas[15] == pytest.approx(140 + 284.6 / 15) and e.coordenadas[-1] == pytest.approx(424.6)
    assert [z[0] for z in e.zonas] == [15, 15]
    assert (t["grampo"].quantidade, t["grampo"].comprimento) == (30, 88)


def test_sapata_de_divisa():
    # principal ∥ A1: pernas h0 − 2c = 25 − 10 = 15 (inclinada), reta 260 − 10 = 250 → C = 280; 1ª a 5 + 0,625
    # distribuição ∥ B1: reta 140 − 10 = 130, 1ª a −130 + 5 + 0,4 = −124,6
    t = _por_tipo(av.detalhar(_dados())[0])
    p, q = t["principal"], t["distribuicao"]
    assert (p.segmentos, p.comprimento) == ([15, 250, 15], 280) and p.rotulo == "9 N7 φ 12,5 C/15 C=280"
    assert p.coordenadas[0] == pytest.approx(5.625) and p.coordenadas[-1] == pytest.approx(125.625)
    assert (q.segmentos, q.rotulo) == ([130], "17 N8 φ 8 C/15 C=130")
    assert q.coordenadas[0] == pytest.approx(-124.6)
    # reta (h0 = h1): pernas h1 − 2c = 50
    assert _por_tipo(av.detalhar(_dados(h0=0.60))[0])["principal"].segmentos == [50, 250, 50]


def test_massa_e_sem_grampo():
    pos, _ = av.detalhar(_dados(estribos_vao=av.EstribosTrecho(0.20, 2), pele=None, costura=0.0))
    assert "grampo" not in _por_tipo(pos) and "pele" not in _por_tipo(pos)
    t = _por_tipo(pos)
    ml16 = 7850 * math.pi * 0.016 ** 2 / 4
    assert t["topo"].massa == pytest.approx(4 * 5.60 * ml16)


def test_dados_invalidos():
    casos = [dict(hv=0.50), dict(f=1.30), dict(z=1.0), dict(bw=3.0), dict(phi_l=15.0), dict(n_topo=2.5),
             dict(fck=None), dict(estribos_vao=av.EstribosTrecho(0.2, 1)), dict(principal=av.ArranjoBarras(12.5, 10, 0.15)),
             dict(distribuicao=av.ArranjoBarras(8.0, 18, 0.15)), dict(p2=av.Pilar("", 0.3, 0.3))]
    for kw in casos:
        assert av.validar(_dados(**kw)), kw
    assert av.validar(_dados()) == []
    # revisão: s ≤ ø do estribo (eles se tocam) recusado nos dois trechos; s = 1e−9 não pode virar 10¹¹ estribos
    for nome in ("estribos_sapata", "estribos_vao"):
        for s in (1e-9, 0.008):
            assert any("tocam" in e for e in av.validar(_dados(**{nome: av.EstribosTrecho(s, 2)}))), (nome, s)
    assert av.validar(_dados(estribos_vao=av.EstribosTrecho(0.0081, 2))) == []


def test_avisos_de_arranjo_incompleto():
    _, avisos = av.detalhar(_dados(n_topo=0, n_fundo=0, principal=None))
    assert any("sem barras do topo" in a for a in avisos) and any("sem a principal" in a for a in avisos)


def test_modo_sapatacalc_vai_e_volta_no_arquivo():
    """D-383: o modo SapataCalc fica nos dados (no arquivo só quando ligado); sem ele, as regras adotadas."""
    d = _dados()
    assert d.compativel_sapatacalc and av.de_dict(av.para_dict(d)).compativel_sapatacalc
    from dataclasses import replace
    novo = replace(d, compativel_sapatacalc=False)
    assert "compativel_sapatacalc" not in av.para_dict(novo)
    assert not av.de_dict(av.para_dict(novo)).compativel_sapatacalc


def test_regras_adotadas_da_d383():
    """D-383, o caso acima sem o modo SapataCalc e sem a sapata do P2 (c = 5, ø_l 16, ø_t 8, principal ø12,5 e
    distribuição ø8, xend = 430 cm, hv = 80):
    - apoio na malha da sapata de divisa: 1,25 + 0,8 = 2,05 cm;
    - topo: perna ⌊80 − 10 − 1,6 − 2,05⌋ = ⌊66,35⌋ = 66, reta 420 → C = 552;
    - fundo, pele e costura de x = 5 + 1,6 + max(2; 1,6; 2,28) = 8,88: reta ⌊430 − 17,76⌋ = 412; fundo com ganchos 19
      (8ø + D/2 + ø = 12,8 + 4 + 1,6 = 18,4 → 19 ≤ 66) → C = 450;
    - estribo: altura ⌊80 − 10 − 2,05⌋ = 67; o 1º fora da dobra do topo (D-550, opção A do Eng. Rodrigo em 23/11/2026;
      antes 5 + 0,4 + 1,6 = 7,0): perna em 5 + 0,8 = 5,8, raio no eixo (8 + 1,6)/2 = 4,8 (pino 5ø, Tabela 9.2), fim
      do arco 10,6, mais o raio envolvente do estribo 1,15 × 0,4 = 0,46 → 11,06, arredondado a 0,5 cm → 11,5;
    - principal: pernas ⌊25 − 10⌋ = 15 (sem mudança)."""
    from dataclasses import replace
    pos, avisos = av.detalhar(replace(_dados(), compativel_sapatacalc=False))
    pt = _por_tipo(pos)
    assert pt["topo"].segmentos == [66, 420, 66] and pt["topo"].comprimento == 552
    assert pt["fundo"].segmentos == [19, 412, 19] and pt["pele"].segmentos == [412]
    assert pt["estribo"].segmentos[1] == 67 and pt["estribo"].coordenadas[0] == pytest.approx(11.5)
    assert pt["principal"].segmentos[0] == 15
    assert any("D-383" in a for a in avisos)
