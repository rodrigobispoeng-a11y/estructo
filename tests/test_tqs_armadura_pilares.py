"""T.5N3 — as posições do desenho do pilar do TQS viram a armação do pilar (`tqs.armadura_pilares`).

Arquivos e dados sintéticos (nenhum arquivo do TQS no repositório), na disposição conferida nos 12 pilares do
Mod-Padrão (formato em docs/inventario/TQS-DWG-FERROS.md). Caso: P1 20/50, c = 2,5, dois lances de 300 cm; no desenho
os pisos 0, 1 e 2 em y = 0; 171,4; 342,9. Oráculo à mão:
- N2 6 ø10 reto 81 em y = −23,4 (abaixo do piso 0) → arranque no lance 1, C = 81;
- N1 6 ø10 reto 375 em y = 0 → longitudinal do lance 1 (pisos 0 a 1); N5 6 ø10 reto 298 em y = 171,4 → lance 2;
- N3 poligonal ø5 de vértices (−1, 1), (−1, −14), (44, −14), (44, 1) → estribo de vão 45 × 15 (medida externa);
  31 no lance 1, faixa c/12; 25 no lance 2, faixas c/7 (curta, traspasse) e c/14 (a mais comprida) → s = 14;
- N4 poligonal ø5 de vértices (0, 14), (0, −1) → grampo de 15, 31 e 25: 1 grampo por camada; 6 barras com 1 grampo
  → 3 barras na face de 50 e 2 na de 20 (arranjo (3, 2), b = 50 paralelo a x);
- N7 grampo (código 3) 3 ø5 c/22,5 no piso 2, reto 40 e dobra 15 → grampo de topo em U no lance 2, C = 2 · 40 + 15 = 95
  (o C=95 do P1 N7 no desenho do TQS enviado pelo Eng. Rodrigo, 24/11/2026);
- escala da elevação pelo lance 2: 300 / 171,5 = 1,749; arranque 23,4 abaixo do piso 0 → 23,4 · 1,749 = 40,9 ≈ 41 cm
  (o «41» do desenho do TQS); faixa c/12 de −20,6 a 0 → 36,0 / 12 = 3 estribos na fundação («3 N3 N4» do TQS);
- com o piso 1 em y = 191,5 (P1 do Mod-Padrão): lance 1 = 191,5 · 1,749 = 335 cm (o «335» do TQS: 300 + DFS 35).
"""
from __future__ import annotations

import struct

import pytest
from test_tqs_dwg_ferros import _dwg, _ferro, _texto

from estructo.pilares import armacao as ap
from estructo.tqs import armadura_pilares as tp
from estructo.tqs.dwg_ferros import ler_dwg_tqs


def _poligonal(n, qtd, phi, pontos, y):
    """Ferro poligonal (código 4): o bloco do reto com o código trocado e a marca 220, −1, −1 com os vértices."""
    b = bytearray(_ferro(n, 4, qtd, 1, phi, linhas=((16.2, y),)))
    q = len(b) + 16
    b += struct.pack("<3ii", 220, -1, -1, len(pontos))
    for x, yy in pontos:
        b += struct.pack("<ii", q + 44, 36) + struct.pack("<2d", x, yy) + b"\0" * 20
        q += 44
    return bytes(b + b"\0" * 32)


def test_poligono_do_estribo_e_do_grampo_do_pilar():
    est = _poligonal(3, 31, 5.0, [(-1, 1), (-1, -14), (44, -14), (44, 1)], 83.3)
    gr = _poligonal(4, 31, 5.0, [(0, 14), (0, -1)], 111.8)
    des = ler_dwg_tqs(_dwg([est, gr]))
    n3, n4 = des.ferros
    assert (n3.tipo, n3.codigo_tipo, n3.quantidade) == ("poligonal", 4, 31)
    assert n3.poligono == ((-1, 1), (-1, -14), (44, -14), (44, 1))
    assert n4.poligono == ((0, 14), (0, -1))


def test_faixas_e_niveis_do_desenho():
    faixa = _ferro(0, 5, 0, 1, 0.0, faixas=((178.8, 178.8, 0.0, 12.0),), linhas=())
    pisos = b"".join(_texto(194.6, y, 2.0, str(k)) for k, y in ((0, 0.0), (1, 171.4), (2, 342.9)))
    dados = tp.dados_do_pilar(ler_dwg_tqs(_dwg([faixa], extras=pisos + _texto(110.0, 88.0, 2.0, "300"))), "x.DWG")
    assert dados["niveis"] == [[0, 0.0], [1, 171.4], [2, 342.9]]
    assert [f[2] for f in dados["faixas"]] == [12.0]
    assert dados["ferros"] == []


