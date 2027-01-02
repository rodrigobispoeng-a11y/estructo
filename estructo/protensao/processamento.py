"""W.1 a W.4 da fatia 1 (23/11/2026): viga protendida do modelo → motor de protensão do VigaCalc → armadura passiva no
mesmo dimensionamento e na mesma armação das vigas de concreto armado. Sem Qt.

Fluxo (pedido do Eng. Rodrigo, 23/11/2026, thread «VIGA PROTENDIDA»):

1. a grelha do pavimento já resolvida (`vigas.processamento.resolver_grelha`) dá, para a viga, o diagrama de cada
   natureza de ação com fator 1 (todos os casos permanentes juntos, todos os variáveis juntos);
2. as cargas da viga saem desses diagramas: w = −dV/dx em cada trecho entre estações e P = V⁻ − V⁺ nos saltos de V
   fora dos apoios (as reações dos apoios não são cargas). Viram as cargas g e q do modelo do VigaCalc
   (`esforcos.Modelo`, tf e m, × `KN_TF` = 10 kN/tf, a convenção do app), com os vãos entre os centros dos apoios —
   os mesmos nós da grelha;
3. o VigaCalc dimensiona a protensão (`protensao_calculo.dimensionar`: traçado, perdas, hiperestático, tensões no ato e
   em serviço, ELU com Δσp das não aderentes, cortante, flecha) com o fck dos protendidos (D-530);
4. a passiva necessária do VigaCalc (`Dimensionamento.as_inf`/`as_sup`: ELU com a ativa, mínima de 17.3.5.2.1 e a do
   ato de 17.2.4.3.2) vira um momento equivalente M_eq(x): o Md que, na flexão simples das vigas de concreto armado
   (`vigas.flexao.dimensionar_md`), pede exatamente essa área. Com M_eq no lugar do Md da grelha, o mesmo
   `vigas.dimensionamento.dimensionar_viga` e o mesmo `vigas.armacao.armar_viga` armam a viga (decalagem, cortes,
   ancoragens, estribos, grampos, filas), e a mínima de cada seção passa a ser a da protendida (17.3.5.2.1), não a do
   concreto armado. Assim a passiva sai no MESMO detalhe das vigas validadas em 18/11/2026.

Hipóteses desta fatia (D-532, conservadoras, marcadas na memória):
- viga isolada biapoiada nos centros dos apoios (o modelo do VigaCalc), com as cargas da grelha, no serviço, no ato e
  no traçado; as molas dos pilares da grelha não entram neles nem no hiperestático (o momento positivo fica maior que
  o da grelha). O ELU (flexão, cortante e a passiva) usa os esforços da viga no pórtico espacial quando o critério
  `vigas_esforcos` pede, como nas vigas de concreto armado e como o V-PRO do TQS (D-2530);
- estribos pela cortante de ELU da grelha, sem o alívio da componente vertical da protensão (Vp) nem o acréscimo de Vc
  da 17.4.2.2 b (mais estribo que o VigaCalc).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from estructo.analitico import combinacoes as cm
from estructo.analitico import steel_deck_por_ocorrencia as sdo
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import elementos as el
from estructo.protensao.vigacalc import esforcos as ef
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.vigas import dimensionamento as dm
from estructo.vigas import flexao as fx
from estructo.vigas.esforcos import ELU, DiagramaViga, EsforcoViga

KN_TF = pc.KN_TF   # 10 kN/tf, a convenção do VigaCalc (D2 do app): kN ÷ 10 entra, × 10 sai
TOL_X = 1e-6
RUIDO = 1e-4        # tf e tf/m: o que a carga concentrada numa peça causa de resto de conta nas outras


class ErroProtendida(ValueError):
    pass


@dataclass
class ProtensaoDaViga:
    """O que a protensão produziu para uma viga: o modelo e o resultado do VigaCalc e as cargas tiradas da grelha."""
    modelo: ef.Modelo
    secao: fx.Secao
    fck: float
    parametros: pc.Parametros
    dimensionamento: pc.Dimensionamento
    s_origem: float                   # m, abscissa do eixo (s) do centro do primeiro apoio: x do VigaCalc = s − s_origem
    avisos: list[str] = field(default_factory=list)
    esforco_natureza: object = None   # `EsforcoViga` por natureza (G, Q): refazer com o cabo editado (Diagramas, W.8)
    # D-2530: (x do VigaCalc, M máx, M mín, V máx, V mín) de ELU da viga no pórtico espacial, e os esforços dele por
    # natureza (para a calculadora protendida); None: o ELU sai das cargas da grelha
    elu: tuple | None = None
    natureza_elu: object = None
    moveis: tuple = ()                # D-4224: os diagramas da carga concentrada do piso no pórtico, um por posição, característicos
    ocorrencias: tuple = ()          # D-4228: (ocorrência do piso, os esforços por natureza dela), quando o steel deck muda entre elas

    @property
    def ap_total(self) -> float:
        """cm², a área de todas as cordoalhas da viga."""
        return self.dimensionamento.n * self.parametros.ap

    def s(self, x) -> np.ndarray:
        return np.asarray(x, float) + self.s_origem


# ---------------------------------------------------------------------------------------------- cargas da grelha
def combinacoes_por_natureza(casos) -> list[cm.CombinacaoAnalise]:
    """Uma «combinação» por natureza com fator 1 em cada caso: «G» (permanentes) e «Q» (variáveis). Casos de outras
    naturezas (excepcionais, desaprumo) não entram nas cargas da protendida."""
    ids = [c if isinstance(c, str) else c.id for c in casos]
    proprios = {c.id: getattr(c, "tipo", "") for c in casos if not isinstance(c, str)}
    tipo = {c: (proprios.get(c) or cm.TIPO_DO_CASO.get(c, "")) for c in ids}
    g = tuple((c, 1.0) for c in ids if tipo[c] == cb.PERMANENTE)
    q = tuple((c, 1.0) for c in ids if tipo[c] == cb.VARIAVEL)
    saida = []
    if g:
        saida.append(cm.CombinacaoAnalise("G", cb.QUASE_PERMANENTE, g, "cargas da protendida (natureza)"))
    if q:
        saida.append(cm.CombinacaoAnalise("Q", cb.QUASE_PERMANENTE, q, "cargas da protendida (natureza)"))
    return saida


def cargas_do_diagrama(x, v, a: float, b: float, tipo: str, apoios=()) -> tuple[list[ef.Distribuida], list[ef.Pontual]]:
    """Cargas (tf, tf/m, x do VigaCalc a partir de `a`) que reproduzem o diagrama de cortante (kN) entre os apoios a e
    b (m, s do eixo): w = −dV/dx em cada trecho, P = V⁻ − V⁺ em cada salto dentro do vão (os saltos sobre os apoios
    são as reações). Carga para baixo positiva (convenção do VigaCalc)."""
    distr, pont = [], []
    for k in range(len(x) - 1):
        x0, x1, v0, v1 = float(x[k]), float(x[k + 1]), float(v[k]), float(v[k + 1])
        if x1 - x0 <= TOL_X:
            sobre_apoio = any(s0 - 1e-3 <= x0 <= s1 + 1e-3 for s0, s1 in apoios)   # salto = reação (contínua)
            if a + 1e-3 < x0 < b - 1e-3 and abs(v0 - v1) > 1e-9 and not sobre_apoio:
                pont.append(ef.Pontual(x0 - a, (v0 - v1) / KN_TF, tipo))
            continue
        lo, hi = max(x0, a), min(x1, b)
        if hi - lo <= TOL_X:
            continue
        w = -(v1 - v0) / (x1 - x0) / KN_TF
        if abs(w) > 1e-12:
            distr.append(ef.Distribuida(lo - a, hi - a, w, w, tipo))
    return distr, pont


def cargas_na_ponta(x, v, m, a: float, b: float, tipo: str, livre_ini: bool, livre_fim: bool) -> list[ef.Pontual]:
    """D-1700 (OBRA-9 R02, VPROT203: a V215 pendurada na ponta do balanço): na ponta livre o diagrama da grelha já
    começa (ou acaba) com o cortante da carga concentrada ali (a viga que se apoia na ponta), e o salto de 0 a V
    fica fora das estações. A carga é P = −V no início e P = V no fim (equilíbrio do elemento da ponta), no ponto em
    que o momento se anula: s = s_ponta − M/V (M = 0 sob a carga na ponta livre), limitado à ponta do modelo (a, b)
    e à primeira (última) estação. Carga para baixo positiva, tf (÷ 10)."""
    saida = []
    if len(x) < 2:
        return saida
    for livre, i, lado in ((livre_ini, 0, -1), (livre_fim, len(x) - 1, 1)):
        if not livre or abs(float(v[i])) <= 1e-6:
            continue
        xi, vi, mi = float(x[i]), float(v[i]), float(m[i]) if m is not None else 0.0
        s = xi - mi / vi
        s = min(max(s, a), xi) if lado < 0 else min(max(s, xi), b)
        p = -vi if lado < 0 else vi
        saida.append(ef.Pontual(s - a, p / KN_TF, tipo))
    return saida


def modelo_da_viga(entrada, esf_natureza: EsforcoViga) -> tuple[ef.Modelo, float]:
    """Modelo do VigaCalc e o s do primeiro nó. Fatia 1 (biapoiada) e fatia 2 (23/11/2026: contínua e balanços): um
    tramo entre os centros de apoios vizinhos; o balanço vai do centro do apoio extremo à ponta livre (extremidade
    LIVRE). Apoios simples (rótula) em todos os apoios, como na grelha do pavimento; o hiperestático de protensão sai
    do próprio modelo do VigaCalc (Naaman, cap. 9; Lin & Burns, cap. 10)."""
    apoios = sorted(entrada.apoios, key=lambda ap: ap.s0)
    if len(apoios) < 2:
        raise ErroProtendida(f"{entrada.nome}: a viga protendida precisa de pelo menos dois apoios "
                             f"({len(apoios)} apoio(s)).")
    centros = [ap.centro for ap in apoios]
    livre_ini = any(v.balanco and v.apoio_esq is None for v in entrada.vaos)
    livre_fim = any(v.balanco and v.apoio_dir is None for v in entrada.vaos)
    nos = ([entrada.s_inicio] if livre_ini else []) + centros + ([entrada.s_fim] if livre_fim else [])
    a, b = nos[0], nos[-1]
    distr, pont = [], []
    for d in esf_natureza.diagramas:
        tipo = ef.G if d.nome == "G" else ef.Q
        dd, pp = cargas_do_diagrama(d.x, d.v, a, b, tipo, [(ap.s0, ap.s1) for ap in apoios])
        distr += dd
        pont += pp + cargas_na_ponta(d.x, d.v, d.m, a, b, tipo, livre_ini, livre_fim)
    tramos = [ef.Tramo(x1 - x0) for x0, x1 in zip(nos, nos[1:])]
    ext = (ef.LIVRE if livre_ini else ef.SIMPLES, ef.LIVRE if livre_fim else ef.SIMPLES)
    return ef.Modelo(tramos, ext, pont, distr), a


def cargas_moveis(entrada, m: ef.Modelo, s0: float, diagramas) -> tuple:
    """D-4224: as cargas (tf) de cada posição da carga concentrada do piso na viga, dos `diagramas` dela no pórtico, como as das naturezas em
    `modelo_da_viga`. A posição que não põe carga entre os apoios não entra."""
    fim, faixas, saida = s0 + sum(t.vao for t in m.tramos), [(ap.s0, ap.s1) for ap in entrada.apoios], []
    for d in diagramas:
        distr, pont = cargas_do_diagrama(d.x, d.v, s0, fim, ef.Q, faixas)
        pont += cargas_na_ponta(d.x, d.v, d.m, s0, fim, ef.Q, m.ext[0] == ef.LIVRE, m.ext[1] == ef.LIVRE)
        distr, pont = [q for q in distr if abs(q.w1) > RUIDO], [q for q in pont if abs(q.p) > RUIDO]
        if distr or pont:
            saida.append((tuple(pont), tuple(distr)))
    return tuple(saida)


# ---------------------------------------------------------------------------------------------- parâmetros
def nivel_padrao(caa: str) -> int:
    """NBR 6118:2023, tabela 13.4: pós-tração em CAA I e II → nível 1 (protensão parcial); III e IV → nível 2
    (limitada). Mesma regra do VigaCalc (`interface/pagina_protensao._nivel_padrao`)."""
    return 1 if caa in ("I", "II") else 2


def psi_das_variaveis(projeto, edificio, casos=()) -> tuple[float, float]:
    """D-2870: (ψ1, ψ2) da viga protendida: os critérios `psi1_variavel` e `psi2_variavel`, como na grelha e no pórtico
    (`combinacoes.coeficientes_do_projeto`; NBR 6118:2023, tabela 11.2). Hipótese conservadora: o VigaCalc junta todas as
    variáveis numa só, então valem os maiores ψ1 e ψ2 entre os critérios e os casos variáveis com ψ próprio (D-469)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    psi1, psi2 = (float(cr.valor_efetivo(k, crit, getattr(edificio, "norma", ""),
                                         edificio=getattr(edificio, "id", None)).valor)
                  for k in ("psi1_variavel", "psi2_variavel"))
    proprios = [c.psi for c in casos if getattr(c, "tipo", "") == cb.VARIAVEL and getattr(c, "psi", None) is not None]
    return max([psi1, *(p[1] for p in proprios)]), max([psi2, *(p[2] for p in proprios)])


