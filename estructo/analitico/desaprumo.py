"""S.6: desaprumo como ação horizontal no pórtico e γz por combinação (preparo do G09). Sem Qt; kN, m, rad.

Desaprumo (imperfeição geométrica global, NBR 6118:2023, 11.3.3.4.1):
- θ1 = 1/(100·√H), H em m, limitado a θ1,mín = 1/300 e θ1,máx = 1/200;
- θa = θ1·√((1 + 1/n)/2), n = número de prumadas de pilares contínuos.
H é a altura do edifício, da cota do pavimento mais baixo à do mais alto. A redução por n é opcional (critério
`analise_desaprumo_reducao_prumadas`, desligado no padrão: θa = θ1, conservador e o exigido com lajes lisas ou cogumelo
predominantes). Ligada, n conta os pilares do edifício que vão do pavimento mais baixo ao mais alto; a norma conta as
prumadas do pórtico plano, então essa contagem pode dar n maior e θa menor (contra a segurança, D-191). Pilar isolado
em balanço: θ1 = 1/200.

A estrutura girada de θa faz cada carga vertical ganhar a componente horizontal θa·V na direção do giro. Por isso, cada
carga dos casos verticais (distribuída ou concentrada, no ponto onde está) ganha uma carga horizontal θa·(−Fz) na
direção do caso. As variáveis entram no desaprumo junto com as permanentes (conservador; D-191): a combinação
"permanentes + desaprumo" leva θa·Q sem o Q vertical. É o desaprumo aplicado carga a carga, sem concentrar por pavimento (hipótese D-191). Há um caso por
direção (0°, 90°, 180° e 270°, 0° = +X), no conjunto ELU_horizontal do pórtico (K.2).

γz (15.5.3): γz = 1/(1 − ΔMtot,d/M1,tot,d), por combinação de ELU com ação horizontal:
- M1,tot,d = Σ Fh,d·(z − z0) é o momento de tombamento das forças horizontais de cálculo da combinação, na direção da
  resultante horizontal;
- ΔMtot,d = Σ Pd·u é a soma das forças verticais de cálculo vezes o deslocamento horizontal do ponto de aplicação, na
  mesma direção, da análise de 1ª ordem da combinação. Na carga distribuída, a integral ∫ p·u dx sai por Gauss-Legendre
  de 3 pontos sobre o deslocamento ao longo da barra (`combinacoes.deslocamento_combinado`, S.4b: Hermite mais a
  parcela do vão, exato no elemento de Euler-Bernoulli), com os intervalos cortados nas cargas concentradas e nas
  pontas das parciais; na barra que o S.4b recusa (P1, Iyz), u linear entre as pontas, com aviso;
- z0 é a cota do pavimento mais baixo, como a «Cota inicial» do PORALF.LST do TQS (D-3090, critério
  `gama_z_cota_do_pavimento`); desligado, a cota mais baixa dos nós vinculados;
- com o critério `segunda_ordem_modulo_tf_tqs` (padrão), ΔM × 10/9,80665: o módulo do concreto como o TQS (D-2600).
A rigidez é a do conjunto de cada caso: os verticais com o MULAXI (ELU_vertical) e os horizontais sem (ELU_horizontal),
os dois com os redutores de 15.7.3, como a combinação do Modelo IV (D-191).

Domínio (PLANEJAMENTO 6.5): ΔM ≥ M1, ou M1 quase nulo, dá γz "não aplicável" com diagnóstico. γz > 1,3 vem com aviso,
porque a majoração por 0,95·γz (15.7.2) não vale e a 2ª ordem global exige outro processo. Com menos de 4 pavimentos,
o γz também vem com aviso (15.5.3).
"""
from __future__ import annotations

import math
import weakref
from dataclasses import dataclass, replace

from estructo.analitico import combinacoes as cm
from estructo.analitico import gama_z_em_vetores as gv
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.blocos import cargas as cb
from estructo.normas.materiais_6118 import FATOR_KGF_TQS

THETA1_MIN, THETA1_MAX = 1.0 / 300.0, 1.0 / 200.0      # 11.3.3.4.1
DIRECOES = (0.0, 90.0, 180.0, 270.0)
CASOS_VERTICAIS = ("PP", "Permanente", "Variável")
CONJUNTO = "ELU_horizontal"
GAMA_Z_LIMITE = 1.3                                      # 15.7.2: majoração por 0,95·γz só até 1,3
M1_MINIMO = 1e-9                                         # kN·m


def theta1(altura: float, balanco_isolado: bool = False, minimo: bool = True) -> float:
    """θ1 = 1/(100·√H) entre 1/300 e 1/200; pilar isolado em balanço: 1/200 (11.3.3.4.1). `minimo` False: sem o
    θ1,mín, que o item só exige quando o desaprumo é considerado sozinho (S.11e3, D-376)."""
    if not altura > 0.0:
        raise ValueError("a altura do edifício deve ser maior que zero")
    if balanco_isolado:
        return THETA1_MAX
    t = 1.0 / (100.0 * math.sqrt(altura))
    return min(max(t, THETA1_MIN) if minimo else t, THETA1_MAX)


