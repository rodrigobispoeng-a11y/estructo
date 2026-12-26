"""D-542: escada PLISSADA pela rotina de escadas do Eng. Rodrigo (plissada.lsp 1.9; pedido de 23/11/2026 20h34 UTC).

Oráculo 1, à mão, no caso padrão do painel da rotina (p 30, e 17,5, h 12, n 9, b 115, c 2,5; laje de piso no pé,
patamar de 100 com viga 19 × 50 no topo; Ø8 C/15 em tudo, la 50, lg 15):
- d = h − 2c = 7; estribo de espelho: altura e + h − 2c = 24,5 → 2·(7 + 24,5) + 2·máx(5; 0,5·8) = 73; de piso:
  largura p + h − 2c = 37 → 2·(7 + 37) + 10 = 98;
- quantidades máx(2, ⌈(115 − 5)/15⌉) = ⌈7,33⌉ = 8; 8 espelhos com estribo (o 1º sai: laje de piso no pé) → «8x8»;
  8 pisos → «8x8»; dobras: 9 bocéis + 9 pés = 18 → 54 transversais de 115 − 5 = 110;
- patamar de cima: xs(9) = X1 + 8·30 + 9,5; transversais a cada 15 de xs + 15 até < X9 + 100 − 2,5 − 1 → x = 264,5 …
  339,5 (6 posições: 264,5; 279,5; 294,5; 309,5; 324,5; 339,5 com X1 = 15 + 50 = 65 e X9 = 305: limite 401,5 −
  ... ) — conferido pela rotina: 10 barras (5 posições × 2 camadas) N8 C/15 C=110.
Oráculo 2: a própria rotina, rodada no simulador do Eng. Rodrigo (ferramentas-teste/sim, plrun.py, 23/11/2026) em
6 casos; as chamadas abaixo são as que ela desenhou.
"""
import re

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import escada_plissada as ep
from estructo.aplicacoes.escada_apoios import ApoioNoCorte
from estructo.modelo.elementos import Escada

PAD = dict(p=30, e=17.5, h=12, n=9, b=115, ai=3, l1=100, bwi=20, hvi=40, l2=100, bws=19, hvs=50, c=2.5, fe=8, se=15,
           fa=8, sa=15, ft=8, fp=8, sp=15, la=50, lg=15, **{"as": 0})

ROTINA = [
    ({}, ["10 N8 ø 8 C/15 C=110", "54 N7 ø 8 C=110", "8 N1 ø 8 C/15 C=126", "8 N2 ø 8 C/15 C=126",
          "8 N5 ø 8 C/15 C=161", "8 N6 ø 8 C/15 C=175", "8x8 N3 ø 8 C/15 C=73", "8x8 N4 ø 8 C/15 C=98"]),
    ({"ai": 2, "as": 2}, ["51 N7 ø 8 C=110", "8 N1 ø 8 C/15 C=97", "8 N2 ø 8 C/15 C=111", "8 N5 ø 8 C/15 C=73",
                          "8 N6 ø 8 C/15 C=87", "8x8 N3 ø 8 C/15 C=73", "8x8 N4 ø 8 C/15 C=98"]),
    ({"ai": 0}, ["22 N8 ø 8 C/15 C=110", "54 N7 ø 8 C=110", "8 N1 ø 8 C/15 C=188", "8 N2 ø 8 C/15 C=174",
                 "8 N5 ø 8 C/15 C=161", "8 N6 ø 8 C/15 C=175", "8x8 N4 ø 8 C/15 C=98", "9x8 N3 ø 8 C/15 C=73"]),
    ({"as": 3}, ["54 N7 ø 8 C=110", "7x8 N3 ø 8 C/15 C=73", "8 N1 ø 8 C/15 C=126", "8 N2 ø 8 C/15 C=126",
                 "8 N5 ø 8 C/15 C=126", "8 N6 ø 8 C/15 C=126", "8x8 N4 ø 8 C/15 C=98"]),
    ({"h": 15, "b": 120, "n": 12, "fe": 10, "se": 12.5, "fa": 10, "sa": 12.5},
     ["10 N1 ø 10 C/12.5 C=138", "10 N2 ø 10 C/12.5 C=138", "10 N5 ø 10 C/12.5 C=167", "10 N6 ø 10 C/12.5 C=187",
      "10 N8 ø 8 C/15 C=115", "11x10 N3 ø 10 C/12.5 C=85", "11x10 N4 ø 10 C/12.5 C=110", "72 N7 ø 8 C=115"]),
    ({"ai": 2, "ft": 6.3, "bwi": 25, "hvi": 50},
     ["10 N8 ø 8 C/15 C=110", "51 N7 ø 6.3 C=110", "8 N1 ø 8 C/15 C=107", "8 N2 ø 8 C/15 C=121",
      "8 N5 ø 8 C/15 C=161", "8 N6 ø 8 C/15 C=175", "8x8 N3 ø 8 C/15 C=73", "8x8 N4 ø 8 C/15 C=98"]),
]