def _f(n, codigo, qtd, phi, y, reto=0.0, poligono=(), **k):
    return {"n": n, "tipo": "", "codigo": codigo, "qtd": qtd, "mult": 1, "phi": phi, "reto": reto, "dobra_ini": 0.0,
            "dobra_fim": 0.0, "y": y, "poligono": [list(p) for p in poligono], **k}


EST = [(-1, 1), (-1, -14), (44, -14), (44, 1)]
GR = [(0, 14), (0, -1)]
DADOS = {"arquivo": "00010101.DWG", "avisos": [], "cobrimento": 2.5,
         "niveis": [[0, 0.0], [1, 171.4], [2, 342.9]],
         "faixas": [[-20.6, 0.0, 12.0], [0.0, 171.4, 12.0], [171.4, 200.0, 7.0], [200.0, 342.9, 14.0]],
         "ferros": [_f(1, 0, 6, 10.0, 0.0, 375.0), _f(2, 0, 6, 10.0, -23.4, 81.0),
                    _f(3, 4, 31, 5.0, 83.3, poligono=EST), _f(4, 4, 31, 5.0, 111.8, poligono=GR),
                    _f(3, 4, 25, 5.0, 264.7, poligono=EST), _f(4, 4, 25, 5.0, 293.2, poligono=GR),
                    _f(5, 0, 6, 10.0, 171.4, 298.0),
                    _f(7, 3, 3, 5.0, 342.9, grampo_reto=40.0, grampo_dobra=15.0, esp=22.5)]}


def _lances():
    return [ap.LanceArmacao(nv, z0, z1, 0.50, 0.20, 4, 12.5, 6.3, 0.15, arranjo=(2, 2))
            for nv, z0, z1 in (("Tipo 1", 0.0, 3.0), ("Tipo 2", 3.0, 6.0))]


def test_posicoes_do_tqs_no_pilar():
    arm = ap.ArmacaoPilar(posicoes=(), traspasses_cm={})
    lances, arm2, avisos = tp.armacao_importada(_lances(), arm, DADOS, ["Fundacao", "Tipo 1", "Tipo 2"])
    por_n = {p.numero: p for p in arm2.posicoes}
    assert sorted(por_n) == [1, 2, 3, 4, 5, 7]
    n7 = por_n[7]
    assert (n7.tipo, n7.comprimento_cm, n7.quantidade, n7.lances, n7.medidas_cm, n7.espacamento_cm) == \
        ("grampo_topo", 95, 3, ["Tipo 2"], (40.0, 15.0), 22.5)
    assert (por_n[2].tipo, por_n[2].comprimento_cm, por_n[2].lances) == ("arranque", 81, ["Tipo 1"])
    assert (por_n[1].tipo, por_n[1].comprimento_cm, por_n[1].lances) == ("longitudinal", 375, ["Tipo 1"])
    assert (por_n[5].comprimento_cm, por_n[5].lances) == (298, ["Tipo 2"])
    n3, n4 = por_n[3], por_n[4]
    assert (n3.tipo, n3.medidas_cm, n3.quantidades, n3.quantidade) == ("estribo", (45.0, 15.0), [31, 25], 56)
    assert n3.comprimento_cm == ap._comprimento_estribo_cm(0.45, 0.15, 5.0, "60A")   # C do Estructo (D-524)
    assert (n4.tipo, n4.medidas_cm) == ("grampo", (15.0,))
    assert n3.espacamento_cm == 12.0
    assert [(la.n_barras, la.bitola_mm, la.estribo_mm, la.arranjo) for la in lances] == [(6, 10.0, 5.0, (3, 2))] * 2
    assert [la.s_estribo for la in lances] == pytest.approx([0.12, 0.14])
    assert not any("N7" in a for a in avisos)
    assert arm2.embutimento_arranque == pytest.approx(0.41) and arm2.estribos_fundacao == 3 and arm2.grampos_fundacao
    assert [(la.cota_base, la.cota_topo) for la in lances] == [(0.0, 3.0), (3.0, 6.0)]
    assert avisos[0] == "armadura importada do TQS (00010101.DWG)"