ATIVA_DO_CRITERIO = {"Inicial": "ini", "Final": "fim", "Ambas": "ambas"}


@dataclass(frozen=True)
class ParametrosEstructo(pc.Parametros):
    """Os parâmetros do VigaCalc com a tensão no macaco como critério (Eng. Rodrigo, 23/11/2026: o alongamento do
    escritório fica em 6,5 a 6,7 mm por metro de cabo, o que pede cerca de 0,70·fptk na saída do macaco, abaixo do
    máximo da norma). `frac_fptk` = σpi/fptk, sempre limitada a min(0,80·fptk; 0,88·fpyk) (NBR 6118:2023, 9.6.1.2.1,
    pós-tração com cordoalhas engraxadas RB)."""

    frac_fptk: float = 0.70

    @property
    def sigma_pi(self) -> float:
        return min(self.frac_fptk * self.fptk, 0.80 * self.fptk, 0.88 * self.fpyk)


def parametros_da_viga(edificio, viga, projeto=None, pavimento=None, casos=()) -> pc.Parametros:
    """Padrões do VigaCalc (`interface/pagina_protensao.CAMPOS`): β = 80 %, ativa na ponta inicial, cabo a 4 cm das
    faces, contracurva a 10 % do vão, fckj = 25 MPa aos 7 dias, U = 75 %, encunhamento 6 mm, μ = 0,05, perdas
    diferidas calculadas, 70 % de g no ato, nível pela CAA, compressão em serviço 0,60 fck, ancoragem no centroide,
    trecho reto de 50 cm a partir da face. ψ1/ψ2 dos critérios e dos `casos` da grelha (`psi_das_variaveis`).
    Desde 23/11/2026 os valores vêm da Central de critérios («protensao_*», por escritório, edifício, pavimento ou
    viga), com estes padrões."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()

    def v(k):
        return cr.valor_efetivo(f"protensao_{k}", crit, getattr(edificio, "norma", ""), edificio=getattr(edificio, "id", None),
                                pavimento=getattr(pavimento, "id", None), elemento=getattr(viga, "id", None)).valor
    caa = getattr(edificio, "caa_projeto", "II")
    psi1, psi2 = psi_das_variaveis(projeto, edificio, casos)
    nivel = nivel_padrao(caa) if v("nivel") == "Pela CAA" else int(v("nivel"))
    num = {k: float(v(k)) for k in ("beta", "a_inf", "a_sup", "inflexao", "fckj", "t0", "umidade", "encunhamento",
                                     "mu", "frac_g_ato", "comp_servico", "raio_minimo")}
    return ParametrosEstructo(ativa=ATIVA_DO_CRITERIO[v("ativa")], nivel=nivel, psi1=psi1, psi2=psi2,
                              frac_fptk=float(v("frac_fptk")), **num)


def reto_da_face(projeto, edificio, pavimento=None, viga=None) -> float:
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    return float(cr.valor_efetivo("protensao_reto_face", crit, getattr(edificio, "norma", ""),
                                  edificio=getattr(edificio, "id", None), pavimento=getattr(pavimento, "id", None),
                                  elemento=getattr(viga, "id", None)).valor)


def reto_do_eixo(entrada, reto_da_face: float = 0.50) -> tuple[float, float]:
    """O trecho reto junto às ancoragens é dado da face (50 cm, D69 do VigaCalc); o motor mede do eixo do apoio."""
    apoios = sorted(entrada.apoios, key=lambda ap: ap.s0)
    return (max(reto_da_face - apoios[0].largura / 2, 0.0), max(reto_da_face - apoios[-1].largura / 2, 0.0))


# ---------------------------------------------------------------------------------------------- dimensionamento
def mesa_da_protendida(proc, projeto, edificio, viga, entrada) -> tuple[float, float] | None:
    """D-1701 (OBRA-9 R02, VPROT203: o TQS calcula a protendida em T, «B COLAB.S» 2,98 m e capa de 4 cm no VGESFS,
    a mesma mesa da grelha do Estructo): (abas, hf) em m da mesa colaborante da grelha (VT.1, D-1630; 14.6.2.2) para a
    seção ÚNICA do VigaCalc: a menor soma das abas e a menor hf dos vãos entre apoios (`VigaEntrada.mesa_vao`, a favor
    da segurança); balanços não entram. None: critério `vigas_secao_t` desligado, sem mesa ou um vão retangular."""
    from estructo.vigas import processamento as pv
    if proc is None or not pv.secao_t_ligada(projeto, edificio, viga):
        return None
    mesas = pv.mesas_da_viga(getattr(proc, "snapshot", None), viga.id, entrada.inclinacao)
    if not mesas:
        return None
    com = replace(entrada, mesas=mesas)
    vaos = [v for v in com.vaos if not v.balanco] or list(com.vaos)
    lidas = [com.mesa_vao(v) for v in vaos]
    if not lidas or any(x is None for x in lidas):
        return None
    abas, hf = min(x[0] for x in lidas), min(x[1] for x in lidas)
    if abas <= 1e-9 or not 0.0 < hf < float(entrada.h):
        return None
    return abas, hf


def envoltoria_elu(esforco: EsforcoViga, s_origem: float) -> tuple:
    """D-2530: (x m do VigaCalc, M máx, M mín, V máx, V mín) da envoltória de ELU do esforço (já ponderada)."""
    env = esforco.envoltoria(ELU)
    return (np.asarray(env.x, float) - s_origem, *(np.asarray(y, float) for y in (env.m_max, env.m_min,
                                                                                  env.v_max, env.v_min)))


def natureza_do_portico(edificio, pavimento_id: str, viga_id: str, portico, eixo) -> EsforcoViga:
    """D-2530: os esforços da viga no pórtico por natureza (G e Q com fator 1, sem o vento), para a calculadora
    protendida: do VTN, se houver, ou do enrijecido, ou do principal; no pavimento repetido, da ocorrência de maiores
    momentos de G + Q, o positivo mais o negativo (D-4228: só o positivo escolhia a menos carregada na viga com balanço)."""
    from estructo.vigas import leitura as lt
    snap, resultados = getattr(portico, "vtn", None) or getattr(portico, "enrijecido", None) or portico[:2]
    combs = combinacoes_por_natureza(portico[0].casos)
    ocorrencias = [i.indice for i in edificio.instancias_de(pavimento_id)] or [1]
    lidos = [lt.esforco_do_solver(snap, resultados, combs, viga_id, tipo=lt.PORTICO, ocorrencia=k, eixo=eixo)
             for k in ocorrencias]
    return max(lidos, key=lambda e: sum(max(d.m) - min(d.m) for d in e.diagramas))


def dimensionar(entrada, esf_natureza: EsforcoViga, edificio, pavimento, viga,
                parametros: pc.Parametros | None = None, edicoes: tuple = (), projeto=None,
                mesa: tuple[float, float] | None = None, secao: fx.Secao | None = None,
                esforco_elu: EsforcoViga | None = None, elu: tuple | None = None, casos=(), moveis: tuple = ()) -> ProtensaoDaViga:
    """Protensão da viga pelo VigaCalc, com o fck dos protendidos (D-530) e os critérios «protensao_*» do `projeto`.
    Com `parametros` (o recálculo dos Diagramas), eles valem como estão, com o trecho reto já em coordenadas do
    eixo. `esforco_elu`: os esforços da viga no pórtico, para o ELU (D-2530); `elu`: a envoltória deles já lida.
    `casos`: os casos da grelha, pelos ψ próprios (D-2870). `moveis`: os diagramas da carga concentrada do piso, um por posição (D-4224)."""
    m, s0 = modelo_da_viga(entrada, esf_natureza)
    if esforco_elu is not None:
        elu = envoltoria_elu(esforco_elu, s0)
    if parametros is not None:
        par = parametros
    else:
        par = parametros_da_viga(edificio, viga, projeto, pavimento, casos)
        par = replace(par, reto_ancoragem=reto_do_eixo(entrada, reto_da_face(projeto, edificio, pavimento, viga)))
    b, h = entrada.b * 100.0, entrada.h * 100.0
    if secao is not None:                       # o recálculo dos Diagramas: a mesma seção do processamento
        sec = secao
    elif mesa is not None:                      # D-1701: seção T com a mesa da grelha (`mesa_da_protendida`)
        sec = fx.secao(b, h, b + mesa[0] * 100.0, mesa[1] * 100.0)
    else:
        sec = fx.secao(b, h)
    fck = float(edificio.fck_protendido(pavimento))
    try:
        r = pc.dimensionar(m, sec, fck, par, edicoes=tuple(edicoes), elu=elu, moveis=cargas_moveis(entrada, m, s0, moveis))
    except (pc.ErroProtensao, fx.ErroEntrada, ef.ErroCargas) as erro:
        raise ErroProtendida(f"{entrada.nome}: {erro}") from None
    return ProtensaoDaViga(m, sec, fck, par, r, s0, list(r.avisos), esforco_natureza=esf_natureza, elu=elu, moveis=tuple(moveis))


# ---------------------------------------------------------------------------------------------- passiva
def momento_equivalente(as_cm2: float, bw: float, h: float, dl: float, fck: float, fyk: float,
                        crit=fx.pm.PADRAO) -> float:
    """Md (kN·m, ≥ 0) que pede `as_cm2` de armadura tracionada na flexão simples das vigas de concreto armado
    (`vigas.flexao.dimensionar_md`, as mesmas medidas em m). Bisseção: As(Md) é crescente."""
    if as_cm2 <= 1e-9:
        return 0.0

    def area(md):
        return fx.dimensionar_md(bw, h, dl, fck, md, fyk, crit=crit).as_calc

    lo, hi = 0.0, max(1.0, as_cm2 * 1e-4 * fyk * 1e3 / crit.gama_s * (h - dl))   # As·fyd·d, kN·m
    while area(hi) < as_cm2:
        hi *= 2.0
        if hi > 1e6:
            raise ErroProtendida("a passiva da protensão não cabe na seção como armadura simples")
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if area(mid) < as_cm2:
            lo = mid
        else:
            hi = mid
    return hi


def esforco_equivalente(esforco_elu: EsforcoViga, prot: ProtensaoDaViga, entrada, par: dm.ParametrosViga
                        ) -> EsforcoViga:
    """O esforço de ELU da grelha com o momento trocado pelo M_eq da passiva da protensão (V e T da grelha)."""
    r = prot.dimensionamento
    xs = prot.s(r.x)
    dl = par.d_linha

    # a área calculada (ELU com a ativa e a do ato), sem a mínima: a mínima entra pela seção (`as_min`). O Md da
    # protensão (VigaCalc) desempata as seções de área igual (a seção do vão fica onde o momento é máximo)
    calc_inf = np.maximum(r.as_elu_inf, r.as_ato_inf if r.as_ato_inf is not None else 0.0)
    calc_sup = np.maximum(r.as_elu_sup, r.as_ato_sup if r.as_ato_sup is not None else 0.0)
    md_max, md_min = (np.asarray(m_, float) for m_ in r.md)

    def meq(s, positivo):
        a = float(np.interp(s, xs, calc_inf if positivo else calc_sup))
        bw, h = entrada.secao(s)
        m = momento_equivalente(a, bw, h, dl, par.fck, par.fyk, par.crit)
        desempate = 1e-6 * float(np.interp(s, xs, np.maximum(md_max, 0.0) if positivo else np.maximum(-md_min, 0.0)))
        return m + desempate if positivo else -(m + desempate)

    diagramas = []
    for d in esforco_elu.diagramas:
        if d.tipo != ELU:
            continue
        x = d.x
        mpos = tuple(meq(s, True) for s in x)
        mneg = tuple(meq(s, False) for s in x)
        diagramas.append(DiagramaViga(f"{d.nome} (passiva+)", ELU, x, mpos, d.v, d.t, d.cargas))
        diagramas.append(DiagramaViga(f"{d.nome} (passiva−)", ELU, x, mneg, d.v, d.t, d.cargas))
    if not diagramas:
        raise ErroProtendida(f"{entrada.nome}: sem combinação de ELU na grelha")
    ident = f"{esforco_elu.identificacao}; momento da passiva da protensão (VigaCalc, M_eq)"
    return EsforcoViga(esforco_elu.viga_id, esforco_elu.origem, tuple(diagramas), ident, esforco_elu.avisos)


def _sem_momento(sf: dm.SecaoFlexao, entrada, prot: ProtensaoDaViga, desprezivel: float) -> bool:
    """D-4557: o negativo desprezível (D-2352) no apoio extremo em viga, pelo maior Md da protensão (ELU com o
    hiperestático) no trecho negativo que chega nele. O M_eq não serve: é quase nulo sempre que a ativa basta, e a mínima sumia dali."""
    if sf.md >= 0.0 or sf.resultado.as_calc > 1e-3:
        return False
    apoio, extremos = dm.apoio_do_rotulo(entrada, sf), sorted(entrada.apoios, key=dm.chave_do_apoio)
    if apoio is None or apoio.tipo != dm.VIGA or apoio not in (extremos[0], extremos[-1]):
        return False
    r = prot.dimensionamento
    xs, md = np.asarray(prot.s(r.x), float), np.asarray(r.md[1], float)
    aqui = np.flatnonzero((xs >= apoio.s0 - 0.10) & (xs <= apoio.s1 + 0.10) & (md < 0.0))
    if not len(aqui):
        return True
    i, j = int(aqui[0]), int(aqui[-1])
    while i > 0 and md[i - 1] < 0.0:
        i -= 1
    while j < len(md) - 1 and md[j + 1] < 0.0:
        j += 1
    return float(md[i:j + 1].min()) > -desprezivel


def minima_da_secao(prot: ProtensaoDaViga, sec: fx.Secao) -> float:
    """D-4557: a mínima (cm²) da seção dali. O VigaCalc tem uma seção só, a de referência; na viga de altura ou largura variável o lado maior pede mais:
    máx(ρmín − 0,5·ρp; 0,5·ρmín)·A, com ρp = Ap/A (17.3.5.2.1 e Tabela 19.1, a hipótese do motor), e a mesa da seção de cálculo. Nunca menor que a dele."""
    r, ref = prot.dimensionamento, prot.secao
    area = sec.bw * sec.h + ref.area - ref.bw * ref.h
    rho = fx.pm.rho_min_tabela(prot.fck)
    return max(float(r.as_min), rho * area - 0.5 * prot.ap_total, 0.5 * rho * area)


def dimensionamento_da_passiva(entrada, esforco_elu: EsforcoViga, prot: ProtensaoDaViga, par: dm.ParametrosViga
                               ) -> dm.ResultadoViga:
    """`vigas.dimensionamento.dimensionar_viga` com o M_eq da passiva; a mínima de cada seção passa a ser a da
    protendida (VigaCalc, 17.3.5.2.1), sem a do concreto armado."""
    esf = esforco_equivalente(esforco_elu, prot, entrada, par)
    # D-2364: o M_eq inverte a área do VigaCalc com o d′ fixo (`par.d_linha`); a altura útil com o estribo de cada vão
    # (`estribo_do_vao_d`, D-2321) mudaria a área de volta (estribo mínimo de 12 cm sobe a bitola: ø6,3 em vez de ø5)
    # D-2495/D-2496: as leituras do CAD/Vigas das vigas de concreto armado ficam fora: o momento equivalente devolve a
    # área da passiva só com o d′ e a seção com que foi montado, e o cortante da protendida não foi conferido no RELDTVeT
    res = dm.dimensionar_viga(entrada, esf, replace(par, estribo_do_vao_d=False, cg_minimo_positivo_d=False,
                                                    positivo_pontos_leitura=0, cortante_eixo_apoio_tqs=False,
                                                    cortante_yg_tqs=False, negativo_desprezivel_apoio_viga=0.0))

    def com_a_minima(sf):
        """A seção com a mínima da protendida; a do apoio volta à do meio dele, sem a mínima do lado que mandava."""
        sf = sf.do_meio or sf
        return replace(sf, resultado=replace(sf.resultado, as_min=minima_da_secao(prot, sf.resultado.sec), as_min_md=0.0), lado_que_manda="", do_meio=None)
    # D-4557: os lados de apoio também, para a conferência da As de cima, e o apoio volta a levar a do lado que pede mais
    flexao, lados, faces = ([com_a_minima(sf) for sf in secoes if not _sem_momento(sf, entrada, prot, par.negativo_desprezivel_apoio_viga)]
                            for secoes in (res.flexao, res.flexao_lados, res.flexao_faces))
    flexao = dm.apoio_pelas_faces(entrada, flexao, faces)
    # os avisos da mínima do concreto armado não valem: a mínima é a da protendida
    avisos = tuple(a for a in res.avisos if "As,min" not in a and "mínima" not in a.lower())
    return replace(res, flexao=tuple(flexao), flexao_lados=tuple(lados), flexao_faces=tuple(faces),
                   avisos=avisos + ("Viga protendida: passiva pelo motor do VigaCalc (ELU com a ativa, mínima e ato), D-532.",))


def area_da_passiva(prot: ProtensaoDaViga, s: float, face: str = "inf") -> float:
    r = prot.dimensionamento
    return float(np.interp(s, prot.s(r.x), r.as_inf if face == "inf" else r.as_sup))


def protendidas_do_pavimento(pav, vigas=None) -> list:
    return [v for v in pav.vigas if el.viga_protendida_no_detalhe(v) and (vigas is None or v.id in vigas)]


def _naturezas_da_grelha(proc, outras, naturezas, viga_id: str, ocorrencia: int, eixo) -> list[tuple[int, EsforcoViga]]:
    """(ocorrência do piso, os esforços por natureza na grelha): a primeira e, com outro steel deck, as demais (D-4228)."""
    from estructo.vigas import leitura as lt
    lidos = [(ocorrencia, lt.esforco_do_solver(proc.snapshot, proc.resultados, naturezas, viga_id, ocorrencia=ocorrencia, eixo=eixo))]
    for k, dela in outras.por_ocorrencia(naturezas) if outras else ():
        lidos.append((k, lt.esforco_do_solver(outras.snapshot, outras.resultados, dela, viga_id, ocorrencia=ocorrencia, eixo=eixo)))
    return lidos


def mais_exigente(protensoes: list[tuple[int, ProtensaoDaViga]], entrada) -> ProtensaoDaViga:
    """D-4228: `protensoes` de cada ocorrência do piso (ocorrência, protensão). Vale o cabo da que pede mais cordoalhas (ou da que não passa); ele é
    conferido com as cargas das outras, a passiva e a flecha são as maiores de todas e a verificação que não passa em outra entra nas dele, com aviso."""
    if len(protensoes) == 1:
        return protensoes[0][1]

    def exigencia(par):
        r = par[1].dimensionamento
        return not (r.ok_servico and r.ok_elu), r.n, float(np.sum(r.as_inf + r.as_sup))
    escolhida, prot = max(protensoes, key=exigencia)
    r, passivas, flechas = prot.dimensionamento, {}, list(prot.dimensionamento.flechas)
    verificacoes, ok_elu = list(r.verificacoes), r.ok_elu
    for k, dela in protensoes:
        if k == escolhida:
            continue
        o = pc.com_outras_cargas(r, dela.modelo, dela.fck, elu=dela.elu, moveis=cargas_moveis(entrada, dela.modelo, dela.s_origem, dela.moveis))
        for campo in ("as_inf", "as_sup", "as_elu_inf", "as_elu_sup", "as_ato_inf", "as_ato_sup"):
            minha, outra = passivas.get(campo, getattr(r, campo)), getattr(o, campo)
            if minha is not None and outra is not None:
                passivas[campo] = np.maximum(minha, np.interp(r.x, o.x, outra))
        flechas = [max(a, b, key=lambda f: abs(f[2])) for a, b in zip(flechas, o.flechas)]
        verificacoes += [v for v in o.verificacoes if not v.ok]
        if not o.ok_elu and ok_elu:
            prot.avisos.append(f"ELU: a viga não passa com as cargas da ocorrência {k} do piso.")
        ok_elu = ok_elu and o.ok_elu
        if not o.ok_servico and r.ok_servico:
            falhas = sorted({v.combo for v in o.verificacoes if not v.ok and v.combo != "ato"})
            prot.avisos.append(f"Cabo dimensionado com as cargas da ocorrência {escolhida} do piso: com as da ocorrência {k}, as tensões em serviço passam do "
                               f"limite ({', '.join(falhas)}).")
        prot.avisos += [f"Ocorrência {k} do piso: {a}" for a in o.avisos if a not in r.avisos]
    prot.dimensionamento = replace(r, flechas=flechas, verificacoes=verificacoes, ok_elu=ok_elu, **passivas)
    prot.ocorrencias = tuple((k, dela.esforco_natureza) for k, dela in protensoes)
    return prot


def processar_protendidas(projeto, edificio, proc, ocorrencia: int = 1, vigas=None, andamento=None,
                          portico=None) -> None:
    """Acrescenta ao `ProcessamentoGrelha` do pavimento as vigas protendidas: `VigaProcessada` com o dimensionamento e
    a armação da passiva (os mesmos das vigas de concreto armado) e `protensao` com o resultado do VigaCalc. A viga
    que não fecha fica com `erro`, como as outras. `portico`: o pórtico resolvido; com ele e o critério `vigas_esforcos`
    no pórtico, o ELU sai dele (D-2530). Sem ele, a viga já processada com o pórtico (o detalhe refeito depois de editar
    o cabo) mantém os esforços de ELU que tinha."""
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.vigas import armacao as am
    from estructo.vigas import entrada as en
    from estructo.vigas import leitura as lt
    from estructo.vigas import processamento as pv
    pav = next(p for p in edificio.pavimentos if p.id == proc.pavimento_id)
    naturezas, outras = combinacoes_por_natureza(proc.snapshot.casos), sdo.outras(projeto, edificio, proc)
    from estructo.lajes import hiperestatico as hp
    sob_rpu = hp.vigas_sob_rpu(proc.snapshot)
    for v in protendidas_do_pavimento(pav, vigas):
        if andamento is not None:
            andamento(f"{v.nome}: protensão")
        # D-2103: a viga sob a RPU sai sem o hiperestático da grelha (o VigaCalc já tem o do próprio cabo)
        combs = hp.sem_hiperestatico(proc.combinacoes) if v.id in sob_rpu else proc.combinacoes
        anterior = proc.vigas.get(v.id)
        vp = pv.VigaProcessada(v.id, v.nome)
        proc.vigas[v.id] = vp
        try:
            vp.entrada = en.entrada_da_viga(edificio, pav.id, v.id, soltas=pv.regra_das_vigas_soltas(projeto, edificio))
            guardada = getattr(anterior, "protensao", None) if portico is None else None
            if getattr(guardada, "elu", None) is not None:
                vp.esforco, do_portico, natureza_elu = anterior.esforco, True, guardada.natureza_elu
                moveis = getattr(guardada, "moveis", ())
            else:
                vp.esforco, do_portico = pv.esforco_de_calculo(proc, projeto, edificio, vp, ocorrencia, portico, combs)
                natureza_elu = (natureza_do_portico(edificio, pav.id, v.id, portico, vp.entrada.eixo)
                                if do_portico else None)
                concentrada = ccp.nas_da_transicao(edificio, portico) if do_portico else None
                moveis = concentrada.so_a_forca(edificio, pav.id, v.id, vp.entrada.eixo) if concentrada else ()
            protensoes = [(k, dimensionar(vp.entrada, esf_n, edificio, pav, v,
                                          edicoes=tuple(tuple(e) for e in (getattr(v, "cabo_edicoes", None) or ())),
                                          projeto=projeto,
                                          mesa=mesa_da_protendida(proc, projeto, edificio, v, vp.entrada),
                                          esforco_elu=vp.esforco if do_portico else None, casos=proc.snapshot.casos, moveis=moveis))
                          for k, esf_n in _naturezas_da_grelha(proc, outras, naturezas, v.id, ocorrencia, vp.entrada.eixo)]
            vp.protensao = mais_exigente(protensoes, vp.entrada)
            vp.protensao.natureza_elu = natureza_elu
            par = pv.parametros_da_viga(projeto, edificio, pav, v)
            par = replace(par, fck=vp.protensao.fck)
            vp.dimensionamento = dimensionamento_da_passiva(vp.entrada, vp.esforco, vp.protensao, par)
            # OBRA-3 R02, VP201 (Eng. Rodrigo, 09/12/2026): a passiva segue os critérios de detalhamento das vigas de
            # concreto armado (bitola de flexão por seção, barras por face, folga para menos barras); antes saía com os
            # padrões da armação (Ø16 em 4 camadas de 2 barras no apoio da VP201, onde Ø20 dá menos camadas)
            # D-2003 (CAL.12): na protendida a força do tirante no apoio extremo vai ao cabo ancorado na placa da ponta
            # (fretagem na mesma zona, D-536); os grampos horizontais da passiva ficam só onde o gancho não cabe (D-409)
            par_arm = replace(pv.parametros_armacao(projeto, edificio, v), ancoragem_reta_no_apoio=False)
            vp.armacao = am.armar_viga(vp.dimensionamento, par_arm)
            if passiva_do_tqs(projeto, edificio, pav, v):
                _passiva_do_tqs(pav, v, vp)
            vp.dimensionamento = am.conferir_furos(vp.dimensionamento, vp.armacao, par_arm)      # V.6c4b2
        except (ErroProtendida, en.ErroEntradaViga, lt.ErroLeitura, dm.ErroDimensionamento, ValueError) as erro:
            vp.erro = str(erro)
            continue
        vp.avisos += list(vp.protensao.avisos) + list(vp.dimensionamento.avisos)
        vp.avisos += list(am.cobertura(vp.armacao.barras, vp.dimensionamento, par_arm, final=True))
        if not passiva_do_tqs(projeto, edificio, pav, v):
            vp.sem_barra = am.sem_barra(vp.armacao.barras, vp.dimensionamento, par_arm)          # D-2707
            vp.falta_no_apoio = am.falta_no_apoio(vp.armacao.barras, vp.dimensionamento)     # D-4557
    # 18.3.6: a protendida que recebe outra viga e a viga armada que recebe uma protendida também levam a suspensão
    pv.suspensoes(proc, projeto, edificio)


def passiva_do_tqs(projeto, edificio, pavimento=None, viga=None) -> bool:
    """Critério «Protensão: passiva das vigas protendidas pelo desenho do TQS» (D-1764), por viga."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    return bool(cr.valor_efetivo("protensao_passiva_do_tqs", crit, getattr(edificio, "norma", ""),
                                 edificio=getattr(edificio, "id", None), pavimento=getattr(pavimento, "id", None),
                                 elemento=getattr(viga, "id", None)).valor)


