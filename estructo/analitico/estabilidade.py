"""S.11c: parâmetro de instabilidade α e relatório de estabilidade global por caso de vento (como o PORALF do TQS).
Sem Qt; kN, m.

Parâmetro α (NBR 6118:2023, 15.5.2): α = Htot·√(Nk/(Ecs·Ic)); a estrutura reticulada simétrica é de nós fixos se
α < α1, com α1 = 0,2 + 0,1·n para n ≤ 3 e, para n ≥ 4, 0,6 nas estruturas usuais (associações de pilares-parede e
pórticos), 0,5 só com pórticos e 0,7 só com pilares-parede (critério `alfa1_contraventamento`).
- Htot: do nível mais baixo do edifício (o pavimento mais baixo, «topo da fundação») ao nó mais alto do pórtico.
- Nk: soma das cargas verticais características (PP, permanentes e variáveis), pela soma das reações dos três casos.
- Ecs·Ic do pilar equivalente: o do pilar de seção constante, engastado na base e livre no topo, de altura Htot, que
  sob as mesmas forças horizontais tem o mesmo deslocamento no topo. Roteiro do IBRACON (Estruturas de Concreto Armado,
  vol. 2, 2024, cap. B12, 12.7.5, Exemplo 1): (EI)eq = ΔB/ΔP, com ΔB o deslocamento no topo da barra em balanço de
  rigidez unitária e ΔP o do pórtico sob as forças do caso, com a inércia bruta (conjunto ELS do pórtico, sem os
  redutores de 15.7.3) e o Ecs majorado em 10 % (15.5.1; fator de módulo do pórtico).
- ΔB: força Fi a uma altura ai sobre a base da barra em balanço de altura H dá no topo Fi·ai²·(3H − ai)/(6·EI)
  (fórmula da viga em balanço, Timoshenko & Gere, Mechanics of Materials; a mesma conta do IBRACON, 12.7.5).
- ΔP (hipótese D-369, conservadora): o maior deslocamento, na direção do vento, entre os nós do nível mais alto, menos o
  deslocamento médio dos nós do nível da base. O maior deslocamento dá (EI)eq menor e α maior.

Relatório por caso de vento (colunas do PORALF do TQS V22): CTot (Nk), CHor (soma das forças horizontais), M1 (momento
de tombamento característico), M2 (Σ P·u característico, verticais × 1 e o vento × 1, com a rigidez do processamento) e
γz do caso simples com o majorador γf/γf3 = 1,4/1,1 das ações (15.3.1: γz = 1/(1 − (γf/γf3)·M2/M1), como o TQS lista
no PORALF), e α. Para o dimensionamento valem os γz das combinações (`desaprumo.segunda_ordem_global`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.blocos import cargas as cb

TOL_NIVEL = 0.05                       # m
GAMA_F_SOBRE_GAMA_F3 = 1.4 / 1.1       # 15.3.1: γf = 1,4 com γf3 = 1,1 separado
CONTRAVENTAMENTOS = {"usual (0,6)": 0.6, "só pórticos (0,5)": 0.5, "só pilares-parede (0,7)": 0.7}   # 15.5.2


def alfa1(n: int, contraventamento: str = "usual (0,6)") -> float:
    """α1 (15.5.2): 0,2 + 0,1·n para n ≤ 3; para n ≥ 4, o do tipo de contraventamento."""
    if n < 1:
        raise ValueError("α1: o número de níveis tem de ser pelo menos 1")
    if contraventamento not in CONTRAVENTAMENTOS:
        raise ValueError(f"α1: contraventamento desconhecido: {contraventamento!r}")
    return 0.2 + 0.1 * n if n <= 3 else CONTRAVENTAMENTOS[contraventamento]


def deslocamento_unitario(alturas, forcas, htot: float) -> float:
    """ΔB: deslocamento no topo da barra em balanço de altura htot e EI = 1 sob as forças Fi nas alturas ai (m sobre a
    base): Σ Fi·ai²·(3·htot − ai)/6. Forças abaixo da base (ai ≤ 0) não deslocam o topo."""
    if not htot > 0.0:
        raise ValueError("ΔB: altura total tem de ser positiva")
    total = 0.0
    for a, f in zip(alturas, forcas):
        if a > htot + 1e-9:
            raise ValueError(f"ΔB: força acima do topo ({a:g} m > {htot:g} m)")
        if a > 0.0:
            total += f * a * a * (3.0 * htot - a) / 6.0
    return total


def alfa(htot: float, nk: float, ei_eq: float) -> float:
    """α = Htot·√(Nk/(Ecs·Ic)) (15.5.2)."""
    if not (htot > 0.0 and nk >= 0.0 and ei_eq > 0.0):
        raise ValueError("α: Htot e (EI)eq positivos e Nk não negativo")
    return htot * math.sqrt(nk / ei_eq)


@dataclass(frozen=True)
class Alfa:
    caso: str
    htot: float              # m
    nk: float                # kN
    delta_portico: float     # m, ΔP
    delta_unitario: float    # kN·m³, ΔB (deslocamento × EI)
    ei_eq: float             # kN·m²
    valor: float
    alfa1: float
    n: int

    @property
    def nos_fixos(self) -> bool:
        return self.valor < self.alfa1


@dataclass(frozen=True)
class LinhaEstabilidade:
    """Uma linha do relatório, como o PORALF: caso simples de vento."""
    caso: str
    angulo: float            # graus
    ctot: float              # kN
    chor: float              # kN
    m1: float                # kN·m
    m2: float                # kN·m
    gama_z: float | None
    alfa: Alfa | None
    avisos: tuple[str, ...]


def base_e_topo(snap: ct.AnalysisSnapshot, edificio=None) -> tuple[float, float]:
    """(z0, ztopo): z0 = cota do pavimento mais baixo (ou o nó mais baixo do pórtico); ztopo = o nó mais alto."""
    zs = [n.z for n in snap.nos]
    if not zs:
        raise ValueError("pórtico sem nós")
    z0 = min(p.cota for p in edificio.pavimentos) if edificio is not None and edificio.pavimentos else min(zs)
    return z0, max(zs)


def niveis_acima(edificio) -> int:
    """n de 15.5.2: níveis de barras horizontais acima da base (pisos dos pavimentos acima do mais baixo)."""
    pavs = sorted(edificio.pavimentos, key=lambda p: p.cota)
    return sum(max(int(p.repeticoes), 1) for p in pavs[1:]) or 1


def carga_vertical(resultados: dict[str, ss.ResultadoSnapshot]) -> float:
    """Nk: soma das reações verticais dos casos PP, permanentes e variáveis (característicos), em kN."""
    nk = 0.0
    for caso in dp.CASOS_VERTICAIS:
        r = resultados.get(caso)
        if r is not None:
            nk += sum(v[2] for v in r.reacoes.values())
    return nk


def _forcas_do_caso(snap, caso, d):
    """[(z, F na direção d)] das cargas nodais do caso (o vento é nodal, S.11a)."""
    return [(snap.no(c.no).z, c.forca[0] * d[0] + c.forca[1] * d[1]) for c in snap.cargas_nodais if c.caso == caso]


def alfa_do_caso(snap: ct.AnalysisSnapshot, caso: str, direcao: tuple[float, float], nk: float, z0: float,
                 ztopo: float, n: int, contraventamento: str = "usual (0,6)",
                 resultado_els: ss.ResultadoSnapshot | None = None) -> Alfa:
    """α do caso horizontal (nodal) com o pórtico de rigidez bruta (conjunto ELS). `resultado_els`: o caso já resolvido
    no ELS; sem ele, resolve aqui uma cópia do snapshot com o caso no conjunto ELS."""
    if resultado_els is None:
        casos = tuple(replace(k, conjunto_id="ELS") if k.id == caso else k for k in snap.casos)
        resultado_els = ss.resolver_snapshot(replace(snap, casos=casos), caso)
    forcas = _forcas_do_caso(snap, caso, direcao)
    htot = ztopo - z0
    db = deslocamento_unitario([z - z0 for z, _f in forcas], [f for _z, f in forcas], htot)
    u = resultado_els.deslocamentos

    def proj(no_id):
        v = u[no_id]
        return v[0] * direcao[0] + v[1] * direcao[1]
    topo = [proj(nd.id) for nd in snap.nos if abs(nd.z - ztopo) < TOL_NIVEL and nd.id in u]
    base = [proj(nd.id) for nd in snap.nos if abs(nd.z - z0) < TOL_NIVEL and nd.id in u]
    if not topo:
        raise ValueError(f"α: nenhum nó com deslocamento no nível do topo (z = {ztopo:g} m)")
    dp_ = max(topo) - (sum(base) / len(base) if base else 0.0)       # D-369: o maior do topo
    if not dp_ > 0.0:
        raise ValueError(f"α: deslocamento do topo não positivo no caso {caso!r}")
    ei = db / dp_
    return Alfa(caso, htot, nk, dp_, db, ei, alfa(htot, nk, ei), alfa1(n, contraventamento), n)


def relatorio(projeto, edificio, snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot],
              contraventamento: str | None = None) -> list[LinhaEstabilidade]:
    """Uma linha por caso de vento do snapshot (S.11a), com CTot, CHor, M1, M2, γz do caso simples e α. `resultados`:
    os do processamento (verticais e vento com a rigidez de ELU)."""
    if contraventamento is None:
        from estructo import criterios as cr
        contraventamento = cr.valor_efetivo("alfa1_contraventamento", projeto.criterios, edificio.norma,
                                            edificio=edificio.id).valor
    z0, ztopo = base_e_topo(snap, edificio)
    n = niveis_acima(edificio)
    nk = carga_vertical(resultados)
    verticais = [c for c in dp.CASOS_VERTICAIS if c in resultados]
    linhas = []
    for k in snap.casos:
        if k.tipo != cb.VENTO:
            continue
        forcas = [c.forca for c in snap.cargas_nodais if c.caso == k.id]
        hx, hy = sum(f[0] for f in forcas), sum(f[1] for f in forcas)
        h = math.hypot(hx, hy)
        if h < 1e-12:
            linhas.append(LinhaEstabilidade(k.id, 0.0, nk, 0.0, 0.0, 0.0, None, None,
                                            ("S11-SEM-HORIZONTAL: caso de vento com resultante nula",)))
            continue
        d = (hx / h, hy / h)
        angulo = math.degrees(math.atan2(d[1], d[0])) % 360.0
        avisos = []
        comb = cm.CombinacaoAnalise(f"Estabilidade {k.id}", cb.ELU, tuple((c, 1.0) for c in verticais) + ((k.id, 1.0),))
        g = dp.gama_z(snap, resultados, comb)
        avisos += list(g.avisos)
        gz = None
        if g.m1 > dp.M1_MINIMO:
            r = GAMA_F_SOBRE_GAMA_F3 * g.delta_m / g.m1
            gz = 1.0 / (1.0 - r) if r < 1.0 else None
            if gz is None:
                avisos.append("S11-INSTAVEL: (γf/γf3)·M2/M1 ≥ 1, estrutura instável na análise de 1ª ordem")
        try:
            a = alfa_do_caso(snap, k.id, d, nk, z0, ztopo, n, contraventamento)
        except ValueError as erro:
            a, avisos = None, avisos + [f"S11-ALFA: {erro}"]
        linhas.append(LinhaEstabilidade(k.id, angulo, nk, h, g.m1, g.delta_m, gz, a, tuple(avisos)))
    return linhas


__all__ = ["Alfa", "CONTRAVENTAMENTOS", "GAMA_F_SOBRE_GAMA_F3", "LinhaEstabilidade", "alfa", "alfa1", "alfa_do_caso",
           "base_e_topo", "carga_vertical", "deslocamento_unitario", "niveis_acima", "relatorio"]