def theta_a(altura: float, prumadas: int, balanco_isolado: bool = False, minimo: bool = True) -> float:
    """θa = θ1·√((1 + 1/n)/2) (11.3.3.4.1). Com n = 1 (sem a redução), θa = θ1: é o caso das lajes lisas ou cogumelo
    predominantes (a norma não reduz) e o padrão conservador do critério `analise_desaprumo_reducao_prumadas`."""
    if prumadas < 1:
        raise ValueError("o número de prumadas deve ser pelo menos 1")
    return theta1(altura, balanco_isolado, minimo) * math.sqrt((1.0 + 1.0 / prumadas) / 2.0)


# S.11e3 (D-376): regra de 30 % de 11.3.3.4.1 entre o vento e o desaprumo de cada direção
FRACAO_VENTO_DESAPRUMO = 0.3


def regime_vento_desaprumo(m1_vento: float, m1_desaprumo: float) -> str:
    """11.3.3.4.1: «vento» quando 30 % do vento é maior que o desaprumo (só o vento); «desaprumo» quando o vento é
    menor que 30 % do desaprumo (só o desaprumo, com θ1,mín); «combinados» entre os dois (sem θ1,mín). As ações são
    comparadas pelo momento de tombamento característico na base."""
    if FRACAO_VENTO_DESAPRUMO * abs(m1_vento) > abs(m1_desaprumo):
        return "vento"
    if abs(m1_vento) < FRACAO_VENTO_DESAPRUMO * abs(m1_desaprumo):
        return "desaprumo"
    return "combinados"


def momento_de_tombamento(snap: ct.AnalysisSnapshot, caso: str, direcao: float, z0: float) -> float:
    """Σ Fh·(z − z0) das cargas horizontais do caso na direção (graus), kN·m: distribuída pela resultante no centro do
    trecho, concentrada no ponto, nodal no nó."""
    cx, cy = math.cos(math.radians(direcao)), math.sin(math.radians(direcao))
    barras = {b.id: b for b in snap.barras}
    offs = {o.id: o.vetor for o in snap.offsets}          # PG.24: o mapa dos offsets uma vez, não a cada carga
    m = 0.0
    for x in snap.cargas:
        if x.caso == caso and x.barra_id in barras:
            (pi, _ni, _oi), (pj, _nj, _oj) = _pontas(snap, barras[x.barra_id], offs)
            L = math.dist(pi, pj)
            a, b = x.trecho if x.trecho else (0.0, L)
            zc = pi[2] + (pj[2] - pi[2]) * (a + b) / 2.0 / L
            m += (x.q[0] * cx + x.q[1] * cy) * (b - a) * (zc - z0)
    for x in snap.cargas_concentradas:
        if x.caso == caso and x.barra_id in barras:
            (pi, _ni, _oi), (pj, _nj, _oj) = _pontas(snap, barras[x.barra_id], offs)
            L = math.dist(pi, pj)
            m += (x.forca[0] * cx + x.forca[1] * cy) * (pi[2] + (pj[2] - pi[2]) * x.posicao / L - z0)
    for x in snap.cargas_nodais:
        if x.caso == caso:
            m += (x.forca[0] * cx + x.forca[1] * cy) * (snap.no(x.no).z - z0)
    return m


def com_desaprumo_pelo_vento(snap: ct.AnalysisSnapshot, theta: float, theta_sem_minimo: float, momentos_vento,
                             z0: float, direcoes=DIRECOES) -> tuple[ct.AnalysisSnapshot, list[str]]:
    """O desaprumo de cada direção pela regra de 30 % (D-376): `momentos_vento` = {direção em graus: [M1 dos casos de
    vento da direção, kN·m]}; cada desaprumo é comparado com o vento do mesmo sentido (sem ele, o do mesmo eixo). O desaprumo é medido com
    θ1 sem o mínimo; «vento»: a direção fica sem desaprumo; «desaprumo»: θ com o mínimo (`theta`); «combinados»:
    `theta_sem_minimo`. Devolve o snapshot e um aviso DESAPRUMO-30 por direção.
    PG.24: o snapshot medido e os intermediários saem sem o hash (o texto canônico não o inclui); o hash é calculado
    uma vez, no snapshot final, e só se alguma direção recebeu o desaprumo (o mesmo valor de antes)."""
    medido, _ = com_desaprumo(snap, theta_sem_minimo, direcoes, _hash=False)
    original = snap
    avisos = []
    for d in direcoes:
        mig = momento_de_tombamento(medido, nome_do_caso(d), d, z0)
        # mesma direção e sentido (11.3.3.4.1); sem vento nesse sentido, o do sentido oposto no mesmo eixo
        ventos = [abs(m) for e, ms in momentos_vento.items() if round(e - d) % 360 == 0 for m in ms] or \
            [abs(m) for e, ms in momentos_vento.items() if round(e - d) % 180 == 0 for m in ms]
        m1 = max(ventos, default=0.0)
        reg = regime_vento_desaprumo(m1, mig)
        texto = {"vento": "só o vento", "desaprumo": "só o desaprumo, θ1 com o mínimo de 1/300",
                 "combinados": "vento e desaprumo combinados, θ1 sem o mínimo"}[reg]
        avisos.append(f"DESAPRUMO-30: {d:g}°: vento M1 = {m1:.1f} kN·m, desaprumo M = {mig:.1f} kN·m "
                      f"(θ1 sem o mínimo): {texto} (11.3.3.4.1)")
        if reg != "vento":
            snap, _ = com_desaprumo(snap, theta if reg == "desaprumo" else theta_sem_minimo, (d,), _hash=False)
    return (snap if snap is original else ct.com_hash(snap)), avisos


