"""Q.9a: solução de barras do bloco no modelo de armação do escritório (`fundacoes.blocos.armacao`).

Oráculo: o detalhe de um bloco de 4 estacas do modelo enviado pelo Eng. Rodrigo em 14/11/2026 (135 × 135 cm,
h = 60 cm, cobrimento 4 cm, embutimento 5 cm), refeito à mão pelas regras do cabeçalho do módulo (D-249):
- malha inferior: trecho 135 − 2·4 = 127; ⌊127/25⌋ + 1 = 6 barras ∅10 C/25; perna 60/2 − 4 = 26; C = 26 + 127 + 26
  = 179, nas duas direções (mesma marca);
- malha superior: ⌊127/20⌋ + 1 = 7 ∅6,3 C/20; perna de cima 60 − 4 − (5 + 2) = 49 → C = 225; a de baixo 49 − ⌈0,63⌉
  = 48 → C = 223;
- pele: camadas ⌊(60 − 5 − 4)/20⌋ + 1 = 3, ∅6,3 C/20; reto 127 + 2 = 129; pernas (129 + 40·0,63)/2 = 77,1 → 77;
  C = 283, "2x3";
- numeração: N1 pele, N2 superior em x, N3 inferior, N4 superior em y, N5 arranque, N6 estribos.
"""
import pytest

from estructo.desenho import ferros
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio


def _b4(contorno=None):
    est = tuple(Estaca(f"E{i}", x, y, 0.30) for i, (x, y) in
                enumerate([(-0.375, -0.375), (0.375, -0.375), (0.375, 0.375), (-0.375, 0.375)], 1))
    cont = contorno or ((-0.675, -0.675), (0.675, -0.675), (0.675, 0.675), (-0.675, 0.675))
    return Bloco("B4", cont, 0.60, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.20)),),
                 embutimento=0.05, cobrimento=0.04)


NEC = ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, as_face=0.5, arranque=ar.Arranque(6, 10.0, 80),
                      estribos=ar.EstriboArranque(4, 5.0, 12, 131))


def test_modelo_do_escritorio():
    arm = ar.armar(_b4(), NEC, ar.Parametros(folgas_3d=False))
    pos = {p.marca: p for p in arm.posicoes()}
    assert [ferros.chamada(pos[m]) for m in sorted(pos)] == [
        "6  N1  ø 6.3  C/20  C=283",
        "7  N2  ø 6.3  C/20  C=223",
        "12  N3  ø 10  C/25  C=179",
        "7  N4  ø 6.3  C/20  C=225",
        "6  N5  ø 10  C=80",
        "4  N6  ø 5  C/12  C=131"]
    pele = next(p for p in arm.pecas if p.familia == "pele")
    assert (pele.grupos, pele.quantidade, pele.trechos) == (2, 3, (77, 129, 77))
    assert pos[6].aco == "60A" and pos[3].aco == "50A"
    assert arm.avisos == ()


def test_malha_maior_e_faixa_sobre_a_estaca():
    """As da distribuição 6,0 cm² em x: ∅10 (0,7854) com s = 25 dá 6 barras = 4,71 < 6,0; descendo o espaçamento,
    s = 21 → ⌊127/21⌋ + 1 = 7 barras = 5,50; s = 18 → 8 barras = 6,28 ≥ 6,0 (primeiro s, de 25 para baixo, que basta).
    Faixa do tirante em y = 0,375, 3,0 cm², ∅ estaca 30 → faixa 36 cm; a malha não é abatida (22.7.4.1.1, D-249):
    ∅10 → ⌈3,0/0,7854⌉ = 4 barras; 4·1,0 + 3·máx(2; 1,0; 1,2·1,9 = 2,28) = 10,84 ≤ 36: cabem. Mesma peça da malha (N3)
    com espaçamentos diferentes: a posição da tabela fica sem C/."""
    nec = ar.Necessidades(as_dist_x=6.0, as_dist_y=1.0, as_face=0.5, faixas=(ar.Faixa("x", 0.375, 3.0),))
    arm = ar.armar(_b4(), nec, ar.Parametros(folgas_3d=False))
    inf_x = next(p for p in arm.pecas if p.familia == "inferior x")
    assert (inf_x.bitola, inf_x.espacamento_cm, inf_x.quantidade) == (10.0, 18, 8)
    faixa = next(p for p in arm.pecas if p.familia == "faixa x")
    assert (faixa.quantidade, faixa.bitola, faixa.posicao) == (4, 10.0, 0.375) and faixa.marca == inf_x.marca
    n3 = next(p for p in arm.posicoes() if p.marca == inf_x.marca)
    assert n3.quantidade == 8 + 6 + 4 and n3.espacamento_cm is None


