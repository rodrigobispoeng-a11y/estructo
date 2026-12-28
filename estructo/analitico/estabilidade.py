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
de tombamento característico), M2 (Σ P·u característico: as verticais × 1 vezes o deslocamento horizontal do vento × 1,
com a rigidez do processamento; o deslocamento das próprias verticais fica para o FAVt, como no TQS) e γz do caso
simples com o majorador γf/γf3 = 1,4/1,1 das ações (15.3.1: γz = 1/(1 − (γf/γf3)·M2/M1), como o TQS lista no PORALF),
e α. Para o dimensionamento valem os γz das combinações (`desaprumo.segunda_ordem_global`).

Relatório por combinação de ELU com vento (S.11c2, D-370), como a tabela de FAVt do PORALF:
- CTot, CHor, M1 e M2 característicos da combinação: verticais × 1 e o vento × ψ (o fator do vento na combinação
  dividido pelo γf das ações variáveis, critério `gama_f`).
- M2 = Σ P·u com u = ψ·u_vento + Σ r·u_vertical: as frações r do deslocamento horizontal das cargas verticais são
  critérios (`favt_deslocamento_pp`, `_permanente`, `_variavel`; padrões 0,5, 0,75 e 1, os dois primeiros do TQS).
- FAVt = máx(γz do caso de vento; 1/(1 − (γf/γf3)·M2/M1)): o deslocamento das verticais só agrava (hipótese D-370,
  conservadora; é o que a listagem do TQS mostra, conferida na pasta privada).
- γz de dimensionamento: o da combinação de cálculo (15.5.3, `desaprumo.gama_z`) e o fator dos horizontais que o
  processamento aplica (`desaprumo.fator_global`, 15.7.2). O FAVt é indicador; o dimensionamento usa o γz.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import sobrecarga_reduzida as sr
from estructo.analitico.estabilidade_limites import NBR_6118, LimitesDeslocamento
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
    rigidez: str = "inércia bruta, 1,1·Ecs, 15.5.1"      # a do pórtico do ΔP (D-2602)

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
    fator_u: float = 1.0     # D-2600: o que multiplica os deslocamentos no M2 (`desaprumo.fator_modulo_tf_tqs`)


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


VERTICAIS = (cb.PERMANENTE, cb.VARIAVEL, cb.MISTO)


def tipo_do_caso(k: ct.CasoAnalise) -> str:
    return k.tipo or cm.TIPO_DO_CASO.get(k.id, "")


def casos_verticais(snap: ct.AnalysisSnapshot) -> list[str]:
    """Casos verticais do snapshot: permanentes e variáveis (fixos e do usuário, D-469) sem carga só horizontal."""
    hor = dp.horizontais(snap, [k.id for k in snap.casos])
    return [k.id for k in snap.casos if k.id not in hor and tipo_do_caso(k) in VERTICAIS]


def carga_vertical(resultados: dict[str, ss.ResultadoSnapshot], casos=dp.CASOS_VERTICAIS) -> float:
    """Nk: soma das reações verticais dos casos (característicos; padrão PP, permanentes e variáveis), em kN."""
    nk = 0.0
    for caso in casos:
        r = resultados.get(caso)
        if r is not None:
            nk += sum(v[2] for v in r.reacoes.values())
    return nk


def gama_z_do_caso(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], caso: str,
                   verticais) -> tuple[dp.GamaZ, float | None, list[str]]:
    """(γz do desaprumo, valor com γf/γf3, avisos) do caso simples de vento: cargas verticais × 1 e o vento × 1,
    deslocamentos só do vento × 1 (o M2 do PORALF)."""
    comb = cm.CombinacaoAnalise(f"Estabilidade {caso}", cb.ELU, tuple((c, 1.0) for c in verticais) + ((caso, 1.0),))
    g = dp.gama_z(snap, resultados, comb, deslocamentos=replace(comb, parcelas=((caso, 1.0),)))
    avisos = list(g.avisos)
    if g.m1 <= dp.M1_MINIMO:
        return g, None, avisos
    r = GAMA_F_SOBRE_GAMA_F3 * g.delta_m / g.m1
    if r >= 1.0:
        avisos.append("S11-INSTAVEL: (γf/γf3)·M2/M1 ≥ 1, estrutura instável na análise de 1ª ordem")
        return g, None, avisos
    return g, 1.0 / (1.0 - r), avisos


def _forcas_do_caso(snap, caso, d):
    """[(z, F na direção d)] das cargas nodais do caso (o vento é nodal, S.11a)."""
    return [(snap.no(c.no).z, c.forca[0] * d[0] + c.forca[1] * d[1]) for c in snap.cargas_nodais if c.caso == caso]


def alfa_do_caso(snap: ct.AnalysisSnapshot, caso: str, direcao: tuple[float, float], nk: float, z0: float,
                 ztopo: float, n: int, contraventamento: str = "usual (0,6)",
                 resultado_els: ss.ResultadoSnapshot | None = None, resultado_elu: ss.ResultadoSnapshot | None = None) -> Alfa:
    """α do caso horizontal (nodal) com o pórtico de rigidez bruta (conjunto ELS). `resultado_els`: o caso já resolvido
    no ELS; sem ele, resolve aqui uma cópia do snapshot com o caso no conjunto ELS. `resultado_elu` (D-2602, critério
    `alfa_rigidez_reduzida`): o caso com a rigidez de ELU (15.7.3) no lugar da bruta, com o módulo da D-2600."""
    if resultado_elu is not None:
        resultado_els = resultado_elu
    elif resultado_els is None:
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
    if resultado_elu is not None:
        dp_ *= dp.fator_modulo_tf_tqs(snap)
    if not dp_ > 0.0:
        raise ValueError(f"α: deslocamento do topo não positivo no caso {caso!r}")
    ei = db / dp_
    return Alfa(caso, htot, nk, dp_, db, ei, alfa(htot, nk, ei), alfa1(n, contraventamento), n,
                *(("rigidez reduzida de ELU, 15.7.3, como o γz",) if resultado_elu is not None else ()))