def test_lance_1_mais_alto_no_tqs_pelo_dfs_da_fundacao():
    niveis = [[0, 0.0], [1, 191.5], [2, 363.0]]
    ferros = [{**f, "y": f["y"] + 20.1 if f["y"] > 0 else f["y"]} for f in DADOS["ferros"]]
    dados = {**DADOS, "niveis": niveis, "ferros": ferros}
    lances, _arm, avisos = tp.armacao_importada(_lances(), ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados,
                                                ["Fundacao", "Tipo 1", "Tipo 2"])
    assert lances[0].cota_base == pytest.approx(3.0 - 3.35) and lances[0].cota_topo == 3.0
    assert lances[1].cota_base == 3.0
    assert any("335 cm no desenho do TQS e 300 no Estructo" in a for a in avisos)


def test_croqui_e_faixa_sem_1x_com_um_grampo():
    from estructo.aplicacoes import pilar_detalhe as pd
    assert (pd._vezes(1, 31), pd._vezes(2, 31)) == ("31", "2x31")


def test_lance_sem_desenho_fica_com_a_armacao_do_estructo():
    est = ap.PosicaoPilar(1, "estribo", 6.3, 100, 40, ["Tipo 1", "Tipo 2"], (44.0, 14.0), 15.0, [20, 20])
    arm = ap.ArmacaoPilar(posicoes=(est,), traspasses_cm={})
    dados = {**DADOS, "ferros": [f for f in DADOS["ferros"] if f["y"] >= 171.4]}     # só o lance 2 no TQS
    lances, arm2, avisos = tp.armacao_importada(_lances(), arm, dados, ["Fundacao", "Tipo 1", "Tipo 2"])
    extra = [p for p in arm2.posicoes if p.lances == ["Tipo 1"]]
    assert [(p.numero, p.tipo, p.quantidades) for p in extra] == [(8, "estribo", [20])]
    assert lances[0].n_barras == 4
    assert "lance Tipo 1: sem armadura no desenho do TQS; fica a do Estructo" in avisos


def test_mapa_pelo_numpil(tmp_path):
    (tmp_path / "NUMPIL.DAT").write_bytes(b"         1\r\nP1  \r\n         2\r\nP2  \r\n      8001\r\nB1  \r\n")
    for nome in ("00010101.DWG", "00010102.DWG", "00010704.DWG"):
        (tmp_path / nome).write_bytes(b"")
    assert {k: v.name for k, v in tp.mapa_de_pilares(tmp_path).items()} == {"P1": "00010101.DWG",
                                                                           "P2": "00010102.DWG"}


def test_armadura_do_tqs_do_pilar_fica_gravada_no_arquivo(tmp_path):
    from test_fatia_viga_grelha import caso

    from estructo.modelo import arquivo as arq
    proj, ed, _ter, _v = caso(q=20.0)
    p = ed.pilares[0]
    p.armadura_tqs = DADOS
    lido = arq.abrir(arq.salvar(proj, tmp_path / ("obra" + arq.EXTENSAO)))
    assert next(x for x in lido.edificios[0].pilares if x.id == p.id).armadura_tqs == DADOS