def test_faixa_troca_a_bitola_quando_nao_cabe():
    """Faixa de 36 cm com 12,0 cm²: ∅10 → 16 barras: 16 + 15·2,28 = 50,2 > 36; ∅12,5 (1,2272) → 10: 12,5 + 9·2,28 =
    33,0 ≤ 36: cabe. Com 40 cm² nem ∅25 cabe numa camada (9 barras: 22,5 + 8·2,5 = 42,5 > 36). Desde o Q.9f5
    (pranchas 006/007) a faixa vai então para duas camadas: ∅16 → 20 barras, 10 por camada: 16 + 9·2,28 = 36,5 > 36;
    ∅20 (3,1416) → 13 barras, 7 por camada: 14 + 6·2,28 = 27,7 ≤ 36: cabe. Com 70 cm² nem ∅25 em duas camadas
    (15 barras, 8 por camada: 20 + 7·2,5 = 37,5 > 36): recusa. Uma peça por camada (D-253 d): 7 na de baixo e 6 na de
    cima."""
    arm = ar.armar(_b4(), ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, faixas=(ar.Faixa("y", -0.375, 12.0),)), ar.Parametros(folgas_3d=False))
    faixa = next(p for p in arm.pecas if p.familia == "faixa y")
    assert (faixa.bitola, faixa.quantidade, faixa.camadas) == (12.5, 10, 1)
    arm = ar.armar(_b4(), ar.Necessidades(faixas=(ar.Faixa("y", -0.375, 40.0),)), ar.Parametros(folgas_3d=False))
    faixas = [(p.bitola, p.quantidade, p.camadas, p.camada) for p in arm.pecas if p.familia == "faixa y"]
    assert faixas == [(20.0, 7, 2, 1), (20.0, 6, 2, 2)]
    with pytest.raises(ForaDoDominio, match="não comporta"):
        ar.armar(_b4(), ar.Necessidades(faixas=(ar.Faixa("y", -0.375, 70.0),)), ar.Parametros(folgas_3d=False))


def test_recusas():
    with pytest.raises(ForaDoDominio, match="retangular"):
        ar.armar(_b4(((-0.675, -0.675), (0.675, -0.675), (0.0, 0.675))), NEC, ar.Parametros(folgas_3d=False))
    with pytest.raises(ForaDoDominio, match="direções x e y"):
        ar.armar(_b4(), ar.Necessidades(faixas=(ar.Faixa("diagonal", 0.0, 1.0),)), ar.Parametros(folgas_3d=False))


def test_tabela_pelo_modulo_unico():
    d = ar.tabela(ar.armar(_b4(), NEC, ar.Parametros(folgas_3d=False)), (0.0, 0.0), 25.0)
    textos = " ".join(t.texto for t in d.textos)
    assert "B4" in textos and "RESUMO DE AÇO" in textos


