"""Carga concentrada em qualquer ponto da laje de steel deck (AS.9i, D-4122): NBR 8800:2024, N.3.1.4 (punção) e N.6 (largura efetiva e armadura de
distribuição). Sem Qt.

Em kN e m; o que é por metro de largura diz. A laje é a de `laje_mista`: vãos simplesmente apoiados."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import laje_mista as lm
from estructo.aco.materiais import E
from estructo.modelo.catalogo_steel_deck import DadosDeck
from estructo.modelo.produtos_fechamento import Produto
from estructo.unidades import formatar_numero as num

FYD = 500.0 / 1.15                                  # CA-50
BITOLAS, PASSOS = (6.3, 8.0, 10.0, 12.5), (0.20, 0.175, 0.15, 0.125, 0.10)
SOBRE_A_FORMA = 0.020                               # m, da fôrma à barra de distribuição
TETO, SEM_TETO = 2.70, 0.002                        # N.6.2.2
FASE = "Carga concentrada"


@dataclass(frozen=True)
class Carga:
    """`forca` em kN, característica; `ao_longo` e `atraves` são os lados do contato, na direção do vão e na outra."""
    forca: float
    ao_longo: float
    atraves: float
    revestimento: float = 0.0                       # m, a espessura que espalha a carga
    com_a_sobrecarga: bool = True


@dataclass(frozen=True)
class Distribuicao:
    """As barras atravessando as nervuras, em cima da fôrma; `phi` zero quando a laje dispensa."""
    phi: float = 0.0                                # mm
    passo: float = 0.0
    precisa: float = 0.0                            # cm²/m

    @property
    def area(self) -> float:
        """cm²/m."""
        return math.pi / 4 * (self.phi / 10) ** 2 / self.passo if self.phi else 0.0


def dos_valores(v: dict) -> Carga | None:
    """A carga da área com os valores `v`; None sem ela."""
    return Carga(v["carga_concentrada"], v["contato_vao"], v["contato_traves"], v["contato_piso"], v["carga_com_sobrecarga"]) if v["carga_concentrada"] else None


def nota(c: Carga, barras: Distribuicao | None, itens) -> str:
    """O que a laje diz da carga. `itens`: as verificações dela, da área toda."""
    texto = f"Carga de {num(c.forca, 1)} kN em {num(100 * c.ao_longo, 0)} × {num(100 * c.atraves, 0)} cm, na pior posição de cada vão, " \
            f"{'com' if c.com_a_sobrecarga else 'sem'} a sobrecarga. A punção junto de borda livre ou de vão não entra. Ela também vai às vigas de apoio e aos pilares de aço, no relatório Perfis de aço; "\
            "a fundação e as peças de concreto não a recebem."
    if not itens:
        return texto
    if barras is not None:
        return f"{texto} Armadura de distribuição {texto_das_barras(barras)} (N.6.3)."
    return f"{texto} " + ("Dispensa armadura de distribuição (N.6.3.3)." if all(x.ok for x in itens) else "A laje não passa nem com armadura de distribuição.")


def texto_das_barras(b: Distribuicao) -> str:
    return f"ø{num(b.phi, 1 if b.phi % 1 else 0)} c/{num(100 * b.passo, 1 if round(1000 * b.passo) % 10 else 0)} cm (CA-50) atravessando as nervuras, " \
           f"{num(100 * SOBRE_A_FORMA, 0)} cm acima da fôrma"


def espalhada(c: Carga, tc: float) -> float:
    """bm (N.6.1.1)."""
    return c.atraves + 2 * (tc + c.revestimento)


def largura(bm: float, lp: float, vao: float, momento: bool) -> float:
    """N.6.2.1, sem o teto de N.6.2.2: bem dos vãos simplesmente apoiados ou bev."""
    return bm + (2.0 if momento else 1.0) * lp * (1 - lp / vao)


def perimetro_critico(c: Carga, df: float, tc: float) -> float:
    """Figura N.6: `tc` para os lados e `df` para as pontas, na direção das nervuras, com os cantos arredondados no raio menor."""
    a, b, r = c.atraves + 2 * c.revestimento, c.ao_longo + 2 * c.revestimento, min(tc, df)
    return 2 * (a + 2 * tc - 2 * r) + 2 * (b + 2 * df - 2 * r) + 2 * math.pi * r


def puncao(c: Carga, d: DadosDeck, ht: float, tc: float, fck: float, transversal: float = 0.0) -> float:
    """kN (N.3.1.4), sem armadura longitudinal além da fôrma. `transversal`: cm²/m das barras de distribuição."""
    df = ht - d.cg / 1000
    d1 = (df + tc) / 2 * 1000
    rho = min(math.sqrt(d.area / 1000 / (df * 1000) * transversal * 100 / 1000 / (tc * 1000)), 0.02)
    tau = max(0.13 * min(1 + math.sqrt(200 / d1), 2.0) * (100 * rho * fck) ** (1 / 3), 0.30 * 0.21 * fck ** (2 / 3) / lm.GAMA_C)
    return perimetro_critico(c, df, tc) * d1 * tau


def momento_transversal(fd: float, be: float, vao: float, ao_longo: float) -> float:
    """kN·m/m (N.6.3.1)."""
    return fd * be / (15 * min(vao / 2 + ao_longo, vao))


def aco_transversal(md: float, tc: float, fck: float) -> float:
    """cm²/m, com as barras a `SOBRE_A_FORMA` do topo da fôrma; infinito quando o concreto não dá conta."""
    d, fc = tc - SOBRE_A_FORMA - 0.005, 0.85 * lm.fragilidade(fck) * fck * 1000 / lm.GAMA_C
    if d <= 0 or (dentro := 1 - 2 * md / (fc * d * d)) <= 0:
        return math.inf
    x = d * (1 - math.sqrt(dentro))                 # altura do bloco
    return fc * x / (FYD * 1000) * 1e4 if x <= 0.8 * 0.45 * d else math.inf


def escolher(precisa: float) -> Distribuicao | None:
    boas = [(a, phi, s) for phi in BITOLAS for s in PASSOS if (a := math.pi / 4 * (phi / 10) ** 2 / s) >= precisa - 1e-9]
    if not boas:
        return None
    _a, phi, s = min(boas)
    return Distribuicao(phi, s, precisa)


def _itens(produto: Produto, d: DadosDeck, c: Carga, vao: float, ht: float, fck: float, qd: float, sobrecarga: float, barras: Distribuicao | None,
           teto: float = math.inf):
    """(verificações, o que faltou) com `barras` e a largura até `teto`, a mesma que as dimensionou: sem elas, só a espalhada (N.6.3.3)."""
    tc, df, fd = ht - produto.altura, ht - d.cg / 1000, lm.USO_VARIAVEL * c.forca
    bm = espalhada(c, tc)
    teto = min(teto, math.inf if barras is not None and barras.area >= SEM_TETO * tc * 1e4 - 1e-9 else TETO * tc / ht)

    def be(lp, momento):
        return np.minimum(largura(bm, lp, vao, momento) if barras is not None else bm, teto)
    itens, faltou, meio = [], [], vao / 2
    if (mrd := lm.momento_resistente(produto, d, ht, fck)) is not None:              # sem ele, `em_servico` já diz por quê
        itens.append(lm.Item(FASE, "Momento positivo", qd * vao ** 2 / 8 + fd * vao / 4 / be(meio, True), mrd, "kN·m/m", "N.3.1.1 e N.6.2"))
    # perto do apoio a carga desce direto: a posição mais próxima deixa df entre a face do contato e o eixo do apoio
    perto = np.linspace(min(df + c.ao_longo / 2, meio), meio, 41)
    v = qd * vao / 2 + fd * (1 - perto / vao) / be(perto, False)
    itens.append(lm.Item(FASE, "Força cortante vertical", float(v.max()), lm.cortante_vertical(produto, ht, fck), "kN/m", "N.3.1.3 e N.6.2"))
    if d.m:
        x = np.linspace(0.0, vao, 81)[:, None]
        por_metro = fd / be(perto, True)
        v = qd * vao / 2 + por_metro * (1 - perto / vao)
        m = np.maximum((qd * x * (vao - x) / 2 + por_metro * np.where(x <= perto, x * (1 - perto / vao), perto * (1 - x / vao))).max(axis=0),
                       qd * perto * (vao - perto) / 2 + por_metro * perto * (1 - perto / vao))                                       # e debaixo da carga
        resiste = np.array([lm.cisalhamento_longitudinal(d, ht, 4 * ls) for ls in m / v])                                 # N.3.1.2.2 c
        k = int((v / np.maximum(resiste, 1e-9)).argmax())
        itens.append(lm.Item(FASE, "Cisalhamento longitudinal", float(v[k]), float(resiste[k]), "kN/m", "N.3.1.2 e N.6.2"))
    else:
        faltou.append("o cisalhamento longitudinal com a carga concentrada: faltam no catálogo m e k de ensaio")
    itens.append(lm.Item(FASE, "Punção", fd, puncao(c, d, ht, tc, fck, barras.area if barras is not None else 0.0), "kN", "N.3.1.4"))
    if d.inercia:
        ei = E * 1000 * lm.inercia_mista(produto, d, ht, fck)
        w = c.forca * vao ** 3 / (48 * ei * float(be(meio, True))) + 5 * sobrecarga * vao ** 4 / (384 * ei)
        itens.append(lm.Item(FASE, "Flecha", w * 1000, vao / 350 * 1000, "mm", "N.3.2.2 e N.6.2"))
    return itens, faltou


def verificar(produto: Produto, d: DadosDeck, c: Carga, vao: float, ht: float, fck: float, g_chapa: float, g_concreto: float, revestimento: float,
              sobrecarga: float) -> tuple[list, list[str], Distribuicao]:
    """(verificações, o que faltou, barras de distribuição) no vão. Sem barras quando a laje passa sem elas; senão, as que a norma pede; por fim, com 0,2 %."""
    tc = ht - produto.altura
    if tc <= 0 or not (d.area and d.fy and d.cg):
        return [], ["a carga concentrada: falta no catálogo a área, o centro ou o fy da fôrma"] if tc > 0 else [], Distribuicao()
    sobrecarga = sobrecarga if c.com_a_sobrecarga else 0.0
    qd = lm.USO_ACO * g_chapa + lm.USO_CONCRETO * g_concreto + lm.USO_REVESTIMENTO * revestimento + lm.USO_VARIAVEL * sobrecarga
    dados = (produto, d, c, vao, ht, fck, qd, sobrecarga)
    itens, faltou = _itens(*dados, None)
    if all(x.ok for x in itens):
        return itens, faltou, Distribuicao()
    melhor, bem = (itens, faltou, Distribuicao()), largura(espalhada(c, tc), vao / 2, vao, True)
    for minimo, teto in ((0.0, TETO * tc / ht), (SEM_TETO * tc * 1e4, math.inf)):
        md = momento_transversal(lm.USO_VARIAVEL * c.forca, min(bem, teto), vao, c.ao_longo)
        barras = escolher(max(minimo, aco_transversal(md, tc, fck)))
        if barras is None:
            continue
        itens, faltou = _itens(*dados, barras, teto)
        if max(x.aproveitamento for x in itens) < max(x.aproveitamento for x in melhor[0]) - 1e-9:
            melhor = itens, faltou, barras
        if all(x.ok for x in itens):
            break
    return melhor