def test_estribo_do_lance_1_desenhado_logo_acima_do_piso_1():
    """T.10c (aceite do G11T, P3 19/40 do Rangel): o TQS desenha a seção do estribo do lance 1 logo acima do piso 1.
    Pisos 0, 1 e 2 em y = 0; 35,7; 289,3. N3 ø5 9 em y = 37,7 e 30 em y = 149,6, os dois no lance 2 pelo y; o lance 1
    sem nenhum N3 → o de y = 37,7 (2,0 acima do piso 1, menos de 1/4 do lance de 253,6) é o do lance 1. Oráculo à mão:
    N3 quantidades [9, 30]; grampo N4 9 em y = 25,7 (lance 1) e 30 em y = 182,6 (lance 2) → 1 grampo por camada nos
    dois lances; 6 ø10 com 1 grampo → 3 barras na face de 40 e 2 na de 19 → arranjo (2, 3) (b = 19 em x).
    Faixa c/12 de −34,3 a 35,7 (o lance 1 desce abaixo do piso 0, fundo do bloco) → s = 12 no lance 1."""
    est = [(-1, 1), (-1, -35), (14, -35), (14, 1)]
    dados = {"arquivo": "00010103.DWG", "avisos": [], "cobrimento": 2.5,
             "niveis": [[0, 0.0], [1, 35.7], [2, 289.3]],
             "faixas": [[-34.3, 35.7, 12.0], [35.7, 289.3, 12.0]],
             "ferros": [_f(1, 0, 6, 10.0, -36.4, 120.0), _f(3, 4, 9, 5.0, 37.7, poligono=est),
                        _f(3, 4, 30, 5.0, 149.6, poligono=est), _f(4, 4, 9, 5.0, 25.7, poligono=[(0, 34), (0, -1)]),
                        _f(4, 4, 30, 5.0, 182.6, poligono=[(0, 34), (0, -1)]), _f(5, 0, 6, 10.0, 35.7, 330.0)]}
    lances = [ap.LanceArmacao(nv, z0, z1, 0.19, 0.40, 4, 12.5, 6.3, 0.15, arranjo=(2, 2))
              for nv, z0, z1 in (("01-TERREO", 0.0, 1.0), ("02-SUPERIOR", 1.0, 4.6))]
    lances, arm2, _av = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados,
                                             ["00-TOPO-FUND", "01-TERREO", "02-SUPERIOR"])
    por_n = {p.numero: p for p in arm2.posicoes}
    assert (por_n[3].lances, por_n[3].quantidades) == (["01-TERREO", "02-SUPERIOR"], [9, 30])
    assert (por_n[4].lances, por_n[4].quantidades) == (["01-TERREO", "02-SUPERIOR"], [9, 30])
    assert lances[1].arranjo == (2, 3)
    assert [la.s_estribo for la in lances] == pytest.approx([0.12, 0.12])


def test_duas_representacoes_no_meio_do_lance_ficam_no_lance():
    """Contraprova: a mais baixa no meio do lance (y = 150, mais de 1/4 acima do piso 1) não desce de lance."""
    ferros = [{"n": 3, "codigo": 4, "y": 150.0}, {"n": 3, "codigo": 4, "y": 200.0}]
    assert tp._lances_dos_estribos(ferros, [[0, 0.0], [1, 35.7], [2, 289.3]], {0: 0.0, 1: 35.7, 2: 289.3}) == {}


def test_estribo_do_lance_1_desenhado_abaixo_do_piso_0():
    """T.10c (aceite do G11T, Rangel P19 e Yara e Moacir P3): a seção do estribo do lance 1 desenhada abaixo do piso 0,
    dentro da faixa c/12 que vai de −34,3 a 35,7 (sobe até o piso 1). Oráculo: N3 9 em y = −11,1 → lance 1 (não é
    arranque); N3 30 em y = 149,6 → lance 2; quantidades [9, 30]."""
    est = [(-1, 1), (-1, -35), (14, -35), (14, 1)]
    dados = {"arquivo": "00010119.DWG", "avisos": [], "cobrimento": 2.5,
             "niveis": [[0, 0.0], [1, 35.7], [2, 289.3]],
             "faixas": [[-34.3, 35.7, 12.0], [35.7, 289.3, 12.0]],
             "ferros": [_f(1, 0, 4, 10.0, -36.4, 120.0), _f(3, 4, 9, 5.0, -11.1, poligono=est),
                        _f(3, 4, 30, 5.0, 149.6, poligono=est), _f(4, 0, 4, 10.0, 35.7, 330.0)]}
    lances = [ap.LanceArmacao(nv, z0, z1, 0.19, 0.40, 4, 12.5, 6.3, 0.15, arranjo=(2, 2))
              for nv, z0, z1 in (("01-TERREO", 0.0, 1.0), ("02-SUPERIOR", 1.0, 4.6))]
    _l, arm2, avisos = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados,
                                            ["00-TOPO-FUND", "01-TERREO", "02-SUPERIOR"])
    n3 = next(p for p in arm2.posicoes if p.numero == 3)
    assert (n3.lances, n3.quantidades) == (["01-TERREO", "02-SUPERIOR"], [9, 30])
    assert not any("N3" in a for a in avisos)


