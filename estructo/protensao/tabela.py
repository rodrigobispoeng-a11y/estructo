"""W.6 (fatia 1, 23/11/2026): tabela de protensão e resumo de protensão da prancha. Sem Qt.

O conteúdo é o da tabela de protensão do TQS (PRO####T, lida pelo VigaCalc em `protensao_tqs.ler_tabela`): aço; por
cabo, cordoalhas e Ø, quantidade de cabos, comprimento unitário e total, ancoragens ativas (A), passivas (P) e
intermediárias (I), alongamento na ponta inicial e na final; e o resumo de protensão (Ø, comprimento, massa por metro,
peso, peso + 4 % e as ancoragens). O desenho segue o módulo único das tabelas da família (`tabela_aco`): largura de
110 mm, linhas de 3,5 mm, cabeçalho e títulos com 2,5 mm e valores com 2,0 mm, em Romans, centralizados na coluna.

Hipóteses (D-533; a ponta para protensão já decidida):
- comprimento de cada cordoalha = comprimento desenvolvido da camada entre as faces + `PONTA_PROTENSAO` em cada ponta
  ativa (decidido pelo Eng. Rodrigo em 23/11/2026: 0,90 m; D-533);
- alongamento teórico de cada ponta ativa = ∫ P(x) dx / (Ep · Ap), com a força após o atrito e antes da acomodação das
  cunhas (NBR 6118:2023, 9.6.3.3.2.2: P(x) = Pi · e^−(μ·Σα + k·x)), até o ponto em que a força da outra ponta passa a
  governar (protensão nas duas pontas);
- massa linear da monocordoalha engraxada Ø12,7 = 0,890 kgf/m (a do resumo de protensão do TQS); peso + 4 %, como lá.

Unidades: comprimentos em m, alongamentos em mm, pesos em kgf, como na tabela do TQS.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

PONTA_PROTENSAO = 0.90          # m por ponta ativa (Eng. Rodrigo, 23/11/2026, D-533)
MASSA_LINEAR = {12.7: 0.890}    # kgf/m, monocordoalha engraxada (hipótese D-533)
ACRESCIMO_PESO = 0.04           # «kgf+4%» do resumo do TQS
TIPO = "Monocordoalhas não aderentes"


@dataclass
class LinhaCabo:
    cabo: str                   # "C1"
    cordoalhas: int             # por cabo
    diametro: float             # mm
    quantidade: int             # cabos iguais
    unitario: float             # m, comprimento médio de uma cordoalha
    total: float                # m, todas as cordoalhas da linha
    ativas: int
    passivas: int
    intermediarias: int
    along_ini: float            # mm
    along_fim: float            # mm
    massa_linear: float = 0.890  # kgf/m (critério «protensao_massa_cordoalha»)

    def como_dict(self) -> dict:
        return asdict(self)


def _comprimento(pontos_cm) -> float:
    return sum(math.hypot(xb - xa, yb - ya) for (xa, ya), (xb, yb) in zip(pontos_cm, pontos_cm[1:])) / 100.0


def ancoragens(det, aj) -> tuple[int, int]:
    """(ativas, passivas) nas duas pontas: o tipo de cada camada (`tipos_ancoragem`) vezes as placas dela (uma
    cordoalha por placa)."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    a = p = 0
    for ponta, arr in (("ini", det.arranjo_inicio), ("fim", det.arranjo_fim)):
        tipos = pdet.tipos_ancoragem(det, aj, ponta)
        for camada, t in zip(arr.camadas, tipos):
            k = sum(1 for _z, o in arr.placas if round(o, 2) == camada)
            a += k if t == "A" else 0
            p += k if t == "P" else 0
    return a, p


def alongamentos(dimensionamento, ext_ini: float = 0.0, ext_fim: float = 0.0) -> tuple[float, float]:
    """(ini, fim) em mm por cordoalha: ∫ P dx / (Ep·Ap) da ponta ativa até onde a outra ponta passa a governar.
    `ext_ini`/`ext_fim` (m): trecho reto do eixo do apoio extremo até a face, com a força da ponta."""
    r = dimensionamento
    par = r.par
    x = np.asarray(r.perdas.x, float)
    p = np.asarray(r.perdas.p_atrito, float)                  # kN por cordoalha, após o atrito
    rigidez = par.ep * par.ap / 10.0                          # kN: Ep (MPa) · Ap (cm²) = Ep/10 (kN/cm²) · Ap
    if par.ativa == "ini":
        corte = len(x) - 1
    elif par.ativa == "fim":
        corte = 0
    else:                                                     # nas duas: o mínimo da força é o encontro
        corte = int(np.argmin(p))
    ini = fim = 0.0
    if par.ativa in ("ini", "ambas"):
        ini = (float(np.trapezoid(p[:corte + 1], x[:corte + 1])) + p[0] * ext_ini) / rigidez * 1000.0
    if par.ativa in ("fim", "ambas"):
        fim = (float(np.trapezoid(p[corte:], x[corte:])) + p[-1] * ext_fim) / rigidez * 1000.0
    return ini, fim