def armadura_tqs_da_protendida(pav, viga) -> dict | None:
    """D-1764 (OBRA-15, Eng. Rodrigo, 18/12/2026: «manter as armaduras passivas detalhadas do TQS»): a armadura do
    desenho do TQS que vale para a passiva da protendida. A igualada no TQS (D-1762, `igualado` = a primeira do grupo)
    usa o desenho da primeira, que traz o título do grupo «Va=Vb» com ela; o desenho próprio da igualada é anterior à
    igualação. Sem desenho do TQS: None (a passiva sai do cálculo, decisão de 10/12/2026)."""
    cabeca_id = getattr(viga, "igualado", "") or ""
    if cabeca_id and cabeca_id != viga.id:
        cabeca = next((x for x in pav.vigas if x.id == cabeca_id), None)
        dados = getattr(cabeca, "armadura_tqs", None) or {}
        nomes = {n.upper() for n in (dados.get("iguais") or [])}
        if nomes & ({viga.nome.upper(), (getattr(viga, "titulo_tqs", "") or "").upper()} - {""}):
            return dados
    return getattr(viga, "armadura_tqs", None) or None


def _passiva_do_tqs(pav, viga, vp) -> None:
    """D-1764: a passiva da protendida com as posições do desenho do TQS (`tqs.armadura_vigas.armacao_importada`, a
    mesma do T.5N2 das vigas de concreto armado) no lugar da armada pelo cálculo. O dimensionamento da passiva do
    VigaCalc continua: a cobertura (`armacao.cobertura`) confere o desenho do TQS contra ele e avisa o que faltar."""
    from estructo.tqs.armadura_vigas import armacao_importada
    from estructo.vigas import armacao as am
    dados = armadura_tqs_da_protendida(pav, viga)
    if not dados:
        return
    pv = vp.dimensionamento.parametros
    try:
        arm = armacao_importada(vp.entrada, dados, am.ACO_TABELA.get(pv.fyk, "50A"), pv.cobrimento * am.CM)
    except (ValueError, KeyError) as erro:        # desenho que não monta: fica a passiva calculada, avisada
        vp.avisos.append(f"passiva do TQS não importada ({str(erro)[:120]}); fica a passiva calculada (D-1764)")
        return
    _mrd_das_importadas(arm, vp.dimensionamento)
    vp.armacao = arm
    do_grupo = dados is not getattr(viga, "armadura_tqs", None)
    vp.igualada_no_tqs = do_grupo           # D-1764: sai no detalhe da primeira (`vigas_do_modelo.documentos`)
    origem = "da primeira do grupo igualado" if do_grupo else "da viga"
    vp.avisos.append(f"passiva pelo desenho do TQS {origem} ({dados.get('arquivo') or 'DWG'}), D-1764")


