"""Padrão de armação de lajes do escritório (prancha 016, D-960 maciça, D-961 capa da treliçada e da nervurada; 28/11/2026).

Oráculos à mão (sem o código do Estructo):

1. Área da barra (NBR 7480, seção nominal): φ5 → π·0,5²/4 = 0,19635 cm²; φ6,3 → π·0,63²/4 = 0,31172 cm².
2. As = 1,60 cm²/m, s máx = 20 cm (20.1: 2h = 20 com h = 10):
   - padrão TQS (qualquer cm inteiro, a menor bitola): φ5 em 0,19635/1,60 = 0,1227 m → s = 12 cm;
   - escritório, positivo (face de baixo): φ5, 12 cm está na série (10, 12, 15, 20) → C/12;
   - escritório, negativo (face de cima, φ ≥ 6,3): φ6,3 em 0,31172/1,60 = 0,1948 m → 19 cm → série para baixo → C/15.
3. As = 1,00 cm²/m, negativo: φ6,3 → 0,31172/1,00 = 31,2 cm, limitado a 20 (s máx) → C/20.
4. Laje 7,00 × 3,00 m (eixos), vigas 20 × 60, h = 10, c = 2,5 (caso da fatia 1): o negativo de borda tem a ponta na
   viga dobrada para baixo com 15 cm (critério `lajes_negativo_dobra_viga`) e a ponta dentro da laje RETA (prancha
   016: «22 N2 φ 6.3 C/15 C=120», só a dobra da viga, «108» + «12»); C = 15 + reta, submúltiplo de 1200 (D-441):
   reta = 0,07 + 0,10 + 0,15·3,00 = 0,62 m da face de fora menos o cobrimento até 0,15·lx além da face → 15 + 62 = 77
   → C = 100 → reta 85.
"""
from __future__ import annotations

import math

import pytest
from test_fatia_laje import borda_015, caso

from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as lp
from estructo.modelo import Criterio

PAR_TQS = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
PAR_ESC = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, espacamentos=(10.0, 12.0, 15.0, 20.0),
                            bitola_minima_negativo=6.3)


def test_padrao_tqs_qualquer_cm_inteiro():
    assert dm.escolher(1.60, 0.20, 12.5, PAR_TQS, dm.SUPERIOR)[:2] == (5.0, 0.12)


def test_positivo_no_escritorio_fica_na_serie():
    assert dm.escolher(1.60, 0.20, 12.5, PAR_ESC, dm.INFERIOR)[:2] == (5.0, 0.12)


def test_negativo_no_escritorio_phi_63_e_serie_para_baixo():
    b, s, av = dm.escolher(1.60, 0.20, 12.5, PAR_ESC, dm.SUPERIOR)
    assert (b, s, av) == (6.3, 0.15, [])
    assert dm.area_barra(6.3) / s >= 1.60          # arredondar para baixo só aumenta o aço
    assert dm.escolher(1.00, 0.20, 12.5, PAR_ESC, dm.SUPERIOR)[:2] == (6.3, 0.20)


def test_negativo_volta_a_lista_quando_phi_63_passa_de_h_sobre_8():
    """h = 4 cm: φ ≤ 5 mm (20.1); sem φ6,3 permitido, a menor bitola volta a valer (não inventa barra)."""
    assert dm.escolher(0.50, 0.08, 5.0, PAR_ESC, dm.SUPERIOR)[0] == 5.0


def test_serie_sem_valor_cabivel_usa_o_minimo_com_aviso():
    """As alto: φ12,5 daria 1,227/9 = 13,6 → 13 cm; a série dá 12 (≥ 10): sem aviso. As = 15: 8 cm < 10 → aviso."""
    assert dm.escolher(9.0, 0.20, 12.5, PAR_ESC, dm.INFERIOR)[:2] == (12.5, 0.12)
    b, s, av = dm.escolher(15.0, 0.20, 12.5, PAR_ESC, dm.INFERIOR)
    assert (b, s) == (12.5, 0.10) and av


