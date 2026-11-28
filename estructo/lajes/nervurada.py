"""Laje nervurada bidirecional moldada no local, com cubetas (fatia 6 de lajes, 22/11/2026). Sem Qt; kN, m (áreas em
cm²).

Cadeia (como a treliçada, `lajes.trelicada`): grelha do pavimento com as linhas nas nervuras (K.3d8b, D-99) →
`esforcos.momentos` (pico por alinhamento = por nervura) → `dimensionar` (nervuras das duas direções, negativos na
capa) → `armar_positivos` (barras por nervura). Hipóteses marcadas na D-500.

Nervura (D-500 itens 1 a 4), NBR 6118:2023:
- seção T da fôrma do catálogo com a capa (`formas_nervura.secao_da_nervura`): hf = capa, h = capa + altura da fôrma;
  alma bw = a menor largura da nervura (embaixo nas cubetas, conservador); largura colaborante 14.6.2.2: bf = bw + 2·b1,
  b1 ≤ 0,5·b2 (b2 = intereixo − bw) e b1 ≤ 0,10·a, com a = l, 0,75·l ou 0,60·l (l = vão entre eixos); bf ≤ intereixo;
- Md da nervura = m·b do alinhamento da grelha (m = M/b por metro, agrupado pelos %M1/%M2 do TQS, D-444; b = largura
  tributária da linha: o intereixo nas nervuras internas e a faixa até a viga nas da borda);
- flexão e mínima pelo motor de vigas (`vigas.flexao`, 17.2 e 17.3.5.2.1 na seção T), CA-50;
- barras por nervura: 1 ou 2 da lista de bitolas (critérios `lajes_nervurada_bitolas` e
  `lajes_nervurada_barras_por_nervura`), a de menor área que basta; duas lado a lado só se cabem na largura de baixo
  com o cobrimento dos dois lados e a folga horizontal de 18.3.2.2 (≥ 2 cm, ≥ φ, ≥ 1,2·dmáx = 2,28 cm com brita 1);
  senão uma sobre a outra, com a folga vertical (≥ 2 cm, ≥ φ, ≥ 0,5·dmáx), e d até o centro das duas;
- as barras da direção de cima apoiam nas da outra direção: d = h − c − φ da de baixo − φ/2 (a direção do menor vão
  fica embaixo, como na maciça);
- cortante, 13.2.4.2 (intereixo ≤ 65 cm: nervura verificada como laje) e 19.4.1: VRd1 = τRd·k·(1,2 + 40·ρ1)·bw·d;
  V da nervura = v·b (v o maior |V| por metro de ELU na face do apoio). V > VRd1: estribos nas nervuras (fatia 7,
  abaixo). Intereixo acima de 65 cm: aviso (13.2.4.2 b e c pedem a mesa e as nervuras como vigas).

Estribos nas nervuras (fatia 7 de lajes, 28/11/2026, D-501; Eng. Rodrigo: «Automático, como o TQS»):
- onde: da face do apoio até o ponto em que o cortante da nervura volta a VRd1 (19.4.1), pela envoltória de ELU da
  grelha ao longo da nervura (interpolação linear entre as estações); VSd na face (19.4.1 permite a d da face:
  conservador, como a verificação acima);
- cálculo (19.4.2 → 17.4.2.2, modelo I, α = 90°): VRd2 = 0,27·αv2·fcd·bw·d, Vc = Vc0 = 0,6·fctd·bw·d (motor de vigas,
  `vigas.cortante`), Asw/s = (VSd − Vc)/(0,9·d·fywd), com fywd ≤ 250 MPa até h = 15 cm e ≤ 435 MPa acima de 35 cm,
  interpolado entre os dois (19.4.2); mínima ρsw = 0,2·fctm/fywk (17.4.1.1.1: a nervura que pede estribo é tratada como
  viga); s ≤ smáx da 18.3.3.2 (0,6·d ≤ 30 cm, ou 0,3·d ≤ 20 cm com VSd > 0,67·VRd2); bw = a menor largura da nervura;
- ramos (TQS docs id 3770, «Alojamento imposto de estribos»; critério `lajes_nervurada_estribo_ramos`): «Automático»
  = 2 ramos (estribo fechado) quando a nervura tem 2 ou mais barras lado a lado, senão 1 ramo (grampo vertical com
  ganchos de 135° nas duas pontas, abraçando a barra de baixo e ancorado na capa);
- medidas externas: altura h − 2c, largura (2 ramos) bw de baixo − 2c, cm para baixo; ganchos de 135° com ponta
  máx(5φ; 5 cm) (9.4.6.1), C pela regra das vigas (`vigas.armacao.gancho_estribo`);
- bitola e espaçamento: a primeira bitola do critério `lajes_nervurada_estribo_bitolas` (ø 5.0 CA-60, ø 6.3 CA-50) com
  s ≥ `lajes_nervurada_estribo_s_min`, s em cm inteiros para baixo; o 1º estribo a s/2 da face, n = teto(L/s) + 1;
- faixa: nervuras vizinhas com estribo no mesmo apoio formam uma faixa com a envoltória (a maior região, o menor s, a
  maior bitola), como o TQS copia a faixa de cisalhamento para as nervuras paralelas (TQS docs id 3896).

Negativos (D-500 item 6): na capa, nas vigas de borda, como a treliçada (D-448): seção da nervura com a mesa
tracionada (bw de baixo × h, por intereixo), mínima da Tabela 19.1 com Ac da seção T por metro (0,67·ρmín na borda sem
continuidade), barras pelo motor da maciça.

Rótulo (D-500 item 7, TQS docs id 54330581 e 3898): a faixa conta as nervuras e o texto «C/NERV» substitui o
espaçamento; com duas barras por nervura, «2x8 N1 ø 10 C/NERV C=620» (8 nervuras com 2 barras), como o «2 x 25 P2 6.3
C/NERV C=500» do manual do TQS.

Armadura de mesa (Eng. Rodrigo, 22/11/2026 19h01–19h14 Cuiabá; D-500 item 11): cubeta acima do critério
`lajes_nervurada_mesa_intereixo` (60 cm) pede armadura de mesa, em tela soldada, dimensionada à FLEXÃO com a carga da
laje; a tela é SUGERIDA (a menor quadrada do catálogo que atende), e o critério `lajes_nervurada_tela` pode fixar
outra. Hipóteses conservadoras (D-500 item 11):
- a mesa entre quatro nervuras é uma placa quadrada de lado = intereixo (maior que o vão livre), simplesmente apoiada
  nos quatro lados (sem a continuidade sobre as nervuras): m = β·pd·l², β = (1 + ν)·0,0368 = 0,0442 com ν = 0,2
  (NBR 6118 8.2.9); 0,0368 é o coeficiente da placa quadrada apoiada com ν = 0 (Timoshenko e Woinowsky-Krieger,
  Theory of Plates and Shells, 2ª ed., §30, Tabela 8: Mx = 0,0479·q·a² com ν = 0,3 = 1,3·0,0368);
- pd = γf·(25·hf + soma das cargas por área lançadas na laje, todas as naturezas e regiões), γf = 1,4 (NBR 8681,
  combinação normal, sem os redutores ψ: conservador);
- tela no meio da capa: d = hf/2; aço CA-60 (fyk = 600 MPa); As pelo motor de vigas numa faixa de 1 m;
- mínima: 0,67·ρmín·hf (Tabela 19.1, armadura positiva de laje em duas direções; ρmín da Tabela 17.3, de CA-50,
  sem a redução do CA-60: conservador).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import trelicada as tl
from estructo.vigas import cortante as ct
from estructo.vigas import flexao as fx

BITOLAS_PADRAO = (6.3, 8.0, 10.0, 12.5, 16.0, 20.0)
INTEREIXO_LAJE = 0.65            # m, 13.2.4.2 a)
DESLOCAMENTO_VIZINHA = 0.3      # × bw: desenho da barra de uma nervura só junto da laje vizinha, deslocada DENTRO da
                                # nervura (pedido do Eng. Rodrigo, 22/11/2026 19h13 Cuiabá)
DMAX_BRITA = 0.019               # m, brita 1 (hipótese da D-500 item 3)
# telas soldadas quadradas (série Q): designação → (ø mm, malha cm, kg/m²). Q61 = 0,97 kg/m² confere com a prancha 016
# do escritório (266 m² → 258 kg); as demais do catálogo de fabricante (área = ø²·π/4/malha, a conferir, D-448)
TELAS_Q = {"Q61": (3.4, 15, 0.97), "Q75": (3.8, 15, 1.21), "Q92": (4.2, 15, 1.48), "Q113": (3.8, 10, 1.80),
           "Q138": (4.2, 10, 2.20), "Q159": (4.5, 10, 2.52), "Q196": (5.0, 10, 3.11), "Q246": (5.6, 10, 3.91),
           "Q283": (6.0, 10, 4.48)}
TELA_AUTOMATICA = "Automática"
BETA_MESA = 1.2 * 0.0368          # placa quadrada apoiada, ν = 0,2 (Timoshenko §30, Tabela 8)
GAMA_CONCRETO = 25.0              # kN/m³ (NBR 6120, concreto armado)
GAMA_F = 1.4
FYK_TELA = 600.0                  # MPa, CA-60


# estribos nas nervuras (fatia 7, D-501)
ESTRIBO_BITOLAS = (5.0, 6.3)
RAMOS_AUTOMATICO, RAMOS_1, RAMOS_2 = "Automático (TQS)", "1 ramo", "2 ramos"
ESTRIBO_S_MIN = 0.07              # m (padrão do critério `lajes_nervurada_estribo_s_min`)
FYWD_LAJE_FINA, FYWD_LAJE_ESPESSA = 250.0, 435.0      # MPa, 19.4.2 (h ≤ 15 cm e h > 35 cm)


class ErroNervurada(ValueError):
    pass


def fywd_laje(h: float) -> float:
    """MPa: limite da tensão nos estribos da laje (19.4.2), 250 até h = 15 cm, 435 acima de 35 cm, linear entre eles."""
    t = min(max((h - 0.15) / 0.20, 0.0), 1.0)
    return FYWD_LAJE_FINA + t * (FYWD_LAJE_ESPESSA - FYWD_LAJE_FINA)


def aco_estribo(phi: float) -> float:
    """fywk (MPa): ø 5.0 e menores são fios CA-60, os demais CA-50."""
    return 600.0 if phi <= 5.0 + 1e-9 else 500.0


@dataclass
class EstriboNervura:
    """Estribos de uma nervura junto de um apoio (lado «a» = coordenada menor), ou de uma faixa de nervuras."""
    lado: str
    inicio: float          # m, da face do apoio
    fim: float             # m, onde V volta a VRd1 (ao longo da nervura)
    vsd: float             # kN por nervura, o maior na região
    vrd1: float
    vrd2: float
    vc: float
    fywd: float            # MPa, o usado (19.4.2 e fywk/γs)
    asw_calc: float        # cm²/m (todos os ramos)
    asw_min: float
    phi: float = 0.0
    ramos: int = 1
    s: float = 0.0         # m
    s_max: float = 0.0     # m
    largura_cm: int = 0    # medidas externas (1 ramo: só a altura)
    altura_cm: int = 0
    avisos: list = field(default_factory=list)

    @property
    def comprimento_regiao(self) -> float:
        return abs(self.fim - self.inicio)

    @property
    def quantidade(self) -> int:
        """Estribos por nervura: o 1º a s/2 da face, teto(L'/s) + 1 no trecho que sobra."""
        if self.s <= 0:
            return 0
        from estructo.desenho import distribuicao as ds
        return ds.quantidade(max(self.comprimento_regiao - self.s / 2, 0.0), self.s)

    @property
    def gancho_cm(self) -> float:
        from estructo.vigas.armacao import gancho_estribo
        return gancho_estribo(self.phi)

    @property
    def comprimento_cm(self) -> int:
        """1 ramo: perna + 2 ganchos; 2 ramos: 2·(b + h) + 2 ganchos (como `vigas.armacao.EstriboViga`)."""
        if self.ramos == 1:
            return math.ceil(self.altura_cm + 2 * self.gancho_cm - 1e-6)
        return math.ceil(2 * (self.largura_cm + self.altura_cm) + 2 * self.gancho_cm - 1e-6)

    @property
    def asw_adotada(self) -> float:
        return self.ramos * dm.area_barra(self.phi) / self.s if self.s > 0 else 0.0

    @property
    def ok(self) -> bool:
        return (self.vsd <= self.vrd2 + 1e-9 and self.s > 0
                and self.asw_adotada >= max(self.asw_calc, self.asw_min) - 1e-9)


def ramos_do_estribo(arranjo: "Arranjo", escolha: str = RAMOS_AUTOMATICO) -> tuple[int, list]:
    """(ramos, avisos): «Automático» como o TQS (id 3770): 2 ramos com 2 ou mais barras lado a lado, senão 1."""
    lado_a_lado = arranjo.n >= 2 and not arranjo.empilhadas
    if escolha == RAMOS_1:
        return 1, []
    if escolha == RAMOS_2:
        if lado_a_lado:
            return 2, []
        return 1, ["estribo de 2 ramos pede 2 barras lado a lado na nervura; ficou com 1 ramo"]
    return (2 if lado_a_lado else 1), []


def dimensionar_estribos(vsd: float, sec: "SecaoNervura", d: float, fck: float, cobrimento: float, ramos: int,
                         bitolas=ESTRIBO_BITOLAS, s_min: float = ESTRIBO_S_MIN, vrd1: float = 0.0,
                         lado: str = "a", inicio: float = 0.0, fim: float = 0.0) -> EstriboNervura:
    """Estribos da nervura para VSd (kN por nervura), hipóteses no cabeçalho (19.4.2 → 17.4.2.2, modelo I)."""
    conc = fx.concreto(fck)
    bw_cm, d_cm = sec.bw * 100.0, d * 100.0
    melhor = None
    for phi in sorted(bitolas):
        fywk = aco_estribo(phi)
        r = ct.dimensionar(bw_cm, d_cm, conc, vsd, fywk=fywk)
        fyw = min(fywk / 1.15, fywd_laje(sec.h))                       # MPa
        asw_calc = r.vsw / (0.9 * d_cm * fyw / 10.0) * 100.0           # cm²/cm → cm²/m
        asw_min = r.asw_min * 100.0
        need = max(asw_calc, asw_min)
        s = min(ramos * dm.area_barra(phi) / need if need > 0 else float("inf"), r.s_max / 100.0)
        s = math.floor(s * 100.0 + 1e-6) / 100.0
        e = EstriboNervura(lado, inicio, fim, vsd, vrd1, r.vrd2, r.vc, fyw, asw_calc, asw_min, phi, ramos, s,
                           r.s_max / 100.0)
        melhor = e                      # sem bitola que atenda o s mínimo, fica a maior (o maior s)
        if s >= s_min - 1e-9:
            break
    e = melhor
    if e.s < s_min - 1e-9:
        e.avisos.append(f"estribos de ø {e.phi:g} com {ramos} ramo(s) pedem s = {e.s * 100:.0f} cm, abaixo de "
                        f"{s_min * 100:g} cm: aumente a altura ou a largura das nervuras")
    if vsd > e.vrd2 + 1e-9:
        e.avisos.append(f"VSd = {vsd:.2f} kN > VRd2 = {e.vrd2:.2f} kN na nervura (17.4.2.2): as bielas esmagam; "
                        "aumente a seção da nervura ou faça região maciça")
    e.altura_cm = int(math.floor((sec.h - 2 * cobrimento) * 100.0 + 1e-6))
    e.largura_cm = int(math.floor((sec.bw_inferior - 2 * cobrimento) * 100.0 + 1e-6)) if ramos == 2 else 0
    return e


def regioes_com_estribo(perfil: list, vrd1: float, f0: float, f1: float) -> list[tuple[str, float, float, float]]:
    """[(lado, início, fim, VSd máx)] da nervura: de cada face até onde V (kN, envoltória) volta a VRd1. `perfil`:
    [(u, V)] ao longo da nervura entre as faces f0 e f1."""
    pts = sorted((u, v) for u, v in perfil if f0 - 1e-6 <= u <= f1 + 1e-6)
    if not pts:
        return []
    meio = 0.5 * (f0 + f1)
    saida = []
    for lado, seq, face in (("a", [p for p in pts if p[0] <= meio + 1e-9], f0),
                            ("b", [p for p in reversed(pts) if p[0] >= meio - 1e-9], f1)):
        # o último ponto da metade com V > VRd1 (o cortante sobe nos cruzamentos com as nervuras da outra direção)
        acima = [i for i, (_u, v) in enumerate(seq) if v > vrd1 + 1e-9]
        if not acima:
            continue
        i = acima[-1]
        vmax = max(v for _u, v in seq[:i + 1])
        if i + 1 < len(seq):
            (u0, v0), (u1, v1) = seq[i], seq[i + 1]
            fim = u0 + (u1 - u0) * (v0 - vrd1) / (v0 - v1)
        else:
            fim = meio
        saida.append((lado, face, fim, vmax))
    return saida


def area_tela(nome: str) -> float:
    """cm²/m de cada direção da tela quadrada: π·ø²/4 / malha."""
    phi, s_cm, _kg = TELAS_Q[nome]
    return math.pi * (phi / 10.0) ** 2 / 4.0 * 100.0 / s_cm


@dataclass
class MesaDim:
    """Armadura de mesa (D-500 item 11): placa quadrada de lado `lado`, capa `hf`, carga `pd` (kN/m²)."""
    lado: float
    hf: float
    pd: float
    md: float = 0.0              # kN·m/m
    d: float = 0.0               # m
    as_calc: float = 0.0         # cm²/m
    as_min: float = 0.0          # cm²/m
    sugerida: str = ""           # a menor tela quadrada que atende
    tela: str = ""               # a adotada (a sugerida ou a do critério)
    avisos: list = field(default_factory=list)

    @property
    def as_nec(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def ok(self) -> bool:
        return self.tela in TELAS_Q and area_tela(self.tela) >= self.as_nec - 1e-9


def dimensionar_mesa(lado: float, hf: float, cargas_area: float, fck: float,
                     tela_criterio: str = TELA_AUTOMATICA) -> MesaDim:
    """A mesa à flexão e a tela (hipóteses no cabeçalho do módulo). `cargas_area`: kN/m² lançados na laje (sem o peso
    próprio, que entra aqui só o da capa)."""
    pd = GAMA_F * (GAMA_CONCRETO * hf + cargas_area)
    m = MesaDim(lado, hf, pd)
    m.md = BETA_MESA * pd * lado ** 2
    m.d = hf / 2.0
    # retângulo de 1 m, NBR 6118 17.2.2 (fck ≤ 50: λ = 0,8, αc = 0,85): Md = 0,68·b·x·fcd·(d − 0,4·x),
    # As = Md / (fyd·(d − 0,4·x)); x/d ≤ 0,45 (14.6.4.3). (O motor de vigas pede d′ < h/2 e a tela fica a h/2.)
    fcd, fyd = fck * 1e3 / 1.4, FYK_TELA * 1e3 / 1.15          # kN/m²
    a, b, c = 0.68 * fcd * 0.4, -0.68 * fcd * m.d, m.md      # 0,272·fcd·x² − 0,68·fcd·d·x + Md = 0
    delta = b * b - 4 * a * c
    x = (-b - math.sqrt(delta)) / (2 * a) if delta >= 0 else float("inf")
    if x > 0.45 * m.d:
        m.as_calc = float("inf")
        m.avisos.append(f"mesa de {hf * 100:g} cm não resiste a Md = {m.md:.2f} kN·m/m (x/d > 0,45)")
    else:
        m.as_calc = m.md / (fyd * (m.d - 0.4 * x)) * 1e4         # cm²/m
    m.as_min = 0.67 * dm.rho_min_tabela(fck) * 100.0 * (hf * 100.0)      # cm²/m: 0,67·ρmín·(100 cm × hf)
    m.sugerida = next((t for t in TELAS_Q if area_tela(t) >= m.as_nec - 1e-9), "")
    if not m.sugerida:
        m.avisos.append(f"As da mesa = {m.as_nec:.2f} cm²/m passa da maior tela quadrada do catálogo")
    m.tela = m.sugerida if tela_criterio == TELA_AUTOMATICA else tela_criterio
    if tela_criterio != TELA_AUTOMATICA and tela_criterio in TELAS_Q and not m.ok:
        m.avisos.append(f"tela {tela_criterio} ({area_tela(tela_criterio):.2f} cm²/m) não atende a mesa "
                        f"(As = {m.as_nec:.2f} cm²/m); sugerida {m.sugerida or '—'}")
    return m


@dataclass(frozen=True)
class Arranjo:
    """Barras de uma nervura: n de bitola φ (mm), lado a lado ou uma sobre a outra."""
    n: int
    phi: float
    empilhadas: bool = False

    @property
    def area(self) -> float:
        return self.n * dm.area_barra(self.phi) if self.n else 0.0

    def d_linha(self, cobrimento: float, phi_abaixo: float = 0.0) -> float:
        """m: da face de baixo ao centro das barras (a direção de cima apoia nas barras de baixo, φ_abaixo em mm)."""
        base = cobrimento + phi_abaixo / 1000.0
        if not self.empilhadas:
            return base + self.phi / 2000.0
        av = max(0.02, self.phi / 1000.0, 0.5 * DMAX_BRITA)
        return base + self.phi / 1000.0 + av / 2


def cabem_lado_a_lado(n: int, phi: float, bw: float, cobrimento: float) -> bool:
    """18.3.2.2: n barras de φ (mm) na largura bw (m) com o cobrimento dos dois lados e a folga horizontal
    ah ≥ máx(2 cm; φ; 1,2·dmáx)."""
    if n <= 1:
        return True
    ah = max(0.02, phi / 1000.0, 1.2 * DMAX_BRITA)
    return n * phi / 1000.0 + (n - 1) * ah <= bw - 2 * cobrimento + 1e-9


@dataclass(frozen=True)
class SecaoNervura:
    direcao: str           # da planta: direção das barras (a nervura corre nela)
    bw: float              # m, a menor largura da nervura (alma)
    bw_inferior: float     # m, embaixo
    h: float
    hf: float
    bf: float
    intereixo: float
    area_por_metro: float

    def como_vigota(self) -> tl.SecaoVigota:
        """Para os negativos pelo mesmo motor da treliçada (D-448)."""
        return tl.SecaoVigota(self.bw, self.bw_inferior, self.h, self.hf, self.bf, self.intereixo,
                              self.area_por_metro)


@dataclass
class NervuraDim:
    """Uma nervura (um alinhamento da grelha) da direção."""
    direcao: str
    coord: float           # m, coordenada transversal (y das nervuras em x)
    largura: float         # m, largura tributária da linha da grelha
    md: float              # kN·m na nervura
    combinacao: str
    v: float               # kN na nervura
    d: float               # m
    as_calc: float         # cm²
    as_min: float
    arranjo: Arranjo
    vrd1: float = 0.0
    avisos: list = field(default_factory=list)
    arranjo_detalhado: Arranjo | None = None   # o da faixa em que a nervura entrou (`_grupos`), quando maior
    estribos: list = field(default_factory=list)   # EstriboNervura por apoio onde V > VRd1 (fatia 7, D-501)

    @property
    def as_necessaria(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def ok(self) -> bool:
        return self.arranjo.area >= self.as_necessaria - 1e-9 and (
            self.v <= self.vrd1 + 1e-9 or (bool(self.estribos) and all(e.ok for e in self.estribos)))


@dataclass
class DimensionamentoNervurada:
    painel: object
    secoes: dict           # direção → SecaoNervura
    nervuras: dict = field(default_factory=dict)       # direção → [NervuraDim] por coordenada
    negativos: list = field(default_factory=list)      # dm.Camada (por metro)
    ordem: tuple = ("x", "y")                          # direção de baixo primeiro
    avisos: list = field(default_factory=list)
    # armadura de mesa na capa (critério do escritório, Eng. Rodrigo, 22/11/2026: cubeta acima de 60 cm), em tela
    mesa: bool = False
    mesa_dim: MesaDim | None = None
    faixas_estribos: list = field(default_factory=list)    # FaixaEstribos (fatia 7, D-501)

    @property
    def ok(self) -> bool:
        return all(n.ok for ns in self.nervuras.values() for n in ns) and all(c.ok for c in self.negativos)


@dataclass
class FaixaEstribos:
    """Nervuras vizinhas com estribos no mesmo apoio: a envoltória delas (D-501)."""
    direcao: str            # das nervuras
    lado: str               # "a" (coordenada menor) ou "b"
    coords: list            # coordenadas transversais das nervuras
    estribo: EstriboNervura

    @property
    def nervuras(self) -> int:
        return len(self.coords)

    @property
    def quantidade(self) -> int:
        return self.nervuras * self.estribo.quantidade


def perfil_cortante(proc, painel, direcao: str) -> dict:
    """{coordenada da nervura: [(u, |V| por metro)]}: envoltória de ELU ao longo das barras da `direcao` (como
    `trelicada.cortantes`, com a posição u na direção da nervura), entre as faces das vigas."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and es._direcao(b) == direcao and (b.largura_tributaria or 0) > 0]
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    f0, f1 = painel.faces(direcao)
    k = 0 if direcao == "x" else 1
    env: dict = {}
    for b in barras:
        t = es._alinhamento(snap, b, direcao, painel)
        larg = float(b.largura_tributaria)
        for e in cm.estacoes(snap, b.id):
            u = cm.ponto_da_estacao(snap, e)[k]
            if not f0 - 1e-6 <= u <= f1 + 1e-6:
                continue
            vz = {caso: float(cm.esforcos_na_estacao(snap, proc.resultados[caso], e)[2]) for caso in casos}
            v = max((abs(sum(f * vz[caso] for caso, f in c.parcelas)) / larg for c in elu), default=0.0)
            chave = (t, round(u, 4))
            env[chave] = max(env.get(chave, 0.0), v)
    out: dict = {}
    for (t, u), v in env.items():
        out.setdefault(t, []).append((u, v))
    return {t: sorted(lst) for t, lst in out.items()}


def _faixas_de_estribos(dim: "DimensionamentoNervurada") -> list:
    """Nervuras vizinhas com estribo no mesmo apoio, com a mesma bitola e o mesmo número de ramos, formam uma faixa: a
    envoltória delas (a maior região, o menor espaçamento), como o TQS copia a faixa de cisalhamento para as nervuras
    paralelas (TQS docs id 3896; D-501)."""
    from dataclasses import replace
    saida = []
    for d in dim.ordem:
        ns = sorted(dim.nervuras[d], key=lambda n: n.coord)
        for lado in ("a", "b"):
            grupo: list = []

            def do_lado(n):
                return next((e for e in n.estribos if e.lado == lado), None)

            def fecha():
                if not grupo:
                    return
                es_ = [do_lado(n) for n in grupo]
                base = max(es_, key=lambda e: (e.asw_adotada, e.phi, -e.s))
                fim = max(e.fim for e in es_) if lado == "a" else min(e.fim for e in es_)
                env = replace(base, fim=fim, vsd=max(e.vsd for e in es_), vrd1=min(e.vrd1 for e in es_),
                              asw_calc=max(e.asw_calc for e in es_), asw_min=max(e.asw_min for e in es_),
                              avisos=sorted({a for e in es_ for a in e.avisos}))
                saida.append(FaixaEstribos(d, lado, [n.coord for n in grupo], env))
                grupo.clear()
            # nervuras vizinhas com estribo no mesmo apoio, a mesma bitola e o mesmo número de ramos (sem igualar
            # «pelo maior»: a nervura da borda com outra bitola fica com faixa própria; lição 37 do HANDOFF)
            for n in ns:
                e = do_lado(n)
                if e is not None and grupo and (do_lado(grupo[-1]).phi, do_lado(grupo[-1]).ramos) == (e.phi, e.ramos):
                    grupo.append(n)
                    continue
                fecha()
                if e is not None:
                    grupo.append(n)
            fecha()
    return saida


def direcao_da_forma(nervura, direcao: str) -> str:
    """A direção da fôrma das nervuras que correm na `direcao` da planta (fôrma girada 90°: trocam)."""
    girada = round(nervura.angulo / 90.0) % 2 == 1
    return ("y" if direcao == "x" else "x") if girada else direcao


def secao(nervura, painel, direcao: str, continuas: int = 0) -> SecaoNervura:
    """Seção T das nervuras que correm na `direcao` da planta. A fôrma chama de «x» as nervuras que correm em x (o
    intereixo delas é medido em y)."""
    from estructo.modelo.formas_nervura import secao_da_nervura
    s = secao_da_nervura(nervura.forma, direcao_da_forma(nervura, direcao), nervura.capa)
    if s is None:
        raise ErroNervurada(f"a fôrma {nervura.forma.nome} não tem nervura em {direcao}")
    l = painel.vao_x if direcao == "x" else painel.vao_y
    bw = min(s.bw_inferior, s.bw_superior)
    bf = tl.largura_colaborante(bw, s.largura_mesa, tl.distancia_a(l, continuas))
    return SecaoNervura(direcao, bw, s.bw_inferior, s.altura_total, nervura.capa, bf, s.largura_mesa,
                        s.area_por_metro)


def _as_para(md: float, sec: SecaoNervura, d_linha: float, fck: float, fyk: float) -> tuple[float, float]:
    r = fx.dimensionar_md(sec.bw, sec.h, d_linha, fck, max(md, 0.0), fyk, sec.bf, sec.hf)
    if r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ErroNervurada(f"Md = {md:.2f} kN·m por nervura não cabe na seção T de h = {sec.h * 100:g} cm")
    return (float(r.as_calc) if md > 1e-9 else 0.0), float(r.as_min)


def escolher_arranjo(md: float, sec: SecaoNervura, fck: float, cobrimento: float, phi_abaixo: float = 0.0,
                     bitolas=BITOLAS_PADRAO, maximo: int = 2, fyk: float = 500.0) -> tuple[Arranjo, float, float, float]:
    """(arranjo, As calc, As mín, d) da nervura: o de menor área que atende As (calculada com o d do próprio arranjo);
    entre áreas iguais, menos barras."""
    candidatos = []
    for n in range(1, maximo + 1):
        for phi in sorted(bitolas):
            arr = Arranjo(n, phi, not cabem_lado_a_lado(n, phi, sec.bw_inferior, cobrimento))
            dl = arr.d_linha(cobrimento, phi_abaixo)
            if dl >= sec.h - sec.hf / 2:
                continue
            as_c, as_m = _as_para(md, sec, dl, fck, fyk)
            if arr.area >= max(as_c, as_m) - 1e-9:
                candidatos.append((arr.area, n, arr, as_c, as_m, sec.h - dl))
    if not candidatos:
        raise ErroNervurada(f"Md = {md:.2f} kN·m por nervura pede mais que {maximo} barras de até "
                            f"φ{max(bitolas):g}: aumente a altura da laje")
    _a, _n, arr, as_c, as_m, d = min(candidatos, key=lambda c: (round(c[0], 6), c[1]))
    return arr, as_c, as_m, d


def dimensionar(painel, mom, nervura, par: dm.ParametrosLaje, proc=None, continuas: dict | None = None,
                bitolas=BITOLAS_PADRAO, maximo: int = 2, estribo_ramos: str = RAMOS_AUTOMATICO,
                estribo_bitolas=ESTRIBO_BITOLAS, estribo_s_min: float = ESTRIBO_S_MIN) -> DimensionamentoNervurada:
    """Nervuras das duas direções e negativos de borda. `mom`: `esforcos.momentos` da laje; `proc`: a grelha resolvida
    (cortante; None: sem verificação, com aviso). `continuas`: direção → pontas contínuas (largura colaborante)."""
    if nervura is None or nervura.forma.tipo != "bidirecional":
        raise ErroNervurada("só a nervurada bidirecional nesta versão")
    continuas = continuas or {}
    secoes = {d: secao(nervura, painel, d, continuas.get(d, 0)) for d in ("x", "y")}
    baixo = painel.direcao_principal
    res = DimensionamentoNervurada(painel, secoes, ordem=(baixo, "y" if baixo == "x" else "x"))
    for d, s in secoes.items():
        if s.intereixo > INTEREIXO_LAJE + 1e-9:
            res.avisos.append(f"intereixo de {s.intereixo * 100:g} cm em {d} acima de 65 cm: 13.2.4.2 pede a mesa "
                              "e as nervuras verificadas como vigas (fica para a próxima fatia)")
    if proc is None:
        res.avisos.append("cortante das nervuras não verificado (sem a grelha)")
    phi_abaixo = 0.0
    for d in res.ordem:
        sec = secoes[d]
        vs = tl.cortantes(proc, painel, d) if proc is not None else {}
        perfis = perfil_cortante(proc, painel, d) if proc is not None else {}
        g0, g1 = painel.faces(d)
        faixas = sorted(mom.faixas.get(d, []), key=lambda f: f.coord)
        f0, f1 = painel.faces("y" if d == "x" else "x")
        faixas = [f for f in faixas if f0 - 1e-6 < f.coord < f1 + 1e-6]
        g = mom.agrupamentos.get(d)
        zona = {id(f) for f in g.zona_max} if g is not None and g.faixas else None
        lista = []
        for f in faixas:
            m = max(f.m, 0.0) if zona is None else (g.md_zona_max if id(f) in zona else g.md_demais)
            md = m * f.largura
            arr, as_c, as_m, dd = escolher_arranjo(md, sec, par.fck, par.cobrimento, phi_abaixo, bitolas, maximo,
                                                   par.fyk)
            v = vs.get(round(f.coord, 4), 0.0) * f.largura
            n = NervuraDim(d, f.coord, f.largura, md, f.combinacao, v, dd, as_c, as_m, arr)
            n.vrd1 = tl.vrd1(sec.bw, dd, arr.area, par.fck)
            if n.v > n.vrd1 + 1e-9:
                # fatia 7 (D-501): estribos de cada face até onde V volta a VRd1
                perfil = [(u, vv * f.largura) for u, vv in perfis.get(round(f.coord, 4), [])]
                ramos, av = ramos_do_estribo(arr, estribo_ramos)
                n.avisos += av
                # sem o perfil (grelha sem estações na nervura): o vão inteiro, conservador
                meio = 0.5 * (g0 + g1)
                regioes = (regioes_com_estribo(perfil, n.vrd1, g0, g1) if perfil else
                           [("a", g0, meio, n.v), ("b", g1, meio, n.v)])
                for lado, ini, fim, vmax in regioes:
                    e = dimensionar_estribos(max(vmax, 0.0), sec, dd, par.fck, par.cobrimento, ramos,
                                             estribo_bitolas, estribo_s_min, n.vrd1, lado, ini, fim)
                    n.estribos.append(e)
                    n.avisos += e.avisos
            lista.append(n)
            res.avisos += [f"nervura em {d}, {'y' if d == 'x' else 'x'} = {f.coord:.2f} m: {a}" for a in n.avisos]
        if not lista:
            raise ErroNervurada(f"{painel.nome}: nenhuma nervura em {d} na grelha")
        res.nervuras[d] = lista
        phi_abaixo = max(n.arranjo.phi for n in lista)
    res.faixas_estribos = _faixas_de_estribos(res)
    if par.negativo_de_borda:
        for d in ("x", "y"):
            for lado in painel.lados_da_direcao(d):
                if painel.apoios[lado].vizinha_id:
                    continue
                res.negativos.append(tl.negativo(painel, lado, d, mom.negativo.get(lado, 0.0),
                                                 secoes[d].como_vigota(), par, borda=True))
    for c in res.negativos:
        res.avisos += [f"{c.papel} {c.lado}: {a}" for a in c.avisos]
    return res


def _grupos(nervuras: list) -> list[list]:
    """Nervuras vizinhas com o mesmo arranjo formam uma faixa (a mesma barra em outra faixa divide a marca). A nervura
    sozinha numa ponta (a da borda, junto da viga) entra na faixa vizinha quando o arranjo dela tem área maior ou igual
    (homogeneização, como o TQS iguala faixas vizinhas; hipótese da D-500 item 9): o desenho não ganha uma faixa de uma
    nervura só e o aço cresce só nela."""
    saida: list = []
    for n in sorted(nervuras, key=lambda x: x.coord):
        if saida and saida[-1][-1].arranjo == n.arranjo:
            saida[-1].append(n)
        else:
            saida.append([n])
    for i in (0, -1):
        if len(saida) > 1 and len(saida[i]) == 1:
            viz = saida[1] if i == 0 else saida[-2]
            if viz[0].arranjo.area >= saida[i][0].arranjo.area - 1e-9:
                n = saida.pop(i)[0]
                n.arranjo_detalhado = viz[0].arranjo
                viz.insert(0 if i == 0 else len(viz), n)
    return saida


def armar_positivos(dim: DimensionamentoNervurada, cobrimento: float, dobra_extremo: bool = True) -> list:
    """`armacao.PosicaoLaje` dos positivos: barras retas de apoio a apoio em cada nervura, como a maciça (ponta na face
    externa da viga menos o cobrimento dela, dobra até o cobrimento de cima nos apoios extremos: a direção de baixo
    h − 2c, a de cima h − 2c − φ da de baixo). Uma faixa por grupo de nervuras vizinhas com o mesmo arranjo: começa
    e acaba nas nervuras das pontas, quantidade = nervuras, `por_nervura` = barras em cada uma. A barra representativa
    fica na nervura mais perto de 1/5 (direção de baixo) ou 4/5 (de cima) da faixa, para as chamadas não se cruzarem."""
    painel = dim.painel
    h = painel.h
    saida = []
    phi_baixo = 0.0
    for i, d in enumerate(dim.ordem):
        e0, e1 = painel.eixos(d)
        la, lb = painel.lados_da_direcao(d)
        apa, apb = painel.apoios[la], painel.apoios[lb]
        a, b = e0 - (apa.b / 2 - apa.cobrimento), e1 + (apb.b / 2 - apb.cobrimento)
        alto = am._cm(h - 2 * cobrimento) if i == 0 else int(math.floor((h - 2 * cobrimento) * 100 - phi_baixo / 10
                                                                       + 1e-6))
        pernas = tuple(alto if dobra_extremo and not painel.apoios[lado].vizinha_id else 0 for lado in (la, lb))
        trechos = [pernas[0], am._cm(b - a), pernas[1]]
        frac = 0.2 if i == 0 else 0.8
        for grupo in _grupos(dim.nervuras[d]):
            arr = max((n.arranjo for n in grupo), key=lambda a: a.area)
            c0, c1 = grupo[0].coord, grupo[-1].coord
            k = min(range(len(grupo)), key=lambda j: abs(grupo[j].coord - (c0 + frac * (c1 - c0))))
            rep = grupo[k].coord
            if apa.vizinha_id:
                # pedido do Eng. Rodrigo (22/11/2026 19h00 Cuiabá): a barra da laje vizinha chega pelo mesmo
                # alinhamento; esta vai para a nervura ao lado (ou, na faixa de uma nervura só, um pouco deslocada no
                # desenho), para as duas não parecerem um ferro único
                if len(grupo) > 1:
                    rep = grupo[k + 1 if k + 1 < len(grupo) else k - 1].coord
                else:
                    # 19h13: fica dentro da nervura, só levemente deslocada para não «emendar» com a vizinha
                    desl = DESLOCAMENTO_VIZINHA * dim.secoes[d].bw
                    rep += desl if rep < 0.5 * sum(painel.eixos("y" if d == "x" else "x")) else -desl

            def pt(u, v):
                return (u, v) if d == "x" else (v, u)
            faixa = am.Faixa([pt(a, rep), pt(b, rep)], pt(0.5 * (a + b), c0), pt(0.5 * (a + b), c1), len(grupo),
                             "", d, d)
            pos = am.PosicaoLaje(0, dm.INFERIOR, dm.INFERIOR, d, arr.phi, dim.secoes[d].intereixo, list(trechos),
                                 [faixa], por_nervura=arr.n)
            igual = next((q for q in saida if (q.direcao, q.bitola, q.trechos, q.por_nervura)
                          == (pos.direcao, pos.bitola, pos.trechos, pos.por_nervura)), None)
            if igual is not None:
                igual.faixas.append(faixa)
            else:
                saida.append(pos)
        phi_baixo = max(n.arranjo.phi for n in dim.nervuras[d])
    return saida