def _mrd_das_importadas(arm, res) -> None:
    """D-1764: as barras principais do desenho do TQS chegam com `mrd_barra` = 0, e a cobertura (`armacao.descobertos`)
    e o ELS só contam as barras com `mrd_barra` > 0: sem isto, toda a passiva do TQS «resistia 0,00 kN·m». Cada barra
    recebe o MRd por barra das n barras dela na face, pela área equivalente em φ_long (`armacao.capacidade`, 17.2.2, e
    `_cap_equivalente`, D-726); a cobertura recalcula o MRd do ponto pelo arranjo, este valor só marca a barra."""
    from estructo.vigas import armacao as am
    from estructo.vigas import parametros as pm
    cap_fn = am.capacidade(res)
    phi_l = res.parametros.phi_long
    for k, b in enumerate(arm.barras):
        if b.papel != am.PRINCIPAL or b.face not in (am.INFERIOR, am.SUPERIOR) or b.mrd_barra > 0:
            continue
        n = b.qtd * pm.area_barra(b.phi) / pm.area_barra(phi_l)
        cap = am._cap_equivalente(cap_fn, b.face, n, (0, 0.0))
        nova = replace(b, mrd_barra=(cap / b.qtd) if cap else 1e-3)   # sem arranjo que caiba: só a marca de principal
        arm.barras[k] = nova
        if arm.marcas and id(b) in arm.marcas:                   # o número de posição do TQS vai com a barra
            arm.marcas[id(nova)] = arm.marcas.pop(id(b))


def n_cordoalhas(prot: ProtensaoDaViga) -> int:
    return int(prot.dimensionamento.n)

