"""GR.2: seções das vigas no desenho da grelha numeradas na ordem do TQS (a cor da viga segue a seção).

Oráculo: o FOR0004.GRE do modelo-padrão (Cobertura, TQS V26; grelha só de vigas gerada pelo GREFOR), lido à mão (o
arquivo do TQS não entra no repositório; os valores medidos estão escritos aqui). Bloco SECOES (b da alma .14 e h .35
em todas): 3 = T, mesa .43, divisor da torção 100; 4 = T, mesa .72, 100; 5 = T, mesa .43, 6,67; 6 = retangular, 6,67.
Bloco BARRAS, na ordem do arquivo (barra: nós → seção):
- V1 (horizontal de cima, y = 8,525, da esquerda para a direita): 1–2 → 3;
- V2 (y = 5,375): 3, 6 → 4 (4 e 5 rígidas, material 2); V3 (y = 3,225): 7, 10 → 4; V4 (y = 0,075): 11–12 → 3;
- V5 (reta e curva, 24 → 34): 13–21 → 5, 22 (ponta) → 6; V6 (24 → 21): 23 → 3, 24–32 → 5, 33 → 6;
- V7 (vertical, x = −3,025): 34 → 4; V8 (x = −0,075): 35–37 → 3.
(A V8 aqui leva a aba de um lado só, .29, com a mesma mesa inteira .43 da V1: o .GRE só grava bf, e a seção é a 3;
no FOR0004.GRE do edifício-exemplo, Tipo, a V4 com aba à direita e a V7 com aba à esquerda, ambas bf .5138, têm a 9.)
Ou seja: as vigas na ordem dos números, cada uma do início ao fim, e um número novo a cada (forma, medidas, divisores)
ainda não visto — 3, 4, 5, 6 —, mesmo com as barras do snapshot noutra ordem.
"""
import math
from types import SimpleNamespace

from estructo.analitico import contrato as ct
from estructo.analitico import desenho_grelha as dg


def _t(ident, esq, dir_):
    """T do Estructo (abas de cada lado, `grelha.secao_da_viga`) com a alma 14/35 e mesa de 4 cm."""
    return ct.SecaoAnalitica(ident, "T", 0.03, 1e-3, 1e-4, 0, 0, 1e-4, False,
                             (("bw", 0.14), ("h", 0.35), ("b_esq", esq), ("hf_esq", 0.04 if esq else 0.0),
                              ("b_dir", dir_), ("hf_dir", 0.04 if dir_ else 0.0)))


T43, T72, T43E = _t("T43", 0.145, 0.145), _t("T72", 0.29, 0.29), _t("T43E", 0.29, 0.0)   # mesas .43, .72, .43
RET = ct.SecaoAnalitica("R", "Retangular", 0.03, 1e-3, 1e-4, 0, 0, 1e-4, False, (("b", 0.14), ("h", 0.35)))
T100, T667 = (1.0, 1.0, 1.0, 0.01), (1.0, 1.0, 1.0, 1 / 6.67)


def _barra(i, viga, s0, secao, mod):
    origem = (ct.OrigemAnalitica(viga, 0, "barra", (s0, s0 + 1.0), 1, 1, "trecho_viga"),)
    return ct.BarraAnalitica(i, "grelha_viga", f"{i}a", f"{i}b", (0, 0, 1), secao, "C30", "eb", (False,) * 6,
                             (False,) * 6, None, None, None, None, (("grelha", mod),), "", origem)


# (barra do .GRE, viga, abscissa, seção, modificador) → seção do .GRE esperada
TQS = [(1, "V1", 0, "T43", T100, 3), (2, "V1", 1, "T43", T100, 3), (3, "V2", 0, "T72", T100, 4),
       (6, "V2", 3, "T72", T100, 4), (7, "V3", 0, "T72", T100, 4), (10, "V3", 3, "T72", T100, 4),
       (11, "V4", 0, "T43", T100, 3), (12, "V4", 1, "T43", T100, 3),
       *[(k, "V5", k - 13, "T43", T667, 5) for k in range(13, 22)], (22, "V5", 9, "R", T667, 6),
       (23, "V6", 0, "T43", T100, 3), *[(k, "V6", k - 23, "T43", T667, 5) for k in range(24, 33)],
       (33, "V6", 10, "R", T667, 6), (34, "V7", 0, "T72", T100, 4),
       (35, "V8", 0, "T43E", T100, 3), (36, "V8", 1, "T43E", T100, 3), (37, "V8", 2, "T43E", T100, 3)]


def _snap(ordem):
    barras = [_barra(f"b{k}", f"id-{v}", s0, sec, mod) for k, v, s0, sec, mod, _n in ordem]
    return SimpleNamespace(barras=barras, secoes=[T43, T72, T43E, RET])


NOMES = {f"id-V{k}": f"V{k}" for k in range(1, 9)}


def test_secoes_na_ordem_do_tqs_mesmo_com_o_snapshot_embaralhado():
    embaralhada = TQS[::-1][::2] + TQS[::-1][1::2]          # as barras do Estructo vêm noutra ordem
    num = dg._numerar_secoes_de_viga(_snap(embaralhada), NOMES)
    assert {f"b{k}": n for k, *_r, n in TQS} == num