def test_necessidades_do_calculo_completo():
    """Bloco de 4 estacas ±0,6 com Nd = 2000: os quatro tirantes do contorno viram quatro faixas (duas em x, duas em y)
    com a área do tirante da treliça (As = T/fyd, conferida no teste da treliça); a distribuição e a pele vêm do Q.6."""
    from estructo.fundacoes.blocos import calculo as cl
    from estructo.fundacoes.blocos.cargas import ELU, Combinacao
    from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    b = Bloco("B1", ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), embutimento=0.05)
    comb = [Combinacao("U1", ELU, (), Carregamento("U1", {"P1": Esforcos(N=2000.0)}, com_peso_proprio=False), False)]
    r = cl.calcular_bloco(b, comb)
    nec = ar.necessidades(r)
    tir = max(1e4 * x.as_nec for x in r.combinacoes[0].trelica.barras if x.barra.tipo == "tirante")
    assert sorted((f.direcao, f.posicao) for f in nec.faixas) == [("x", -0.6), ("x", 0.6), ("y", -0.6), ("y", 0.6)]
    assert all(f.as_cm2 == pytest.approx(tir) for f in nec.faixas)
    cp = r.combinacoes[0].complementares
    assert nec.as_dist_x == pytest.approx(1e4 * cp.as_dist_x) and nec.as_face == pytest.approx(1e4 * cp.pele.as_face)
    arm = ar.armar(b, nec, ar.Parametros(folgas_3d=False))
    assert {p.familia for p in arm.pecas} >= {"pele", "superior x", "inferior x", "inferior y", "superior y"}


def test_necessidades_recusa_envoltoria_incompleta():
    """Sem reações, combinação com erro ou arranque tracionado sem a barra do pilar: recusa com o motivo (nada some em
    silêncio). O tirante superior (Q.9c1, D-668) e a suspensão (Q.9c3, D-696) deixaram de ser recusa aqui
    (`test_blocos_tirante_superior`, `test_blocos_suspensao`)."""
    from types import SimpleNamespace as NS
    with pytest.raises(ForaDoDominio, match="sem reações"):
        ar.necessidades(NS(erro_reacoes="mecanismo", combinacoes=()))
    with pytest.raises(ForaDoDominio, match="U2"):
        ar.necessidades(NS(erro_reacoes=None, combinacoes=(NS(combinacao="U2", erro="bielas e tirantes: sem solução",
                                                                trelica=None, complementares=None),)))
    pele = NS(as_face=0.0)
    comp = NS(as_dist_x=0.0, as_dist_y=0.0, pele=pele, suspensao_exigida=True)
    no = NS(xyz=(0.0, 0.0, 0.7))
    sup = NS(barra=NS(tipo="arranque", i=0, j=1), forca=50.0, as_nec=1e-4)
    tre = NS(modelo=NS(nos=(no, no)), barras=(sup,))
    with pytest.raises(ForaDoDominio, match="arranque"):
        ar.necessidades(NS(erro_reacoes=None, combinacoes=(NS(combinacao="U1", erro=None, trelica=tre,
                                                                complementares=comp),)))
    res = ar.necessidades(NS(erro_reacoes=None, combinacoes=(NS(combinacao="U1", erro=None,
                                                                 trelica=NS(modelo=NS(nos=()), barras=()),
                                                                 complementares=comp),)))
    assert any("suspensão" in a for a in res.avisos)