def theta_do_projeto(projeto, edificio, minimo: bool = True) -> tuple[float, str]:
    """θa do edifício pelos critérios e a explicação. Sem a redução por prumadas (padrão, D-191): θa = θ1, conservador e
    obrigatório com lajes lisas ou cogumelo predominantes. Com a redução ligada, n é a contagem do edifício
    (`parametros_do_edificio`), que pode ser maior que a do pórtico plano da norma (contra a segurança; D-191). Edifício
    com um pilar só e sem vigas: pilar isolado em balanço, θ1 = 1/200."""
    from estructo import criterios as cr
    altura, n = parametros_do_edificio(edificio)
    reduz = cr.valor_efetivo("analise_desaprumo_reducao_prumadas", projeto.criterios, edificio.norma,
                             edificio=edificio.id).valor >= 0.5
    balanco = len(edificio.pilares) == 1 and not any(p.vigas for p in edificio.pavimentos)
    n_usado = n if reduz else 1
    th = theta_a(altura, n_usado, balanco, minimo)
    return th, (f"θa = {th:.6g} rad (11.3.3.4.1): H = {altura:g} m, " +
                ("pilar isolado em balanço (θ1 = 1/200), " if balanco else "") +
                (f"n = {n} prumadas contínuas (redução ligada)" if reduz else "sem a redução por prumadas (θa = θ1)"))


def parametros_do_edificio(edificio) -> tuple[float, int]:
    """(H, n) do edifício: H da cota do pavimento mais baixo à do mais alto; n = pilares que vão do mais baixo ao mais
    alto, isto é, que nascem no mais baixo e cujo último lance chega ao mais alto (morrem no penúltimo, ou no último
    quando ele tem lance acima) (D-191). Edifício de um pavimento só: H = altura dele (pé-direito)."""
    pavs = sorted(edificio.pavimentos, key=lambda p: p.cota)
    if not pavs:
        raise ValueError("edifício sem pavimentos")
    # S.11e3: a cota mais alta pelas instâncias (o pavimento repetido no topo sobe com as repetições)
    cotas = [i.cota for i in edificio.instancias()]
    altura = max(cotas) - min(cotas) if len(pavs) > 1 else pavs[0].pe_direito
    n = sum(1 for p in edificio.pilares
            if p.nasce_pavimento_id == pavs[0].id and p.morre_pavimento_id == pavs[-1].id)   # da base ao topo (D-590)
    return altura, max(n, 1)


def nome_do_caso(direcao: float) -> str:
    return f"Desaprumo {direcao:g}°"


def com_desaprumo(snap: ct.AnalysisSnapshot, theta: float, direcoes=DIRECOES,
                  casos_verticais=CASOS_VERTICAIS, _hash: bool = True) -> tuple[ct.AnalysisSnapshot, dict[str, float]]:
    """O snapshot com um caso de desaprumo por direção (ver o cabeçalho) e {caso: direção em graus}. `_hash=False`
    (PG.24, uso interno): sem recalcular o hash, para um snapshot intermediário."""
    verticais = [c for c in casos_verticais if any(k.id == c for k in snap.casos)]
    if not verticais:
        raise ValueError("snapshot sem casos verticais para o desaprumo")
    casos, cargas, conc, mapa = list(snap.casos), list(snap.cargas), list(snap.cargas_concentradas), {}
    nodais = list(snap.cargas_nodais)
    # D-1423 (BOT.2, hipótese): a barra com as duas pontas no mesmo nó (a viga que fecha a abertura do pilar em U, ligada
    # pelos offsets ao nó do pilar nas duas pontas) leva o desaprumo das cargas dela ao nó, sem o momento de torção da
    # excentricidade. Com o J simbólico do pilar poligonal (D-180), esse torçor girava o pilar sem rigidez (sistema quase
    # singular); o TQS aplica as forças horizontais nos nós (.POR da OBRA-7, casos de vento), e no edifício real a viga
    # fecha a seção do núcleo no piso, que resiste a esse torçor.
    lacos = {b.id: b for b in snap.barras if b.no_i == b.no_j}
    comp = {}
    for bid, b in lacos.items():
        (pi, _ni, _oi), (pj, _nj, _oj) = _pontas(snap, b)
        comp[bid] = math.dist(pi, pj)
    for d in direcoes:
        nome = nome_do_caso(d)
        if any(k.id == nome for k in snap.casos):
            raise ValueError(f"o snapshot já tem o caso {nome}")
        cx, cy = math.cos(math.radians(d)), math.sin(math.radians(d))
        casos.append(ct.CasoAnalise(nome, CONJUNTO, f"S.6: desaprumo θa = {theta:.6g} rad, direção {d:g}° "
                                    f"(11.3.3.4.1), sobre {', '.join(verticais)}"))
        for x in snap.cargas:
            if x.caso in verticais and x.q[2] != 0.0:
                h = -theta * x.q[2]
                if x.barra_id in lacos:                                         # D-1423
                    a, b = x.trecho if x.trecho else (0.0, comp[x.barra_id])
                    nodais.append(ct.CargaNodal(f"{x.id}@{nome}", nome, lacos[x.barra_id].no_i,
                                                (h * cx * (b - a), h * cy * (b - a), 0.0), (0.0, 0.0, 0.0), x.origem))
                    continue
                cargas.append(replace(x, id=f"{x.id}@{nome}", caso=nome, q=(h * cx, h * cy, 0.0)))
        for x in snap.cargas_concentradas:
            if x.caso in verticais and x.forca[2] != 0.0:
                h = -theta * x.forca[2]
                if x.barra_id in lacos:                                         # D-1423
                    nodais.append(ct.CargaNodal(f"{x.id}@{nome}", nome, lacos[x.barra_id].no_i,
                                                (h * cx, h * cy, 0.0), (0.0, 0.0, 0.0), x.origem))
                    continue
                conc.append(replace(x, id=f"{x.id}@{nome}", caso=nome, forca=(h * cx, h * cy, 0.0),
                                    momento=(0.0, 0.0, 0.0)))
        for x in snap.cargas_nodais:                # S.7d: cargas da grelha levadas ao topo do muro
            if x.caso in verticais and x.forca[2] != 0.0:
                h = -theta * x.forca[2]
                nodais.append(replace(x, id=f"{x.id}@{nome}", caso=nome, forca=(h * cx, h * cy, 0.0),
                                      momento=(0.0, 0.0, 0.0)))
        mapa[nome] = float(d)
    novo = replace(snap, casos=tuple(casos), cargas=tuple(cargas), cargas_concentradas=tuple(conc),
                   cargas_nodais=tuple(nodais))
    return (ct.com_hash(novo) if _hash else novo), mapa