def test_divisor_da_torcao_faz_secao_nova_como_no_gre():
    """V5 tem a mesma mesa da V1 (.43) e só muda o divisor da torção: seção 5, não 3 (nível 4, não 5)."""
    num = dg._numerar_secoes_de_viga(_snap(TQS), NOMES)
    assert (num["b1"], num["b13"]) == (3, 5)
    assert (dg.nivel_da_secao(num["b1"]), dg.nivel_da_secao(num["b13"])) == (5, 4)


def test_ordem_natural_dos_nomes():
    """V10 depois de V9 e V2-2 logo depois de V2 (ordem dos números do modelador); sem nomes, a do snapshot."""
    linhas = [(1, "V10", 0, "T72", T100, 0), (2, "V9", 0, "T43", T100, 0), (3, "V2-2", 0, "R", T100, 0),
              (4, "V2", 0, "T72", T667, 0)]
    nomes = {f"id-{v}": v for _k, v, *_r in linhas}
    num = dg._numerar_secoes_de_viga(_snap(linhas), nomes)
    assert (num["b4"], num["b3"], num["b2"], num["b1"]) == (3, 4, 5, 6)
    assert [dg._numerar_secoes_de_viga(_snap(linhas))[f"b{k}"] for k in (1, 2, 3, 4)] == [3, 4, 5, 6]


# --- textos e marcas nas pontas (GRE0004.DWG do edifício-exemplo, Tipo, V26, lido em 15/12/2026) ----------------------
def _barra_xy(i, a, b, tipo, secao, mod=(1.0, 1.0, 1.0, 1.0), fix_i=(), fix_j=(), larg=None):
    return ct.BarraAnalitica(i, tipo, a, b, (0, 0, 1), secao, "C30", "eb", (False,) * 6, (False,) * 6, None, None,
                             None, None, (("grelha", mod),), "", (), largura_tributaria=larg,
                             fixidez_i=fix_i, fixidez_j=fix_j)


def test_eng_e_art_como_o_gre0004():
    """Barra 1 do FOR0004.GRE, (0; 0)→(4,4; 0), seção 3, ENG .90 nas duas pontas: «ENG.90» (h .0075) em (.0075;
    .001875) e (4.3475; .001875), a 0°; ART no nível 5 (o da seção 3) em (.03; 0) e (4.37; 0). Barra 36, de (9,5; 12)
    para (9,5; 10,53): «ENG.90» a 270° em (9.501875; 10.5825)."""
    nos = [SimpleNamespace(id=k, x=x, y=y) for k, (x, y) in
           {"A": (0.0, 0.0), "B": (4.4, 0.0), "C": (9.5, 12.0), "D": (9.5, 10.53)}.items()]
    viga = ct.SecaoAnalitica("V", "Retangular", 0.075, 1e-3, 1e-4, 0, 0, 1e-4, False, (("b", 0.15), ("h", 0.5)))
    barras = [_barra_xy("b1", "A", "B", "grelha_viga", "V", fix_i=(0.9,), fix_j=(0.9,)),
              _barra_xy("b36", "C", "D", "grelha_viga", "V", fix_j=(0.9,))]
    snap = SimpleNamespace(nos=nos, secoes=[viga], barras=barras, casos=[], cargas=[], vinculos=[])
    d = dg.montar(snap)
    eng = sorted((t.texto, round(t.p[0], 6), round(t.p[1], 6), round(math.degrees(t.angulo)) % 360, t.altura)
                 for t in d.textos if t.nivel == dg.N_RIGIDA)
    assert eng == [("ENG.90", 0.0075, 0.001875, 0, 0.0075), ("ENG.90", 4.3475, 0.001875, 0, 0.0075),
                   ("ENG.90", 9.501875, 10.5825, 270, 0.0075)]
    arts = {(round(c.centro[0], 4), round(c.centro[1], 4), c.nivel) for c in d.circulos}
    assert {(0.03, 0.0, 5), (4.37, 0.0, 5)} <= arts