def relatorio(projeto, edificio, snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot],
              contraventamento: str | None = None) -> list[LinhaEstabilidade]:
    """Uma linha por caso de vento do snapshot (S.11a), com CTot, CHor, M1, M2, γz do caso simples e α. `resultados`:
    os do processamento (verticais e vento com a rigidez de ELU)."""
    if contraventamento is None:
        from estructo import criterios as cr
        contraventamento = cr.valor_efetivo("alfa1_contraventamento", projeto.criterios, edificio.norma,
                                            edificio=edificio.id).valor
    from estructo import criterios as crit
    reduzida = crit.valor_efetivo("alfa_rigidez_reduzida", projeto.criterios, edificio.norma, edificio=edificio.id).valor >= 0.5
    z0, ztopo = base_e_topo(snap, edificio)
    n = niveis_acima(edificio)
    verticais = [c for c in casos_verticais(snap) if c in resultados]
    nk = carga_vertical(resultados, verticais)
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
        g, gz, avisos = gama_z_do_caso(snap, resultados, k.id, verticais)
        try:
            a = alfa_do_caso(snap, k.id, d, nk, z0, ztopo, n, contraventamento,
                             resultado_elu=resultados[k.id] if reduzida else None)
        except ValueError as erro:
            a, avisos = None, avisos + [f"S11-ALFA: {erro}"]
        linhas.append(LinhaEstabilidade(k.id, angulo, nk, h, g.m1, g.delta_m, gz, a, tuple(avisos),
                                        dp.fator_modulo_tf_tqs(snap)))
    return linhas


def gama_z_por_pisos(cotas, forcas_horizontais, cargas_verticais, deslocamentos,
                     z0: float = 0.0) -> tuple[float, float, float | None]:
    """(M1,tot,d, ΔMtot,d, γz) na forma tabular por piso (NBR 6118, 15.5.3; IBRACON vol. 2, 12.7.6): M1 = Σ Fd·(z − z0),
    ΔM = Σ Pd·u, com as forças e as cargas de cálculo de cada piso e o deslocamento horizontal do piso na direção do
    vento; γz = 1/(1 − ΔM/M1), None se M1 quase nulo ou ΔM ≥ M1. É a mesma conta do `desaprumo.gama_z` com as cargas
    concentradas nos pisos; serve de resumo por piso e de conferência com o livro."""
    listas = [list(x) for x in (cotas, forcas_horizontais, cargas_verticais, deslocamentos)]
    if len({len(x) for x in listas}) != 1:
        raise ValueError("γz por pisos: as listas precisam ter o mesmo tamanho")
    dados = list(zip(*listas))
    m1 = sum(f * (z - z0) for z, f, _p, _u in dados)
    dm = sum(p * u for _z, _f, p, u in dados)
    if m1 <= dp.M1_MINIMO or dm >= m1:
        return m1, dm, None
    return m1, dm, 1.0 / (1.0 - dm / m1)


# --- S.11d: deslocamentos horizontais no ELS (NBR 6118:2023, 13.3, Tabela 13.3) ---
PSI1_VENTO = cb.PSI_PADRAO[cb.VENTO][1]        # 0,3: combinação frequente do vento (Tabela 11.2, citada na 13.3)
TOL_COLUNA = 0.01            # m: nós de pisos vizinhos na mesma prumada (mesmo x, y)


@dataclass(frozen=True)
class PisoDeslocamento:
    cota: float              # m
    altura: float            # hi, m (do piso de baixo, ou de z0, até este)
    deslocamento: float      # m, na direção do vento
    relativo: float          # m, em relação ao piso de baixo (na mesma prumada no pórtico)
    limite: float            # hi/850
    ok: bool


@dataclass(frozen=True)
class VerificacaoDeslocamentos:
    pisos: tuple[PisoDeslocamento, ...]
    htot: float
    topo: float
    limite_topo: float       # H/1700
    ok_topo: bool
    limites: LimitesDeslocamento = NBR_6118

    @property
    def ok(self) -> bool:
        return self.ok_topo and all(p.ok for p in self.pisos)


def verificar_deslocamentos(cotas, deslocamentos, z0: float = 0.0, relativos=None,
                            limites: LimitesDeslocamento = NBR_6118) -> VerificacaoDeslocamentos:
    """Limites de 13.3 (Tabela 13.3) por piso: |relativo| ≤ hi/850 e, no topo, |d| ≤ H/1700 com H = cota do último piso
    − z0 (IBRACON vol. 2, 12.7.7); d do topo = o maior em módulo entre os pisos (D-371). `relativos`: os deslocamentos entre pisos já tirados do pórtico por prumada; sem
    eles, a diferença entre os deslocamentos dos pisos (o da base, z0, é nulo). `limites`: os do pré-moldado (PRE.7) no lugar deles."""
    cotas, ds = [float(z) for z in cotas], [float(d) for d in deslocamentos]
    if len(cotas) != len(ds) or not cotas or (relativos is not None and len(relativos) != len(cotas)):
        raise ValueError("deslocamentos por pisos: as listas precisam ter o mesmo tamanho, não vazias")
    pisos, abaixo, d_abaixo = [], float(z0), 0.0
    for i, (z, d) in enumerate(zip(cotas, ds)):
        h = z - abaixo
        if h <= 1e-9:
            raise ValueError(f"deslocamentos por pisos: cotas fora de ordem ({z:g} m)")
        rel = float(relativos[i]) if relativos is not None else d - d_abaixo
        lim = h / limites.piso
        pisos.append(PisoDeslocamento(z, h, d, rel, lim, abs(rel) <= lim * (1 + 1e-9)))
        abaixo, d_abaixo = z, d
    htot = cotas[-1] - z0
    lim_topo = htot / limites.topo
    # D-371 (hipótese 6, conservadora): o «topo» é o maior deslocamento entre os pisos; num último nível pequeno
    # (caixa d'água, casa de máquinas) o piso de baixo pode deslocar mais que ele
    topo = max(ds, key=abs)
    return VerificacaoDeslocamentos(tuple(pisos), htot, topo, lim_topo, abs(topo) <= lim_topo * (1 + 1e-9), limites)


@dataclass(frozen=True)
class DeslocamentosEls:
    """Deslocamentos de serviço de um caso de vento (S.11d): pórtico de rigidez bruta (conjunto ELS), E = fator·Ecs e o
    vento × ψ1."""
    caso: str
    direcao: tuple[float, float]
    psi1: float
    fator_modulo: float
    verificacao: VerificacaoDeslocamentos
    avisos: tuple[str, ...] = ()
    fator_u: float = 1.0                # D-2603: o que multiplica os deslocamentos (`hiperestatico.fator_modulo_servico`)