@dataclass(frozen=True)
class GamaZ:
    combinacao: str
    direcao: tuple[float, float]           # unitário, da resultante horizontal da combinação
    m1: float                              # kN·m
    delta_m: float                         # kN·m
    valor: float | None                    # None = não aplicável
    avisos: tuple[str, ...]


def _pontas(snap, b, offs=None):
    """Pontas da barra (ponto com o offset, nó, vetor do offset). `offs` ({id: vetor}) pronto evita refazer o mapa dos
    offsets a cada barra (PG.15: no γz, 3,5 milhões de chamadas no edifício de teste do TQS)."""
    if offs is None:
        offs = {o.id: o.vetor for o in snap.offsets}
    out = []
    for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
        n = snap.no(no)
        o = offs[off] if off else (0.0, 0.0, 0.0)
        out.append(((n.x + o[0], n.y + o[1], n.z + o[2]), no, o))
    return out


def _deslocamento(u_no, o):
    """Translação do ponto da ponta pelo corpo rígido do offset: u + θ × o."""
    ux, uy, uz, rx, ry, rz = u_no
    return (ux + ry * o[2] - rz * o[1], uy + rz * o[0] - rx * o[2], uz + rx * o[1] - ry * o[0])


def _geometria_gz(snap) -> tuple[dict, dict]:
    """({id: barra}, {id: pontas}) do γz guardados no snapshot (fora dos campos, como o índice dos nós): só geometria,
    os mesmos de cada chamada (PG.35)."""
    g = snap.__dict__.get("_geometria_gz")
    if g is None:
        object.__setattr__(snap, "_offsets_gz", {o.id: o.vetor for o in snap.offsets})
        g = ({b.id: b for b in snap.barras}, {})
        object.__setattr__(snap, "_geometria_gz", g)
    return g


def cota_da_base(snap: ct.AnalysisSnapshot) -> float:
    """z0 dos momentos de tombamento (M1 do γz e momento do desaprumo). D-3090: a cota do pavimento mais baixo, como o TQS,
    levada no snapshot como `contrato.COTA_DA_BASE` com o critério `gama_z_cota_do_pavimento`; sem o parâmetro (critério desligado,
    snapshot antigo ou à mão), o vínculo mais baixo (desce com o DFS dos blocos e o poço do elevador)."""
    for x in snap.parametros:
        if x.chave == ct.COTA_DA_BASE:
            return float(x.valor)
    return min(snap.no(v.no).z for v in snap.vinculos) if snap.vinculos else min(n.z for n in snap.nos)


def fator_modulo_tf_tqs(snap: ct.AnalysisSnapshot) -> float:
    """D-2600: o que multiplica os deslocamentos na 2ª ordem global com o módulo do concreto como o TQS (E em tf/m² com
    1 tf = 10 kN e cargas em tf de 9,80665 kN): 10/9,80665 = 1,0197 com o critério `segunda_ordem_modulo_tf_tqs`,
    levado no snapshot como o `p_delta_gama_f3`. 1,0 com ele desligado ou sem o parâmetro (snapshot antigo ou à mão)."""
    ligado = any(x.chave == "segunda_ordem_modulo_tf_tqs" and float(x.valor) >= 0.5 for x in snap.parametros)
    return 1.0 / FATOR_KGF_TQS if ligado else 1.0


def _nodais_gz(snap, fatores, v_de):
    """[(fator, nó, força)] das cargas nodais dos casos da combinação (S.7d)."""
    return [(fatores[x.caso], x.no, v_de(x.caso, x.forca)) for x in snap.cargas_nodais if x.caso in fatores]


VENTO_NA_COBERTURA = "vento na cobertura"
VENTO_NA_PAREDE = "vento na parede"


