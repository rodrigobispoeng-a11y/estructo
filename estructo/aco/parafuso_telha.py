"""O parafuso da telha à sucção do vento (AS.9t e VN.9a; D-4050 e D-4093). Sem Qt; kN e m.

Em cima, a conta de um parafuso: `no_parafuso` dá a força e `resistencias` o que ele aguenta (NBR 14762:2010, 10.5.3). Embaixo, `verificar`, a de um caso avulso, para a
calculadora de vento. A do edifício está em `fixadores_telha`."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.modelo import produtos_fechamento as pr

CABECA, ARRUELA_MINIMA = 0.00794, 0.00127   # m: o sextavado de 5/16" entre faces; a espessura mínima de 10.5
DWE_MAXIMO = 0.016 - 1e-9                   # m: 10.5.3.2 c, e a arruela da folha de telhamento
ZINCO = 0.00004                             # m: as duas faces do revestimento, que a espessura da norma não conta (Seção 4)
FU_DA_TELHA, GAMA = 310.0, 2.0              # MPa: ZAR 230, o aço mais fraco das telhas; 10.5
ARRANCA, RASGA, ROMPE, NA_LUZ = "Arrancamento do parafuso do apoio", "Rasgamento da telha em volta do parafuso", "Tração do próprio parafuso", "Rasgamento da telha translúcida em volta do parafuso"


# --- um parafuso ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Resistencia:
    nome: str
    rd: float                               # kN por parafuso
    item: str


def arrancamento(tf: float, d: float, fu: float) -> float:
    """kN, 10.5.3.1: `tf` e `fu` (MPa) da mesa em que o parafuso se prende."""
    return 0.85 * tf * d * fu * 1e3 / GAMA


def rasgamento(e: float, fu: float = FU_DA_TELHA) -> float:
    """kN, 10.5.3.2: a chapa da telha de espessura nominal `e`, sem o zinco, com a arruela metálica mínima sob a cabeça."""
    t = e - ZINCO
    return 1.5 * t * min(CABECA + 2 * ARRUELA_MINIMA + t, DWE_MAXIMO) * fu * 1e3 / GAMA


def resistencias(e: float, tf: float, fu: float, d: float, tracao: float = 0.0, ensaio: float | None = None) -> list[Resistencia]:
    """Da menor à maior. `tracao`: a nominal do parafuso, do catálogo; `ensaio`: a nominal da telha em volta dele, no lugar da conta. Zero: não informada, e a linha não sai."""
    saida = [Resistencia(ARRANCA, arrancamento(tf, d, fu), "10.5.3.1")]
    if ensaio is None:
        saida.append(Resistencia(RASGA, rasgamento(e), "10.5.3.2"))
    elif ensaio > 0.0:
        saida.append(Resistencia(RASGA, ensaio / GAMA, "ensaio"))
    if tracao > 0.0:
        saida.append(Resistencia(ROMPE, tracao / GAMA, "10.5.3.3"))
    return sorted(saida, key=lambda r: r.rd)


def largura_por_parafuso(util: float, ondas: int, quantos: int) -> float:
    """m de apoio que o parafuso mais carregado leva: meia distância para cada lado, com a telha vizinha continuando a contagem."""
    com = pr.nas_ondas(ondas, quantos)
    vaos = [b - a for a, b in zip(com, [*com[1:], com[0] + ondas])]
    return max(a + b for a, b in zip(vaos, [vaos[-1], *vaos[:-1]])) / 2 * util / ondas


def reacoes(xs, a: float, b: float) -> np.ndarray:
    """As da viga de EI constante com carga 1 de `a` a `b`, pela equação dos três momentos."""
    n, xs = len(xs), np.asarray(xs)
    if n == 1:
        return np.array([b - a])
    vaos, m = np.diff(xs), np.zeros(n)
    m[0], m[-1] = -(xs[0] - a) ** 2 / 2, -(b - xs[-1]) ** 2 / 2
    if n > 2:
        k = np.diag(2 * (vaos[:-1] + vaos[1:])) + np.diag(vaos[1:-1], 1) + np.diag(vaos[1:-1], -1)
        t = -(vaos[:-1] ** 3 + vaos[1:] ** 3) / 4
        t[0] -= vaos[0] * m[0]
        t[-1] -= vaos[-1] * m[-1]
        m[1:-1] = np.linalg.solve(k, t)
    r = np.zeros(n)
    r[0], r[-1] = xs[0] - a, b - xs[-1]
    r[:-1] += vaos / 2 + np.diff(m) / vaos
    r[1:] += vaos / 2 - np.diff(m) / vaos
    return r


def no_parafuso(pressao: float, reacao: float, largura: float) -> float:
    """kN num parafuso. `pressao`: a de cálculo que tira a telha do apoio, kN/m²; `reacao`: `reacao_da_telha`, m; `largura`: `largura_por_parafuso`."""
    return max(0.0, pressao) * reacao * largura


def conselho(pedem: int | None, governa: str) -> str:
    """Quando não atende. `pedem`: parafusos por telha que servem em todos os apoios; `governa`: o nome da menor resistência."""
    if pedem:
        return f"passe para {pedem} parafusos por telha"
    return f"use {'telha mais grossa' if governa in (RASGA, NA_LUZ) else 'apoio de mesa mais grossa' if governa == ARRANCA else 'parafuso mais resistente'} ou aproxime os apoios"


# --- um caso avulso -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class TelhaAvulsa:
    """A telha, os parafusos e o apoio de um cálculo isolado. `tf` e `fu`: da mesa em que o parafuso se prende; `tracao` e `ensaio`: nominais, zero sem informar."""
    produto: pr.Produto
    variante: pr.Variante
    parafusos: int = pr.POR_TELHA           # por telha em cada apoio
    vaos: int = 2                           # seguidos, por telha
    balanco: float = 0.0                    # m, depois do último apoio
    tf: float = 0.00265                     # m
    fu: float = 400.0                       # MPa
    tracao: float = 0.0                     # kN
    ensaio: float = 0.0                     # kN: no lugar da conta do rasgamento
    gama: float = 1.4                       # do vento

    @property
    def ondas(self) -> int:
        """As baixas de uma telha: o maior número de parafusos dela num apoio."""
        return max(1, round(self.produto.util / self.produto.passo))


@dataclass(frozen=True)
class NoParafuso:
    forca: float                            # kN de cálculo
    aproveitamento: float
    bastam: int | None                      # parafusos por telha, a partir dos de agora; None: nem um em cada onda


def reacao_avulsa(entre: float, vaos: int, balanco: float = 0.0) -> float:
    """m de telha no apoio mais carregado, com `vaos` iguais e um balanço; nunca menos que a faixa dele."""
    apoios = [entre * k for k in range(vaos + 1)]
    r = reacoes(apoios, 0.0, apoios[-1] + balanco)
    return float(max(*r, entre / 2 + balanco, entre if vaos > 1 else 0.0))


def resistencias_da(t: TelhaAvulsa) -> tuple[list[Resistencia], list[str]]:
    """(da menor à maior, o que falta informar)."""
    termica, falta = t.produto.linha == pr.TERMICA, []
    if termica and not t.ensaio:
        falta.append("a resistência da telha termoacústica em volta do parafuso, do ensaio do fabricante")
    if not t.tracao:
        falta.append("a tração do próprio parafuso, do catálogo dele")
    return resistencias(t.variante.e, t.tf, t.fu, pr.diametro_do_parafuso(t.produto), t.tracao, t.ensaio if termica or t.ensaio else None), falta


def verificar(t: TelhaAvulsa, succao: float, entre: float) -> NoParafuso:
    """`succao`: característica, kN/m², positiva quando tira a telha do apoio; `entre`: m entre as terças ou as longarinas."""
    if min(entre, t.tf, t.fu, t.gama) <= 0.0 or min(t.balanco, t.tracao, t.ensaio) < 0.0 or t.vaos < 1 or t.parafusos < 2:
        raise ValueError("os dados da telha e do apoio precisam ser maiores que zero, com ao menos dois parafusos por telha")
    ondas = t.ondas
    reacao, rd = reacao_avulsa(entre, t.vaos, t.balanco), resistencias_da(t)[0][0].rd
    forcas = {n: no_parafuso(t.gama * succao, reacao, largura_por_parafuso(t.produto.util, ondas, n)) for n in range(min(t.parafusos, ondas), ondas + 1)}
    f = next(iter(forcas.values()))
    return NoParafuso(f, f / rd, next((n for n, x in forcas.items() if x <= rd * (1 + 1e-9)), None))