def test_criterios_padrao_sao_os_do_escritorio():
    from estructo import criterios as cr
    assert cr.valor_efetivo("lajes_espacamentos", (), "NBR 6118:2023").valor == "Série do escritório"
    assert cr.valor_efetivo("lajes_negativo_bitola_minima", (), "NBR 6118:2023").valor == pytest.approx(6.3)
    assert cr.valor_efetivo("lajes_macica_negativo_dobra_no_vao", (), "NBR 6118:2023").valor is False


def test_pavimento_macica_no_padrao_do_escritorio():
    proj, ed, ter, _laje = caso(carga=2.0, tqs=False)
    borda_015(proj, ed)                                               # oráculo 4: 0,15·lx, sem ℓb (antes do D-1032)
    res = lp.processar_pavimento(proj, ed, ter.id)
    arm = next(iter(res.lajes.values())).armacao
    negs = [p for p in arm.posicoes if p.face == dm.SUPERIOR]
    assert negs and all(p.bitola >= 6.3 for p in negs)
    assert all(round(p.espacamento * 100) in dm.SERIE_ESCRITORIO for p in arm.posicoes)
    borda_y = [p for p in negs if p.direcao == "y"]
    assert borda_y and all(p.trechos == [15, 85, 0] and p.comprimento_cm == 100 for p in borda_y)


def test_pavimento_macica_com_dobra_no_vao_pelo_criterio():
    proj, ed, ter, _laje = caso(carga=2.0, tqs=False)
    borda_015(proj, ed)
    proj.criterios.append(Criterio("lajes_macica_negativo_dobra_no_vao", True, "edifício", ed.id))
    res = lp.processar_pavimento(proj, ed, ter.id)
    negs = [p for p in next(iter(res.lajes.values())).armacao.posicoes if p.face == dm.SUPERIOR and p.direcao == "y"]
    assert negs and all(p.trechos == [15, 80, 5] for p in negs)          # h − 2c = 10 − 5 = 5


def test_continuidade_macica_pontas_retas():
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, ter = caso_duas(carga=2.0, hv=0.6, tqs=False)
    res = lp.processar_pavimento(proj, ed, ter.id)
    cont = [p for q in res.lajes.values() if q.armacao for p in q.armacao.posicoes
            if p.papel == dm.NEGATIVA_CONTINUIDADE]
    assert cont and all(p.trechos[0] == 0 and p.trechos[2] == 0 for p in cont)
    assert all(p.comprimento_cm in (100, 120, 150, 200, 240, 300, 400, 600) for p in cont)


def _plantas_duas_lajes():
    from test_fatia_laje_continuidade import caso_duas

    from estructo.aplicacoes import laje_desenho as ld
    proj, ed, _ter = caso_duas(l=4.0, ly=5.0, carga=2.0, hv=0.6, tqs=False)
    borda_015(proj, ed)                                               # «C=100» da decisão de 28/11 (antes do D-1032)
    docs, _av = ld.documentos(proj, ed)
    return docs


def test_chamada_em_duas_linhas_no_ferro_curto():
    """Decisão do Eng. Rodrigo (28/11/2026): o ferro curto mantém a chamada em duas linhas («19 N1 ø 6.3» e
    «C/20 C=100»), contra a linha única da prancha 016."""
    from estructo.desenho import ferro_desenho as fd
    neg = next(d for d in _plantas_duas_lajes() if "negativa" in d.nome.lower())
    f = next(o.ferro for o in neg.objetos if o.ferro is not None and o.ferro.marca == 1)
    textos = [t.texto for t in fd._textos_laje(f, 50 / 1000)]
    assert "19 N1 ø 6.3" in textos and "C/20 C=100" in textos