def sem_cobertura(snap: ct.AnalysisSnapshot, resultados: dict) -> tuple[ct.AnalysisSnapshot, dict]:
    """O pórtico e os resultados com os casos de vento só com o arrasto dos pisos (MET.21c2, D-3078): a pressão do telhado, quase toda
    vertical, não é o tombamento que o γz mede, e a da parede (MET.21e, D-3111) se equilibra em cada fachada. Sem essas cargas, devolve o que recebeu. Os casos de arrasto se resolvem uma vez por
    pórtico e ficam guardados nele."""
    g = snap.__dict__.get("_sem_cobertura")
    if g is None:
        local = lambda x: bool(x.origem) and x.origem[0].motivo in (VENTO_NA_COBERTURA, VENTO_NA_PAREDE)  # noqa: E731
        casos = sorted({x.caso for x in snap.cargas if local(x)})
        if not casos:
            g = (None, None)
        else:
            # o hash fica o do pórtico inteiro: os resultados dos outros casos são os dele
            limpo = replace(snap, cargas=tuple(x for x in snap.cargas if not local(x)),
                            cargas_concentradas=tuple(x for x in snap.cargas_concentradas if not local(x)))
            feitos, por_carga = {}, {}
            for caso in casos:              # os casos que só diferem no cpi têm o mesmo arrasto
                chave = tuple(sorted((x.no, x.forca, x.momento) for x in limpo.cargas_nodais if x.caso == caso))
                if chave not in por_carga:
                    por_carga[chave] = ss.resolver_snapshot(limpo, caso)
                feitos[caso] = replace(por_carga[chave], caso=caso)
            g = (limpo, feitos)
        object.__setattr__(snap, "_sem_cobertura", g)
    limpo, feitos = g
    return (snap, resultados) if limpo is None else (limpo, {**resultados, **feitos})


def gama_z(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], c: cm.CombinacaoAnalise,
           pavimentos: int | None = None, deslocamentos: cm.CombinacaoAnalise | None = None) -> GamaZ:
    """γz da combinação de ELU (ver o cabeçalho). `deslocamentos`: outra combinação dos casos só para os deslocamentos
    do ΔM (as cargas seguem os fatores de `c`); é o FAVt do relatório de estabilidade (S.11c2,
    `estabilidade.favt`). Sem ela, cargas e deslocamentos são os de `c`."""
    snap, resultados = sem_cobertura(snap, resultados)
    cu = deslocamentos if deslocamentos is not None else c
    if len(snap.cargas) + len(snap.cargas_concentradas) >= gv.MINIMO:      # PG.60: obra grande, em vetores
        r = gv.somas(snap, resultados, c, cu)
        if r is not None:
            h, d, m1, dm, lineares, avisos_comb = r
            avisos = _avisos_gz(avisos_comb, pavimentos)
            return _sem_horizontal(c, avisos) if h < 1e-12 else _fechar_gz(snap, c, d, m1, dm, lineares, avisos)
    # PG.35 (11/12/2026): só os deslocamentos dos nós pedidos, na ordem da soma de `combinar` (antes, a grelha inteira
    # somada a cada combinação: deslocamentos, reações, esforços e cascas), e as pontas das barras guardadas no snapshot
    desl_no, avisos_comb = cm.deslocamentos_nodais(resultados, cu)
    barras, pontas = _geometria_gz(snap)

    def pontas_de(bid):          # PG.15: as mesmas pontas de `_pontas`, uma vez por barra
        r = pontas.get(bid)
        if r is None:
            r = pontas[bid] = _pontas(snap, barras[bid], snap.__dict__["_offsets_gz"])
        return r
    fatores = dict(c.parcelas)
    # D-2451: o empuxo de terra não é ação horizontal da 2ª ordem global (fora do M1; o deslocamento dele fica em `cu`)
    sem_horizontal = empuxos(snap, fatores)
    z0 = cota_da_base(snap)
    termos = []                                      # (fator, ponto i, ponto j, uI, uJ, a, b, F ou q, concentrada?)
    def _v(caso, v):
        return (0.0, 0.0, v[2]) if caso in sem_horizontal else v
    for x in snap.cargas:
        if x.caso in fatores and x.barra_id in barras:
            termos.append((fatores[x.caso], x.barra_id, x.trecho, _v(x.caso, x.q), False))
    for x in snap.cargas_concentradas:
        if x.caso in fatores and x.barra_id in barras:
            termos.append((fatores[x.caso], x.barra_id, (x.posicao, x.posicao), _v(x.caso, x.forca), True))
    nodais = _nodais_gz(snap, fatores, _v)
    hx = sum(f * v[0] for f, _n, v in nodais)
    hy = sum(f * v[1] for f, _n, v in nodais)
    for f, bid, trecho, v, conc in termos:
        (pi, _ni, _oi), (pj, _nj, _oj) = pontas_de(bid)
        L = math.dist(pi, pj)
        comp = 1.0 if conc else ((trecho[1] - trecho[0]) if trecho else L)
        hx += f * v[0] * comp
        hy += f * v[1] * comp
    h = math.hypot(hx, hy)
    avisos = _avisos_gz(avisos_comb, pavimentos)
    if h < 1e-12:
        return _sem_horizontal(c, avisos)
    d = (hx / h, hy / h)
    m1 = dm = 0.0
    eixos_de = next(iter(resultados.values())).eixos
    lineares: set[str] = set()

    em = cm.deslocador(snap, resultados, cu)
    ja: dict = {}             # PG.15: (barra, x, lado) → o mesmo valor do S.4b (cada caso de carga da barra repete os
    #                           pontos de Gauss); a barra que passa a linear não consulta mais, como na conta direta

    def u_na(bid, x, lado, ui, uj, L):
        """Deslocamento horizontal na direção d no ponto x da barra (S.4b; linear se recusado)."""
        if bid not in lineares:
            chave = (bid, x, lado)
            r = ja.get(chave)
            if r is not None:
                return r
            try:
                loc = em(bid, x, lado)
                e = eixos_de[bid]
                # a mesma `sum` (compensada no Python 3.12+) dos mesmos 3 termos, numa lista (PG.35)
                g0 = sum([loc[0] * e[0][0], loc[1] * e[1][0], loc[2] * e[2][0]])
                g1 = sum([loc[0] * e[0][1], loc[1] * e[1][1], loc[2] * e[2][1]])
                r = ja[chave] = g0 * d[0] + g1 * d[1]
                return r
            except ValueError:
                lineares.add(bid)
        # o mesmo que sum(... for k in range(2)): 0 + termo 0 + termo 1, na mesma ordem (PG.15)
        return 0 + (ui[0] + (uj[0] - ui[0]) * x / L) * d[0] + (ui[1] + (uj[1] - ui[1]) * x / L) * d[1]

    cortes_da_barra: dict[str, list[float]] = {}
    for x in snap.cargas_concentradas:
        if x.caso in fatores:
            cortes_da_barra.setdefault(x.barra_id, []).append(x.posicao)
    for x in snap.cargas:
        if x.caso in fatores and x.trecho is not None:
            cortes_da_barra.setdefault(x.barra_id, []).extend(x.trecho)
    gauss = ((-math.sqrt(3 / 5), 5 / 9), (0.0, 8 / 9), (math.sqrt(3 / 5), 5 / 9))
    da_barra: dict = {}
    for f, bid, trecho, v, conc in termos:
        r = da_barra.get(bid)
        if r is None:            # PG.15: pontas, comprimento e deslocamentos das pontas, uma vez por barra (mesmos valores)
            (pi, ni, oi), (pj, nj, oj) = pontas_de(bid)
            r = da_barra[bid] = (pi, pj, math.dist(pi, pj), _deslocamento(desl_no(ni), oi),
                                 _deslocamento(desl_no(nj), oj))
        pi, pj, L, ui, uj = r
        a, b = trecho if trecho else (0.0, L)
        horiz = v[0] * d[0] + v[1] * d[1]
        vert = -v[2]
        if conc:
            m1 += f * horiz * (pi[2] + (pj[2] - pi[2]) * a / L - z0)
            if vert:
                dm += f * vert * u_na(bid, a, "dir", ui, uj, L)
            continue
        m1 += f * horiz * (b - a) * ((pi[2] + (pj[2] - pi[2]) * (a + b) / (2 * L)) - z0)   # z linear: exato
        if vert:
            pontos = sorted({a, b, *(t for t in cortes_da_barra.get(bid, ()) if a < t < b)})
            for x0, x1 in zip(pontos, pontos[1:]):
                meio, meia = (x0 + x1) / 2, (x1 - x0) / 2
                (g0, w0), (g1, w1), (g2, w2) = gauss       # a soma de `sum` sobre os 3 pontos, na mesma ordem (PG.15)
                dm += f * vert * meia * (0 + w0 * u_na(bid, meio + g0 * meia, "dir", ui, uj, L)
                                         + w1 * u_na(bid, meio + g1 * meia, "dir", ui, uj, L)
                                         + w2 * u_na(bid, meio + g2 * meia, "dir", ui, uj, L))
    for f, no, v in nodais:     # força nodal: no ponto do nó, com o deslocamento dele (o momento de transporte da
        # transferência não entra no ΔM: é constante, não gira com o deslocamento horizontal, hipótese do γz)
        n = snap.no(no)
        m1 += f * (v[0] * d[0] + v[1] * d[1]) * (n.z - z0)
        if v[2]:
            u = desl_no(no)
            dm += f * -v[2] * (u[0] * d[0] + u[1] * d[1])
    return _fechar_gz(snap, c, d, m1, dm, len(lineares), avisos)