def _caso(cs):
    """Os parâmetros do painel da plissada (cm) no modelo do Estructo: n espelhos, n − 1 pisos; tipos de apoio da
    rotina (0 patamar com viga, 2 viga sob o 1º degrau / no topo, 3 laje de piso) como apoios do corte A-A."""
    q = dict(PAD)
    q.update({k: float(v) for k, v in cs.items()})
    n, e, p, h = int(q["n"]), q["e"] / 100, q["p"] / 100, q["h"] / 100
    L, ne = (n - 1) * p, n * e
    esc = Escada(pontos=[(0, 0), (L, 0)], largura=q["b"] / 100, espessura=h, espelho=e, piso=p,
                 desnivel_inicio=ne, desnivel_fim=0, tipo="Plissada")
    ap = []
    ai, as_ = int(q["ai"]), int(q["as"])
    L1, L2, la = q["l1"] / 100, q["l2"] / 100, q["la"] / 100
    if ai == 2:
        ap.append(ApoioNoCorte("Viga", "V1", "Início", h - q["bwi"] / 100, h, 0.0, q["hvi"] / 100))
    if ai == 0:
        ap += [ApoioNoCorte("Viga", "V1", "Início", -L1 - q["bwi"] / 100, -L1, 0.0, q["hvi"] / 100),
               ApoioNoCorte("Laje", "L1", "Início", -L1, 0.0, 0.0, h)]
    if ai == 3:
        ap.append(ApoioNoCorte("Laje", "L1", "Início", -(la + 0.15), 0.0, 0.0, h))
    if as_ == 2:
        ap.append(ApoioNoCorte("Viga", "V2", "Fim", L + h, L + h + q["bws"] / 100, ne, q["hvs"] / 100))
    if as_ == 0:
        ap += [ApoioNoCorte("Viga", "V2", "Fim", L + L2, L + L2 + q["bws"] / 100, ne, q["hvs"] / 100),
               ApoioNoCorte("Laje", "L2", "Fim", L, L + L2, ne, h)]
    if as_ == 3:
        ap.append(ApoioNoCorte("Laje", "L2", "Fim", L, L + la + 0.15, ne, h))
    par = el.ParametrosEscada(bitola_principal=q["fe"], espacamento_principal=q["se"] / 100,
                              bitola_negativa=q["fa"], espacamento_negativa=q["sa"] / 100,
                              bitola_transversal=q["ft"], bitola_patamar=q["fp"], espacamento_patamar=q["sp"] / 100,
                              ancoragem_laje=la, perna_viga=q["lg"] / 100)
    return esc, tuple(ap), par, q["c"] / 100


def _rotulo(p):
    q = f"{p.grupos}x{p.quantidade // p.grupos}" if p.grupos > 1 else f"{p.quantidade}"
    s = f" C/{p.espacamento * 100:g}" if p.espacamento else ""
    return f"{q} N{p.marca} ø {p.bitola:g}{s} C={p.comprimento_cm}"


def test_caso_padrao_a_mao():
    esc, ap, par, c = _caso({})
    arm = ep.armar(esc, c, par, ap)
    assert arm.geo["ti"] == 3 and arm.geo["ts"] == 0
    er, et = arm.peca("estribo espelho"), arm.peca("estribo piso")
    assert (er.marca, er.grupos, er.quantidade, er.comprimento_cm) == (3, 8, 64, 73)
    assert (et.marca, et.grupos, et.quantidade, et.comprimento_cm) == (4, 8, 64, 98)
    tr = arm.peca("transversal")
    assert (tr.marca, tr.quantidade, tr.comprimento_cm, tr.espacamento) == (7, 54, 110, 0.0)
    # o estribo do 2º espelho: x de X1 + 30 + c a X1 + 30 + h − c; y de 17,5 − 12 + 2,5 a 35 − 2,5 (s a partir de X1)
    assert [v for q in arm.geo["er"][0] for v in q] == pytest.approx([0.325, 0.08, 0.395, 0.08, 0.395, 0.325, 0.325, 0.325])


@pytest.mark.parametrize("cs,chamadas", ROTINA)
def test_chamadas_iguais_as_da_rotina(cs, chamadas):
    esc, ap, par, c = _caso(cs)
    assert sorted(_rotulo(p) for p in ep.armar(esc, c, par, ap).pecas) == sorted(chamadas)


@pytest.mark.parametrize("cs,chamadas", ROTINA[:2])
def test_documento_da_plissada(cs, chamadas):
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho import relacao_ferros as rf
    esc, ap, par, c = _caso(cs)
    doc = ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0))
    textos = []
    for o in doc.objetos:
        if o.ferro is not None:
            rep = fdz.representacao(o.ferro, doc.escala, fdz.FORMATO_ESCRITORIO)
            # o estribo (como o de viga, 23/11) quebra a chamada em duas linhas, «C=» na segunda
            linhas = []
            for t in rep.textos:
                if t.texto.startswith("C=") and linhas:
                    linhas[-1] += " " + t.texto
                else:
                    linhas.append(t.texto)
            textos += [x for x in linhas if " C=" in x]
    assert sorted(textos) == sorted(chamadas)
    ps = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "E1")}
    assert sum(q for q, _c in ps.values()) == sum(int(re.match(r"(\d+)(?:x(\d+))?", ch).group(1)) *
                                                  int(re.match(r"(\d+)(?:x(\d+))?", ch).group(2) or 1)
                                                  for ch in chamadas)


def test_plissada_sem_apoio_fica_fora_do_arranjo():
    esc, _ap, par, c = _caso({})
    with pytest.raises(el.ForaDoArranjo):
        ep.armar(esc, c, par, ())