def test_nome_da_laje_fora_das_barras_e_chamadas():
    """O nome da laje («L1», «L2») não fica sobre barra, faixa ou texto de ferro (antes, a chamada do meio da faixa
    positiva passava sobre «L1 h=10»)."""
    from estructo.aplicacoes import laje_desenho as ld
    mm = 50 / 1000
    for doc in _plantas_duas_lajes():
        ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
        segs = [s for f in ferros for s in ld._textos_como_segmentos(f, mm)]
        segs += [(tuple(f.pontos[i]), tuple(f.pontos[i + 1])) for f in ferros for i in range(len(f.pontos) - 1)]
        titulos = [o.anotacao for o in doc.objetos if o.nivel == ld.N_NOME and o.anotacao is not None
                   and o.anotacao.texto in ("L1", "L2")]
        assert len(titulos) == 2
        for t in titulos:
            x, y = t.pontos[0]
            caixa = (x, y - 1.6 * ld.NOME_MM * mm, x + 0.6 * ld.NOME_MM * 2 * mm, y + ld.NOME_MM * mm)
            assert not any(ld._caixa_cruza_segmento(caixa, a, b, 0.0) for a, b in segs), (doc.nome, t.texto)


def test_largura_da_faixa_fora_do_titulo_do_pilar():
    """«(480)» da faixa vertical não fica sobre «P2» / «20/20» (o título do pilar dentro do canto da laje)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = 50 / 1000
    alt = fd._altura("texto.faixa")
    for doc in _plantas_duas_lajes():
        titulos = [o.anotacao for o in doc.objetos if o.nivel == ld.N_ROTULO and o.anotacao]
        caixas = [(t.pontos[0][0], t.pontos[0][1], t.pontos[0][0] + largura_do_texto(t.texto, t.altura_texto) * mm,
                   t.pontos[0][1] + t.altura_texto * mm) for t in titulos]
        for f in (o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.faixa
                  and o.ferro.faixa_desenhada):     # canto (L.7c5): sem faixa nem largura desenhadas
            a, b = tuple(f.faixa[0]), tuple(f.faixa[1])
            k = 0 if abs(a[1] - b[1]) < 1e-9 else 1
            fim, outro = max(a[k], b[k]), a[1 - k]
            r0 = fd.recuo_texto_faixa_laje_mm(f)
            lo = fim - (r0 + largura_do_texto(f"({round(math.dist(a, b) * 100):d})", alt)) * mm
            hi = fim - r0 * mm
            assert not any(c[k] < hi and c[k + 2] > lo and c[1 - k] < outro + alt * mm and c[3 - k] > outro - alt * mm
                           for c in caixas), doc.nome


# --- capa da treliçada e da nervurada (D-961, 28/11/2026): a mesma série e o mesmo φ mínimo da prancha 016, que é
# de laje treliçada (C/10, C/12, C/15, C/20, φ6,3 e φ8 nos negativos da capa) ---------------------------------------

def _secao_trelicada():
    from estructo.lajes import trelicada as tl
    # h = 16 (capa 4 + EPS 12), intereixo 42, nervura 9 em cima e 12 embaixo; seção T por metro =
    # (0,42·0,04 + (0,09 + 0,12)/2·0,12)/0,42 = (0,0168 + 0,0126)/0,42 = 0,070 m²/m
    return tl.SecaoVigota(bw=0.09, bw_inferior=0.12, h=0.16, hf=0.04, bf=0.42, intereixo=0.42, area_por_metro=0.07)


def test_negativo_da_capa_minimo_phi_63():
    """Md = 0 (só a mínima): Tabela 19.1, borda, 0,67·ρmín·Ac = 0,67 × 0,15 % × 700 cm² = 0,7035 cm²/m (fck 25,
    ρmín = 0,150 %, Tabela 17.3). s máx = mín(2h; 20) = 20 cm.
    - TQS: φ5 → 0,19635/0,7035 = 27,9 → 20 cm → φ5 C/20;
    - escritório: φ6,3 → 0,31172/0,7035 = 44,3 → 20 cm → φ6,3 C/20."""
    from estructo.lajes import trelicada as tl
    par_tqs = dm.ParametrosLaje(fck=25.0, cobrimento=0.025)
    par_esc = dm.ParametrosLaje(fck=25.0, cobrimento=0.025, espacamentos=dm.SERIE_ESCRITORIO,
                                bitola_minima_negativo=6.3)
    c = tl.negativo(None, "x0", "x", 0.0, _secao_trelicada(), par_tqs)
    assert c.as_min == pytest.approx(0.67 * 0.0015 * 700, rel=1e-6)
    assert (c.bitola, c.espacamento) == (5.0, 0.20)
    c = tl.negativo(None, "x0", "x", 0.0, _secao_trelicada(), par_esc)
    assert (c.bitola, c.espacamento) == (6.3, 0.20)


def test_negativo_da_capa_serie_para_baixo():
    """Md = 10 kN·m/m → 4,2 kN·m por nervura (intereixo 42), seção retangular bw = 12 cm (a de baixo, mesa
    tracionada), fcd = 25/1,4 = 17,857 MPa, fyd = 434,78 MPa (17.2.2, bloco retangular 0,8x com 0,85fcd):
    0,85·17,857·0,12·0,8 = 1,4571 MN/m e Md = 1,4571·x·(d − 0,4x).
    - TQS, φ5: d = 16 − 2,5 − 0,25 = 13,25 cm → 0,5829x² − 0,19307x + 0,0042 = 0 → x = 2,341 cm;
      As = 0,0042/(434,78·(0,1325 − 0,4·0,02341)) = 0,7845 cm² por nervura = 1,868 cm²/m;
      0,19635/1,868 = 10,5 → C/10;
    - escritório, φ6,3: d = 16 − 2,5 − 0,315 = 13,185 cm → x = 2,354 cm; As = 0,7890 cm² por nervura =
      1,879 cm²/m; 0,31172/1,879 = 16,6 → 16 cm → série para baixo → C/15."""
    from estructo.lajes import trelicada as tl
    par_tqs = dm.ParametrosLaje(fck=25.0, cobrimento=0.025)
    par_esc = dm.ParametrosLaje(fck=25.0, cobrimento=0.025, espacamentos=dm.SERIE_ESCRITORIO,
                                bitola_minima_negativo=6.3)
    c = tl.negativo(None, "x0", "x", 10.0, _secao_trelicada(), par_tqs)
    assert c.as_calc == pytest.approx(1.868, abs=0.001)
    assert (c.bitola, c.espacamento) == (5.0, 0.10)
    c = tl.negativo(None, "x0", "x", 10.0, _secao_trelicada(), par_esc)
    assert c.as_calc == pytest.approx(1.879, abs=0.001)
    assert (c.bitola, c.espacamento) == (6.3, 0.15)


def test_pavimento_trelicada_e_nervurada_no_padrao_do_escritorio():
    """Processamento com os critérios padrão: os negativos da capa da treliçada (caso da fatia 5) e da nervurada
    (caso da fatia 6) saem com φ ≥ 6,3 e espaçamento da série (D-961)."""
    from test_fatia_laje_nervurada import caso as caso_nervurada
    from test_grelha_trelicada_s5a import _caso as caso_trelicada
    proj, ed, _c, _l = caso_trelicada()
    proj2, ed2 = caso_nervurada()[:2]
    for p, e in ((proj, ed), (proj2, ed2)):
        negs = []
        for pav in e.pavimentos:
            res = lp.processar_pavimento(p, e, pav.id)
            negs += [q for x in res.lajes.values() if x.armacao for q in x.armacao.posicoes if q.face == dm.SUPERIOR]
        assert negs
        assert all(q.bitola >= 6.3 for q in negs)
        assert all(round(q.espacamento * 100) in dm.SERIE_ESCRITORIO for q in negs if q.espacamento)
