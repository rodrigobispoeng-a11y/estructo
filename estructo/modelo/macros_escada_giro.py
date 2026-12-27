"""Macro da escada metálica em L ou em U (AS.11, D-4340 a D-4342): dois lances retos e o patamar em que ela vira. Sem Qt.

Cada lance é uma `Escada` de `macros_escada`, com as mesmas longarinas, degraus e ligações. O primeiro chega na viga da frente do patamar; o segundo sai
dela, no U, ou da viga do lado, no L. O patamar é um quadro de perfis U de costas para dentro, com travessas e piso, sobre quatro pilaretes de tubo
engastados no pé. As chaves das peças dos lances levam «1.» ou «2.» na frente; as do patamar, nada.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import degraus_da_escada as dg
from estructo.modelo import macros_escada as me
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.macros_escada import FOLGA_NO_TOPO, Apoio, Degrau, Escada, Lance, Z
from estructo.modelo.perfis_metalicos import perfil

PATAMAR_MINIMO = 1.20                    # m: NBR 9050:2020, 6.8.4
ATE_A_VIGA = 1.50                        # m: quanto a escada anda para o topo encostar na viga de cima
LANCE_ALTO = 3.20                        # m, o valor de partida da D-3630 para o lance sem patamar
PERNA_DA_TAMPA = 6.0                      # mm: a força do canto chega à tampa só embaixo das almas, e o filete mínimo não basta com o guarda-corpo
PARA_DENTRO = -1                         # de que lado das vigas do patamar, de uma ponta à outra, está o piso
SOLDA_NO_CANTO = 0.015                   # m, da chapa que prende o segundo lance às costas da viga do canto
FILETE = 12.0                            # mm: da ponta da mesa à tampa do pilarete e da tampa ao tubo
DA_BORDA = 30.0                          # mm, do chumbador do pilarete à borda da placa
ATE_O_CHUMBADOR = 35.0                   # mm, da face do pilarete ao chumbador
VIGAS = ("V1", "V2", "VE", "VD")         # a da frente, a de trás, a da esquerda e a da direita de quem sobe o primeiro lance


@dataclass
class ComGiro:
    primeiro: Escada
    segundo: Escada
    ya: float                            # m: as faces de fora do patamar, da direita à esquerda do primeiro lance
    yb: float
    comprimento: float                   # do patamar
    andou: float                         # m, ao longo do segundo lance
    saida: str                           # a viga de que o segundo lance sai
    avisos: list[str]

    @property
    def frente(self) -> float:
        """x da face da viga da frente, no primeiro lance."""
        return self.primeiro.L

    @property
    def resumo(self) -> str:
        from estructo.unidades import formatar_numero as fn
        a, b = self.primeiro, self.segundo
        total = Escada.resumo.fget(_inteira(a, b))
        return (f"{total} Lances de {a.n} e {b.n} espelhos, patamar de {fn(self.comprimento, 2)} × {fn(self.yb - self.ya, 2)} m."
                + (f" A escada andou {fn(100 * abs(self.andou), 0)} cm {'para a frente' if self.andou > 0 else 'para trás'} para encostar na viga de cima." if abs(self.andou) > 0.005 else ""))


def _inteira(a: Escada, b: Escada) -> Escada:
    s = copy.copy(a)
    s.n = a.n + b.n
    return s


def _da_reta(v: dict) -> dict:
    """Os parâmetros da escada reta que vale para os dois lances."""
    return cj.conferir(cj.ESCADA, {**{k: v[k] for k in cj.padroes(cj.ESCADA) if k in v and k != "patamar"}, "subida": cj.ATE_O_PONTO, "medida": cj.PELO_PISO,
                                   "patamares": cj.SEM_PATAMAR, "ultimo": False})


def resolver(c, v: dict, edificio=None) -> ComGiro:
    pe, rumo = (np.array(p, float) for p in c.pontos)
    H = v["altura"] if v["subida"] == cj.PELA_ALTURA else float(rumo[2] - pe[2])
    if H < 0.60:
        raise ConjuntoInvalido("marque o pé e depois um ponto no rumo do primeiro lance, na cota do piso de cima; na planta, dê a altura")
    d = (rumo - pe) * (1.0, 1.0, 0.0)
    if np.linalg.norm(d) < 0.20:
        raise ConjuntoInvalido("os dois pontos estão na mesma prumada: o segundo dá o rumo do primeiro lance")
    d /= np.linalg.norm(d)
    w = np.array([-d[1], d[0], 0.0])
    lado = 1 if v["giro"] == cj.VIRA_A_ESQUERDA else -1
    viga, longarina = perfil(v["viga"]), perfil(v["longarina"])
    if viga.forma != "U":
        raise ConjuntoInvalido("Vigas do patamar: use um perfil U, sem as abas do enrijecido")
    if longarina.forma not in me.FORMAS:
        raise ConjuntoInvalido("Longarinas: use um perfil U, U enrijecido ou I")
    # --- os espelhos
    p, larg = v["piso"], v["largura"]
    n, _m = me._espelhos({"espelhos": v["espelhos"], "lance_maximo": math.inf}, H, lambda _n, _m: p, 0)  # noqa: SLF001
    n1 = v["primeiro"] or math.ceil(n / 2)
    if n < 4 or not 2 <= n1 <= n - 2:
        raise ConjuntoInvalido(f"cada lance tem pelo menos dois espelhos: a escada tem {n}" + (f" e o primeiro lance pede {n1}" if v["primeiro"] else ""))
    e, n2 = H / n, n - n1
    # --- as medidas em planta
    b = viga.b / 1000
    fora = larg + 2 * ((longarina.b if longarina.forma != "I" else (longarina.b + longarina.tw) / 2) / 1000)               # de ponta a ponta das mesas de um lance
    em_l = v["forma"] == cj.EM_L
    # em L, a chapa que prende o segundo lance cai na viga do lado, entre as costas da frente e do fundo, e com lugar para a solda
    canto = max(0.0, b + SOLDA_NO_CANTO - (fora - larg) / 2 + (longarina.tw + v["t_topo"]) / 1000) if em_l else 0.0
    cabe = fora + 2 * canto
    comprimento = v["patamar"] or max(PATAMAR_MINIMO, 0.01 * math.ceil(100 * cabe - 1e-6))
    if em_l and comprimento < cabe - 1e-6:
        raise ConjuntoInvalido(f"o patamar é mais curto que o segundo lance, que pede {math.ceil(100 * cabe - 1e-6)} cm com as ligações dele")
    if comprimento < larg - 1e-6 and not em_l:
        raise ConjuntoInvalido("o patamar é mais curto que a largura do lance")
    outro = fora + v["entre"]                                              # de eixo a eixo dos lances, no U
    ya, yb = (-fora / 2, fora / 2) if em_l else sorted((-lado * fora / 2, lado * (outro + fora / 2)))
    y0 = {cj.NO_CENTRO: 0.0, cj.NA_ESQUERDA: -larg / 2, cj.NA_DIREITA: larg / 2}[v["linha"]]
    frente, bocel = me._frente(v) / 1000, v["bocel"]  # noqa: SLF001
    L1, L2 = (n1 - 1) * p, (n2 - 1) * p
    topo_da_viga = -me._piso_do_patamar(v) / 1000                           # do piso do patamar para baixo  # noqa: SLF001
    livre = (topo_da_viga - (viga.h - viga.tf) / 1000, topo_da_viga - viga.tf / 1000)
    # --- os lances
    ate = p + bocel + FOLGA_NO_TOPO                                        # o segundo tem um degrau no nível do patamar, para a longarina alcançar a viga
    O1 = pe + y0 * w
    d2, w2 = (lado * w, -lado * d) if em_l else (-d, -w)
    O2 = O1 + (L1 + comprimento - canto - fora / 2) * d + (lado * fora / 2 + lado * ate) * w if em_l else O1 + (L1 - ate) * d + lado * outro * w
    O2 = O2 + n1 * e * Z
    avisos, andou, chega = [], 0.0, None
    if edificio is not None:
        chega = me._apoio(edificio, set(c.barras.values()), O2 + L2 * d2 + n2 * e * Z, d2, larg, alcance=ATE_A_VIGA)  # noqa: SLF001
        if chega is None:
            avisos.append(f"nenhuma viga no rumo do segundo lance a até {ATE_A_VIGA:.1f} m do topo: a longarina ficou solta ali.".replace(".", ",", 1))
        else:
            andou = chega.face - larg / 2 * abs(chega.tan)                 # de viés, vale o canto que chega antes
    O1, O2 = O1 + andou * d2, O2 + andou * d2
    piso = float(pe[2]) + n1 * e

    def da_viga(ident: str, face: float, sinal: int) -> Apoio:
        """`sinal`: para onde, no lance, a viga fica da face dela."""
        return Apoio(ident, face, face + sinal * (viga.b - viga.tw) / 1000, face + sinal * b / 2, piso + topo_da_viga, piso + topo_da_viga - viga.h / 1000,
                     (piso + livre[0], piso + livre[1]))
    de = "V1" if not em_l else "VE" if lado > 0 else "VD"
    primeiro = Escada(O1, d, w, n1 * e, L1, n1, e, p, [Degrau(k, (k - 1) * p, p, k * e) for k in range(1, n1)], [n1], frente, bocel, larg, 0.0, da_viga("V1", L1, 1))
    segundo = Escada(O2, d2, w2, n2 * e, L2, n2, e, p, [Degrau(k, (k - 1) * p, p, k * e) for k in range(n2)], [n2], frente, bocel, larg, 0.0,
                     None if chega is None else replace(chega, **{k: L2 - andou + getattr(chega, k) for k in ("face", "alma", "eixo")}),
                     partida=da_viga(de, -ate, -1))
    for s in (primeiro, segundo):
        me._completar(s, _da_reta(v), False)  # noqa: SLF001
        if s.H > LANCE_ALTO + 1e-6:
            avisos.append(f"um lance tem {s.H:.2f} m de altura: confira o limite da legislação do local.".replace(".", ",", 1))
    return ComGiro(primeiro, segundo, ya, yb, comprimento, andou, de, avisos)


# --- as peças -------------------------------------------------------------------------------------------------------
def escada_com_giro(c, v: dict, edificio=None) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    g, reta, saida = resolver(c, v, edificio), _da_reta(v), _Barras()
    saida.feito, saida.resumo, saida.avisos = Feito(), g.resumo, list(g.avisos)
    chega = g.segundo.apoio
    saida.feito.de_fora = {chega.id} if chega is not None and chega.aco else set()
    try:
        _patamar(g, v, saida)
        for prefixo, s in (("1.", g.primeiro), ("2.", g.segundo)):
            lance = _Barras()
            lance.feito = Feito()
            me._montar(s, reta, lance)  # noqa: SLF001
            _juntar(saida, lance, prefixo)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    saida.resumo += me.texto_do_concreto(saida.feito.chapas.values())
    saida.avisos = [x for x in saida.avisos if not x.startswith("nenhuma viga no topo")]
    return saida


def _juntar(saida: _Barras, lance: _Barras, prefixo: str) -> None:
    de, para = lance.feito, saida.feito
    meus = {*lance, *de.objetos()}

    def nome(k: str) -> str:
        return prefixo + k if k in meus else k
    for k, b in lance.items():
        saida[nome(k)] = b
    for campo in ("chapas", "parafusos", "soldas"):
        for k, x in getattr(de, campo).items():
            if campo == "soldas":
                x.principal, x.secundarias = nome(x.principal), [nome(i) for i in x.secundarias]
            getattr(para, campo)[nome(k)] = x
    for campo in ("cortes", "desvios"):
        getattr(para, campo).extend((nome(k), *resto) for k, *resto in getattr(de, campo))
    saida.avisos += [x for x in lance.avisos if x not in saida.avisos]


def pe_do_pilarete(v: dict) -> tuple[float, float]:
    """mm: (lado da placa, do centro ao chumbador)."""
    a = perfil(v["pilarete"]).h / 2 + ATE_O_CHUMBADOR
    lado = me._acima(2 * (a + DA_BORDA), 10.0)  # noqa: SLF001
    return lado, lado / 2 - DA_BORDA


def recuo_do_pilarete(viga, poste) -> float:
    """Da borda do patamar ao eixo do pilarete, na unidade dos perfis: as duas paredes de fora do tubo ficam embaixo das almas das duas vigas do canto."""
    return viga.b - viga.tw / 2 + (poste.h - poste.tw) / 2


def _patamar(g: ComGiro, v: dict, saida: _Barras) -> None:
    s, f, viga, trav, poste = g.primeiro, saida.feito, perfil(v["viga"]), perfil(v["travessa"]), perfil(v["pilarete"])
    if trav.forma == "L":
        raise ConjuntoInvalido("Travessas do patamar: use um perfil U, I ou tubo")
    if poste.forma != "TR" or abs(poste.h - poste.b) > 0.1:
        raise ConjuntoInvalido("Pilaretes: use um tubo quadrado")
    if trav.h > viga.h - 2 * viga.tf:
        raise ConjuntoInvalido("as travessas do patamar são mais altas que as vigas dele")
    b, h, piso, espessura = viga.b / 1000, viga.h / 1000, s.H, me._piso_do_patamar(v) / 1000  # noqa: SLF001
    cima = piso - espessura
    z, x1, x2 = cima - h / 2, g.frente + b / 2, g.frente + g.comprimento - b / 2
    pontas = {"V1": ((x1, g.ya), (x1, g.yb)), "V2": ((x2, g.yb), (x2, g.ya)),
              "VE": ((x1, g.yb - b / 2), (x2, g.yb - b / 2)), "VD": ((x2, g.ya + b / 2), (x1, g.ya + b / 2))}
    # --- o piso e a carga dele
    grade = v["degrau"] == cj.DE_GRADE
    me._tira(f, "PT", s, g.frente, g.frente + g.comprimento, g.ya, g.yb, piso, 1000 * espessura, v["aco"], v["grade"] if grade else "")  # noqa: SLF001
    dg.com_relevo(f.chapas["PT"], v)
    y0, y1 = g.ya + b / 2, g.yb - b / 2
    n = cj._partes(y1 - y0, v["vao_piso"])  # noqa: SLF001
    ys = [y0 + (y1 - y0) * k / n for k in range(n + 1)]
    limites = [g.ya, *((p + q) / 2 for p, q in zip(ys, ys[1:])), g.yb]
    fixa = me.peso([f.chapas["PT"]]) / (g.comprimento * (g.yb - g.ya)) + v["permanente"]
    faixas = [(p, q) for p, q in zip(limites, limites[1:])]
    carga = [{"carga_permanente": round(fixa * (q - p) * g.comprimento / (x2 - x1), 6),            # a barra vai de eixo a eixo e leva o que passa deles
              "carga_variavel": round(v["variavel"] * (q - p) * g.comprimento / (x2 - x1), 6)} for p, q in faixas]
    # --- as vigas, de costas para dentro
    for chave, (de, ate) in pontas.items():
        saida.por(chave, s.ponto(*de, z), s.ponto(*ate, z), v["viga"], bm.TRAVESSA_DE_ESCADA, (False, False),
                  **(carga[-1] if chave == "VE" else carga[0] if chave == "VD" else {}))
        if chave not in saida:
            raise ConjuntoInvalido("o patamar é curto demais")
    lados = ((0, g.frente + b, 1), (1, g.frente + g.comprimento - b, -1))                         # (ponta, a face das costas da V1 e da V2, para onde fica a peça)
    chaves = []
    for k, y in enumerate(ys[1:-1], 1):
        chave = f"T{k}"
        desce = cima - trav.h / 2000 - z
        saida.por(chave, s.ponto(x1, y, z), s.ponto(x2, y, z), v["travessa"], bm.TRAVESSA_DE_ESCADA, (False, False), **carga[k])
        f.desvios += [(chave, 0, tuple(desce * Z)), (chave, 1, tuple(desce * Z))]
        chaves.append((chave, y, cima - trav.h / 2000))
    for chave, y, alto in (("VE", g.yb - b / 2, z), ("VD", g.ya + b / 2, z), *chaves):
        for _ponta, x, para in lados:
            f.cortar(chave, s.ponto(x, y, alto), s.ponto(x - para * (b + 0.05), y, alto), -para * s.d)
    for nome, quem in (("SV1", "V1"), ("SV2", "V2")):
        f.soldar(nome, quem, ["VE", "VD", *(k for k, _y, _a in chaves)], {"perna": 0.0, "lados": ps.CONTORNO})
    f.soldar("SPT", "PT", [*VIGAS, *(k for k, _y, _a in chaves)], {"perna": 0.0, "lados": ps.DOIS_LADOS})
    # --- os pilaretes
    t, graute, tampa = v["t_pe"] / 1000, v["graute"] / 1000, v["t_topo"] / 1000
    recuo, meio = FILETE / 1000, poste.h / 2000
    lado_da_tampa = 2 * (meio + recuo)
    ate = recuo_do_pilarete(viga, poste) / 1000
    if min(g.comprimento, g.yb - g.ya) < 2 * ate + lado_da_tampa + 0.05 or ate < meio + recuo or z - h / 2 - tampa - t - graute < 0.10:
        raise ConjuntoInvalido("não cabe pilarete embaixo do patamar: suba o patamar ou troque o pilarete")
    chumbado, (placa, a) = v["pe"] != cj.SEM_CHAPA, pe_do_pilarete(v)
    quatro = [(i, j) for i in (-1, 1) for j in (-1, 1)]
    for k, (na_frente, y, para) in enumerate(((True, g.ya, 1), (True, g.yb, -1), (False, g.ya, 1), (False, g.yb, -1)), 1):
        x = g.frente + (ate if na_frente else g.comprimento - ate)
        y, chave, embaixo = y + para * ate, f"P{k}", z - h / 2 - tampa
        saida.por(chave, s.ponto(x, y, 0.0), s.ponto(x, y, z), v["pilarete"], bm.PILAR, (False, False), s.d)
        f.cortar(chave, s.ponto(x, y, embaixo), s.ponto(x, y, z + 0.05), Z)
        lt = 1000 * lado_da_tampa
        f.chapa(f"TP{k}", s.ponto(x, y, embaixo + tampa / 2), s.d, s.w, _quadrado(lt), v["t_topo"], v["aco"])
        f.soldar(f"ST{k}", chave, [f"TP{k}"], {"perna": PERNA_DA_TAMPA, "lados": ps.CONTORNO})
        f.soldar(f"SA{k}", "V1" if na_frente else "V2", [f"TP{k}"], {"perna": 0.0, "lados": ps.CONTORNO}, ps.OBRA)
        f.soldar(f"SL{k}", "VD" if para > 0 else "VE", [f"TP{k}"], {"perna": 0.0, "lados": ps.CONTORNO}, ps.OBRA)       # a tampa pega as duas vigas do canto
        if not chumbado:
            continue
        pe = t + graute
        f.cortar(chave, s.ponto(x, y, pe), s.ponto(x, y, -0.05), -Z)
        centro = s.ponto(x, y, pe - t / 2)
        f.chapa(f"PB{k}", centro, s.d, s.w, _quadrado(placa), v["t_pe"], v["aco"])
        f.soldar(f"SB{k}", chave, [f"PB{k}"], {"perna": 0.0, "lados": ps.CONTORNO})
        me._chumbar(f, f"CB{k}", [centro + (i * a * s.d + j * a * s.w) / 1000 + t / 2 * Z for i, j in quatro], -Z, v, v["graute"])  # noqa: SLF001


def _quadrado(lado: float) -> list:
    m = lado / 2
    return [(-m, -m), (m, -m), (m, m), (-m, m)]


# --- para as contas -------------------------------------------------------------------------------------------------
def lances(c, edificio) -> list[Lance]:
    """Os dois lances como escadas retas, com as peças deles nas chaves de lá. As vigas do patamar vêm com o id da barra."""
    v = cj.conferir(cj.ESCADA_LU, c.parametros)
    reta = _da_reta(v)
    try:
        g = resolver(c, v, edificio)
        resolvidas = (g.primeiro, g.segundo)
        for s in resolvidas:
            for q in (s.apoio, s.partida):
                if q is not None:
                    q.id = c.barras.get(q.id, q.id)
    except ConjuntoInvalido:
        resolvidas = (None, None)
    saida = []
    for k, s in enumerate(resolvidas, 1):
        prefixo = f"{k}."
        barras, criadas = ({x[2:]: i for x, i in de.items() if x.startswith(prefixo)} for de in (c.barras, c.criadas))
        saida.append(Lance(f"{c.nome} lance {k}", cj.ESCADA, c.pontos, c.u, c.normal, [], reta, barras, c.revisao, f"{c.id}|{k}", criadas=criadas, resolvida=s, dona=c.id))
    return saida


def piso_sobre_as_vigas(conjuntos) -> dict[str, float]:
    """id da viga do patamar → m de piso em cima dela: o guarda-corpo vai por cima dele."""
    saida = {}
    for c in conjuntos or ():
        if c.tipo == cj.ESCADA_LU:
            espessura = me._piso_do_patamar(cj.conferir(cj.ESCADA_LU, c.parametros)) / 1000  # noqa: SLF001
            saida.update({c.barras[k]: espessura for k in ("V1", "V2", "VE", "VD") if k in c.barras})
    return saida


# o pilarete de cada canto, embaixo das duas vigas que se encontram nele: (viga do lado, ponta) → pilarete
CANTOS = {("VD", 1): "P1", ("VE", 0): "P2", ("VD", 0): "P3", ("VE", 1): "P4"}


def vigas_do_patamar(edificio) -> tuple[set[str], set[str]]:
    """Os ids das quatro vigas e os das travessas dos patamares, soldadas nelas."""
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.ESCADA_LU]
    return {c.barras[k] for c in macros for k in VIGAS if k in c.barras}, {i for c in macros for k, i in c.barras.items() if k[0] == "T"}


def no_patamar(edificio) -> dict[tuple[str, int], tuple[str, bool]]:
    """(id da barra, ponta 0 ou 1) → (id da viga do patamar em que ela se apoia, se é num canto do quadro), nas escadas em L ou em U: as linhas não se
    tocam (D-4340)."""
    saida = {}
    for c in edificio.conjuntos_metalicos:
        if c.tipo != cj.ESCADA_LU:
            continue
        v = cj.conferir(cj.ESCADA_LU, c.parametros)
        de = "V1" if v["forma"] == cj.EM_U else "VE" if v["giro"] == cj.VIRA_A_ESQUERDA else "VD"
        # as vigas dos lados primeiro: a longarina que cai na ponta de uma delas segue para onde ela chega
        onde = {("VE", 0): "V1", ("VE", 1): "V2", ("VD", 0): "V2", ("VD", 1): "V1", ("1.LE1", 1): "V1", ("1.LD1", 1): "V1", ("2.LE1", 0): de, ("2.LD1", 0): de,
                ("P1", 1): "V1", ("P2", 1): "V1", ("P3", 1): "V2", ("P4", 1): "V2"}
        for k in c.barras:
            if k[0] == "T":
                onde.update({(k, 0): "V1", (k, 1): "V2"})
        saida.update({(c.barras[k], ponta): (c.barras[q], (k, ponta) in CANTOS or k in CANTOS.values()) for (k, ponta), q in onde.items() if k in c.barras and q in c.barras})
    return saida