def _avisos_gz(da_combinacao, pavimentos) -> list[str]:
    avisos = list(da_combinacao)
    if pavimentos is not None and pavimentos < 4:
        avisos.append("S6-GAMA-Z-PAVIMENTOS: γz é para estruturas de pelo menos 4 andares (15.5.3)")
    return avisos


def _sem_horizontal(c, avisos) -> GamaZ:
    return GamaZ(c.nome, (0.0, 0.0), 0.0, 0.0, None,
                 tuple(avisos + ["S6-GAMA-Z-SEM-HORIZONTAL: combinação sem ação horizontal"]))


def _fechar_gz(snap, c, d, m1, dm, lineares: int, avisos) -> GamaZ:
    """O γz e os avisos com M1 e ΔM somados (`lineares`: nº de barras com o deslocamento linear entre as pontas)."""
    if lineares:
        avisos.append(f"S6-GAMA-Z-LINEAR: {lineares} barra(s) com o deslocamento linear entre as pontas no ΔM "
                      "(trecho P1 ou Iyz, fora do S.4b)")
    dm *= fator_modulo_tf_tqs(snap)          # D-2600
    if m1 <= M1_MINIMO:
        return GamaZ(c.nome, d, m1, dm, None,
                     tuple(avisos + ["S6-GAMA-Z-M1: momento de tombamento quase nulo; γz não aplicável"]))
    if dm >= m1:
        return GamaZ(c.nome, d, m1, dm, None,
                     tuple(avisos + ["S6-GAMA-Z-INSTAVEL: ΔM ≥ M1; γz não aplicável (estrutura instável na 2ª ordem)"]))
    valor = 1.0 / (1.0 - dm / m1)
    if valor > GAMA_Z_LIMITE:
        avisos.append(f"S6-GAMA-Z-ACIMA: γz = {valor:.3f} > {GAMA_Z_LIMITE:g}; a majoração por 0,95·γz (15.7.2) não "
                      "vale, a 2ª ordem global exige outro processo (P-Δ)")
    return GamaZ(c.nome, d, m1, dm, valor, tuple(avisos))