def test_folgas_3d_da_d384():
    """D-384 (opção `folgas_3d`, desligada por padrão). Oráculo à mão no B4 do modelo (135 × 135, h = 60, c = 4,
    emb = 5), NBR 6118:2023 Tabela 9.1 (CA-50, ø < 20: pino D = 5ø); retos e perna da superior ao cm para baixo;
    contagem n = ⌈largura/s⌉ + 1:
    - pele ø6,3: reto 135 − 2·4 = 127; pernas (127 + 40·0,63)/2 = 76,1 → 76; C = 279;
    - malhas entram ø_pele: c_ef = 4,63; reto das malhas 135 − 2·4,63 = 125,74 → 125;
    - inferior de fora (paralela a x) ø10: ⌈125,74/25⌉ + 1 = 7; de dentro (paralela a y): largura 135 − 2·(4,63 + 1,0
      + 5,0/2) = 118,74 → ⌈4,75⌉ + 1 = 6; perna 26; C = 26 + 125 + 26 = 177, mesma marca, 13 barras;
    - superior de fora (paralela a y) ø6,3, depois da dobra da inferior x (3b): 135 − 2·(4,63 + 1,0 + 2,5) = 118,74 →
      ⌈5,94⌉ + 1 = 7; de dentro (paralela a x): o mais estreito entre 3b com a folga ah do canto (Q.9a2),
      135 − 2·(4,63 + 1,0 + 2,5 + 2,28) = 114,18, e a regra 2, 135 − 2·(4,63 + 0,63 + 3,15/2) = 121,33 → 114,18 →
      ⌈5,71⌉ + 1 = 7;
    - superior recua ø_inf + D_inf/2 + ø_sup = 1,0 + 2,5 + 0,63 = 4,13 de cada lado: reto 125,74 − 8,26 = 117,48 → 117;
      perna de cima 60 − 4 − 5 − 1,0 − 1,0 = 49 → C = 215; a de baixo 49 − ⌈0,63⌉ = 48 → C = 213."""
    arm = ar.armar(_b4(), NEC, ar.Parametros(folgas_3d=True))
    pos = {p.marca: p for p in arm.posicoes()}
    assert [ferros.chamada(pos[m]) for m in sorted(pos)] == [
        "6  N1  ø 6.3  C/20  C=279",
        "7  N2  ø 6.3  C/20  C=213",
        "13  N3  ø 10  C/25  C=177",
        "7  N4  ø 6.3  C/20  C=215",
        "6  N5  ø 10  C=80",
        "4  N6  ø 5  C/12  C=131"]
    fam = {p.familia: p for p in arm.pecas}
    assert fam["pele"].trechos == (76, 127, 76)
    assert (fam["inferior x"].quantidade, fam["inferior y"].quantidade) == (7, 6)
    assert fam["inferior x"].trechos == (26, 125, 26)
    assert fam["superior x"].trechos == (48, 117, 48) and fam["superior y"].trechos == (49, 117, 49)
    assert any("D-384" in a for a in arm.avisos) and arm.folgas_3d
    assert ar.Parametros().folgas_3d is True and ar.armar(_b4(), NEC, ar.Parametros(folgas_3d=False)).avisos == ()


def test_folgas_3d_faixa_com_reto_para_baixo():
    """D-384: com a opção ligada, a faixa sobre as estacas leva o reto da malha da direção dela, ao cm para baixo:
    135 − 2·(4 + 0,63) = 125,74 → 125 (no padrão do escritório, 127)."""
    nec = ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, as_face=0.5, faixas=(ar.Faixa("x", 0.375, 2.0),))
    fx = next(p for p in ar.armar(_b4(), nec, ar.Parametros(folgas_3d=True)).pecas if p.familia == "faixa x")
    assert fx.trechos[1] == 125
    assert next(p for p in ar.armar(_b4(), nec, ar.Parametros(folgas_3d=False)).pecas if p.familia == "faixa x").trechos[1] == 127