def test_barra_desenhada_num_lance_sobe_pelo_de_cima_sem_barra():
    """T.10c2 (aceite do G11T, Ronaldo P21 14/30): pisos 0 a 4 em y = 0; 50; 222,5; 335; 385 do desenho; lances do
    Estructo 9,5–10,5; 10,5–13,95; 13,95–16,2 e 16,2–17,2 m. N5 arranque; N4 6 ø12,5 C=435 em y = 50 (lance 2); N6 6 ø12,5
    C=282,5 em y = 242,5 (lance 3). O lance 4 não tem barra desenhada. Oráculo à mão: o N6 vai de 13,95 a 13,95 + 2,825
    = 16,775 m, passa do meio do lance 4 (16,70) → vale nos lances 3 e 4, com 6 barras (as mesmas, contadas uma vez).
    O N4 (10,5 + 4,35 = 14,85) não chega ao meio do lance 3 (15,075) e o lance 3 já tem o N6: fica só no 2."""
    dados = {"arquivo": "00010121.DWG", "avisos": [], "cobrimento": 2.5,
             "niveis": [[0, 0.0], [1, 50.0], [2, 222.5], [3, 335.0], [4, 385.0]], "faixas": [],
             "ferros": [_f(5, 0, 6, 12.5, -17.5, 185.0), _f(4, 0, 6, 12.5, 50.0, 435.0),
                        _f(6, 0, 6, 12.5, 242.5, 282.5)]}
    niveis = ["00-TOPO-FUND", "01-TERREO", "02-SUPERIOR", "03-HALL", "03-COBERTURA"]
    cotas = ((9.5, 10.5), (10.5, 13.95), (13.95, 16.2), (16.2, 17.2))
    lances = [ap.LanceArmacao(nv, z0, z1, 0.14, 0.30, 4, 10.0, 5.0, 0.15, arranjo=(2, 2))
              for nv, (z0, z1) in zip(niveis[1:], cotas)]
    lances, arm2, avisos = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados, niveis)
    por_n = {p.numero: p for p in arm2.posicoes}
    assert (por_n[6].lances, por_n[6].quantidades, por_n[6].quantidade) == (["03-HALL", "03-COBERTURA"], [6, 6], 6)
    assert por_n[4].lances == ["02-SUPERIOR"]
    assert [la.n_barras for la in lances[1:]] == [6, 6, 6]
    assert any("N6: desenhada no lance 03-HALL e sobe pelo 03-COBERTURA" in a for a in avisos)


def test_pavimento_atravessado_sem_marca_no_desenho_casado_pela_altura():
    """EO.5 (OBRA-3, P1 20/50): o desenho do TQS marca os pisos 0, 1, 2 e 3 em y = 0; 50; 222,5; 385 e o pilar do
    Estructo tem quatro lances, 9,5–10,5 (01-TERREO); 10,5–13,95 (02-SUPERIOR); 13,95–16,2 (03-HALL, que o pilar só
    atravessa) e 16,2–17,2 (03-COBERTURA). Oráculo à mão:
    - escala do desenho pelo lance 2: (13,95 − 10,5) · 100 / (222,5 − 50) = 345 / 172,5 = 2,0 cm por unidade;
    - piso 3 no 03-HALL: (16,2 − 13,95) · 100 / 162,5 = 1,385; na 03-COBERTURA: (17,2 − 13,95) · 100 / 162,5 = 2,0 →
      o piso 3 é a 03-COBERTURA e o lance 3 do TQS cobre o 03-HALL e a 03-COBERTURA;
    - N5 4 ø10 C=295 em y = 237,5 (lance 3) vale nos dois, 4 barras (as mesmas, contadas uma vez);
    - N3 estribo: 11 no lance 1, 32 no 2 e 25 no lance 3 do TQS, repartidos pela altura 2,25 : 1,00 →
      25 · 2,25 / 3,25 = 17,3 → 17 e 25 − 17 = 8; o grampo N6 (1 por camada) acompanha: 17 e 8."""
    est = [(-1, 1), (-1, -14), (44, -14), (44, 1)]
    dados = {"arquivo": "00010101.DWG", "avisos": [], "cobrimento": 2.5,
             "niveis": [[0, 0.0], [1, 50.0], [2, 222.5], [3, 385.0]],
             "faixas": [[-12.0, 0.0, 12.0], [0.0, 50.0, 12.0], [50.0, 237.5, 12.0], [237.5, 385.0, 12.0]],
             "ferros": [_f(1, 0, 4, 10.0, -17.5, 175.0), _f(3, 4, 11, 5.0, 44.875, poligono=est),
                        _f(3, 4, 32, 5.0, 123.375, poligono=est), _f(3, 4, 25, 5.0, 290.875, poligono=est),
                        _f(6, 4, 25, 5.0, 300.0, poligono=GR),
                        _f(4, 0, 4, 10.0, 50.0, 415.0), _f(5, 0, 4, 10.0, 237.5, 295.0)]}
    niveis = ["00-TOPO-FUND", "01-TERREO", "02-SUPERIOR", "03-HALL", "03-COBERTURA"]
    cotas = ((9.5, 10.5), (10.5, 13.95), (13.95, 16.2), (16.2, 17.2))
    lances = [ap.LanceArmacao(nv, z0, z1, 0.50, 0.20, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))
              for nv, (z0, z1) in zip(niveis[1:], cotas)]
    lances, arm2, avisos = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados, niveis)
    por_n = {p.numero: p for p in arm2.posicoes}
    assert (por_n[5].lances, por_n[5].quantidades, por_n[5].quantidade) == (["03-HALL", "03-COBERTURA"], [4, 4], 4)
    assert (por_n[3].lances, por_n[3].quantidades) == (["01-TERREO", "02-SUPERIOR", "03-HALL", "03-COBERTURA"],
                                                       [11, 32, 17, 8])
    assert (por_n[6].lances, por_n[6].quantidades) == (["03-HALL", "03-COBERTURA"], [17, 8])
    assert por_n[4].lances == ["02-SUPERIOR"]
    assert [la.n_barras for la in lances] == [4, 4, 4, 4]
    assert not any("sem armadura no desenho do TQS" in a for a in avisos)
    assert any("3 → 03-COBERTURA" in a for a in avisos)