def linha_do_cabo(prot, det, aj, nome: str = "C1", quantidade: int = 1, ponta: float = PONTA_PROTENSAO,
                  massa_linear: float = MASSA_LINEAR[12.7], cabos: int = 1) -> LinhaCabo:
    """A linha da tabela do cabo médio dimensionado e detalhado (`det`, com os ajustes `aj` do editor)."""
    r = prot.dimensionamento
    a, p = ancoragens(det, aj)
    n = sum(c.cordoalhas for c in det.camadas) or int(r.n)
    total = sum(c.cordoalhas * _comprimento(c.pontos) for c in det.camadas) + ponta * a
    ext = max(det.comprimento / 100.0 - float(r.x[-1] - r.x[0]), 0.0) / 2.0
    ini, fim = alongamentos(r, ext, ext)
    # «cabos»: as n cordoalhas em cabos iguais de n/cabos cordoalhas (Eng. Rodrigo, 19/12/2026, OBRA-14 VPROT303:
    # «2 de 2», como o C3 do TQS); comprimento unitário, total e ancoragens não mudam
    k = int(cabos or 1)
    por = n // k if k > 1 and n % k == 0 else n
    k = n // por
    return LinhaCabo(nome, por, 12.7, int(quantidade) * k, round(total / n, 1), round(total * quantidade, 1),
                     a * quantidade, p * quantidade, 0, round(ini), round(fim), float(massa_linear))


# LP.6: cabos em planta das lajes protendidas (`protensao_lajes.CaboLaje`). A massa linear da monocordoalha engraxada
# Ø15,2 não está no resumo do TQS: HIPÓTESE D-1234, a do Ø12,7 do critério mais o aço a mais (área 1,40 − 0,99 cm² ×
# 7,85 g/cm³ = 0,322 kgf/m); a capa e a graxa iguais.
ACRESCIMO_ACO_15 = (1.40 - 0.99) * 0.785          # kgf/m


def massa_linear_da_bitola(bitola: float, massa_12: float = MASSA_LINEAR[12.7]) -> float:
    return round(massa_12 + (ACRESCIMO_ACO_15 if bitola > 14.0 else 0.0), 3)


def linhas_dos_cabos_de_laje(cabos, ponta: float = PONTA_PROTENSAO,
                             massa_linear: float = MASSA_LINEAR[12.7]) -> list[LinhaCabo]:
    """As linhas da tabela de protensão da planta de cabos de laje (LP.6), na ordem dos números dos cabos (o número
    da RPU, regra do Eng. Rodrigo de 05/12/2026): os cabos de mesmo número, cordoalhas, bitola, comprimento unitário
    (0,1 m), ancoragens e alongamentos (mm) numa linha só, com a quantidade Q; cabos de uma RPU que ficaram diferentes
    (desvio, edição) saem em outra linha com o mesmo nome (HIPÓTESE D-1234). Por cordoalha, como na tabela do TQS
    (L_3_8): comprimento unitário = comprimento do cabo em planta + `ponta` em cada ponta ativa; A, P e I = placas
    (uma por cordoalha) nas pontas ativas, passivas e nas intermediárias; alongamento por ponta ativa (mm)."""
    grupos: dict[tuple, list] = {}
    for c in cabos:
        if len(c.pontos) < 2:
            continue
        pontas = (c.ancoragem_inicio, c.ancoragem_fim)
        na = sum(1 for p in pontas if p == "Ativa")
        nn = int(c.cordoalhas)
        unit = round(_comprimento([(100.0 * x, 100.0 * y) for x, y in c.pontos]) + ponta * na, 1)
        chave = (int(c.numero), nn, float(c.bitola), unit, na, 2 - na, len(c.intermediarias),
                 round(float(c.alongamento_inicio)), round(float(c.alongamento_fim)))
        grupos.setdefault(chave, []).append(c)
    saida = []
    for (num, nn, phi, unit, na, npas, ni, a_ini, a_fim), lista in sorted(grupos.items(), key=lambda kv: kv[0]):
        q = len(lista)
        saida.append(LinhaCabo(f"F{num}", nn, phi, q, unit, round(unit * nn * q, 1), na * nn * q, npas * nn * q,
                               ni * nn * q, a_ini, a_fim, massa_linear_da_bitola(phi, massa_linear)))
    return saida