def test_folgas_3d_faixa_mais_grossa_que_a_malha():
    """D-384 (4): com a faixa x em ∅12,5 e a malha x em ∅10. Faixa de 36 cm com 8,0 cm², nos vãos da malha (item 5):
    malha x com 7 barras em 125,74 → s_real = 124,74/6 = 20,79, m = ⌊36/20,79⌋ + 1 = 2 barras da malha; ∅10 → 11 barras: 13·1,0 + 12·2,28 = 40,4 > 36; ∅12,5 → ⌈8,0/1,2272⌉ = 7 barras:
    9·1,25 + 8·2,28 = 29,5 ≤ 36: cabe (a 1ª versão deste teste usava 12,0 cm², que com a regra 5 vai a ∅16).
    As folgas usam a maior bitola da direção x: ø = 1,25 e D = 5·1,25 = 6,25 (Tabela 9.1).
    À mão, B4 (c_ef = 4,63):
    - inferior y (de dentro): 135 − 2·(4,63 + 1,25 + 3,125) = 116,99 → ⌈4,68⌉ + 1 = 6;
    - superior y (de fora, depois da dobra da inferior x): 116,99 → ⌈5,85⌉ + 1 = 7;
    - perna da superior de cima ⌊60 − 4 − 5 − 1,25 − 1,0⌋ = ⌊48,75⌋ = 48; a de baixo 47;
    - reto da superior x: 125,74 − 2·(1,25 + 3,125 + 0,63) = 115,73 → 115 (C = 209); superior y: 125,74 − 2·(1,0 + 2,5
      + 0,63) = 117,48 → 117 (C = 213)."""
    nec = ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, as_face=0.5, faixas=(ar.Faixa("x", 0.375, 8.0),))
    fam = {p.familia: p for p in ar.armar(_b4(), nec, ar.Parametros(folgas_3d=True)).pecas}
    assert (fam["faixa x"].bitola, fam["faixa x"].quantidade, fam["faixa x"].trechos) == (12.5, 7, (26, 125, 26))
    assert (fam["inferior x"].quantidade, fam["inferior y"].quantidade) == (7, 6)
    assert fam["superior y"].quantidade == 7
    assert fam["superior x"].trechos == (47, 115, 47) and fam["superior y"].trechos == (48, 117, 48)


def test_folgas_3d_folga_ah_no_canto_da_superior_x():
    """D-384 (1b): bloco 135 × 120 (ly = 120). A superior x se distribui em y a partir de c_ef + ø_inf_y + D_inf_y/2 +
    ah = 4,63 + 1,0 + 2,5 + 2,28 = 10,41 (ah = máx(2; 1,0; 1,2·1,9) = 2,28): largura 120 − 20,82 = 99,18 →
    ⌈4,96⌉ + 1 = 6 barras (sem a folga ah seriam 103,74 → 7; a regra 2 dá 120 − 2·6,835 = 106,33, mais larga)."""
    b = _b4(((-0.675, -0.60), (0.675, -0.60), (0.675, 0.60), (-0.675, 0.60)))
    fam = {p.familia: p for p in ar.armar(b, NEC, ar.Parametros(folgas_3d=True)).pecas}
    assert fam["superior x"].quantidade == 6


def test_folgas_3d_faixa_nos_vaos_da_malha():
    """D-384 (5): faixa x de 12,0 cm² na largura 1,2·30 = 36 cm, malha x ∅10 com 7 barras (s_real = 20,79) → m = ⌊36/20,79⌋ + 1 = 2
    barras da malha na faixa. ∅12,5 → 10 barras: 12·1,25 + 11·2,28 = 40,1 > 36; ∅16 (2,0106) → 6 barras: 8·1,6 + 7·2,28 = 28,8 ≤ 36.
    Sem a opção, a faixa sozinha cabe em ∅12,5 (10·1,25 + 9·2,28 = 33,0). Com ø_dir_x = 16 e D = 8 (Tabela 9.1):
    inferior y 135 − 2·(4,63 + 1,6 + 4,0) = 114,54 → 6; perna de cima ⌊60 − 4 − 5 − 1,6 − 1,0⌋ = 48, a de baixo 47;
    reto da superior x 125,74 − 2·(1,6 + 4,0 + 0,63) = 113,28 → 113."""
    nec = ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, as_face=0.5, faixas=(ar.Faixa("x", 0.375, 12.0),))
    fam = {p.familia: p for p in ar.armar(_b4(), nec, ar.Parametros(folgas_3d=True)).pecas}
    assert (fam["faixa x"].bitola, fam["faixa x"].quantidade) == (16.0, 6)
    assert fam["inferior y"].quantidade == 6
    assert fam["superior x"].trechos == (47, 113, 47) and fam["superior y"].trechos == (48, 117, 48)
    padrao = {p.familia: p for p in ar.armar(_b4(), nec, ar.Parametros(folgas_3d=False)).pecas}
    assert (padrao["faixa x"].bitola, padrao["faixa x"].quantidade) == (12.5, 10)