def test_topo_do_pilar_acima_do_nivel_ainda_casa_pela_altura():
    """EO.5: o lance de cima dimensionado com o topo 34 cm acima do nível (T.10h) fica com o id do lance no nome, que
    não está na lista das ocorrências; a altura casa: (17,54 − 13,95) / 1,625 = 2,21 contra 2,0 (razão 1,10 ≤ 1,25),
    e no 03-HALL 1,385 (razão 1,44)."""
    m = tp.mapa_dos_pisos([ap.LanceArmacao(nv, z0, z1, 0.5, 0.2, 4, 10.0, 5.0, 0.12) for nv, z0, z1 in
                           (("01-TERREO", 9.5, 10.5), ("02-SUPERIOR", 10.5, 13.95), ("03-HALL", 13.95, 16.2),
                            ("75d05763", 16.2, 17.54))],
                          {0: 0.0, 1: 50.0, 2: 222.5, 3: 385.0}, {1: 0, 2: 1, 3: 2})
    assert m == {1: 0, 2: 1, 3: 3}


def test_dividir_pela_altura():
    assert tp.dividir(25, [2.25, 1.0]) == [17, 8]
    assert tp.dividir(7, [1.0, 1.0, 1.0]) == [3, 2, 2]
    assert tp.dividir(5, [3.0]) == [5]


def test_barra_que_nasce_acima_do_pe_do_lance_sobe_pelo_de_cima():
    """EO.5 (OBRA-3 P22): pisos 0 a 4 em y = 0; 50; 222,5; 335; 385; N2 4 ø10 C=475 em y = 50; N4 4 ø10 C=234,5 em
    y = 266,5 (lance 3), sem barra desenhada no lance 4. Oráculo à mão: escala 345 / 172,5 = 2,0; o N4 nasce em
    13,95 + (266,5 − 222,5) · 2,0 / 100 = 14,83 m e vai a 14,83 + 2,345 = 17,175 m, acima do meio do lance 4
    (16,7) → vale nos lances 3 e 4. Pelo pé do lance (13,95 + 2,345 = 16,295) não subiria."""
    est = [(-1, 1), (-1, -14), (44, -14), (44, 1)]
    dados = {"arquivo": "00010122.DWG", "avisos": [], "cobrimento": 2.5,
             "niveis": [[0, 0.0], [1, 50.0], [2, 222.5], [3, 335.0], [4, 385.0]], "faixas": [],
             "ferros": [_f(3, 0, 4, 10.0, -17.5, 175.0), _f(2, 0, 4, 10.0, 50.0, 475.0),
                        _f(4, 0, 4, 10.0, 266.5, 234.5), _f(1, 4, 11, 5.0, 42.4, poligono=est),
                        _f(1, 4, 37, 5.0, 123.4, poligono=est), _f(1, 4, 12, 5.0, 265.9, poligono=est),
                        _f(1, 4, 9, 5.0, 377.4, poligono=est)]}
    niveis = ["00-TOPO-FUND", "01-TERREO", "02-SUPERIOR", "03-HALL", "03-COBERTURA"]
    cotas = ((9.5, 10.5), (10.5, 13.95), (13.95, 16.2), (16.2, 17.2))
    lances = [ap.LanceArmacao(nv, z0, z1, 0.50, 0.20, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))
              for nv, (z0, z1) in zip(niveis[1:], cotas)]
    _l, arm2, _av = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados, niveis)
    por_n = {p.numero: p for p in arm2.posicoes}
    assert (por_n[4].lances, por_n[4].quantidade) == (["03-HALL", "03-COBERTURA"], 4)