def deslocamentos_els(snap: ct.AnalysisSnapshot, caso: str, direcao: tuple[float, float], z0: float,
                      psi1: float = PSI1_VENTO, fator_modulo: float = 1.0,
                      fator_u: float = 1.0, limites: LimitesDeslocamento = NBR_6118) -> DeslocamentosEls:
    """Deslocamentos horizontais do caso de vento `caso` (nodal, S.11a) no ELS, 13.3: o caso resolvido no conjunto ELS
    (inércia bruta, sem os redutores de 15.7.3) com o módulo E = fator_modulo·Ecs em todos os materiais (critério
    `els_fator_modulo`, padrão 1 = Ecs, 14.5.2 e IBRACON 12.7.7; 1,1 nos importados do TQS, D-2603) e multiplicado por ψ1
    (combinação frequente, só o vento) e por `fator_u` (o módulo em tf/m² a 10 kN por tf, D-2603).
    Pisos: as cotas das forças nodais do caso. O deslocamento do piso é o maior, na direção do vento, entre os nós do
    nível (como o ΔP do α, D-369); o relativo é o maior em módulo entre os nós da mesma prumada (x, y a 1 cm) do piso e
    do de baixo (z0: a base); sem prumada comum, a diferença dos deslocamentos dos pisos."""
    materiais = tuple(replace(m, fator_e=float(fator_modulo)) for m in snap.materiais)
    casos = tuple(replace(k, conjunto_id="ELS") for k in snap.casos if k.id == caso)
    if not casos:
        raise ValueError(f"deslocamentos de ELS: caso {caso!r} não está no snapshot")
    s = ct.com_hash(replace(snap, materiais=materiais, casos=casos))
    u = ss.resolver_snapshot(s, caso).deslocamentos
    cotas = sorted({round(snap.no(c.no).z, 6) for c in snap.cargas_nodais if c.caso == caso
                    and snap.no(c.no).z > z0 + TOL_NIVEL})
    if not cotas:
        raise ValueError(f"deslocamentos de ELS: o caso {caso!r} não tem forças nodais acima da base")

    def nivel(z):
        k = fator_u * psi1
        return {(round(n.x / TOL_COLUNA), round(n.y / TOL_COLUNA)): k * (u[n.id][0] * direcao[0] + u[n.id][1] * direcao[1])
                for n in snap.nos if abs(n.z - z) < TOL_NIVEL and n.id in u}
    avisos, ds, rels = [], [], []
    baixo = nivel(z0)
    for z in cotas:
        aqui = nivel(z)
        if not aqui:
            raise ValueError(f"deslocamentos de ELS: nenhum nó com deslocamento no nível {z:g} m")
        d = max(aqui.values())
        comuns = [aqui[k] - baixo[k] for k in aqui.keys() & baixo.keys()]
        if comuns:
            rels.append(max(comuns, key=abs))
        else:
            rels.append(d - (max(baixo.values()) if baixo else 0.0))
            avisos.append(f"S11-ELS-PRUMADA: {z:g} m sem nó na mesma prumada no piso de baixo; relativo entre os máximos")
        ds.append(d)
        baixo = aqui
    return DeslocamentosEls(caso, direcao, float(psi1), float(fator_modulo),
                            verificar_deslocamentos(cotas, ds, z0, rels, limites), tuple(avisos), float(fator_u))


# D-370 (critérios favt_deslocamento_*); D-2458: o empuxo de terra inteiro, como no M2 das combinações do PORALF
FRACOES_PADRAO = {"PP": 0.5, "Permanente": 0.75, "Variável": 1.0, "Empuxo": 1.0}


@dataclass(frozen=True)
class LinhaCombinacao:
    """Uma linha da tabela de FAVt: combinação de ELU com um caso de vento (S.11c2)."""
    combinacao: str
    regra: str                 # a combinação por extenso (`combinacoes.explicar`)
    caso_vento: str
    angulo: float              # graus
    psi_vento: float
    fator_vento: float         # o fator do vento na combinação de cálculo (γf·ψ)
    gama_q: float
    ctot: float                # kN (verticais × 1)
    chor: float                # kN (vento × ψ)
    m1: float                  # kN·m, característico
    m2: float                  # kN·m, característico, com as frações do deslocamento das verticais
    fracoes: tuple[tuple[str, float], ...]
    gama_z_caso: float | None
    favt: float | None
    gama_z: float | None       # da combinação de cálculo (o do dimensionamento)
    m1_d: float                # kN·m
    delta_m_d: float           # kN·m
    fator: float | None        # fator dos horizontais no dimensionamento (15.7.2)
    limite_nos_fixos: float
    alfa: Alfa | None
    avisos: tuple[str, ...]
    rm2m1: float | None = None          # S.11e: P-Δ em dois passos (ADR-0015), quando o critério manda calcular
    fator_u: float = 1.0                # D-2600: o que multiplica os deslocamentos no M2 e no ΔM
    multiplicador: str = "0,95·γz"      # ou «γz», no pré-moldado com o critério da NBR 9062 (PRE.7)


def _fracao(snap, caso, fracoes, empuxos=frozenset()) -> float:
    """Fração do deslocamento horizontal do caso vertical no M2; `empuxos`: os casos de `desaprumo.empuxos` (D-2458)."""
    if caso in empuxos:                     # «Empuxo», «Empuxo 2»… (pela origem das cargas)
        return fracoes["Empuxo"]
    if caso in fracoes:
        return fracoes[caso]
    k = next((x for x in snap.casos if x.id == caso), None)
    t = tipo_do_caso(k) if k is not None else ""
    # o caso misto (permanente + variável, não separável) leva a fração da variável: a maior no padrão (conservador)
    return fracoes["Variável"] if t in (cb.VARIAVEL, cb.MISTO) else fracoes["Permanente"]