def test_folgas_3d_superior_x_depois_da_dobra_da_superior_y():
    """D-384 (2b): bloco 135 × 121,5. Superior y (ø6,3, D = 3,15) recuada pela regra 3: reto ⌊121,5 − 2·4,63 −
    2·(1,0 + 2,5 + 0,63)⌋ = ⌊103,98⌋ = 103, pernas a (121,5 − 103)/2 = 9,25 da face. A superior x parte depois da dobra
    dela: 9,25 + 0,63 + 1,575 = 11,455 → largura 121,5 − 22,91 = 98,59 → ⌈4,93⌉ + 1 = 6 barras. Pela 3b com ah
    (4,63 + 1,0 + 2,5 + 2,28 = 10,41) seriam 100,68 → 7."""
    b = _b4(((-0.675, -0.6075), (0.675, -0.6075), (0.675, 0.6075), (-0.675, 0.6075)))
    fam = {p.familia: p for p in ar.armar(b, NEC, ar.Parametros(folgas_3d=True)).pecas}
    assert fam["superior y"].trechos[1] == 103
    assert fam["superior x"].quantidade == 6


def test_faixa_em_duas_camadas_quando_nao_cabe_numa():
    """Q.9f5 (pranchas 006/007: faixas em duas camadas com a nota de espaçamento mínimo). Cálculo à mão, B4, faixa x
    de 50 cm² na largura 1,2·30 = 36 cm, ah = máx(2; φ; 1,2·1,9 = 2,28) cm (NBR 6118:2023, 18.3.2.2):
    - uma camada não cabe com nenhuma bitola: ø25 (4,909 cm²) pede 11 barras, 11·2,5 + 10·2,5 = 52,5 > 36;
    - duas camadas, menor bitola: ø16 pede 25 barras, 13 por camada: 13·1,6 + 12·2,28 = 48,2 > 36; ø20 (3,1416 cm²)
      pede 16 barras, 8 por camada: 8·2,0 + 7·2,28 = 31,96 ≤ 36. Resultado: 16 ø20 em 2 camadas.
    Faixa que cabe numa camada continua numa (3 cm²: 4 ø10, camadas = 1)."""
    arm = ar.armar(_b4(), ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, faixas=(ar.Faixa("x", 0.375, 50.0),)), ar.Parametros(folgas_3d=False))
    f1, f2 = [p for p in arm.pecas if p.familia == "faixa x"]
    assert (f1.bitola, f1.quantidade, f1.camadas, f1.camada) == (20.0, 8, 2, 1)
    assert (f2.bitola, f2.quantidade, f2.camadas, f2.camada) == (20.0, 8, 2, 2)
    # uma marca por camada (pranchas 006/007, D-253 d). A de cima é um U por dentro do de baixo: φ + ah = 2 + 2,28 =
    # 4,28 cm de cada lado entre eixos, o reto 2·4,28 = 8,56 → 9 cm mais curto (cm inteiro para cima); a perna φ + av =
    # 2 + 2 = 4 cm mais curta (av = máx(2; φ; 0,5·1,9)), as pontas na mesma altura
    assert f1.marca != f2.marca
    assert f2.trechos == (f1.trechos[0] - 4, f1.trechos[1] - 9, f1.trechos[2] - 4)
    arm = ar.armar(_b4(), ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, faixas=(ar.Faixa("x", 0.375, 3.0),)), ar.Parametros(folgas_3d=False))
    (f,) = [p for p in arm.pecas if p.familia == "faixa x"]
    assert (f.bitola, f.quantidade, f.camadas) == (10.0, 4, 1)