def empuxos(snap: ct.AnalysisSnapshot, casos) -> set[str]:
    """Casos de empuxo de terra (D-2451): o «Empuxo» (muro integrado e carga de empuxo solta, EMP.2) e os casos cujas
    cargas vêm todas de carga de empuxo (origem com motivo «empuxo»: «Empuxo 2», «Empuxo 3»…)."""
    from estructo.analitico import empuxo_muro as em
    pedidos = set(casos)
    so_empuxo: dict[str, bool] = {}      # uma varredura das cargas dos casos pedidos (nada guardado no snapshot, que
    for grupo in (snap.cargas_concentradas, snap.cargas, snap.cargas_nodais):     # se compara por pickle)
        for x in grupo:
            if x.caso in pedidos and so_empuxo.get(x.caso, True):
                so_empuxo[x.caso] = any(o.motivo == "empuxo" for o in x.origem)
    return {c for c in pedidos if c == em.EMPUXO or so_empuxo.get(c, False)}


_HORIZONTAIS: dict = {}                  # PG.57: id do snapshot → (referência fraca, {caso: é horizontal?})


def horizontais(snap: ct.AnalysisSnapshot, casos) -> set[str]:
    """Casos com carga horizontal e sem vertical (desaprumo e vento): as ações horizontais da 2ª ordem global.
    D-2451 (VI.11d3c, 22/12/2026): o empuxo de terra fica de fora, como no TQS (o PORALF conta só o vento no CHor e no
    M1, e a transferência às vigas multiplica só os casos de vento pelo MultH): não entra no M1 do γz nem é majorado
    por 0,95·γz; o deslocamento dele entra no ΔM com as cargas verticais (`gama_z`).
    PG.57 (23/12/2026): a resposta de cada caso fica guardada enquanto o snapshot (imutável) vive: cada viga perguntava
    de novo pelos três pórticos (OBRA-7: 408 vigas × 3 × 770 mil cargas)."""
    casos = list(casos)
    item = _HORIZONTAIS.get(id(snap))
    if item is None or item[0]() is not snap:
        for k in [k for k, (r, _d) in list(_HORIZONTAIS.items()) if r() is None]:
            _HORIZONTAIS.pop(k, None)
        item = _HORIZONTAIS[id(snap)] = (weakref.ref(snap), {})
    sabidos = item[1]
    faltam = [c for c in casos if c not in sabidos]
    if faltam:
        sim = _horizontais_do_snapshot(snap, faltam)
        sabidos.update((c, c in sim) for c in faltam)
    return {c for c in casos if sabidos[c]}


def _horizontais_do_snapshot(snap: ct.AnalysisSnapshot, casos: list) -> set[str]:
    """A conta de `horizontais`, varrendo as cargas. O caso de vento conta também com a parcela vertical da cobertura (MET.21c2)."""
    fora = empuxos(snap, casos)
    ventos = {k.id for k in snap.casos if k.tipo == cb.VENTO}
    saida = set()
    for caso in casos:
        if caso in fora:
            continue
        vs = ([x.q for x in snap.cargas if x.caso == caso] + [x.forca for x in snap.cargas_concentradas if x.caso == caso]
              + [x.forca for x in snap.cargas_nodais if x.caso == caso])
        if vs and (caso in ventos or all(abs(v[2]) < 1e-12 for v in vs)) and any(abs(v[0]) + abs(v[1]) > 0.0 for v in vs):
            saida.add(caso)
    return saida


def gama_z_inteiro_acima(snap: ct.AnalysisSnapshot) -> float:
    """PRE.7 (D-3612; NBR 9062, 5.1.2.12): o γz acima do qual os horizontais levam o γz inteiro, sem o 0,95. Infinito sem o critério."""
    return next((float(p.valor) for p in snap.parametros if p.chave == "gama_z_inteiro_acima"), math.inf)


def multiplicador(valor: float, inteiro_acima: float = math.inf) -> float:
    """O que multiplica os horizontais na 2ª ordem global: 0,95·γz (15.7.2) ou, acima de `inteiro_acima`, o γz."""
    return valor if valor > inteiro_acima else max(1.0, 0.95 * valor)


def nome_do_multiplicador(valor: float, inteiro_acima: float = math.inf) -> str:
    return "γz" if valor > inteiro_acima else "0,95·γz"


def fator_global(g: GamaZ, limite_nos_fixos: float, inteiro_acima: float = math.inf) -> float | None:
    """Fator dos horizontais da combinação para a 2ª ordem global: 1 com γz ≤ limite de nós fixos (15.5.3, 2ª ordem
    global desprezável; critério `gama_z_nos_fixos`), 0,95·γz até 1,3 (15.7.2), None quando não vale (γz não aplicável
    ou acima de 1,3)."""
    if g.valor is None or g.valor > GAMA_Z_LIMITE:
        return None
    return 1.0 if g.valor <= limite_nos_fixos else multiplicador(g.valor, inteiro_acima)