def test_dois_pisos_com_o_lance_de_cima_sem_nome_seguem_a_ordem():
    """EO.5 (OBRA-3 P2): pisos 1 e 2 marcados, o lance de cima com o topo 30 cm acima do nível (T.10h) leva o id no
    nome e não casa pelo nome: o piso 2 vai para o lance seguinte ao do piso 1."""
    ls = [ap.LanceArmacao(nv, z0, z1, 0.5, 0.2, 4, 10.0, 5.0, 0.12) for nv, z0, z1 in
          (("01-TERREO", 9.5, 10.5), ("a70d710e", 10.5, 14.25))]
    assert tp.mapa_dos_pisos(ls, {0: 0.0, 1: 50.0, 2: 222.5}, {1: 0, 2: None}) == {1: 0, 2: 1}


def test_nivel_do_lance_com_topo_fora_da_planta_tem_o_nome_do_pavimento():
    """EO.5 (OBRA-3, P2 e P25): topo do pilar 30 cm acima da 02-SUPERIOR (T.10h); o nível do lance no detalhe
    era o id do lance; agora é o nome da ocorrência da planta do lance."""
    from types import SimpleNamespace
    from estructo.modelo import InstanciaPavimento
    from estructo.pilares.armacao_modelo import _nivel
    inst = [InstanciaPavimento("t", "01-TERREO", 1, 0.0, 3.45), InstanciaPavimento("s", "02-SUPERIOR", 1, 3.45, 3.25)]
    ed = SimpleNamespace(instancias=lambda: inst,
                         instancias_de=lambda pid: [i for i in inst if i.pavimento_id == pid])
    assert _nivel(ed, 3.45, "s") == "02-SUPERIOR"
    assert _nivel(ed, 3.75, "s") == "02-SUPERIOR"
    assert _nivel(ed, 3.75, "s#1") == "02-SUPERIOR"
    assert _nivel(ed, 9.0, "x") == "x"


def test_pe_do_pilar_abaixo_do_pavimento_mais_baixo_leva_o_nome_dele():
    """EO.5 (entrega real da OBRA-3: «TOPO FUN» no pé de todos os pilares)."""
    from types import SimpleNamespace
    from estructo.modelo import InstanciaPavimento
    from estructo.aplicacoes.pilares_do_modelo import nome_do_nivel_base
    ed = SimpleNamespace(instancias=lambda: [InstanciaPavimento("f", "00-TOPO-FUND", 1, -1.0, 1.0),
                                             InstanciaPavimento("t", "01-TERREO", 1, 0.0, 3.45)])
    assert nome_do_nivel_base(ed, -1.4) == "00-TOPO-FUND"
    assert nome_do_nivel_base(ed, -1.0) == "00-TOPO-FUND"
    assert nome_do_nivel_base(ed, -0.6) == "00-TOPO-FUND"
    assert nome_do_nivel_base(ed, 0.0) == "01-TERREO"