def relatorio_combinacoes(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], combs,
                          gama_q: float, fracoes: dict[str, float] | None = None, limite_nos_fixos: float = 1.1,
                          alfas: dict[str, Alfa] | None = None, gamas: dict[str, dp.GamaZ] | None = None,
                          agrupar: bool = False) -> list[LinhaCombinacao]:
    """Uma linha por combinação de ELU com um caso de vento e nenhuma outra ação horizontal (ver o cabeçalho; as com
    desaprumo ficam de fora, como no PORALF). `gama_q`: γf das ações variáveis (o ψ do vento é o fator dele na
    combinação sobre `gama_q`); `alfas`: o α de cada caso de vento (`relatorio`); `gamas`: os γz de dimensionamento já
    calculados ({combinação: GamaZ}, `desaprumo.segunda_ordem_global`). `agrupar`: uma linha por caso de vento, ψ e
    verticais (o FAVt é o mesmo), com a combinação de maior γz de dimensionamento (a governante; não aplicável
    primeiro)."""
    fracoes = {**FRACOES_PADRAO, **(fracoes or {})}
    if not gama_q > 0.0:
        raise ValueError("FAVt: γf das ações variáveis tem de ser positivo")
    cache: dict[str, tuple] = {}
    linhas = []
    grupos: dict[tuple, int] = {}
    for c in combs:
        f = favt_da_combinacao(snap, resultados, c, gama_q, fracoes, cache)
        if f is None:
            continue
        caso, psi, fv, vert, fr, gk, gz_caso, favt, avisos = f
        gd = (gamas or {}).get(c.nome) or dp.gama_z(snap, resultados, c)
        avisos += [a for a in gd.avisos if a not in avisos]
        forcas = [x.forca for x in snap.cargas_nodais if x.caso == caso]
        hx, hy = sum(f[0] for f in forcas), sum(f[1] for f in forcas)
        angulo = math.degrees(math.atan2(hy, hx)) % 360.0 if math.hypot(hx, hy) > 1e-12 else 0.0
        ln = LinhaCombinacao(
            c.nome, cm.explicar(c), caso, angulo, psi, fv, gama_q, carga_vertical(resultados, vert),
            psi * math.hypot(hx, hy), gk.m1, gk.delta_m, fr, gz_caso, favt, gd.valor, gd.m1, gd.delta_m,
            dp.fator_global(gd, limite_nos_fixos, dp.gama_z_inteiro_acima(snap)), limite_nos_fixos, (alfas or {}).get(caso), tuple(avisos),
            fator_u=dp.fator_modulo_tf_tqs(snap),
            multiplicador=dp.nome_do_multiplicador(gd.valor or 0.0, dp.gama_z_inteiro_acima(snap)))
        if not agrupar:
            linhas.append(ln)
            continue
        chave = (caso, round(psi, 9), tuple(vert))
        i = grupos.get(chave)
        if i is None:
            grupos[chave] = len(linhas)
            linhas.append(ln)
        elif _pior(ln.gama_z) > _pior(linhas[i].gama_z):
            linhas[i] = ln
    return linhas


def favt_da_combinacao(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], c, gama_q: float,
                       fracoes: dict[str, float] | None = None, cache: dict | None = None):
    """O FAVt da combinação de ELU com UM caso de vento e nenhuma outra ação horizontal (S.11c2, D-370), ou None (outra
    combinação). Devolve (caso de vento, ψ, fator do vento, verticais, frações, γz característico com as frações,
    γz do caso simples, FAVt ou None, avisos). Como o PORALF do TQS: cargas verticais × 1 e o vento × ψ; o deslocamento
    das verticais entra pelas frações (`favt_deslocamento_*`); FAVt = máx(γz do caso simples; 1/(1 − (γf/γf3)·M2/M1)),
    o que deixa de fora o deslocamento das verticais quando ele alivia. `cache`: {caso: γz do caso} entre chamadas."""
    fracoes = {**FRACOES_PADRAO, **(fracoes or {})}
    if c.finalidade != cb.ELU:
        return None
    cache = {} if cache is None else cache
    if "" not in cache:                     # os conjuntos de casos do snapshot, uma vez por cache
        ventos = {k.id for k in snap.casos if k.tipo == cb.VENTO}
        outras = dp.horizontais(snap, [k.id for k in snap.casos]) - ventos
        cache[""] = (ventos, outras, [x for x in casos_verticais(snap) if x in resultados],
                     frozenset(dp.empuxos(snap, [k.id for k in snap.casos])))
    ventos, outras, todas, emp = cache[""]
    if any(n in outras and f for n, f in c.parcelas):
        return None
    vs = [(n, f) for n, f in c.parcelas if n in ventos and f > 0.0]
    if len(vs) != 1:
        return None
    verticais = set(todas)
    caso, fv = vs[0]
    psi = fv / gama_q
    # D-2601: nas combinações de pilares e fundações a «Variável reduzida» (D-2079) está no lugar da «Variável»; o M2 leva
    # a carga inteira, como o PORALF do TQS (CTot igual em todas as combinações). Sem isto a variável sumia do M2
    inteira = {sr.CASO: sr.ORIGINAL}
    vert = [n for n, f in ((inteira.get(n, n), f) for n, f in c.parcelas) if n in verticais and f > 0.0 and n in resultados]
    if caso not in cache:
        cache[caso] = gama_z_do_caso(snap, resultados, caso, todas)      # o mesmo do relatório por caso
    _g0, gz_caso, av_caso = cache[caso]
    cargas = cm.CombinacaoAnalise(f"FAVt {c.nome}", cb.ELU, tuple((n, 1.0) for n in vert) + ((caso, psi),))
    fr = tuple((n, _fracao(snap, n, fracoes, emp)) for n in vert)
    desl = replace(cargas, parcelas=fr + ((caso, psi),))
    # o FAVt só depende do caso, do ψ, das verticais e das frações (γg favorável ou desfavorável dão o mesmo): uma conta
    chave = (caso, round(psi, 9), tuple(vert), fr)
    gk = cache.get(chave)
    if gk is None:
        if caso in dp.horizontais(snap, [caso]):
            gk = _favt_por_partes(snap, resultados, caso, psi, todas, tuple(vert), fr, cache)
        else:                               # vento com carga vertical: a conta inteira
            gk = dp.gama_z(snap, resultados, cargas, deslocamentos=desl)
        cache[chave] = gk
    gk = replace(gk, combinacao=cargas.nome)
    avisos = list(av_caso)
    favt = None
    if gz_caso is not None and gk.m1 > dp.M1_MINIMO:
        r = GAMA_F_SOBRE_GAMA_F3 * gk.delta_m / gk.m1
        if r < 1.0:
            favt = max(gz_caso, 1.0 / (1.0 - r))
        else:
            avisos.append("S11-FAVT-INSTAVEL: (γf/γf3)·M2/M1 ≥ 1 com o deslocamento das verticais")
    return caso, psi, fv, vert, fr, gk, gz_caso, favt, avisos