def majorada(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, g: GamaZ,
             limite_nos_fixos: float = 1.1) -> cm.CombinacaoAnalise | None:
    """A combinação com os casos horizontais multiplicados pelo `fator_global`, ou None quando não vale."""
    inteiro = gama_z_inteiro_acima(snap)
    k = fator_global(g, limite_nos_fixos, inteiro)
    if k is None:
        return None
    hor = horizontais(snap, [n for n, _f in c.parcelas])
    return replace(c, parcelas=tuple((n, f * k if n in hor else f) for n, f in c.parcelas),
                   regra=f"{c.regra}; horizontais × {nome_do_multiplicador(g.valor, inteiro)} = {k:.4f} (15.7.2)")


def majorada_acima_do_limite(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, g: GamaZ) -> cm.CombinacaoAnalise:
    """D-2537: a combinação com os horizontais × 0,95·γz também com γz acima de 1,3, como o MultH do TQS sem P-Δ. Fora do
    processo simplificado da 15.7.2; quem chama avisa. γz não aplicável (ΔM ≥ M1): ValueError."""
    if g.valor is None:
        raise ValueError(f"S6-GAMA-Z-INSTAVEL: {c.nome}: 0,95·γz não se aplica com γz não aplicável")
    inteiro = gama_z_inteiro_acima(snap)
    k = multiplicador(g.valor, inteiro)
    hor = horizontais(snap, [n for n, _f in c.parcelas])
    return replace(c, parcelas=tuple((n, f * k if n in hor else f) for n, f in c.parcelas),
                   regra=f"{c.regra}; horizontais × {nome_do_multiplicador(g.valor, inteiro)} = {k:.4f} (acima de 1,3, fora da 15.7.2, D-2537)")


def limite_do_projeto(projeto, edificio) -> float:
    """Limite de γz para nós fixos pelo critério `gama_z_nos_fixos` (15.5.3); quem chama `segunda_ordem_global` lê aqui."""
    from estructo import criterios as cr
    return cr.valor_efetivo("gama_z_nos_fixos", projeto.criterios, edificio.norma, edificio=edificio.id).valor


def segunda_ordem_global(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], combs,
                         limite_nos_fixos: float = 1.1, pavimentos: int | None = None, favt=None):
    """γz de cada combinação de ELU com horizontal e o dicionário {nome: (combinação majorada, γz)} que
    `combinacoes.esforcos_de_pilares` usa.
    - γz até 1,3: a combinação majorada (`majorada`) e o γz.
    - Resultante horizontal nula ou momento de tombamento quase nulo (S6-GAMA-Z-SEM-HORIZONTAL, S6-GAMA-Z-M1): sem
      tombamento a 2ª ordem global é desprezável; sai a própria combinação com γz = 1 (fator 1).
    - γz acima de 1,3 ou instável (ΔM ≥ M1): (None, γz ou None). O processo simplificado do 15.7.2 não vale, e
      `esforcos_de_pilares` recusa (pedido da frente de pilares: nada sai de 1ª ordem sem aviso).
    `favt` (D-1711, critério `gama_z_favt`, `estabilidade.favt_do_projeto`): função {combinação → (FAVt ou None,
    avisos)}, ou None quando a combinação não é de um caso de vento só. Nessas, o valor que decide o 0,95·γz e o limite
    de 1,3 é o FAVt, como o TQS (MultH = 0,95·FAVt; o γz do caso simples de vento é o mínimo); ΔM e M1 continuam os da
    combinação de cálculo, para a explicação."""
    gamas, mapa = [], {}
    hor_todos = horizontais(snap, [k.id for k in snap.casos])
    with cm.deslocamentos_guardados():      # PG.31: deslocamento de cada caso uma vez para todas as combinações
        for c in combs:
            if c.finalidade != cb.ELU or not any(n in hor_todos for n, _f in c.parcelas):
                continue
            g = gama_z(snap, resultados, c, pavimentos)
            f = favt(c) if favt is not None else None
            if f is not None:
                valor, av = f
                texto = ("instável" if valor is None else f"{valor:.4f}")
                g = replace(g, valor=valor, avisos=g.avisos + tuple(av) + (
                    f"S11-FAVT: 2ª ordem global pelo FAVt = {texto} (γz da combinação de cálculo "
                    f"{'não aplicável' if g.valor is None else f'{g.valor:.4f}'}; D-1711, como o TQS)",))
            gamas.append(g)
            if g.valor is None and any(a.startswith(("S6-GAMA-Z-SEM-HORIZONTAL", "S6-GAMA-Z-M1")) for a in g.avisos):
                mapa[c.nome] = (c, 1.0)
            else:
                mapa[c.nome] = (majorada(snap, c, g, limite_nos_fixos), g.valor)
    return gamas, mapa


__all__ = ["empuxos", "theta_do_projeto", "limite_do_projeto", "segunda_ordem_global", "theta1", "theta_a", "parametros_do_edificio", "nome_do_caso", "com_desaprumo", "GamaZ", "gama_z",
           "horizontais", "fator_global", "majorada", "majorada_acima_do_limite", "DIRECOES", "GAMA_Z_LIMITE", "FRACAO_VENTO_DESAPRUMO",
           "regime_vento_desaprumo", "momento_de_tombamento", "com_desaprumo_pelo_vento"]