def test_lance_so_com_o_arranque_do_tqs_fica_com_as_barras_do_arranque():
    """OBRA-3 R02, P16 14/60 (Eng. Rodrigo, 08/12/2026 21h20 Cuiabá: «por que a seção tem mais ferros?»): no desenho
    do TQS o lance 1 (térreo de 1,00 m, pisos 0 e 1 em y = 0 e 50) não tem barra longitudinal própria: o N1 8 ø12,5
    C = 190 nasce em y = −20 (arranque) e passa o lance inteiro (−20 + 190 = 170 > 50); o N5 8 ø12,5 nasce no piso 1.
    A seção do lance 1 ficava com o arranjo do dimensionamento do Estructo (26 barras, 13 × 2). Oráculo à mão: as
    barras do lance 1 são as 8 do N1; N4 12 × 2 grampos em 12 camadas → 2 grampos por camada → 4 barras na face de 60
    e 2 na de 14 → arranjo (2, 4) (b = 14 em x), o mesmo do lance 2."""
    est = [(-1.255, 1.255), (-1.255, -7.745), (53.745, -7.745), (53.745, 1.255)]
    gr = [(0, 7.745), (0, -1.255)]
    dados = {"arquivo": "00010116.DWG", "avisos": [], "cobrimento": 2.5,
             "niveis": [[0, 0.0], [1, 50.0], [2, 222.5]],
             "faixas": [[-18.0, 50.0, 12.0], [50.0, 222.5, 12.0]],
             "ferros": [_f(1, 0, 8, 12.5, -20.0, 190.0), _f(3, 4, 12, 6.3, 42.12, poligono=est),
                        {**_f(4, 4, 12, 6.3, 35.63, poligono=gr), "mult": 2}, _f(5, 0, 8, 12.5, 50.0, 455.0),
                        _f(6, 4, 34, 6.3, 123.1, poligono=est), {**_f(7, 4, 34, 6.3, 156.4, poligono=gr), "mult": 2}]}
    lances = [ap.LanceArmacao("01-TERREO", 9.5, 10.5, 0.14, 0.60, 26, 12.5, 6.3, 0.12, arranjo=(2, 13)),
              ap.LanceArmacao("02-SUPERIOR", 10.5, 13.95, 0.14, 0.60, 8, 12.5, 6.3, 0.12, arranjo=(2, 4))]
    lances, _arm, _av = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados,
                                             ["00-TOPO-FUND", "01-TERREO", "02-SUPERIOR"])
    assert (lances[0].n_barras, lances[0].bitola_mm, lances[0].arranjo) == (8, 12.5, (2, 4))
    assert (lances[1].n_barras, lances[1].arranjo) == (8, (2, 4))


def test_barra_que_sobe_pelo_lance_de_cima_guarda_o_pe_acima_do_nivel():
    """OBRA-3 R02, P22 (Eng. Rodrigo, 08/12/2026 22h09 Cuiabá: «no P22 a barra não deve ir até a cobertura?»). Desenho
    do TQS: pisos 0..4 em y = 0; 50; 222,5; 335; 385 (Superior 345 cm = 172,5 → escala 2,0). O N6 4 ø10 C = 234,5 em
    y = 266,5 está no lance 3 (Hall, 225 cm) e sobe pela Cobertura (100 cm), sem barra própria (T.10c2). Oráculo à
    mão: pé (266,5 − 222,5) × 2 = 88 cm acima do Superior; 13,95 + 0,88 + 2,345 = 17,175 ≈ topo 17,20. A posição
    fica nos dois lances, contada uma vez (4), com o pé de 88 cm (grupo da emenda alternada, FR.2b)."""
    dados = {"arquivo": "00010122.DWG", "avisos": [], "cobrimento": 2.5,
             "niveis": [[0, 0.0], [1, 50.0], [2, 222.5], [3, 335.0], [4, 385.0]],
             "faixas": [[-12.0, 50.0, 12.0], [50.0, 266.5, 12.0], [266.5, 335.0, 12.0], [335.0, 385.0, 12.0]],
             "ferros": [_f(4, 0, 4, 12.5, 50.0, 485.0), _f(5, 0, 4, 12.5, -17.5, 185.0),
                        _f(6, 0, 4, 10.0, 266.5, 234.5)]}
    lances = [ap.LanceArmacao(nv, z0, z1, 0.14, 0.30, 4, 12.5, 5.0, 0.12, arranjo=(2, 2))
              for nv, z0, z1 in (("01-TERREO", 9.5, 10.5), ("02-SUPERIOR", 10.5, 13.95), ("03-HALL", 13.95, 16.2),
                                 ("03-COBERTURA", 16.2, 17.2))]
    _l, arm2, _av = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados,
                                         ["00-TOPO-FUND", "01-TERREO", "02-SUPERIOR", "03-HALL", "03-COBERTURA"])
    n6 = next(p for p in arm2.posicoes if p.numero == 6)
    assert (n6.lances, n6.quantidade, n6.alternada, n6.medidas_cm) == (["03-HALL", "03-COBERTURA"], 4, True, (88,))