def _favt_por_partes(snap, resultados, caso, psi, todas, vert, fr, cache) -> dp.GamaZ:
    """O γz característico do FAVt por superposição (D-2623): M1 = ψ·M1 do vento e M2 = ψ·M2 do deslocamento do vento +
    M2 do deslocamento das verticais (frações `fr`), com as verticais × 1 nos dois. O deslocamento é linear nos casos e
    o M2 das verticais, linear na direção: duas direções de vento bastam para todas (as outras saem por projeção)."""
    if vert == tuple(todas):
        gv = cache[caso][0]                                # o caso simples: as mesmas verticais × 1
    else:
        gv = cache.get(("vento", caso, vert))
        if gv is None:
            gv = cache[("vento", caso, vert)] = gama_z_do_caso(snap, resultados, caso, vert)[0]
    if gv.direcao == (0.0, 0.0):                           # vento sem resultante: nada tomba
        return gv
    base = cache.setdefault(("verticais", vert, fr), [])   # [(direção, M2)] já calculados
    d = gv.direcao
    m2 = _projetado(base, d)
    if m2 is None:
        c = cm.CombinacaoAnalise("FAVt verticais", cb.ELU, tuple((n, 1.0) for n in vert) + ((caso, 1.0),))
        m2 = dp.gama_z(snap, resultados, c, deslocamentos=replace(c, parcelas=fr)).delta_m if fr else 0.0
        base.append((d, m2))
    m1, dm = psi * gv.m1, psi * gv.delta_m + m2
    return replace(gv, m1=m1, delta_m=dm, valor=1.0 / (1.0 - dm / m1) if m1 > dp.M1_MINIMO and dm < m1 else None)


def _projetado(base, d) -> float | None:
    """M2 na direção `d` pelos já calculados: na mesma reta, ±; com duas direções independentes, a combinação linear."""
    for (x, y), m in base:
        if abs(x * d[1] - y * d[0]) < 1e-9:
            return m if x * d[0] + y * d[1] > 0.0 else -m
    if len(base) < 2:
        return None
    ((x1, y1), m1), ((x2, y2), m2) = base[:2]
    det = x1 * y2 - y1 * x2
    if abs(det) < 0.1:
        return None                                        # quase paralelas: calcula a direção pedida
    return (m1 * (d[0] * y2 - d[1] * x2) + m2 * (d[1] * x1 - d[0] * y1)) / det


def favt_do_projeto(projeto, edificio, snap, resultados, cache: dict | None = None):
    """D-1711: a função {combinação → FAVt} que a 2ª ordem global do dimensionamento usa (`desaprumo.segunda_ordem_global`,
    parâmetro `favt`), com o γf das variáveis e as frações dos critérios; None com o critério `gama_z_favt` desligado.
    `cache`: o de `cache_do_portico`, para vigas, pilares e fundações do mesmo pórtico não repetirem a conta."""
    from estructo import criterios as cr
    if cr.valor_efetivo("gama_z_favt", projeto.criterios, edificio.norma, edificio=edificio.id).valor < 0.5:
        return None
    coef, _psi = cm.coeficientes_do_projeto(projeto, edificio)
    fracoes = fracoes_do_projeto(projeto, edificio)
    cache = {} if cache is None else cache

    def favt(c):
        f = favt_da_combinacao(snap, resultados, c, coef.gama_q, fracoes, cache)
        return None if f is None else (f[7], tuple(f[8]))
    return favt


CACHE_FAVT = "favt_dos_porticos"       # no `PorticoResolvido`: {pórtico: cache do FAVt}


def cache_do_portico(portico, qual: str = "") -> dict | None:
    """O cache do FAVt do pórtico resolvido (`qual`: "" o principal, "enrijecido" ou "vtn"), guardado nele. O dos outros
    dois começa com o que é do vento (os horizontais são os mesmos casos nos três). None na tupla simples (testes)."""
    todos = getattr(portico, CACHE_FAVT, None)
    if todos is None:
        todos = {}
        try:
            setattr(portico, CACHE_FAVT, todos)
        except AttributeError:
            return None
    if qual not in todos:
        do_vento = {k: v for k, v in todos.get("", {}).items()
                    if not isinstance(k, tuple) or k[0] == "vento"} if qual else {}
        todos[qual] = do_vento
    return todos[qual]


def favt_do_auxiliar(projeto, edificio, portico, qual: str):
    """D-2623: a função {combinação → FAVt} do pórtico `qual` ("enrijecido" ou "vtn") do pórtico resolvido, com o
    deslocamento das verticais dele, como o PORALF do TQS, que dá um FAVt por combinação dos casos principais (transição ×
    MULETR) e outro por combinação do VTN. None sem o pórtico, sem o FAVt (`gama_z_favt`) ou com o critério
    `favt_por_portico` desligado (o do principal nos três)."""
    from estructo import criterios as cr
    par = getattr(portico, qual, None)
    if par is None or cr.valor_efetivo("favt_por_portico", projeto.criterios, edificio.norma,
                                       edificio=edificio.id).valor < 0.5:
        return None
    return favt_do_projeto(projeto, edificio, par[0], par[1], cache=cache_do_portico(portico, qual))


def _pior(gz: float | None) -> float:
    return math.inf if gz is None else gz


@dataclass(frozen=True)
class RelatorioEstabilidade:
    """O relatório de estabilidade global do edifício (S.11c2): casos de vento, combinações e o resumo."""
    casos: tuple[LinhaEstabilidade, ...]
    combinacoes: tuple[LinhaCombinacao, ...]
    no_dimensionamento: bool           # critério `analise_acoes_horizontais` (D-368)
    limite_nos_fixos: float
    maior_gama_z: tuple[str, float | None] | None     # (combinação, γz) de dimensionamento, todas as de ELU
    avisos: tuple[str, ...]
    deslocamentos: tuple[DeslocamentosEls, ...] = ()   # S.11d: um por caso de vento
    dinamica: object | None = None      # DIN.1: `dinamica_vento.DinamicaDoVento`, com o critério ligado