@dataclass
class Resumo:
    diametro: float
    comprimento: float          # m
    massa_linear: float         # kgf/m
    peso: float                 # kgf
    peso_acrescido: float       # kgf
    ativas: int
    passivas: int
    intermediarias: int


def resumo(linhas: list[LinhaCabo]) -> list[Resumo]:
    saida = []
    for d, m in sorted({(l.diametro, l.massa_linear) for l in linhas}):
        ls = [l for l in linhas if (l.diametro, l.massa_linear) == (d, m)]
        c = sum(l.total for l in ls)
        saida.append(Resumo(d, c, m, c * m, c * m * (1.0 + ACRESCIMO_PESO), sum(l.ativas for l in ls),
                            sum(l.passivas for l in ls), sum(l.intermediarias for l in ls)))
    return saida


# --------------------------------------------------------------------------------------------------- desenho
LARGURA_MM = 110.0
# colunas na ordem do TQS (CABO, Ø, Q, UNITÁRIO, TOTAL, A, P, I, INI, FIN), com as larguras acertadas para os textos de
# 2,0 mm em Romans caberem na largura de 110 mm das tabelas da família


def _acumulado(larguras) -> tuple:
    out, x = [0.0], 0.0
    for w in larguras:
        x += w
        out.append(round(x, 2))
    return tuple(out)


COLUNAS_MM = _acumulado((13.5, 17.0, 6.0, 16.0, 14.0, 7.5, 7.5, 7.5, 10.5, 10.5))
COLUNAS_RESUMO_MM = _acumulado((15.0, 19.0, 13.0, 11.0, 14.0, 7.5, 7.5, 7.5))
TITULO_MM, LINHA_MM, SEPARACAO_MM = 4.38, 3.5, 10.0
GRANDE, PEQUENO = 2.5, 2.0
BASE_TITULO, BASE_VALOR = 3.44, 2.75


def _num(v: float) -> str:
    """Como no TQS: ponto decimal, sem zeros sobrando (27.8, 26, 0.890 fica para a massa)."""
    t = f"{v:.1f}".rstrip("0").rstrip(".")
    return t if t not in ("-0", "") else "0"


def altura_mm(linhas, resumos) -> float:
    a = TITULO_MM + 2 * TITULO_MM + LINHA_MM * len(linhas)
    if resumos:
        a += SEPARACAO_MM + 3 * TITULO_MM + 2 * TITULO_MM + LINHA_MM * len(resumos)
    return a


