"""T.5N3b — as posições do desenho do bloco do TQS viram a armação do bloco (`tqs.armadura_blocos`).

Dados sintéticos com os números do B1 do Mod-Padrão (2 estacas ø30 a 75 cm, bloco 135 × 60 × 50, c = 2,5 no desenho
do TQS; nenhum arquivo do TQS no repositório). Oráculo à mão:
- N1 estribo 4 ø6,3 c/12,5 de seção 135/60 → anel da pele (135 − 5) × (60 − 5) = 130 × 55;
- N2 5 ø12,5 reto 128,74 com dobras 32 para cima → tirante (32, 129, 32), C = 193 (o C=193 do TQS);
- N3 3 ø6,3 c/20 reto 128,63 com dobras 7 para baixo → superior (7, 129, 7), C = 143;
- N4 estribo 7 ø6,3 c/20 de seção 57/45 → estribo vertical (57 − 5) × (45 − 5) = 52 × 40;
- C dos fechados pela regra do Estructo (ganchos de 135°, mantida pelo Eng. Rodrigo em 24/11/2026, D-525).
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes.sapata import gancho_estribo_cm
from estructo.fundacoes.blocos import arranjos as ar
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo.tqs import armadura_blocos as tb


def _f(n, codigo, qtd, phi, reto=0.0, dobras=(0.0, 0.0), superior=False, b=None, h=None, esp=None):
    return {"n": n, "tipo": "", "codigo": codigo, "qtd": qtd, "mult": 1, "phi": phi, "reto": reto,
            "dobra_ini": dobras[0], "dobra_fim": dobras[1], "superior": superior, "b": b, "h": h,
            "cobrimento": 2.5, "esp": esp, "variaveis": [], "poligono": []}


DADOS = {"origem": "TQS", "arquivo": "0001B001.DWG", "avisos": [], "ferros": [
    _f(1, 2, 4, 6.3, b=135.0, h=60.0, esp=12.5), _f(2, 0, 5, 12.5, 128.74, (32.0, 32.0)),
    _f(3, 0, 3, 6.3, 128.63, (7.0, 7.0), superior=True, esp=20.0), _f(4, 2, 7, 6.3, b=57.0, h=45.0, esp=20.0)]}


def _contrato(n=2):
    arr = ar.CATALOGO[n][0]
    return ar.bloco_padrao(arr, 0.30, 0.50, 0.50, 0.20, fator=2.5, folga=0.15)


def test_bloco_de_2_estacas_nas_familias_do_estructo():
    arm, avisos = tb.armacao_importada(_contrato(), DADOS)
    por = {p.marca: p for p in arm.pecas}
    assert [(p.familia, p.marca) for p in arm.pecas] == [("anel pele", 1), ("faixa x", 2), ("superior x", 3),
                                                         ("estribo transversal", 4)]
    assert (por[1].trechos, por[1].quantidade, por[1].espacamento_cm) == ((130, 55), 4, 12.5)
    # 370 + 2 · 7,97 = 385,9 → 386 (ao cm, meio para cima)
    assert por[1].comprimento == round(2 * (130 + 55) + 2 * gancho_estribo_cm(6.3, "50A")) == 386
    assert (por[2].trechos, por[2].quantidade, por[2].comprimento_cm, por[2].bitola) == ((32, 129, 32), 5, 193, 12.5)
    assert (por[3].trechos, por[3].comprimento_cm, por[3].espacamento_cm) == ((7, 129, 7), 143, 20)
    assert (por[4].trechos, por[4].quantidade) == ((52, 40), 7)
    assert avisos[0] == "armadura importada do TQS (0001B001.DWG)"


def test_bloco_de_4_estacas_sem_a_armacao_do_estructo_fica_com_ela():
    with pytest.raises(ForaDoDominio, match="4 estacas"):
        tb.armacao_importada(_contrato(4), DADOS)


def _base(contrato):
    from estructo.aplicacoes import blocos_do_modelo as bm
    return bm._armar(contrato, 4, None)[0]


def _g(n, qtd, mult, phi, reto, dobra, esp, faixa=None, variaveis=(), codigo=0, poligono=()):
    f = _f(n, codigo, qtd, phi, reto, (dobra, dobra), esp=esp)
    f.update(mult=mult, variaveis=list(variaveis), poligono=[list(p) for p in poligono],
             faixas=[list(faixa)] if faixa else [])
    return f


VERTICAL, HORIZONTAL = (54.1, 306.0, 54.1, 436.0), (56.6, 438.5, 186.6, 438.5)    # faixas na planta do desenho

# B8 do Mod-Padrão (4 estacas, BLOCO.LST: Prin.X/Y 3 ø20, Susp.X/Y 7 ø12,5 C/20, Laterl 4 ø10 C/15): o TQS numera a
# gaiola x (N2) antes do tirante x (N3)
DADOS_4 = {"origem": "TQS", "arquivo": "0001B008.DWG", "avisos": [], "ferros": [
    _g(1, 4, 2, 10.0, 130.0, 85.0, 15.0), _g(2, 7, 2, 12.5, 127.5, 46.0, 20.0, VERTICAL),
    _g(3, 3, 2, 20.0, 127.5, 41.0, 6.25, VERTICAL), _g(4, 3, 2, 20.0, 127.5, 43.0, 6.25, HORIZONTAL),
    _g(5, 7, 2, 12.5, 127.5, 47.5, 20.0, HORIZONTAL)]}


def test_bloco_de_4_estacas_pele_tirantes_e_gaiolas():
    """Oráculo: a BLOCO.LST do B8 (pele = N1; em cada direção o de faixa mais estreita, 3 × 6,25 = 19 contra 7 × 20 =
    140, é o tirante, um sobre cada uma das 2 linhas de estacas; o outro é a gaiola ∩ + U)."""
    c = _contrato(4)
    arm, avisos = tb.armacao_importada(c, DADOS_4, base=_base(c))
    fam = [(p.familia, p.marca) for p in arm.pecas]
    assert fam == [("pele", 1), ("faixa x", 3), ("faixa x", 3), ("gaiola x", 2), ("faixa y", 4), ("faixa y", 4),
                   ("gaiola y", 5)]
    por = {p.familia: p for p in arm.pecas}
    assert (por["pele"].quantidade, por["pele"].grupos, por["pele"].trechos) == (4, 2, (85, 130, 85))
    ys = sorted({round(e.y, 6) for e in c.estacas})
    assert sorted(p.posicao for p in arm.pecas if p.familia == "faixa x") == ys
    assert (por["faixa x"].bitola, por["faixa x"].quantidade, por["faixa x"].trechos) == (20.0, 3, (41, 128, 41))
    assert (por["gaiola y"].grupos, por["gaiola y"].espacamento_cm, por["gaiola y"].trechos) == (2, 20, (48, 128, 48))
    tab = {q.marca: q.quantidade for q in arm.posicoes()}
    assert tab == {1: 8, 2: 14, 3: 6, 4: 6, 5: 14}          # 2x4, 2x7, 2x3, 2x3, 2x7
    assert avisos[0] == "armadura importada do TQS (0001B008.DWG)"


def test_bloco_de_4_estacas_com_faixas_a_mais_fica_com_a_do_estructo():
    dados = {**DADOS_4, "ferros": [dict(f, mult=3) if f["n"] == 3 else f for f in DADOS_4["ferros"]]}
    c = _contrato(4)
    with pytest.raises(ForaDoDominio, match="3 faixas do TQS e 2 linhas"):
        tb.armacao_importada(c, dados, base=_base(c))


# B4 do Mod-Padrão (3 estacas, BLOCO.LST: Prin.X 4 ø12,5 por alinhamento, Susp.X 8 ø6,3 C/15, Susp.Y 7 ø6,3 C/20,
# Laterl 3 ø10 C/20)
HEXAGONO = ((-53.4, 2.5), (53.4, 2.5), (69.3, 30.0), (15.9, 122.4), (-15.9, 122.4), (-69.3, 30.0))
DADOS_3 = {"origem": "TQS", "arquivo": "0001B004.DWG", "avisos": [], "ferros": [
    _g(1, 8, 2, 6.3, 118.63, 32.0, 15.0, VERTICAL, (116.2, 133.5, 127.8, 110.4, 93.1, 75.8, 58.5, 41.2)),
    _g(2, 4, 3, 12.5, 117.55, 32.0, 8.33),
    _g(3, 3, 1, 10.0, 0.0, 0.0, 20.0, codigo=4, poligono=HEXAGONO),
    _g(4, 7, 2, 6.3, 117.63, 33.0, 20.0, HORIZONTAL, (37.1, 80.7, 115.3, 119.9, 115.3, 80.7, 37.1))]}


def test_bloco_de_3_estacas_malhas_tirantes_e_cinta():
    """Oráculo: a BLOCO.LST do B4; os 3 tirantes nos lados das estacas («3x4 N2», as linhas do arranjo do Estructo);
    a cinta em anel no hexágono do TQS: lados 106,8 / 31,8 (√(15,9² + 27,5²)) / 106,7 …, perímetro
    3 · 106,8 + 3 · 31,77 = 415,7 cm, + 40 · 1,0 = 455,7 → C = 456 (D-528)."""
    c = _contrato(3)
    base = _base(c)
    arm, _ = tb.armacao_importada(c, DADOS_3, base=base)
    assert [(p.familia, p.marca) for p in arm.pecas] == [("malha x", 1), ("tirante lado", 2), ("tirante lado", 2),
                                                         ("tirante lado", 2), ("cinta", 3), ("malha y", 4)]
    por = {p.familia: p for p in arm.pecas}
    assert por["malha x"].variaveis == (116, 134, 128, 110, 93, 76, 58, 41)
    assert (por["malha x"].quantidade, por["malha x"].grupos, por["malha x"].trechos) == (8, 2, (32, 134, 32))
    assert por["malha y"].variaveis == (37, 81, 115, 120, 115, 81, 37)
    linhas = [p.linha for p in base.pecas if p.familia == "tirante lado"]
    assert [p.linha for p in arm.pecas if p.familia == "tirante lado"] == linhas
    assert {(p.bitola, p.quantidade, p.trechos) for p in arm.pecas if p.familia == "tirante lado"} == {
        (12.5, 4, (32, 118, 32))}
    assert (por["cinta"].comprimento_cm, por["cinta"].lados, por["cinta"].quantidade) == (456, (), 3)
    assert {q.marca: q.quantidade for q in arm.posicoes()} == {1: 16, 2: 12, 3: 3, 4: 14}


def test_bloco_de_3_estacas_com_tirantes_a_menos_fica_com_a_do_estructo():
    dados = {**DADOS_3, "ferros": [dict(f, mult=2) if f["n"] == 2 else f for f in DADOS_3["ferros"]]}
    c = _contrato(3)
    with pytest.raises(ForaDoDominio, match="poligonal"):
        tb.armacao_importada(c, dados, base=_base(c))


def test_mapa_pelo_nomblof(tmp_path):
    (tmp_path / "NOMBLOF.DAT").write_bytes(b"        1.00000\r\n   2\r\n    1\r\nB1\r\n    2\r\nB2\r\n")
    for nome in ("0001B001.DWG", "0001B002.DWG", "0001B003.DWG"):
        (tmp_path / nome).write_bytes(b"")
    assert {k: v.name for k, v in tb.mapa_de_blocos(tmp_path).items()} == {"B1": "0001B001.DWG",
                                                                          "B2": "0001B002.DWG"}


def test_bloco_importado_sai_com_os_numeros_do_tqs(tmp_path):
    from test_tqs_blocos_ldf import _edificio

    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import arquivo as arq
    e, _ = _edificio()
    pav = e.pavimentos[0]
    b1 = next(b for b in pav.blocos if b.nome == "B1")
    b1.armadura_tqs = DADOS
    feitos, _avisos = bm._armados(e, pav)
    arm = next(a for b, _c, a, _d in feitos if b.nome == "B1")
    assert [p.marca for p in arm.pecas] == [1, 2, 3, 4]
    lido = arq.abrir(arq.salvar(Projeto(obra=Obra("x"), edificios=[e]), tmp_path / ("obra" + arq.EXTENSAO)))
    assert next(b for b in lido.edificios[0].pavimentos[0].blocos if b.nome == "B1").armadura_tqs == DADOS


def test_malha_de_5_mm_do_tqs_vai_como_ca60_no_desenho():
    """B6 e B9 do Mod-Padrão: malha y «10 ø5» do TQS. O ø5 só existe em CA-60 (NBR 7480); com 50A a validação recusava o
    «Detalhar» de todo o edifício («ø 5.0 não é bitola nominal do 50A»)."""
    from estructo.aplicacoes import bloco_poligonal_desenho as bp
    from estructo.desenho import ferros
    dados = {**DADOS_3, "ferros": [dict(f, phi=5.0) if f["n"] == 4 else f for f in DADOS_3["ferros"]]}
    c = _contrato(3)
    arm, _ = tb.armacao_importada(c, dados, base=_base(c))
    fs = [o.ferro for o in bp.documento(c, arm).objetos if o.ferro is not None]
    assert {f.aco for f in fs if f.bitola == 5.0} == {"60A"}
    assert all(any(abs(f.bitola - b) < 1e-6 for b in ferros.BITOLAS[f.aco]) for f in fs)


def _fe(n, qtd, phi, b, h, esp, faixa):
    return {**_f(n, 2, qtd, phi, b=b, h=h, esp=esp), "cobrimento": 3.0, "faixas": [list(faixa)]}


# B3 da OBRA-2 (T.10e3): N1 3 ø8 70/70 c/20 (faixa na elevação), N2 3 ø10 67,4/48 (faixa em y na planta, de (43,1; 276,5)
# a (43,1; 340,5)) e N3 3 ø10 67,4/50 (faixa em x, de (51,6; 349) a (115,6; 349)); tabela do TQS: N2 C=229, N3 C=233
DADOS_UMA = {"origem": "TQS", "arquivo": "0001B003.DWG", "avisos": [], "ferros": [
    _fe(1, 3, 8.0, 70.0, 70.0, 20.0, (45.9, 107.5, 40.4, 162.5)),
    _fe(3, 3, 10.0, 67.4, 50.0, 25.0, (51.6, 349.0, 115.6, 349.0)),
    _fe(2, 3, 10.0, 67.4, 48.0, 25.0, (43.1, 276.5, 43.1, 340.5))]}


def test_bloco_de_1_estaca_estribo_horizontal_e_verticais_do_tqs():
    """T.10e3. Oráculo à mão (bloco 70 × 70, cobrimento 3 do desenho): N1 lado 70 − 6 = 64, ganchos de ø8 2·(5 + 4) = 18
    (D-250) → C = 4·64 + 18 = 274; N2 (faixa em y → plano xz) 61,4 → 61 × 42, C = 2·(61 + 42) + 23 = 229; N3 (faixa em
    x → plano yz) 61 × 44, C = 2·(61 + 44) + 23 = 233 (os C da tabela do TQS)."""
    arr = ar.CATALOGO[1][0]
    contrato = ar.bloco_padrao(arr, 0.30, 0.60, 0.30, 0.20, folga=0.20)
    arm, avisos = tb.armacao_importada(contrato, DADOS_UMA)
    pecas = {p.marca: p for p in arm.pecas}
    assert {n: (p.familia, p.quantidade, p.bitola, p.espacamento_cm, p.comprimento_cm) for n, p in pecas.items()} == {
        1: ("estribo horizontal", 3, 8.0, 20, 274), 2: ("estribo vertical x", 3, 10.0, 25, 229),
        3: ("estribo vertical y", 3, 10.0, 25, 233)}
    assert not any("não importado" in a for a in avisos)


def test_cinta_com_o_c_da_tabela_do_tqs():
    """D-528 (Eng. Rodrigo, 06/12/2026, «C da tabela do TQS»; OBRA-1 B11/B18: tabela 537, perímetro + 40ø = 542): com a
    linha da tabela de ferros do TQS da posição da cinta, o C é o dela; sem tabela, o perímetro + 40ø (456, acima)."""
    c = _contrato(3)
    dados = dict(DADOS_3, tabela=[["50A", 3, 10.0, 3, 450, 1350]])
    arm, _ = tb.armacao_importada(c, dados, base=_base(c))
    assert next(p for p in arm.pecas if p.familia == "cinta").comprimento_cm == 450