def fracoes_do_projeto(projeto, edificio) -> dict[str, float]:
    from estructo import criterios as cr

    def v(chave):
        return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    return {"PP": v("favt_deslocamento_pp"), "Permanente": v("favt_deslocamento_permanente"),
            "Variável": v("favt_deslocamento_variavel"), "Empuxo": v("favt_deslocamento_empuxo")}


def do_edificio(projeto, edificio, transferido=None) -> RelatorioEstabilidade:
    """O relatório do edifício: pórtico com as cargas e a transferência das grelhas (como `portico_resolvido` do
    processamento), desaprumo e vento sempre (o relatório é indicador; se entram no dimensionamento é o critério
    `analise_acoes_horizontais`, D-368), casos resolvidos e combinações dos critérios. Pode levar minutos: chamar fora
    da linha da interface. `transferido` (IU.F13): o `PorticoResolvido.transferido` do mesmo modelo (o pórtico
    carregado e transferido que o global ou o visualizador já resolveram), para não refazer as grelhas."""
    from estructo.analitico import cargas, portico, transferencia
    from estructo.analitico import vento as vt
    avisos: list[str] = []
    if transferido is not None:
        snap, falha = transferido
        if falha is not None:
            avisos.append(f"estabilidade sem a transferência das grelhas ({falha[:120]})")
        else:
            avisos += transferencia.avisos_de_fora(edificio, snap, "estabilidade")       # VI.10d3a
    else:
        snap = cargas.carregar_portico(projeto, edificio, portico.gerar(projeto, edificio))
        if snap.erros:
            raise ValueError(f"o pórtico não monta ({snap.erros[0].mensagem}, {snap.erros[0].codigo})")
        try:
            snap = transferencia.transferir_edificio(projeto, edificio, snap).portico
            avisos += transferencia.avisos_de_fora(edificio, snap, "estabilidade")       # VI.10d3a
        except Exception as erro:              # grelha que não transfere: segue com as cargas diretas, avisado
            avisos.append(f"estabilidade sem a transferência das grelhas ({str(erro)[:120]})")
        from estructo.analitico import molas_blocos
        snap, av = molas_blocos.refeitas(projeto, edificio, snap, "estabilidade")             # como no `portico_resolvido`
        avisos += av
    casos, av = vt.casos_do_edificio(projeto, edificio)
    avisos += av
    from estructo.analitico import dinamica_vento as dv
    dinamica, casos, av = dv.do_projeto(projeto, edificio, snap, casos)          # DIN.1 a DIN.3: só com o critério
    avisos += av
    if not casos:
        avisos.append("S11-SEM-VENTO: o edifício não tem vento (informe V0 e os casos nos dados do edifício)")
    try:
        snap, av = vt.desaprumo_do_edificio(projeto, edificio, snap, casos)      # D-376: regra de 30 %
        avisos += av
    except ValueError as erro:
        avisos.append(f"sem desaprumo ({erro})")
    snap, av = vt.com_vento(snap, edificio, casos, vt.base_no_primeiro_piso(projeto, edificio),
                          vt.faixa_de_cima_no_pe(projeto, edificio))
    avisos += av
    resultados = cm.resolver_casos(snap)
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    combs, av = cm.combinacoes(snap.casos, coef, psi, excepcional=cm.excepcionais_do_projeto(projeto, edificio),
                                pares_que_somam=cm.pares_do_projeto(projeto, edificio),
                                variaveis_sempre=cm.variaveis_sempre_do_projeto(projeto, edificio))
    avisos += list(av)
    limite = float(dp.limite_do_projeto(projeto, edificio))
    gamas, _mapa = dp.segunda_ordem_global(snap, resultados, combs, limite,
                                           favt=favt_do_projeto(projeto, edificio, snap, resultados))   # D-1711
    linhas = relatorio(projeto, edificio, snap, resultados)
    alfas = {ln.caso: ln.alfa for ln in linhas if ln.alfa is not None}
    comb = relatorio_combinacoes(snap, resultados, combs, coef.gama_q, fracoes_do_projeto(projeto, edificio), limite,
                                 alfas, {g.combinacao: g for g in gamas}, agrupar=True)
    maior = max(gamas, key=lambda g: _pior(g.valor), default=None)
    from estructo import criterios as cr
    modo = cr.valor_efetivo("p_delta_aplicar", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    comb = com_p_delta(snap, resultados, comb, {c.nome: c for c in combs}, modo)
    desl = []
    fator = float(cr.valor_efetivo("els_fator_modulo", projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    from estructo.lajes.hiperestatico import fator_modulo_servico
    fator_u = fator_modulo_servico(projeto, edificio)
    z0, _ztopo = base_e_topo(snap, edificio)
    from estructo.analitico import estabilidade_pre_moldada as e7                                # PRE.7
    limites = e7.limites_de_deslocamento(edificio, projeto.criterios)
    avisos += e7.avisos_do_gama_z(projeto, edificio, gamas)
    for ln in linhas:
        if ln.chor <= 0.0:
            continue
        a = math.radians(ln.angulo)
        try:
            desl.append(deslocamentos_els(snap, ln.caso, (math.cos(a), math.sin(a)), z0, fator_modulo=fator,
                                          fator_u=fator_u, limites=limites))
        except ValueError as erro:
            avisos.append(f"S11-ELS: {ln.caso}: {erro}")
    return RelatorioEstabilidade(tuple(linhas), tuple(comb), vt.ligado(projeto, edificio), limite,
                                 None if maior is None else (maior.combinacao, maior.valor), tuple(avisos),
                                 tuple(desl), dinamica)


P_DELTA_MODOS = ("γz > 1,3", "sempre", "nunca", "0,95·γz sem limite")   # os mesmos de `p_delta.MODOS`


def com_p_delta(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], linhas, combs: dict,
                modo: str = "γz > 1,3") -> list[LinhaCombinacao]:
    """S.11e: o RM2M1 do P-Δ em dois passos (ADR-0015, `p_delta`) nas linhas de combinação, pelo critério
    `p_delta_aplicar`: «γz > 1,3» (padrão: só onde a majoração por 0,95·γz não vale, 15.7.2, ou o γz não se aplica),
    «sempre», «nunca» ou «0,95·γz sem limite» (D-2537: só onde o γz não se aplica). Combinação instável na
    2ª ordem: RM2M1 None e o aviso S11-PDELTA-INSTAVEL."""
    if modo not in P_DELTA_MODOS:
        raise ValueError(f"P-Δ: modo desconhecido {modo!r}")
    from estructo.analitico import p_delta as pd
    saida = []
    for ln in linhas:
        if modo == "nunca" or (modo == "γz > 1,3" and ln.gama_z is not None and ln.gama_z <= dp.GAMA_Z_LIMITE) \
                or (modo == pd.SEM_LIMITE and ln.gama_z is not None) \
                or ln.combinacao not in combs:
            saida.append(ln)
            continue
        try:
            r = pd.resolver_combinacao(snap, resultados, combs[ln.combinacao])
            saida.append(replace(ln, rm2m1=r.rm2m1))
        except pd.Instavel as erro:
            saida.append(replace(ln, avisos=ln.avisos + (f"S11-PDELTA-INSTAVEL: {erro}",)))
    return saida


def pontos_polares(itens) -> list[tuple[float, float | None, str]]:
    """Gráfico polar do γz ou do FAVt por ângulo de vento (como o do TQS): de (ângulo em graus, valor, nome), o pior
    valor de cada ângulo (não aplicável, None, é o pior), em ordem de ângulo. Os casos +e e −e do mesmo ângulo viram
    um ponto."""
    por_angulo: dict[float, tuple[float | None, str]] = {}
    for ang, valor, nome in itens:
        a = round(float(ang) % 360.0, 6)
        atual = por_angulo.get(a)
        if atual is None or _pior(valor) > _pior(atual[0]):
            por_angulo[a] = (valor, nome)
    return [(a, v, n) for a, (v, n) in sorted(por_angulo.items())]


# --- árvore de explicação (PLANEJAMENTO 6.5 e 8: combinação → ações → critérios → fórmula → valores → resultado) ---
@dataclass(frozen=True)
class NoExplicacao:
    texto: str
    filhos: tuple["NoExplicacao", ...] = ()

    def percorrer(self):
        yield self
        for f in self.filhos:
            yield from f.percorrer()


def _n(v: float | None, casas: int = 3) -> str:
    return "não aplicável" if v is None else f"{v:.{casas}f}".replace(".", ",")


def _g(v: float) -> str:
    return f"{v:.4g}".replace(".", ",")


def _v(valor: float, k: float, rotulo: str) -> str:
    return f"{_g(valor * k)} {rotulo}"


def _no(texto, *filhos) -> NoExplicacao:
    return NoExplicacao(texto, tuple(f if isinstance(f, NoExplicacao) else NoExplicacao(f) for f in filhos))


def explicar_alfa(a: Alfa, forca: tuple[float, str] = (1.0, "kN")) -> NoExplicacao:
    k, u = forca
    return _no(f"α do {a.caso} = {_n(a.valor)} ({'nós fixos' if a.nos_fixos else 'nós móveis'}: α1 = {_n(a.alfa1, 2)})",
               _no("Fórmula (NBR 6118, 15.5.2): α = Htot·√(Nk/(Ecs·Ic))",
                   f"Htot = {_g(a.htot)} m (da base ao nó mais alto)",
                   f"Nk = {_v(a.nk, k, u)} (reações das cargas verticais características)",
                   f"α = {_g(a.htot)}·√({_g(a.nk * k)}/{_g(a.ei_eq * k)}) = {_n(a.valor)}"),
               _no("Pilar equivalente (IBRACON vol. 2, 12.7.5): (EI)eq = ΔB/ΔP",
                   f"ΔB = Σ F·a²·(3·H − a)/6 = {_v(a.delta_unitario, k, u + '·m³')} (barra em balanço de EI = 1)",
                   f"ΔP = {_g(a.delta_portico)} m (maior deslocamento do topo menos o médio da base, D-369, "
                   "conservador)",
                   f"(EI)eq = {_v(a.ei_eq, k, u + '·m²')} ({a.rigidez})"),
               _no(f"α1 = {_n(a.alfa1, 2)} (15.5.2)",
                   f"n = {a.n} nível(is) acima da base" + (": α1 = 0,2 + 0,1·n" if a.n <= 3 else
                                                           ": α1 pelo tipo de contraventamento (critério)")))


def _modulo_no_m2(fator_u: float) -> list[NoExplicacao]:
    """D-2600: a linha da memória do γz com o módulo do concreto menor na 2ª ordem; nada com o módulo da 8.2.8."""
    return [] if fator_u == 1.0 else [
        _no(f"Deslocamentos do M2 e do ΔM × {_n(fator_u, 4)}: E em tf/m² com 1 tf = 10 kN, {_n(100.0 * (1.0 - 1.0 / fator_u), 1)} % "
            "menor que o da 8.2.8 (critério «segunda_ordem_modulo_tf_tqs»)")]


def explicar_caso(ln: LinhaEstabilidade, forca: tuple[float, str] = (1.0, "kN")) -> NoExplicacao:
    """`forca`: (fator de kN para a unidade da tela, nome dela); os momentos saem em «nome·m»."""
    k, u = forca
    filhos = [_no(f"Ações características do {ln.caso}",
                  f"CTot = {_v(ln.ctot, k, u)} (verticais × 1)", f"CHor = {_v(ln.chor, k, u)} (vento × 1)"),
              _no("Fórmula (NBR 6118, 15.5.3 e 15.3.1): γz = 1/(1 − (γf/γf3)·M2/M1), γf/γf3 = 1,4/1,1",
                  f"M1 = Σ F·(z − z0) = {_v(ln.m1, k, u + '·m')}",
                  f"M2 = Σ P·u_vento (verticais × 1, deslocamento só do vento) = {_v(ln.m2, k, u + '·m')}",
                  f"γz = {_n(ln.gama_z)}"), *_modulo_no_m2(ln.fator_u)]
    if ln.alfa is not None:
        filhos.append(explicar_alfa(ln.alfa, forca))
    filhos += [_no(a) for a in ln.avisos]
    return NoExplicacao(f"γz do {ln.caso} = {_n(ln.gama_z)}", tuple(filhos))


def _cm(v: float) -> str:
    return f"{100.0 * v:.3f}".replace(".", ",")


def _modulo_no_servico(fator_u: float) -> list[NoExplicacao]:
    """D-2603: a linha da memória que diz que os deslocamentos de serviço levam o módulo do concreto como o TQS."""
    return [] if fator_u == 1.0 else [
        _no(f"Deslocamentos × {_n(fator_u, 4)}: E do concreto em tf/m² com 1 tf = 10 kN e cargas em tf de 9,80665 kN, 1,9 % "
            "menor que o da 8.2.8 (critério «servico_modulo_tf_tqs»)")]


def explicar_deslocamentos(d: DeslocamentosEls) -> NoExplicacao:
    """Árvore do deslocamento de serviço de um caso de vento (S.11d), em cm."""
    v = d.verificacao
    razao = f"H/{v.htot / abs(v.topo):.0f}".replace(".", ",") if abs(v.topo) > 1e-12 else "sem deslocamento"
    pisos = [_no(f"{_g(p.cota)} m: hi = {_g(p.altura)} m; d = {_cm(p.deslocamento)} cm; entre pisos = "
                 f"{_cm(p.relativo)} cm; limite hi/{_g(v.limites.piso)} = {_cm(p.limite)} cm → {'ok' if p.ok else 'EXCEDE'}")
             for p in reversed(v.pisos)]
    return _no(f"Deslocamentos de serviço do {d.caso} ({v.limites.norma}): {'atende' if v.ok else 'NÃO atende'}",
               _no(f"Ação: vento × ψ1 = {_g(d.psi1)} (combinação frequente, Tabela 11.2), sem as cargas verticais"),
               _no(f"Modelo: pórtico com a inércia bruta (conjunto ELS, sem os redutores de 15.7.3) e E = "
                   f"{_g(d.fator_modulo)}·Ecs (critério «els_fator_modulo», D-371)"),
               *_modulo_no_servico(d.fator_u),
               _no(f"Topo: d = {_cm(v.topo)} cm ({razao}); limite H/{_g(v.limites.topo)} = {_g(v.htot)}/{_g(v.limites.topo)} = {_cm(v.limite_topo)} cm "
                   f"→ {'ok' if v.ok_topo else 'EXCEDE'}",
                   "d: o maior deslocamento entre os pisos (na direção do vento, entre os nós de cada nível), com a "
                   "translação da base (D-371)"),
               _no(f"Entre pavimentos (hi/{_g(v.limites.piso)}; relativo na mesma prumada):", *pisos),
               *d.avisos)


def explicar_combinacao(ln: LinhaCombinacao, forca: tuple[float, str] = (1.0, "kN")) -> NoExplicacao:
    k, u = forca
    fr = ", ".join(f"{n} {_g(f)}" for n, f in ln.fracoes) or "nenhuma vertical"
    situacao = ("acima de 1,3: a majoração por 0,95·γz não vale (P-Δ, S.11e)" if ln.fator is None else
                "nós fixos: horizontais × 1" if ln.fator == 1.0 else
                f"horizontais × {ln.multiplicador} = {_n(ln.fator, 4)}")
    filhos = [_no(f"Combinação governante: {ln.regra}",
                  f"ψ = {_g(ln.fator_vento)}/{_g(ln.gama_q)} = {_g(ln.psi_vento)} (vento na combinação sobre o γf)"),
              _no("Ações características da combinação",
                  f"CTot = {_v(ln.ctot, k, u)} (verticais × 1)", f"CHor = {_v(ln.chor, k, u)} (vento × ψ)"),
              _no("Critérios", f"γf/γf3 = 1,4/1,1 (15.3.1)",
                  f"frações do deslocamento das verticais (D-370): {fr}",
                  f"limite de nós fixos γz ≤ {_g(ln.limite_nos_fixos)} (critério gama_z_nos_fixos, 15.5.3)"),
              _no("FAVt (indicador, como o TQS): máx(γz do caso; 1/(1 − (γf/γf3)·M2/M1)) (D-370)",
                  f"M1 = ψ·Σ F·(z − z0) = {_v(ln.m1, k, u + '·m')}",
                  f"M2 = Σ P·(ψ·u_vento + Σ r·u_vertical) = {_v(ln.m2, k, u + '·m')}",
                  f"γz do {ln.caso_vento} = {_n(ln.gama_z_caso)}",
                  f"FAVt = {_n(ln.favt)}"),
              _no("γz de dimensionamento (NBR 6118, 15.5.3): γz = 1/(1 − ΔMtot,d/M1,tot,d)",
                  f"M1,tot,d = {_v(ln.m1_d, k, u + '·m')}", f"ΔMtot,d = {_v(ln.delta_m_d, k, u + '·m')} (deslocamentos da combinação "
                  "de cálculo)", f"γz = {_n(ln.gama_z)}", f"Situação (15.7.2): {situacao}"), *_modulo_no_m2(ln.fator_u)]
    if ln.rm2m1 is not None:
        filhos.append(_no(f"P-Δ em dois passos (ADR-0015): RM2M1 = 1 + ΔM/M1 = {_n(ln.rm2m1)}",
                          "passo 1: as verticais da combinação, lineares, dão a força normal de cada barra",
                          "passo 2: as horizontais com K + KG(N), matriz geométrica P-Δ, rigidez de ELU (15.7.3)",
                          "ΔM = Σ P·u com os deslocamentos finais do P-Δ (D-372); os horizontais não levam 0,95·γz"))
    if ln.alfa is not None:
        filhos.append(explicar_alfa(ln.alfa, forca))
    filhos += [_no(a) for a in ln.avisos]
    return NoExplicacao(f"FAVt da {ln.combinacao} = {_n(ln.favt)}", tuple(filhos))


__all__ = ["Alfa", "CONTRAVENTAMENTOS", "DeslocamentosEls", "PisoDeslocamento", "PSI1_VENTO",
           "VerificacaoDeslocamentos", "deslocamentos_els", "verificar_deslocamentos", "FRACOES_PADRAO", "GAMA_F_SOBRE_GAMA_F3", "LinhaCombinacao", "LinhaEstabilidade",
           "NoExplicacao", "P_DELTA_MODOS", "RelatorioEstabilidade", "com_p_delta", "alfa", "alfa1", "alfa_do_caso", "base_e_topo", "carga_vertical", "casos_verticais",
           "deslocamento_unitario", "do_edificio", "explicar_alfa", "explicar_caso", "explicar_combinacao", "explicar_deslocamentos",
           "fracoes_do_projeto", "gama_z_do_caso", "gama_z_por_pisos",
           "niveis_acima", "pontos_polares", "relatorio", "relatorio_combinacoes", "tipo_do_caso"]