def test_trecho_i40_e_s1m2_como_o_gre0004():
    """Laje até a viga: o trecho de 1 cm com I40 vai no nível 86 e o texto dele, de h 0,00025641, no 81 em (2,56e-5;
    .35003); a linha de laje no 81 com o texto em (.0125; .3525). A rígida da laje vai da ponta da laje (.1; 4,9) ao
    apoio (.01; 4,9), «S1M2» a 180° em (.099167; 4.899167)."""
    nos = [SimpleNamespace(id=k, x=x, y=y) for k, (x, y) in
           {"A": (0.0, 0.35), "B": (0.01, 0.35), "C": (4.49, 0.35), "E": (0.01, 4.9), "F": (0.1, 4.9),
            "G": (4.34, 4.9)}.items()]
    laje = ct.SecaoAnalitica("L", "Retangular", 0.04, 1e-4, 1e-4, 0, 0, 1e-4, False, (("b", 0.35), ("h", 0.12)))
    barras = [_barra_xy("i40", "A", "B", "grelha_laje", "L", (1.0, 1 / 40, 1.0, 1 / 6), larg=0.35),
              _barra_xy("l1", "B", "C", "grelha_laje", "L", (1.0, 1.0, 1.0, 1 / 6), larg=0.35),
              _barra_xy("l2", "F", "G", "grelha_laje", "L", (1.0, 1.0, 1.0, 1 / 6), larg=0.35),
              ct.BarraAnalitica("r", "elo_rigido", "E", "F", (0, 0, 1), "", "", "eb", (False,) * 6, (False,) * 6,
                                None, None, None, None, (), "", ())]
    origem = (ct.OrigemAnalitica("P1", 0, "apoio", None, 1, 1, "apoio_laje_grelha"),)
    vinc = [ct.Vinculo("V1", "E", (False,) * 6, (), "", True, origem, None)]
    snap = SimpleNamespace(nos=nos, secoes=[laje], barras=barras, casos=[], cargas=[], vinculos=vinc)
    d = dg.montar(snap)
    assert [(ln.a, ln.b) for ln in d.linhas if ln.nivel == dg.N_LAJE_CURTA] == [((0.0, 0.35), (0.01, 0.35))]
    assert ((0.01, 0.35), (4.49, 0.35)) in [(ln.a, ln.b) for ln in d.linhas if ln.nivel == dg.N_LAJE]
    textos = {(t.texto, round(t.p[0], 6), round(t.p[1], 6), round(t.altura, 8)) for t in d.textos
              if t.nivel in (dg.N_LAJE, dg.N_RIGIDA_LAJE)}
    assert (".35/.12I40T6", 2.6e-05, 0.350026, 0.00025641) in textos
    assert (".35/.12T6", 0.0125, 0.3525, 0.025) in textos
    assert ("S1M2", 0.099167, 4.899167, 0.00833333) in textos
    rig = [ln for ln in d.linhas if ln.nivel == dg.N_RIGIDA_LAJE]
    assert [(ln.a, ln.b) for ln in rig] == [((0.1, 4.9), (0.01, 4.9))]
    assert dg.cor_do_nivel(dg.N_LAJE_CURTA) == 224


def test_carga_parcial_da_viga_no_trecho():
    """Parede de 1,564 tf/m (PP) de 7,4 a 8,95 m na viga x = 9,5 do edifício-exemplo, em barras seguidas do Estructo
    (trechos (.05; .35), (0; .35), (0; .1)): uma carga só, «Cd1.56» e «Cd1.56(2)» (caso 1 = soma, caso 2 = PP, como as
    uniformes), centradas no trecho do outro lado da linha (o de cima é o da uniforme), com o tique de h em cada ponta (sintaxe do manual do Grelha-TQS; posição: D-2341)."""
    nos = [SimpleNamespace(id=k, x=9.5, y=y) for k, y in {"A": 7.35, "B": 7.7, "C": 8.05, "D": 8.4}.items()]
    viga = ct.SecaoAnalitica("V", "Retangular", 0.075, 1e-3, 1e-4, 0, 0, 1e-4, False, (("b", 0.15), ("h", 0.5)))
    barras = [_barra_xy("b1", "A", "B", "grelha_viga", "V"), _barra_xy("b2", "B", "C", "grelha_viga", "V"),
              _barra_xy("b3", "C", "D", "grelha_viga", "V")]
    q = (0, 0, -1.564 * dg.TF)
    cargas = [SimpleNamespace(caso="PP", barra_id="b1", q=q, trecho=(0.05, 0.35)),
              SimpleNamespace(caso="PP", barra_id="b2", q=q, trecho=(0.0, 0.35)),
              SimpleNamespace(caso="PP", barra_id="b3", q=q, trecho=(0.0, 0.1))]
    snap = SimpleNamespace(nos=nos, secoes=[viga], barras=barras, casos=[SimpleNamespace(id="PP")], cargas=cargas,
                           vinculos=[])
    d = dg.montar(snap)
    textos = sorted((t.texto, round(t.p[0], 4), round(t.p[1], 4), round(math.degrees(t.angulo)))
                    for t in d.textos if t.nivel == dg.N_CARGA_VIGA)
    # trecho de 7,4 a 8,15 (meio 7,775), vertical para cima: texto de 6 letras × .05 começa em 7,625; 9 letras em 7,55;
    # à direita da linha (a esquerda de quem sobe é a da uniforme): 1,25·h e 2,5·h além dela
    assert textos == [("Cd1.56", 9.5625, 7.625, 90), ("Cd1.56(2)", 9.625, 7.55, 90)]
    tiques = sorted((ln.a, ln.b) for ln in d.linhas if ln.nivel == dg.N_CARGA_VIGA)
    assert [tuple(tuple(round(x, 4) for x in p) for p in t) for t in tiques] == \
        [((9.5, 7.4), (9.55, 7.4)), ((9.5, 8.15), (9.55, 8.15))]