def desenho(linhas: list[LinhaCabo], origem, escala: float = 1000.0, aco: str = "CP190 RB 12.7"):
    """A tabela de protensão e, 10 mm abaixo, o resumo; `origem` é o canto de cima à esquerda (m, ou mm com
    `escala` 1000 = mm de papel)."""
    from estructo.desenho import tabela_aco as ta
    from estructo.desenho.relacao_ferros import DesenhoTabela
    k = escala / 1000.0
    x0, y0 = origem
    X = lambda x: x0 + x * k                     # noqa: E731
    Y = lambda y: y0 - y * k                     # noqa: E731
    L, T = [], []

    def h(y, a=0.0, b=LARGURA_MM):
        L.append(ta._linha([(X(a), Y(y)), (X(b), Y(y))]))

    def v(x, ya, yb):
        L.append(ta._linha([(X(x), Y(ya)), (X(x), Y(yb))]))

    def c(texto, a, b, y, alt=PEQUENO):
        ta._centro(T, texto, X(a), X(b), Y(y), alt)

    col = COLUNAS_MM
    # título «PROTENSÃO: AÇO CP190 RB 12.7»
    h(0.0)
    v(0.0, 0.0, TITULO_MM)
    v(LARGURA_MM, 0.0, TITULO_MM)
    c(f"PROTENSÃO: AÇO {aco}", 0.0, LARGURA_MM, BASE_TITULO, GRANDE)
    y = TITULO_MM
    h(y)
    # cabeçalho em duas faixas: COMPRIMENTO (m), ANCORAGENS e ALONG (mm) sobre as subcolunas
    y1, y2 = y + TITULO_MM, y + 2 * TITULO_MM
    for a_, b_ in ((col[3], col[5]), (col[5], col[8]), (col[8], col[10])):
        h(y1, a_, b_)
    for x in (col[0], col[1], col[2], col[3], col[5], col[8], col[10]):
        v(x, y, y2)
    for x in (col[4], col[6], col[7], col[9]):
        v(x, y1, y2)
    c("COMPRIMENTO (m)", col[3], col[5], y + BASE_TITULO)
    c("ANCORAGENS", col[5], col[8], y + BASE_TITULO)
    c("ALONG (mm)", col[8], col[10], y + BASE_TITULO)
    for texto, i in (("CABO", 0), ("Ø (mm)", 1), ("Q", 2)):
        c(texto, col[i], col[i + 1], y + TITULO_MM + BASE_TITULO - TITULO_MM / 2)
    for texto, i in (("UNITÁRIO", 3), ("TOTAL", 4), ("A", 5), ("P", 6), ("I", 7), ("INI", 8), ("FIN", 9)):
        c(texto, col[i], col[i + 1], y1 + BASE_TITULO)
    y = y2
    h(y)
    for l in linhas:
        vals = (l.cabo, f"{l.cordoalhas} Ø {l.diametro:.1f}", str(l.quantidade), _num(l.unitario), _num(l.total),
                str(l.ativas), str(l.passivas), str(l.intermediarias), _num(l.along_ini), _num(l.along_fim))
        for i, t in enumerate(vals):
            c(t, col[i], col[i + 1], y + BASE_VALOR)
        for x in col:
            v(x, y, y + LINHA_MM)
        y += LINHA_MM
        h(y)
    resumos = resumo(linhas)
    if resumos:
        cr = COLUNAS_RESUMO_MM
        w = cr[-1]
        y += SEPARACAO_MM
        h(y, 0.0, w)
        c("RESUMO DE PROTENSÃO", 0.0, w, y + BASE_TITULO, GRANDE)
        c(TIPO, 0.0, w, y + TITULO_MM + BASE_TITULO)
        y += 2 * TITULO_MM
        v(0.0, y - 2 * TITULO_MM, y)
        v(w, y - 2 * TITULO_MM, y)
        h(y, 0.0, w)
        y1, y2 = y + TITULO_MM, y + 2 * TITULO_MM
        h(y1, cr[2], cr[5])
        h(y1, cr[5], cr[8])
        for x in (cr[0], cr[1], cr[2], cr[5], cr[8]):
            v(x, y, y2)
        for x in (cr[3], cr[4], cr[6], cr[7]):
            v(x, y1, y2)
        c("CABO", cr[2], cr[5], y + BASE_TITULO)
        c("ANCORAGENS", cr[5], cr[8], y + BASE_TITULO)
        c("Ø (mm)", cr[0], cr[1], y + TITULO_MM + BASE_TITULO - TITULO_MM / 2)
        c("COMPR (m)", cr[1], cr[2], y + TITULO_MM + BASE_TITULO - TITULO_MM / 2)
        for texto, i in (("kgf/m", 2), ("kgf", 3), ("kgf+4%", 4), ("A", 5), ("P", 6), ("I", 7)):
            c(texto, cr[i], cr[i + 1], y1 + BASE_TITULO)
        y = y2
        h(y, 0.0, w)
        for r in resumos:
            vals = (f"{r.diametro:.1f}", _num(r.comprimento), f"{r.massa_linear:.3f}", f"{r.peso:.0f}",
                    f"{r.peso_acrescido:.0f}", str(r.ativas), str(r.passivas), str(r.intermediarias))
            for i, t in enumerate(vals):
                c(t, cr[i], cr[i + 1], y + BASE_VALOR)
            for x in cr:
                v(x, y, y + LINHA_MM)
            y += LINHA_MM
            h(y, 0.0, w)
    return DesenhoTabela(L, T)


def linhas_de_dicts(dados) -> list[LinhaCabo]:
    return [LinhaCabo(**d) for d in (dados or [])]


def linha_do_tqs(linha: dict, calculada: dict) -> dict:
    """A linha da tabela de protensão do TQS (`protensao_tqs.LinhaProtensao` como dict, OBRA-3 R02 09/12/2026, D-1339)
    no formato de `LinhaCabo.como_dict`; a massa linear fica a do critério (a da linha calculada)."""
    return LinhaCabo(str(linha.get("cabo") or calculada.get("cabo", "C1")), int(linha["cordoalhas"]),
                     float(linha["diametro"]), int(linha["quantidade"]), float(linha["comp_unitario"]),
                     float(linha["comp_total"]), int(linha["ativas"]), int(linha["passivas"]),
                     int(linha.get("intermediarias") or 0), float(linha.get("along_ini") or 0.0),
                     float(linha.get("along_fin") or 0.0),
                     float(calculada.get("massa_linear", MASSA_LINEAR[12.7]))).como_dict()
