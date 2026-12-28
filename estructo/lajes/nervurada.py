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
- as barras da direção de cima apoiam nas da outra direção: d = h − c − φ da de baixo − φ/2 (a direção x embaixo,
  como o TQS, D-2645; com o critério `lajes_altura_util_camadas_tqs` desligado, a do menor vão);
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
  = 2 ramos quando a nervura tem 2 ou mais barras lado a lado, senão 1 ramo;
- forma (D-2547, critério `lajes_nervurada_estribo_forma`): aberta, como os desenhos do TQS: abas de 15 cm na capa (gancho a
  90°, 9.4.6.1: ≥ 10φ e ≥ 7 cm) e, embaixo, a base (2 ramos) ou o U de 5 cm que abraça a barra (1 ramo); C = soma dos lados.
  Opção: ganchos de 135° com ponta máx(5φ; 5 cm), C pela regra das vigas (`vigas.armacao.gancho_estribo`);
- medidas externas: altura h − 2c, largura (2 ramos) bw de baixo − 2c, cm para baixo;
- bitola e espaçamento: a primeira bitola do critério `lajes_nervurada_estribo_bitolas` (ø 5.0 CA-60, ø 6.3 CA-50) com
  s ≥ `lajes_nervurada_estribo_s_min`, s em cm inteiros para baixo; o 1º estribo a s/2 da face, n = teto(L/s) + 1;
- faixa maciça da unidirecional (D-2610): só nos trechos em que V > VRd1, como o TQS (.FAT), com b × h da faixa; larga
  demais para dois ramos (18.3.3.2), leva linhas de grampos nas barras de baixo;
- faixa: nervuras vizinhas com estribo no mesmo apoio formam uma faixa com a envoltória (a maior região, o menor s, a
  maior bitola), como o TQS copia a faixa de cisalhamento para as nervuras paralelas (TQS docs id 3896).

Região maciça (capitel) dentro da nervurada apoiada em vigas (fatia 8 de lajes, 28/11/2026, D-502; Eng. Rodrigo:
«Maciço na nervurada com vigas» primeiro, a laje lisa com capitel nos pilares depois). Como o TQS (docs id 3896, Faixas
de distribuição): faixa sobre área maciça calcula numa seção contínua e distribui a armadura por metro dentro dela; as
de nervura, uma barra por nervura. Hipóteses (D-502):
- região retangular (o comando Lajes › Capitéis do modelador), sem pilar dentro (pilar dentro = punção, próxima fatia);
- esforços: a envoltória de ELU das estações da grelha DENTRO da região (as barras dela já têm a rigidez do capitel,
  K.3d8c), por metro (m = −My/b, v = |Vz|/b, como `esforcos.momentos`), em cada direção;
- flexão por metro numa seção retangular 1,00 m × h (o motor da maciça, `dimensionamento.as_flexao`), d o das barras
  das nervuras da direção (as complementares ficam no mesmo nível); mínima da maciça em duas direções, Tabela 19.1:
  positiva ρs ≥ 0,67·ρmín, negativa ρs ≥ ρmín (a região é laje maciça: conservador frente à mínima da nervura);
- as barras das nervuras que atravessam a região contam por metro (a menor área de barra delas ÷ intereixo); falta
  aço: armadura complementar distribuída na largura da região (bitola e s pelo motor da maciça, s ≤ mín(2h; 20 cm)),
  reta, da face da região mais o cobrimento (ou da viga, como as positivas, quando a região encosta no apoio);
  ancoragem: ℓb,nec (9.4.2.5, boa aderência, α = 1) até cada ponta a partir do meio da região; não cabe: aviso;
- negativo: só na região que não encosta num apoio da direção (junto do apoio vale o negativo de borda da laje, com a
  seção da nervura, conservador), quando m− passa do critério `lajes_nervurada_macico_m_neg_lim` (o
  «Momento lim para excluir negativos» do TQS, 0,04 tf·m/m = 0,39 kN·m/m), barras retas dentro da região;
- cortante por metro (19.4.1, bw = 1 m, ρ1 com toda a armadura de baixo da direção); V > VRd1: não atende, a armadura
  transversal da região maciça (punção) fica para a próxima fatia;
- nervuras que atravessam a região: o cortante e os estribos contam só fora dela (a região maciça junto do apoio
  absorve o cortante, a nervura é verificada na face da região); o Md da nervura continua o pico do alinhamento
  (com o trecho maciço: conservador).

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

Nervurada unidirecional (VI.11e3e3, 22/12/2026, D-2552), como as faixas FAP/FAN do TQS V26 (EST-OP-LAJES-UNI2, Piso 1):
- nervura: retângulo bw × h, sem a mesa, cada uma com o Md dela (sem agrupar por %M1/%M2), barras na camada de baixo
  nas duas orientações da laje; mínima ρmín·bw·h (17.3.5.2.1);
- faixa maciça da ponta das nervuras (D-2550): retângulo b × h na outra direção, apoiado nas barras das nervuras;
  barras distribuídas na largura dela, s ≤ 20 cm (20.1);
- negativo das nervuras: mínima ρmín·bw·h por nervura, sem a capa (D-2555, `lajes_nervurada_uni_minima_alma`);
- negativo no lado paralelo às nervuras: só nas faixas (`negativo_das_faixas`), por metro de faixa;
- capa: tela sempre, a única armadura transversal entre as faixas. Mesa em uma direção sobre as nervuras,
  m = pd·l²/8 com l = intereixo (sem a continuidade: conservador), As ≥ 0,9 cm²/m, ≥ 20 % da armadura das nervuras e
  ρs ≥ 0,5·ρmín (Tabela 19.1, armadura secundária de laje armada em uma direção).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fxs
from estructo.lajes import negativos_bi as nb
from estructo.lajes import trechos_uni as tu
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
TRECHO_V, TRECHO_APOIO = "Só onde V > VRd1", "Do apoio até o último ponto com V > VRd1"      # D-2611
# D-2547: a forma do estribo, medida nos desenhos ES?R####I da biblioteca do TQS (docs/inventario/TQS-ESTRIBO-LAJE.md)
FORMA_ABERTA, FORMA_GANCHOS = "Aberto com abas na capa (TQS)", "Ganchos de 135°"
ABA_CM, GANCHO_U_CM, BASE_U_CM, BASE_MIN_CM = 15, 5, 5, 3
ESTRIBO_S_MIN = 0.07              # m (padrão do critério `lajes_nervurada_estribo_s_min`)
ESTRIBO_PADRAO = (RAMOS_AUTOMATICO, ESTRIBO_BITOLAS, ESTRIBO_S_MIN)
# D-2548: o que o TQS adota nas faixas de cisalhamento (FOR####.FET do EST-OP-TRE-SHAFT, 109 dos 112 trechos): a menor área entre estas
# bitolas e estes espaçamentos (cm), com a mínima de fywk ≤ 500 MPa e um ramo até 11 cm de largura (há 1 em 10 e 2 em 12,25)
TQS_BITOLAS, TQS_ESPACAMENTOS_CM, TQS_UM_RAMO = (5.0, 6.3, 8.0), (10, 12, 14, 16, 18, 20), 0.11
FYWD_LAJE_FINA, FYWD_LAJE_ESPESSA = 250.0, 435.0      # MPa, 19.4.2 (h ≤ 15 cm e h > 35 cm)


# região maciça (fatia 8, D-502)
MACICO_M_NEG_LIM = 0.04 * 9.80665  # kN·m/m (padrão de `lajes_nervurada_macico_m_neg_lim`: 0,04 tf·m/m do TQS)
PAPEL_MACICO, PAPEL_MACICO_NEG = "positivo da região maciça", "negativo da região maciça"
# L.10n5 (D-504 item 10): as 2 barras ao longo da borda livre, nos cantos do U (NBR 6118, figura 20.1: «2ø»)
PAPEL_BORDA_LIVRE = am.PAPEL_BORDA_LIVRE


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
    linhas: int = 1        # linhas paralelas de estribos na largura da faixa maciça (D-2610)
    pecas: int = 0         # quantidade ajustada para o último estribo não passar do fim da faixa maciça (D-2610)
    base_cm: int = BASE_U_CM    # 1 ramo aberto: o lado de baixo do U que abraça a barra (D-2547)
    forma: str = FORMA_ABERTA
    como_tqs: bool = False  # espaçamento de 10 a 20 cm, além do smáx da 18.3.3.2 (D-2548)
    simples: bool = False   # o grampo único do arranjo simplificado (D-2549)
    afastado: bool = False  # o trecho da nervura não começa na face do apoio: junto de um furo, por exemplo (D-2611)

    @property
    def comprimento_regiao(self) -> float:
        return abs(self.fim - self.inicio)

    @property
    def quantidade(self) -> int:
        """Estribos por nervura: o 1º a s/2 da face, teto(L'/s) + 1 no trecho que sobra; no mínimo 2 (L.10n4, D-503:
        região curta, de menos de um espaçamento, ainda leva 2 estribos, o que é construtivo e a favor da segurança)."""
        if self.s <= 0:
            return 0
        if self.pecas:
            return self.pecas
        from estructo.desenho import distribuicao as ds
        return max(2, ds.quantidade(max(self.comprimento_regiao - self.s / 2, 0.0), self.s))

    @property
    def gancho_cm(self) -> float:
        from estructo.vigas.armacao import gancho_estribo
        return gancho_estribo(self.phi)

    @property
    def pontos_cm(self) -> list[tuple[int, int]]:
        """D-2547: o estribo aberto, cm por fora, com a base em y = 0. 1 ramo: gancho em U embaixo, perna e aba para o mesmo lado.
        2 ramos: base, duas pernas e as abas cruzadas, cada uma para o lado da outra perna."""
        h, b = self.altura_cm, self.base_cm if self.ramos == 1 else self.largura_cm
        if self.ramos == 1:
            return [(b, GANCHO_U_CM), (b, 0), (0, 0), (0, h), (ABA_CM, h)]
        return [(b - ABA_CM, h), (b, h), (b, 0), (0, 0), (0, h), (ABA_CM, h)]

    @property
    def lados_cm(self) -> list[int]:
        p = self.pontos_cm
        return [abs(c[0] - a[0]) + abs(c[1] - a[1]) for a, c in zip(p, p[1:])]

    @property
    def comprimento_cm(self) -> int:
        """Aberto (D-2547): a soma dos lados, por fora. Com ganchos de 135°: 1 ramo, perna + 2 ganchos; 2 ramos,
        2·(b + h) + 2 ganchos (como `vigas.armacao.EstriboViga`)."""
        if self.forma == FORMA_ABERTA:
            return sum(self.lados_cm)
        if self.ramos == 1:
            return math.ceil(self.altura_cm + 2 * self.gancho_cm - 1e-6)
        return math.ceil(2 * (self.largura_cm + self.altura_cm) + 2 * self.gancho_cm - 1e-6)

    @property
    def asw_adotada(self) -> float:
        return self.linhas * self.ramos * dm.area_barra(self.phi) / self.s if self.s > 0 else 0.0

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


def _basta(e: EstriboNervura) -> bool:
    return e.asw_adotada >= max(e.asw_calc, e.asw_min) - 1e-9


def dimensionar_estribos(vsd: float, sec: "SecaoNervura", d: float, fck: float, cobrimento: float, ramos: int,
                         bitolas=ESTRIBO_BITOLAS, s_min: float = ESTRIBO_S_MIN, vrd1: float = 0.0,
                         lado: str = "a", inicio: float = 0.0, fim: float = 0.0, linhas: int = 1,
                         na_faixa: bool = False, como_tqs: bool = False) -> EstriboNervura:
    """Estribos da nervura para VSd (kN por nervura), hipóteses no cabeçalho (19.4.2 → 17.4.2.2, modelo I). `linhas`:
    linhas paralelas na faixa maciça larga (D-2610). `como_tqs`: a bitola e o espaçamento de menor área da lista do TQS, sem o smáx da
    18.3.3.2 (D-2548)."""
    conc = fx.concreto(fck)
    bw_cm, d_cm = sec.bw * 100.0, d * 100.0
    melhor = None
    for phi in sorted(TQS_BITOLAS if como_tqs else bitolas):
        fywk = min(aco_estribo(phi), 500.0) if como_tqs else aco_estribo(phi)
        r = ct.dimensionar(bw_cm, d_cm, conc, vsd, fywk=fywk)
        fyw = min(fywk / 1.15, fywd_laje(sec.h))                       # MPa
        asw_calc = r.vsw / (0.9 * d_cm * fyw / 10.0) * 100.0           # cm²/cm → cm²/m
        asw_min = r.asw_min * 100.0
        need = max(asw_calc, asw_min)
        s = min(linhas * ramos * dm.area_barra(phi) / need if need > 0 else float("inf"), r.s_max / 100.0)
        s = math.floor(s * 100.0 + 1e-6) / 100.0
        if como_tqs:
            serve = [q / 100.0 for q in TQS_ESPACAMENTOS_CM if linhas * ramos * dm.area_barra(phi) / (q / 100.0) >= need - 1e-9]
            s = max(serve, default=TQS_ESPACAMENTOS_CM[0] / 100.0)
        e = EstriboNervura(lado, inicio, fim, vsd, vrd1, r.vrd2, r.vc, fyw, asw_calc, asw_min, phi, ramos, s,
                           r.s_max / 100.0, linhas=linhas, como_tqs=como_tqs)
        if como_tqs:                    # a menor área que basta; sem nenhuma, a maior
            if melhor is None or (e.asw_adotada < melhor.asw_adotada if serve and _basta(melhor) else
                                  bool(serve) or e.asw_adotada > melhor.asw_adotada):
                melhor = e
            continue
        melhor = e                      # sem bitola que atenda o s mínimo, fica a maior (o maior s)
        if s >= s_min - 1e-9:
            break
    e = melhor
    if como_tqs and not _basta(e):
        e.avisos.append(f"estribos de ø {e.phi:g} a cada {e.s * 100:.0f} cm não bastam para VSd = {vsd:.2f} kN (17.4.2.2): aumente a altura "
                        "ou a largura da peça")
    elif not como_tqs and e.s < s_min - 1e-9:
        e.avisos.append(f"estribos de ø {e.phi:g} com {linhas * ramos} ramo(s) pedem s = {e.s * 100:.0f} cm, abaixo de "
                        f"{s_min * 100:g} cm: aumente a altura "
                        + ("da laje ou a largura da faixa maciça" if na_faixa else "ou a largura das nervuras"))
    if vsd > e.vrd2 + 1e-9:
        e.avisos.append(f"VSd = {vsd:.2f} kN > VRd2 = {e.vrd2:.2f} kN na {'faixa' if na_faixa else 'nervura'} "
                        "(17.4.2.2): as bielas esmagam; aumente "
                        + ("a altura da laje ou a largura da faixa maciça" if na_faixa else
                           "a seção da nervura ou faça região maciça"))
    e.altura_cm = int(math.floor((sec.h - 2 * cobrimento) * 100.0 + 1e-6))
    e.largura_cm = int(math.floor((sec.bw_inferior - 2 * cobrimento) * 100.0 + 1e-6)) if ramos == 2 else 0
    e.base_cm = max(BASE_MIN_CM, min(BASE_U_CM, int(math.floor((sec.bw_inferior - 2 * cobrimento) * 100.0 + 1e-6))))
    return e


def trechos_com_estribo(perfil: list, vrd1: float, f0: float, f1: float, junta: float) -> list[tuple[str, float, float, float]]:
    """D-2611: [(lado, início, fim, VSd máx)] só dos trechos em que V passa de VRd1, em cada metade do vão, como as faixas de
    cisalhamento do TQS (.FAT). Trechos a menos de `junta` (m, o d da nervura) um do outro viram um só, e o que começa a menos
    disso da face começa nela: uma fissura a 45° passaria entre os dois sem cruzar estribo."""
    pts = sorted((u, v) for u, v in perfil if f0 - 1e-6 <= u <= f1 + 1e-6)
    meio = 0.5 * (f0 + f1)
    antes, depois = [p for p in pts if p[0] <= meio], [p for p in pts if p[0] > meio]
    if antes and depois:                 # o V no meio do vão, interpolado: o trecho que passa dele segue até ele dos dois lados
        (ua, va), (ub, vb) = antes[-1], depois[0]
        pts = sorted(set(pts) | {(meio, va + (vb - va) * (meio - ua) / (ub - ua))})
    saida = []
    for lado, seq, face, sg in (("a", [p for p in pts if p[0] <= meio + 1e-9], f0, 1.0),
                                ("b", [p for p in pts if p[0] >= meio - 1e-9], f1, -1.0)):
        if not seq:
            continue
        trechos = [(a, b, v) if lado == "a" else (b, a, v) for a, b, v in trechos_acima(seq, vrd1)]
        juntos: list = []
        for ini, fim, v in sorted(trechos, key=lambda t: sg * t[0]):
            if not juntos and sg * (ini - face) < junta:
                ini = face
            if juntos and sg * (ini - juntos[-1][2]) < junta:
                _l, a, _f, va = juntos.pop()
                ini, v = a, max(v, va)
            juntos.append((lado, ini, fim, v))
        saida += juntos
    return saida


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


def trechos_acima(perfil: list, vrd1: float) -> list[tuple[float, float, float]]:
    """D-2610: [(de, até, VSd máx)] dos trechos em que V (kN) passa de VRd1, só eles, como as faixas de cisalhamento do TQS (.FAT);
    `perfil`: [(u, V)], interpolado entre as estações."""
    saida: list = []
    pts = sorted(perfil)

    def cruza(p, q):
        return p[0] + (q[0] - p[0]) * (vrd1 - p[1]) / (q[1] - p[1])
    for i, (u, v) in enumerate(pts):
        if v <= vrd1 + 1e-9:
            continue
        de = cruza(pts[i - 1], pts[i]) if i and pts[i - 1][1] <= vrd1 + 1e-9 else u
        ate = cruza(pts[i], pts[i + 1]) if i + 1 < len(pts) and pts[i + 1][1] <= vrd1 + 1e-9 else u
        if saida and pts[i - 1][1] > vrd1 + 1e-9:
            de, vmax = saida[-1][0], max(saida.pop()[2], v)
        else:
            vmax = v
        saida.append((de, ate, vmax))
    return saida


def espacamento_dos_ramos(vsd: float, vrd2: float, d: float) -> float:
    """m: maior distância entre ramos na largura (18.3.3.2): d ≤ 80 cm com VSd ≤ 0,20·VRd2, senão 0,6·d ≤ 35 cm."""
    return min(d, 0.80) if vsd <= 0.20 * vrd2 else min(0.6 * d, 0.35)


def caber_na_faixa(e: EstriboNervura, limite: float) -> None:
    """D-2610: o 1º estribo a s/2 do começo do trecho; se o último passaria do `limite` (m, onde a faixa maciça acaba), o
    espaçamento diminui até ele caber, em cm inteiros."""
    livre = abs(limite - e.inicio)
    if e.s <= 0 or (e.quantidade - 0.5) * e.s <= livre + 1e-9:
        return
    n = max(2, e.quantidade - 1)
    while True:
        s = math.floor(livre / (n - 0.5) * 100.0 + 1e-6) / 100.0
        if s <= e.s + 1e-9:
            break
        n += 1
    if s > 0:
        e.s, e.pecas = s, n


def estribos_da_faixa(n: "NervuraDim", h: float, perfil: list, limites: tuple, cobrimento: float, fck: float,
                      escolha: str = RAMOS_AUTOMATICO, bitolas=ESTRIBO_BITOLAS, s_min: float = ESTRIBO_S_MIN,
                      trecho: str = TRECHO_V, como_tqs: bool = False) -> None:
    """D-2610: os estribos da faixa maciça `n` nos trechos em que V > VRd1, no máximo um conjunto por metade dela (os da mesma metade
    juntam-se num só). Uma barra embaixo: grampo de 1 ramo. Mais barras: estribo de 2 ramos, se os dois ramos ficam à distância da
    18.3.3.2; senão linhas de grampos, cada uma numa barra de baixo. `limites`: (de, até) em que cabe estribo, m. `trecho`: o critério das
    nervuras; fora do TRECHO_V, os estribos começam no limite (a faixa junto da viga, D-2640). `como_tqs`: 2 ramos em toda faixa de mais de
    11 cm, sem a distância entre ramos da 18.3.3.2 (D-2548)."""
    b = n.b_barras or n.faixa
    sec = SecaoNervura(n.direcao, b, b, h, h / 2, b, b, h)
    if not perfil:                                   # sem as estações: a faixa inteira não é conhecida, só avisa
        n.avisos.append(f"VSd = {n.v:.2f} kN > VRd1 = {n.vrd1:.2f} kN (19.4.1) sem o cortante ao longo da faixa: "
                        "armadura transversal não calculada")
        return
    u0, u1 = min(u for u, _v in perfil), max(u for u, _v in perfil)
    lados: dict = {}
    for de, ate, vmax in trechos_acima(perfil, n.vrd1):
        lado = "a" if de + ate <= u0 + u1 + 1e-9 else "b"
        a, z, v = lados.get(lado, (de, ate, vmax))
        lados[lado] = (min(a, de), max(z, ate), max(v, vmax))
    if trecho != TRECHO_V:
        lados = {lado: (min(a, z), max(a, z), v) for lado, a, z, v in regioes_com_estribo(perfil, n.vrd1, *limites)}
    for lado, (de, ate, vmax) in lados.items():
        ini, fim = (de, ate) if lado == "a" else (ate, de)

        def estribo(ramos, linhas=1):
            return dimensionar_estribos(vmax, sec, n.d, fck, cobrimento, ramos, bitolas, s_min, n.vrd1, lado, ini, fim,
                                        linhas, na_faixa=True, como_tqs=como_tqs)
        e = estribo(1)
        entre = math.inf if como_tqs else espacamento_dos_ramos(vmax, e.vrd2, n.d)
        barras = 1 if como_tqs and b <= TQS_UM_RAMO else n.arranjo.n
        fechado = barras >= 2 and escolha != RAMOS_1 and b - 2 * cobrimento <= entre + 1e-9
        if fechado:
            e = estribo(2)
        if barras >= 2 and (not fechado or (barras > 2 and (not e.ok or e.avisos))):
            # as linhas ficam nas barras de baixo: no mínimo as que respeitam a distância entre ramos
            livre = b - 2 * cobrimento - n.arranjo.phi / 1000.0
            passo = barras - 1 if como_tqs else max(1, math.floor(entre / (livre / (barras - 1)) + 1e-6))
            # o fechado que não basta só dá lugar a mais de dois ramos
            for linhas in range(max(3 if fechado else 1, min(barras, math.ceil((barras - 1) / passo) + 1)), barras + 1):
                e = estribo(1, linhas)
                # a primeira que atende com o smáx (menos estribos); senão, todas as barras
                if e.ok and not e.avisos and como_tqs or e.ok and not e.avisos and e.s >= math.floor(e.s_max * 100.0 + 1e-6) / 100.0 - 1e-9:
                    break
        if escolha == RAMOS_2 and e.ramos != 2:
            causa = ("há uma barra só embaixo" if barras < 2 else "ele não basta para o cortante" if fechado else
                     "os ramos ficam mais longe que o limite da 18.3.3.2")
            e.avisos.append(f"estribo de 2 ramos não serve nesta faixa ({causa}); ficou com grampos de 1 ramo")
        s_antes = e.s
        caber_na_faixa(e, limites[1] if lado == "a" else limites[0])
        if e.s < s_min - 1e-9 <= s_antes:
            e.avisos.append(f"estribos a cada {e.s * 100:.0f} cm para caber na faixa maciça, abaixo de {s_min * 100:g} cm")
        n.estribos.append(e)
        n.avisos += e.avisos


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
    uma_direcao: bool = False    # D-2552: capa da unidirecional, faixa sobre as nervuras em vez de placa

    @property
    def as_nec(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def ok(self) -> bool:
        return self.tela in TELAS_Q and area_tela(self.tela) >= self.as_nec - 1e-9


def dimensionar_mesa(lado: float, hf: float, cargas_area: float, fck: float,
                     tela_criterio: str = TELA_AUTOMATICA, as_nervuras: float | None = None) -> MesaDim:
    """A mesa à flexão e a tela (hipóteses no cabeçalho do módulo). `cargas_area`: kN/m² lançados na laje (sem o peso
    próprio, que entra aqui só o da capa). `as_nervuras` (cm²/m): na unidirecional, a armadura das nervuras (D-2552)."""
    pd = GAMA_F * (GAMA_CONCRETO * hf + cargas_area)
    m = MesaDim(lado, hf, pd, uma_direcao=as_nervuras is not None)
    m.md = pd * lado ** 2 / 8.0 if m.uma_direcao else BETA_MESA * pd * lado ** 2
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
    if m.uma_direcao:                        # Tabela 19.1, armadura secundária de laje armada em uma direção
        m.as_min = max(0.9, 0.2 * as_nervuras, 0.5 * dm.rho_min_tabela(fck) * 100.0 * (hf * 100.0))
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
    minima_alma: bool = False      # D-2555: o negativo com a mínima de bw × h (unidirecional)
    bw_minima: float = 0.0         # m, D-2617: a largura da mínima do positivo (a média da nervura inclinada); 0: a `bw`
    md_min_negativo: float = 0.0   # kN·m por nervura, D-2642: Md,mín com a mesa tracionada; 0: a mínima da Tabela 19.1

    def como_vigota(self) -> tl.SecaoVigota:
        """Para os negativos pelo mesmo motor da treliçada (D-448)."""
        return tl.SecaoVigota(self.bw, self.bw_inferior, self.h, self.hf, self.bf, self.intereixo,
                              self.area_por_metro, self.minima_alma, self.md_min_negativo)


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
    faixa: float = 0.0     # m: largura da faixa maciça na ponta das nervuras da unidirecional (0 = nervura; D-2552)
    # D-2558: onde a barra termina em cada ponta (m, já com o cobrimento) quando não é no apoio; None: vai ao apoio
    pontas: tuple = (None, None)
    b_cortante: float = 0.0          # m, D-2612: a largura maciça da borda usada no VRd1 (0: a da nervura)
    no_furo: tuple = (False, False)       # a ponta fica na face do furo: a barra dobra ali
    negativo: Arranjo | None = None       # barras de cima da linha maciça junto do furo
    md_neg: float = 0.0
    # D-2640, só na faixa maciça junto da viga: a largura de baixo, onde ficam as barras, e o eixo da nervura da fôrma dentro dela (m)
    b_barras: float = 0.0
    eixo: float | None = None
    tira_do_pilar: bool = False           # D-2618 e D-2644: a tira maciça da linha do pilar sem viga, com o cortante e o positivo dela
    grupo: fxs.Agrupamento | None = None  # D-2641: a faixa de nervuras iguais que deu o Md (kN·m por nervura)
    md_proprio: float = 0.0               # kN·m, D-2641: o momento da nervura sozinha

    @property
    def rotulo(self) -> str:
        return "Faixa maciça" if self.faixa else "Nervura"

    @property
    def trecho(self) -> str:
        """D-2558: até onde vai a linha que não chega aos dois apoios; vazio na de apoio a apoio."""
        if self.pontas == (None, None):
            return ""
        a, b = (None if p is None else f"{p:.2f} m".replace(".", ",") for p in self.pontas)
        return f"do apoio a {b}" if a is None else f"de {a} ao apoio" if b is None else f"de {a} a {b}"

    @property
    def as_necessaria(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def ok(self) -> bool:
        return self.arranjo.area >= self.as_necessaria - 1e-9 and (
            self.v <= self.vrd1 + 1e-9 or (bool(self.estribos) and all(e.ok for e in self.estribos)))


@dataclass
class FaixaDoApoio:
    """Largura em que um negativo se distribui sobre o apoio (o capitel da unidirecional, D-2558)."""
    coord: float
    faixa: float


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
    regioes: list = field(default_factory=list)            # RegiaoMacica (fatia 8, D-502)
    tiras: list = field(default_factory=list)              # TiraMacica (D-2618): a linha do pilar onde não há cubetas
    unidirecional: bool = False      # D-2552: nervuras só em `ordem[0]`; na outra direção, as faixas maciças das pontas
    com_furo: bool = False           # D-2616: bidirecional com furo, cada nervura com o momento dela
    # D-2558: {lado: [(t0, t1, m)]} do negativo do capitel que encosta no apoio (m, kN·m/m); as faixas das pontas dele não entram
    negativos_capitel: dict = field(default_factory=dict)
    negativos_faixas: dict = field(default_factory=dict)      # D-2643: {lado: negativos_bi.NegativoApoio}

    def faixas_macicas(self, direcao: str) -> list:
        """As faixas maciças da unidirecional com barras na `direcao` (D-2552)."""
        return [n for n in self.nervuras.get(direcao, ()) if n.faixa]

    def faixas_no_apoio(self, lado: str) -> list:
        """As faixas maciças que chegam ao apoio do `lado` fora do capitel (D-2558): as que levam o negativo dele. A tira
        maciça da linha do pilar (D-2618) tem o negativo à parte (D-2643); o mesmo na faixa junto da viga da
        bidirecional (D-2640), a que tem `eixo`."""
        d, ponta = lado[0], int(lado[1])
        return [n for n in self.faixas_macicas(d) if n.pontas[ponta] is None and not n.tira_do_pilar and n.eixo is None
                and not any(t0 - 1e-6 <= n.coord <= t1 + 1e-6 for t0, t1, _m in self.negativos_capitel.get(lado, ()))]

    @property
    def ok(self) -> bool:
        return (all(n.ok for ns in self.nervuras.values() for n in ns) and all(c.ok for c in self.negativos)
                and all(r.ok for r in self.regioes) and all(t.ok or t.armada for t in self.tiras))


@dataclass
class FaixaEstribos:
    """Nervuras vizinhas com estribos no mesmo apoio: a envoltória delas (D-501)."""
    direcao: str            # das nervuras
    lado: str               # "a" (coordenada menor) ou "b"
    coords: list            # coordenadas transversais das nervuras
    estribo: EstriboNervura
    faixa: float = 0.0      # m: largura da faixa maciça (D-2610); 0 = nervuras

    @property
    def nervuras(self) -> int:
        return len(self.coords)

    @property
    def quantidade(self) -> int:
        return self.nervuras * self.estribo.linhas * self.estribo.quantidade


def cortantes_das_barras(proc, painel, direcao: str, momento: bool = False) -> dict:
    """{coordenada da nervura: [[(u, |V| em kN)] de cada barra]}: envoltória de ELU das barras da `direcao`, com a posição u na direção da
    nervura, entre as faces das vigas. D-2614: o V da própria barra, e não o por metro vezes uma largura só da linha: junto de pilar e
    capitel a malha tem mais linhas, e a largura tributária muda ao longo dela. `momento`: o M+ da barra (kN·m, −My como em
    `esforcos.momentos`) no lugar do |V| (D-2644)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and es._direcao(b) == direcao and (b.largura_tributaria or 0) > 0]
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    f0, f1 = painel.faces(direcao)
    k = 0 if direcao == "x" else 1
    out: dict = {}
    # PG.73: as estações entre as faces de todas as barras e o esforço de cada combinação nelas, em bloco
    dentro = []
    for b in barras:
        ests = cm.estacoes(snap, b.id)
        us = [(e, p[k]) for e, p in zip(ests, cm.pontos_da_barra(snap, b.id, ests)) if f0 - 1e-6 <= p[k] <= f1 + 1e-6]
        if us:
            dentro.append((b, us))
    somas_c = cm.esforco_nas_combinacoes(snap, proc.resultados, elu, [(b.id, [e for e, _u in us]) for b, us in dentro],
                                         4 if momento else 2) if dentro else []
    n = 0
    for b, us in dentro:
        pts = []
        for _e, u in us:
            somas = [s[n] for s in somas_c]
            n += 1
            pts.append((round(u, 4), max((max(-q, 0.0) if momento else abs(q) for q in somas), default=0.0)))
        if pts:
            out.setdefault(es._alinhamento(snap, b, direcao, painel), []).append(sorted(pts))
    return out


def perfil_cortante(barras: dict) -> dict:
    """{coordenada da nervura: [(u, |V| em kN)]} de `cortantes_das_barras`: no nó, o maior das barras que chegam nele. D-2618: onde a linha
    não tem barra (a do pilar, entre um pilar e outro) o V é zero, e não o interpolado entre as duas pontas."""
    out: dict = {}
    for t, trechos in barras.items():
        env: dict = {}
        for pts in trechos:
            for u, v in pts:
                env[u] = max(env.get(u, 0.0), v)
        fim = None
        for a, b in sorted((pts[0][0], pts[-1][0]) for pts in trechos):
            if fim is not None and a - fim > 1e-3:
                env[round(fim + 1e-4, 4)] = env[round(a - 1e-4, 4)] = 0.0
            fim = b if fim is None else max(fim, b)
        out[t] = sorted(env.items())
    return out


def cortantes_na_face(barras: list, capitel: tuple, macico: tuple) -> tuple[float, float]:
    """D-2619: o maior |V| (kN), de cada lado, entre a face do `capitel` (u0, u1) e a da primeira cubeta, o fim do `macico` (D-2613), nas
    `barras` [[(u, V)]] da nervura que ficam fora do capitel (o meio delas). O TQS começa ali a faixa de cisalhamento, e o cortante pode
    mudar no nó antes da cubeta. Lado em que o maciço é o próprio capitel: zero, o perfil da nervura já tem essas barras."""
    meios = [(0.5 * (pts[0][0] + pts[-1][0]), pts) for pts in barras]
    antes = [v for w, pts in meios if w <= capitel[0] for u, v in pts if u >= macico[0] - 1e-6]
    depois = [v for w, pts in meios if w >= capitel[1] for u, v in pts if u <= macico[1] + 1e-6]
    return (max(antes, default=0.0) if macico[0] < capitel[0] - 1e-6 else 0.0,
            max(depois, default=0.0) if macico[1] > capitel[1] + 1e-6 else 0.0)


def elevar_nas_faces(perfil: list, proprio: list, faces: list) -> list:
    """D-2619: o `perfil` [(u, V)] da nervura com o V das `faces` [(u, V)] no lugar do `proprio` dela, se maior: o que as linhas vizinhas
    e o furo somam ao perfil continua somado."""
    if not proprio or not faces:
        return perfil
    us, vs = [p[0] for p in proprio], [p[1] for p in proprio]
    acrescimo: dict = {}
    for u, v in faces:
        acrescimo[u] = max(acrescimo.get(u, 0.0), v - float(np.interp(u, us, vs)))
    return [(u, v + acrescimo.get(u, 0.0)) for u, v in perfil]


def caixa_do_capitel(contorno) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) do capitel retangular (eixos da planta); outro polígono: ErroNervurada (D-502)."""
    pts = [(float(x), float(y)) for x, y in contorno]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if len(pts) != 4 or any(min(abs(x - x0), abs(x - x1)) > 1e-4 or min(abs(y - y0), abs(y - y1)) > 1e-4
                            for x, y in pts):
        raise ErroNervurada("capitel não retangular: fica para a próxima fatia (D-502)")
    return x0, y0, x1, y1


def capitel_retangular(contorno) -> bool:
    try:
        caixa_do_capitel(contorno)
    except ErroNervurada:
        return False
    return True


def retangulos_do_capitel(contorno, direcao: str) -> list[tuple[float, float, float, float]]:
    """L.10n6 (D-505): o capitel de lados paralelos aos eixos (L, T, U, cruz) cortado em faixas ao longo da `direcao`
    das barras: cada faixa é o maior retângulo (x0, y0, x1, y1) que as barras atravessam de uma face à outra do capitel
    (cortes nas cotas transversais dos vértices; fatias vizinhas com o mesmo intervalo se juntam). Retângulo: ele
    mesmo. Lado inclinado: ErroNervurada (o capitel da nervurada acompanha as nervuras; o TQS só aceita retangular)."""
    pts = [(float(x), float(y)) for x, y in contorno]
    if len(pts) > 1 and math.dist(pts[0], pts[-1]) <= 1e-9:
        pts = pts[:-1]
    tol = 1e-4
    lados = list(zip(pts, pts[1:] + pts[:1]))
    if len(pts) < 4 or any(abs(a[0] - b[0]) > tol and abs(a[1] - b[1]) > tol for a, b in lados):
        raise ErroNervurada("capitel com lado inclinado: os lados do capitel acompanham as nervuras (paralelos aos "
                            "eixos da planta, D-505)")
    k = 0 if direcao == "x" else 1               # u: ao longo das barras; t: transversal
    ts = sorted({round(p[1 - k], 6) for p in pts})
    abertos: dict = {}                           # (u0, u1) → t0 da faixa em aberto
    saida = []
    for ta, tb in zip(ts, ts[1:]):
        tm = 0.5 * (ta + tb)
        # lados paralelos à transversal (u constante) que a linha t = tm atravessa
        us = sorted(a[k] for a, b in lados if abs(a[k] - b[k]) <= tol and min(a[1 - k], b[1 - k]) < tm
                    < max(a[1 - k], b[1 - k]))
        intervalos = {(round(us[i], 6), round(us[i + 1], 6)) for i in range(0, len(us) - 1, 2)}
        for iv in [iv for iv in abertos if iv not in intervalos]:
            saida.append((iv, abertos.pop(iv), ta))
        for iv in intervalos:
            abertos.setdefault(iv, ta)
    saida += [(iv, t0, ts[-1]) for iv, t0 in abertos.items()]
    rets = [(u0, t0, u1, t1) if direcao == "x" else (t0, u0, t1, u1) for (u0, u1), t0, t1 in saida]
    return sorted(rets, key=lambda r: (r[1], r[0]) if direcao == "x" else (r[0], r[1]))


def faixas_macicas(nervura, direcao: str) -> list[tuple[float, float, float, float]]:
    """As faixas de todos os capitéis da nervura na `direcao` (`retangulos_do_capitel`)."""
    return [r for c in (getattr(nervura, "capiteis", None) or ()) if len(c) >= 3
            for r in retangulos_do_capitel(c, direcao)]


def trechos_macicos(caixas, direcao: str, coord: float) -> list[tuple[float, float]]:
    """Intervalos (u0, u1) na `direcao` em que a nervura do alinhamento `coord` atravessa as regiões maciças."""
    saida = []
    for x0, y0, x1, y1 in caixas:
        t0, t1, u0, u1 = (y0, y1, x0, x1) if direcao == "x" else (x0, x1, y0, y1)
        if t0 - 1e-6 <= coord <= t1 + 1e-6:
            saida.append((u0, u1))
    return sorted(saida)


def somar_perfis(parcelas: list, pontos=()) -> list[tuple[float, float]]:
    """D-2614: a soma de fator × V das linhas `parcelas` [(fator, [(u, V)])], cada uma interpolada nas estações de todas e nos `pontos`: as
    estações de linhas vizinhas não coincidem onde a malha muda. Fora das barras dela, a linha não entra."""
    parcelas = [(k, [q[0] for q in p], [q[1] for q in p]) for k, p in parcelas if p]
    if not parcelas:
        return []
    us = np.array(sorted({u for _k, x, _y in parcelas for u in x} | set(pontos)))
    return [(float(u), float(v)) for u, v in zip(us, sum(k * np.interp(us, x, y, left=0.0, right=0.0) for k, x, y in parcelas))]


def trechos_livres(perfil: list, macicos: list, g0: float, g1: float) -> list[tuple[float, float, list]]:
    """D-2613: [(de, até, perfil)] dos pedaços da nervura fora das regiões maciças `macicos`, entre as faces g0 e g1 dos apoios. Cada
    pedaço conta como um vão: a face da região vale como face de apoio, com o cortante da estação da nervura mais perto dela."""
    saida, u = [], g0
    for a, b in [*sorted(macicos), (g1, g1)]:
        if min(a, g1) - u > 1e-3:
            pts = [(q, v) for q, v in perfil if u - 1e-6 <= q <= min(a, g1) + 1e-6]
            if pts:
                pontas = [(w, p[1]) for w, p in ((u, pts[0]), (min(a, g1), pts[-1])) if abs(w - p[0]) > 1e-6]
                saida.append((u, min(a, g1), sorted(pts + pontas)))
        u = max(u, b)
    return saida


def macico_ate_as_cubetas(vazios: list, altura_util: float, direcao: str, t0: float, t1: float, trecho: tuple,
                          faces: tuple) -> tuple[float, float]:
    """D-2613: o `trecho` (u0, u1) da nervura no capitel, levado de cada lado até a face da primeira cubeta entre as que entram na largura
    (t0, t1), ou até a face do apoio (`faces`), se ela está a menos da `altura_util`: ali a seção também é maciça, e toda fissura a 45°
    sai desse pedaço para o capitel ou para a nervura. Mais longe fica a face do capitel, como o TQS, a favor da segurança.
    `vazios`: caixas (x0, y0, x1, y1) das cubetas e dos furos."""
    u0, u1 = trecho
    na_largura = [(q[0], q[2]) if direcao == "x" else (q[1], q[3]) for q in vazios
                  if (min(q[3], t1) - max(q[1], t0) if direcao == "x" else min(q[2], t1) - max(q[0], t0)) > 1e-3]
    a = min(u0, max([faces[0], *(min(q, u0) for p, q in na_largura if p < u0 - 1e-3)]))
    b = max(u1, min([faces[1], *(max(p, u1) for p, q in na_largura if q > u1 + 1e-3)]))
    return a if u0 - a < altura_util else u0, b if b - u1 < altura_util else u1


@dataclass
class TiraMacica:
    """D-2618: a linha da grelha que não é nervura (a do pilar sem viga), nos trechos em que faltam cubetas: ali o concreto é maciço de
    uma nervura à outra, e o cortante dela é dessa tira, não das nervuras vizinhas."""
    direcao: str
    coord: float
    b: float               # m, da alma de uma nervura vizinha à da outra
    trechos: list          # [(de, até)] maciços, m
    v: float               # kN, o maior fora dos capitéis (neles vale a punção)
    vrd1: float            # kN, sem contar barras (ρ1 = 0)
    armada: bool = False   # com V > VRd1: os estribos foram calculados

    @property
    def ok(self) -> bool:
        return self.v <= self.vrd1 + 1e-9


def limites_da_tira(coord: float, antes: float, depois: float, outras: list, bw: float, intereixo: float) -> tuple[float, float]:
    """D-2618: (t0, t1) da tira maciça da linha em `coord`: da alma (largura média `bw`) da nervura em `antes` à da nervura em `depois`,
    sem passar do meio da distância às `outras` linhas entre elas, nem da largura de uma cubeta com a linha no meio."""
    meia = (intereixo - bw) / 2
    t0 = max([antes + bw / 2, coord - meia, *((c + coord) / 2 for c in outras if antes < c < coord)])
    t1 = min([depois - bw / 2, coord + meia, *((c + coord) / 2 for c in outras if coord < c < depois)])
    return t0, t1


def trechos_sem_cubeta(vazios: list, direcao: str, t0: float, t1: float, faces: tuple, minimo: float) -> list[tuple[float, float]]:
    """D-2618: [(de, até)] ao longo da `direcao`, entre as `faces` dos apoios, em que nenhuma das caixas `vazios` (x0, y0, x1, y1), cubetas
    e furos, entra na largura (t0, t1). Só os de pelo menos `minimo` (m, o intereixo): falta uma cubeta. Menos que isso é a nervura
    transversal ou a borda junto da viga."""
    cheios = sorted((q[0], q[2]) if direcao == "x" else (q[1], q[3]) for q in vazios
                    if (min(q[3], t1) - max(q[1], t0) if direcao == "x" else min(q[2], t1) - max(q[0], t0)) > 1e-3)
    saida, u = [], faces[0]
    for a, b in [*cheios, (faces[1], faces[1])]:
        if min(a, faces[1]) - u >= minimo - 1e-6:
            saida.append((u, min(a, faces[1])))
        u = max(u, b)
    return saida


def separar_perfil(perfil: list, trechos: list) -> tuple[list, list]:
    """D-2618: (dentro, fora): o `perfil` [(u, V)] com V só nos `trechos`, e só fora deles. No limite o V é o interpolado dos dois lados."""
    if not perfil or not trechos:
        return [], perfil
    us, vs = [p[0] for p in perfil], [p[1] for p in perfil]
    cortes = [w for q in trechos for u in q for w in (u - 1e-5, u + 1e-5) if us[0] < w < us[-1]]
    pts = sorted([*perfil, *((w, float(np.interp(w, us, vs))) for w in cortes)])
    dentro = [any(a - 1e-9 <= u <= b + 1e-9 for a, b in trechos) for u, _v in pts]
    return [(u, v if d else 0.0) for (u, v), d in zip(pts, dentro)], [(u, 0.0 if d else v) for (u, v), d in zip(pts, dentro)]


def _dentro(u: float, trechos) -> bool:
    return any(u0 + 1e-6 < u < u1 - 1e-6 for u0, u1 in trechos)


def esforcos_na_regiao(proc, painel, caixa, direcao: str, fora_v=()) -> tuple[float, str, float, float]:
    """(m+ máx, combinação, m− máx em módulo, |v| máx), por metro, das estações das barras da `direcao` dentro da
    `caixa` (bordas incluídas), envoltória de ELU (D-502; m = −My/b como `esforcos.momentos`). `fora_v`: caixas
    (x0, y0, x1, y1) cujas estações não entram no |v| (L.10n6: em volta do pilar o cortante é da punção)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and es._direcao(b) == direcao and (b.largura_tributaria or 0) > 0]
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    x0, y0, x1, y1 = caixa
    mp, comb, mn, v = 0.0, "", 0.0, 0.0
    for b in barras:
        larg = float(b.largura_tributaria)
        for e in cm.estacoes(snap, b.id):
            px, py = cm.ponto_da_estacao(snap, e)[:2]
            if not (x0 - 1e-6 <= px <= x1 + 1e-6 and y0 - 1e-6 <= py <= y1 + 1e-6):
                continue
            ef = {caso: cm.esforcos_na_estacao(snap, proc.resultados[caso], e) for caso in casos}
            conta_v = not any(a - 1e-6 <= px <= c_ + 1e-6 and b_ - 1e-6 <= py <= d_ + 1e-6 for a, b_, c_, d_ in fora_v)
            for c in elu:
                m = -sum(f * float(ef[caso][4]) for caso, f in c.parcelas) / larg
                vv = abs(sum(f * float(ef[caso][2]) for caso, f in c.parcelas)) / larg if conta_v else 0.0
                if m > mp:
                    mp, comb = m, c.nome
                mn = max(mn, -m)
                v = max(v, vv)
    return mp, comb, mn, v


def perfil_momento_faixa(proc, painel, t0: float, t1: float, direcao: str) -> list[tuple[float, float, float]]:
    """[(u, m− médio, m+ médio)] por metro, envoltória de ELU, na faixa [t0, t1] transversal à `direcao` (L.10n4,
    D-503): em cada seção u, a soma dos momentos das barras da `direcao` cujo alinhamento cai na faixa, dividida pela
    soma das larguras tributárias delas (o momento da faixa distribuído na largura, como o TQS faz nas faixas sobre a
    região maciça, docs id 3715). Cada alinhamento é interpolado linearmente entre as estações; fora das barras dele
    (dentro do pilar, além das pontas) não entra na soma nem na largura."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and es._direcao(b) == direcao and (b.largura_tributaria or 0) > 0]
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    k = 0 if direcao == "x" else 1
    lidas = []
    for b in barras:
        t = es._alinhamento(snap, b, direcao, painel)
        if t0 - 1e-6 <= t <= t1 + 1e-6:
            lidas.append((t, b, cm.estacoes(snap, b.id)))
    if not lidas or not elu:
        return []
    # M da barra (kN·m), positivo tracionando embaixo: −My (como `esforcos.momentos`), por combinação, em bloco
    mys = -np.array(cm.esforco_nas_combinacoes(snap, proc.resultados, elu, [(b.id, ests) for _t, b, ests in lidas], 4))
    alinh: dict = {}
    inicio = 0
    for t, b, ests in lidas:
        pts = [(float(cm.ponto_da_estacao(snap, e)[k]), mys[:, inicio + i]) for i, e in enumerate(ests)]
        inicio += len(ests)
        pts.sort(key=lambda q: q[0])
        alinh.setdefault(t, []).append((float(b.largura_tributaria), pts))
    us = sorted({round(u, 4) for lst in alinh.values() for _l, pts in lst for u, _m in pts})
    saida = []
    for u in us:
        soma, larg = np.zeros(len(elu)), 0.0
        for lst in alinh.values():
            for lb_, pts in lst:
                if not pts or not pts[0][0] - 1e-6 <= u <= pts[-1][0] + 1e-6:
                    continue
                for (ua, ma), (ub, mb) in zip(pts, pts[1:] or pts):
                    if ua - 1e-6 <= u <= ub + 1e-6:
                        w = 0.0 if ub - ua <= 1e-9 else (u - ua) / (ub - ua)
                        soma += ma + w * (mb - ma)
                        larg += lb_
                        break
        if larg <= 1e-9:
            continue
        saida.append((u, float((-soma / larg).max()), float((soma / larg).max())))
    return saida


def zona_negativa(perfil, u0: float, u1: float) -> tuple[float, float]:
    """(ua, ub): o trecho contínuo com m− médio > 0 que contém a região [u0, u1] (L.10n4, D-503), com o ponto de
    momento nulo interpolado; sem perfil, a própria região."""
    if not perfil:
        return u0, u1
    ua, ub = u0, u1
    esq = [p for p in perfil if p[0] <= u0 + 1e-6]
    for (pa, ma, _), (pb, mb, _) in zip(reversed(esq[:-1]), reversed(esq[1:])):
        if ma <= 0.0:
            ua = pb - (pb - pa) * (mb / (mb - ma)) if mb > 0.0 else pb
            break
        ua = pa
    dir_ = [p for p in perfil if p[0] >= u1 - 1e-6]
    for (pa, ma, _), (pb, mb, _) in zip(dir_, dir_[1:]):
        if mb <= 0.0:
            ub = pa + (pb - pa) * (ma / (ma - mb)) if ma > 0.0 else pa
            break
        ub = pb
    return min(ua, u0), max(ub, u1)


def m_neg_em(perfil, u: float) -> float:
    """m− médio interpolado na seção u (0 fora do perfil)."""
    for (pa, ma, _), (pb, mb, _) in zip(perfil, perfil[1:]):
        if pa - 1e-6 <= u <= pb + 1e-6:
            w = 0.0 if pb - pa <= 1e-9 else (u - pa) / (pb - pa)
            return ma + w * (mb - ma)
    return 0.0


@dataclass
class DirecaoMacico:
    """A região maciça numa direção das barras (D-502); áreas em cm²/m."""
    direcao: str
    m_pos: float
    combinacao: str
    m_neg: float
    v: float
    d: float
    as_calc: float
    as_min: float
    as_nervuras: float            # das barras das nervuras que atravessam a região
    complementar: dm.Camada | None = None
    negativo: dm.Camada | None = None
    vrd1: float = 0.0
    lb_nec: float = 0.0           # m
    ancoragem_disponivel: float = 0.0     # m, do meio da região até a ponta da complementar
    encosta: bool = False         # a região encosta num apoio da direção
    avisos: list = field(default_factory=list)
    sobre_pilar: str = ""         # L.10n4 (D-503): nomes dos pilares sem viga dentro da região (cortante = punção)
    negativo_de: tuple | None = None      # (a, b) m, extensão do negativo sobre o pilar (zona de m− + al + ℓb)
    md_nervura_face: float = 0.0  # kN·m por nervura na face da região (compressão embaixo, bw)
    as_nervura_face: float = 0.0  # cm²/m que a nervura pede na face da região
    zona: tuple = (0.0, 0.0)      # m, o trecho de m− médio > 0 que contém a região
    # L.10n5 (D-504): região com vários pilares (faixa maciça da borda livre): um negativo por pilar; D-4330: um por faixa
    negativos_pilar: list = field(default_factory=list)       # NegativoPilar
    fator_minimo: float = 0.67    # parcela da ρmín da Tabela 19.1 (1,00 na unidirecional, D-2558)
    regra_min: str = ""           # o texto da mínima do positivo, para a memória (D-4410)

    @property
    def as_necessaria(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def as_efetiva(self) -> float:
        return self.as_nervuras + (self.complementar.as_efetiva if self.complementar else 0.0)

    @property
    def ok(self) -> bool:
        cortante = bool(self.sobre_pilar) or self.v <= self.vrd1 + 1e-9      # sobre o pilar: a punção (19.5)
        return (self.as_efetiva >= self.as_necessaria - 1e-9 and cortante
                and (self.negativo is None or self.negativo.ok)
                and all(np_.negativo.ok for np_ in self.negativos_pilar))


@dataclass
class NegativoPilar:
    """L.10n5 (D-504): o negativo sobre um pilar de uma região maciça com vários pilares (faixa da borda livre),
    calculado no capitel equivalente dele (`capitel_equivalente`) como o do capitel de um pilar só (D-503)."""
    pilar: str
    caixa: tuple                  # (x0, y0, x1, y1) do capitel equivalente
    m_neg: float                  # kN·m/m, momento da faixa médio na largura do capitel equivalente
    negativo: dm.Camada
    de: tuple                     # (a, b) m, extensão da barra
    faixa: tuple                  # (t0, t1) m, largura onde as barras se distribuem
    md_nervura_face: float = 0.0
    as_nervura_face: float = 0.0
    avisos: list = field(default_factory=list)
    linhas: tuple = ()            # D-4330: coordenadas das linhas da grelha da faixa; vazio, um negativo só, pelo momento médio


@dataclass
class RegiaoMacica:
    indice: int
    caixa: tuple                  # (x0, y0, x1, y1), m
    h: float
    direcoes: dict = field(default_factory=dict)      # direção → DirecaoMacico

    pilares: tuple = ()           # L.10n4: pilares sem viga dentro da região (capitel)
    caixa_macica: tuple = ()      # (x0, y0, x1, y1) até a face das cubetas em volta (barras e distribuição)
    # L.10n6 (D-505): capitel não retangular, uma região por faixa e direção («x2»: a 2ª faixa das barras em x)
    poligono: tuple = ()
    faixa: str = ""
    caixas_direcao: dict = field(default_factory=dict)    # D-2558: direção → caixa das barras, sem a faixa da ponta
    m_tiras: dict = field(default_factory=dict)           # D-2644: direção → maior m+ (kN·m/m) das tiras do pilar dentro da caixa maciça

    @property
    def nome(self) -> str:
        return f"região maciça {self.indice + 1}" + (f", faixa {self.faixa}" if self.faixa else "")

    @property
    def ok(self) -> bool:
        return all(dd.ok for dd in self.direcoes.values())


def dimensionar_direcao_macico(direcao: str, m_pos: float, m_neg: float, v: float, h: float, d: float,
                               as_nervuras: float, comprimento: float, par: dm.ParametrosLaje, encosta: bool = False,
                               m_neg_lim: float = MACICO_M_NEG_LIM, combinacao: str = "",
                               sobre_pilar: str = "", fator_minimo: float | None = None) -> DirecaoMacico:
    """Uma direção da região maciça (hipóteses no cabeçalho, D-502). `comprimento`: extensão da complementar (m);
    `encosta`: a região toca um apoio da direção (sem negativo próprio). `fator_minimo`: None, a mesma mínima do positivo das maciças
    (D-2463): 0,15 %·h ou o As do Md,mín (D-4410), como as faixas do capitel nas FAP do TQS (D-2644), ou 0,67·ρmín com o critério desligado."""
    from estructo.concreto import ancoragem as anc
    do_md_min, rho, minima = 0.0, dm.rho_min_tabela(par.fck), ""
    if fator_minimo is None:
        fator_minimo = 1.0 if par.minima_md_min_tqs else 0.67
        if par.minima_md_min_tqs:
            rho, minima = dm.rho_min(par), "17.3.5.2.1: maior entre 0,15 %·b·h e o As do Md,mín"        # D-4410
            do_md_min = dm.minima_da_faixa_tqs(h, direcao, par, d)
    ac = h * 1.0 * 1e4
    minima = minima or f"Tabela 19.1: ρs ≥ {fator_minimo:.2f}".replace(".", ",").replace("19,1", "19.1") + "·ρmín"
    phi_max = h * 1000 / 8                                     # 20.1
    s_max = min(2 * h, 0.20)                                   # 20.1
    r = DirecaoMacico(direcao, m_pos, combinacao, m_neg, v, d, dm.as_flexao(m_pos, h, d, par.fck_flexao, par.fyk_flexao),
                      max(fator_minimo * rho * ac, do_md_min), as_nervuras, encosta=encosta, sobre_pilar=sobre_pilar,
                      fator_minimo=fator_minimo, regra_min=minima)
    falta = r.as_necessaria - as_nervuras
    if falta > 1e-9:
        c = dm.Camada(PAPEL_MACICO, direcao, dm.INFERIOR, md=m_pos, d=d, as_calc=falta, as_min=0.0,
                      regra_min=minima + " (maciça), menos as barras das nervuras", s_max=s_max)
        c.bitola, c.espacamento, c.avisos = dm.escolher(falta, s_max, phi_max, par)
        r.complementar = c
        r.avisos += c.avisos
        aco = "CA-60" if par.fyk >= 600 else "CA-50"
        razao = min(falta / c.as_efetiva, 1.0) if c.as_efetiva > 0 else 1.0
        r.lb_nec = anc.lb_nec(par.fck, c.bitola, razao, 1.0, aco, True) / 1000.0
        r.ancoragem_disponivel = comprimento / 2.0
        if r.ancoragem_disponivel < r.lb_nec - 1e-9:
            r.avisos.append(f"complementar ø {c.bitola:g} em {direcao}: ℓb,nec = {r.lb_nec * 100:.0f} cm não cabe do meio "
                            f"da região até a ponta ({r.ancoragem_disponivel * 100:.0f} cm, 9.4.2.5): aumente a região")
    if not encosta and m_neg > m_neg_lim + 1e-9:
        phi_n = min(par.bitolas)
        for _ in range(2):
            n = dm._camada(PAPEL_MACICO_NEG, direcao, dm.SUPERIOR, m_neg, h, h - par.cobrimento - phi_n / 2000,
                           max(rho * ac, do_md_min), minima if do_md_min else "Tabela 19.1: negativa, ρs ≥ ρmín", s_max, phi_max, par)
            if n.bitola == phi_n:
                break
            phi_n = n.bitola
        r.negativo = n
        r.avisos += n.avisos
    r.vrd1 = tl.vrd1(1.0, d, r.as_efetiva, par.fck)
    if v > r.vrd1 + 1e-9 and not sobre_pilar:
        r.avisos.append(f"VSd = {v:.2f} kN/m > VRd1 = {r.vrd1:.2f} kN/m na região maciça em {direcao} (19.4.1): a "
                        "armadura transversal da região maciça fica para a próxima fatia; aumente h ou a armadura")
    return r


def as_das_nervuras_por_metro(cruzam: list, intereixo: float) -> float:
    """cm²/m das nervuras que cruzam a região maciça: a menor área por metro. A linha da faixa maciça larga (D-2995) pode ter
    largura maior que o intereixo; a barra dela vale para essa largura."""
    return min((n.arranjo.area / max(intereixo, n.largura) for n in cruzam), default=0.0)


def _faixa_da_regiao(direcao: str, a: float, b: float, t0: float, t1: float, s: float, rep: float,
                     frac_dist: float = 0.12) -> am.Faixa:
    """Barras na `direcao` de a a b, distribuídas em [t0, t1] (1ª e última a s/2 das bordas); a barra representativa
    no alinhamento `rep` e a linha da distribuição a `frac_dist` do comprimento, perto de uma ponta (desenho: longe
    da chamada, que fica no meio da barra em duas linhas)."""
    from estructo.desenho import distribuicao as ds
    c0, c1 = t0 + s / 2, t1 - s / 2
    n = ds.quantidade(max(c1 - c0, 0.0), s)
    u = a + frac_dist * (b - a)

    def pt(u_, v):
        return (u_, v) if direcao == "x" else (v, u_)

    return am.Faixa([pt(a, rep), pt(b, rep)], pt(u, c0), pt(u, max(c1, c0)), n, "", direcao, direcao)


def _alinhamento_entre_nervuras(coords, t0: float, t1: float, frac: float = 0.7) -> float:
    """O meio entre duas nervuras vizinhas dentro de [t0, t1] mais perto de t0 + frac·(t1 − t0): a barra
    representativa da complementar não cai sobre a barra de uma nervura nem no meio da laje (o nome dela) no desenho;
    sem nervuras, o próprio ponto."""
    alvo = t0 + frac * (t1 - t0)
    cs = sorted(coords)
    meios = [0.5 * (p + q) for p, q in zip(cs, cs[1:]) if t0 - 1e-6 <= 0.5 * (p + q) <= t1 + 1e-6]
    return min(meios, key=lambda m: abs(m - alvo)) if meios else alvo


def extensao_na_regiao(painel, caixa, direcao: str, cobrimento: float) -> tuple[float, float, bool]:
    """(a, b, encosta) da barra reta da região na `direcao`: das faces da região mais o cobrimento; a ponta que encosta
    na face de um apoio vai até a face de fora da viga menos o cobrimento dela, como as positivas (D-502)."""
    x0, y0, x1, y1 = caixa
    u0, u1 = (x0, x1) if direcao == "x" else (y0, y1)
    g0, g1 = painel.faces(direcao)
    e0, e1 = painel.eixos(direcao)
    la, lb = painel.lados_da_direcao(direcao)
    apa, apb = painel.apoios[la], painel.apoios[lb]
    # L.10n5 (D-504): a borda livre não é apoio; a região que chega nela não «encosta» (tem o negativo próprio)
    ta, tb = u0 <= g0 + 1e-3 and not apa.livre, u1 >= g1 - 1e-3 and not apb.livre
    a = e0 - (apa.b / 2 - apa.cobrimento) if ta else u0 + cobrimento
    b = e1 + (apb.b / 2 - apb.cobrimento) if tb else u1 - cobrimento
    return a, b, ta or tb


def caixas_das_cubetas(nervura) -> list[tuple[float, float, float, float]]:
    """(x0, y0, x1, y1) de cada cubeta na planta, pela largura de baixo do vazio (a face onde ficam as barras
    positivas); vazio cortado, a medida dele. Fôrma girada 90°: trocam os lados."""
    girada = round(nervura.angulo / 90.0) % 2 == 1
    f = nervura.forma
    saida = []
    for v in getattr(nervura, "vazios", None) or ():
        lx_f, ly_f = v.medida_x or f.vazio_inferior_x, v.medida_y or f.vazio_inferior_y
        lx, ly = (ly_f, lx_f) if girada else (lx_f, ly_f)
        cx, cy = v.centro
        saida.append((cx - lx / 2.0, cy - ly / 2.0, cx + lx / 2.0, cy + ly / 2.0))
    return saida


def caixa_ate_as_cubetas(nervura, caixa, painel=None) -> tuple[float, float, float, float]:
    """A região maciça de verdade em volta do capitel: cada lado vai até a face da cubeta mais perto (entre as que
    ficam na largura do capitel); sem cubeta do lado (viga), o lado do capitel. Pedido do Eng. Rodrigo (28/11/2026):
    a armadura do capitel vai até a face da cubeta e se distribui em toda a faixa maciça."""
    x0, y0, x1, y1 = caixa
    cubs = caixas_das_cubetas(nervura)
    tol = 1e-3

    def perto(lst, padrao, fn):
        return fn(lst) if lst else padrao

    nx1 = perto([a for a, b, c, d in cubs if b < y1 - tol and d > y0 + tol and a >= x1 - tol], x1, min)
    nx0 = perto([c for a, b, c, d in cubs if b < y1 - tol and d > y0 + tol and c <= x0 + tol], x0, max)
    ny1 = perto([b for a, b, c, d in cubs if a < x1 - tol and c > x0 + tol and b >= y1 - tol], y1, min)
    ny0 = perto([d for a, b, c, d in cubs if a < x1 - tol and c > x0 + tol and d <= y0 + tol], y0, max)
    if painel is not None:
        fx0, fx1 = painel.faces("x")
        fy0, fy1 = painel.faces("y")
        nx0, nx1, ny0, ny1 = max(nx0, fx0), min(nx1, fx1), max(ny0, fy0), min(ny1, fy1)
    return min(nx0, x0), min(ny0, y0), max(nx1, x1), max(ny1, y1)


def pilares_na_caixa(pilares, caixa) -> tuple:
    """Nomes dos pilares (nome, polígono) com o centroide dentro da caixa (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = caixa
    saida = []
    for nome, poli in pilares or ():
        cx = sum(p[0] for p in poli) / len(poli)
        cy = sum(p[1] for p in poli) / len(poli)
        if x0 - 1e-6 <= cx <= x1 + 1e-6 and y0 - 1e-6 <= cy <= y1 + 1e-6:
            saida.append(nome)
    return tuple(sorted(saida))


def negativo_sobre_pilar(r: DirecaoMacico, perfil, u0: float, u1: float, sec: "SecaoNervura", h: float,
                         par: dm.ParametrosLaje, faces: tuple = (True, True)) -> None:
    """L.10n4 (D-503): no capitel sobre o pilar, a nervura que sai da região recebe o negativo com a compressão
    embaixo, no retângulo bw (de baixo) × h, como o negativo da treliçada (17.2); o negativo da região cobre o que
    ela pede por metro (As da nervura / intereixo). A barra vai do momento nulo da faixa, deslocado de al = d
    (18.3.2.3.1, o limite do al sem armadura transversal), mais ℓb,nec (9.4.2.5), de cada lado."""
    from estructo.concreto import ancoragem as anc
    r.zona = zona_negativa(perfil, u0, u1)
    n = r.negativo
    if n is None:
        return
    # `faces`: só a face que dá para as cubetas tem nervura (L.10n5: o capitel equivalente dentro da faixa maciça)
    m_face = max(m_neg_em(perfil, u0) if faces[0] else 0.0, m_neg_em(perfil, u1) if faces[1] else 0.0, 0.0)
    r.md_nervura_face = m_face * sec.intereixo
    if r.md_nervura_face > 1e-9:
        rr = fx.dimensionar_md(sec.bw_inferior, h, h - n.d, par.fck_flexao, -r.md_nervura_face, par.fyk_flexao)
        if rr.armadura_dupla or not math.isfinite(rr.as_calc):
            r.avisos.append(f"nervura na face da região: Md = {r.md_nervura_face:.2f} kN·m não cabe com a compressão "
                            f"embaixo (bw = {sec.bw_inferior * 100:g} cm): aumente a região maciça ou a altura")
        else:
            r.as_nervura_face = float(rr.as_calc) / sec.intereixo
            if r.as_nervura_face > n.as_calc + 1e-9:
                n.as_calc = r.as_nervura_face
                phi_max = h * 1000 / 8                                     # 20.1
                n.bitola, n.espacamento, av = dm.escolher(n.as_necessaria, n.s_max, phi_max, par)
                r.avisos = [a for a in r.avisos if a not in n.avisos] + list(av)
                n.avisos = list(av)
    ua, ub = r.zona
    aco = "CA-60" if par.fyk >= 600 else "CA-50"
    razao = min(n.as_necessaria / n.as_efetiva, 1.0) if n.as_efetiva > 0 else 1.0
    lb = anc.lb_nec(par.fck, n.bitola, razao, 1.0, aco, True) / 1000.0
    r.negativo_de = (ua - n.d - lb, ub + n.d + lb)


def picos_do_capitel(proc, painel, d: str, caixa: tuple, macica: tuple, nervuras, tiras) -> list:
    """D-4330: `faixas.Faixa` de cada linha da grelha que passa na região maciça, com o maior m− por metro nela (envoltória de ELU, sem
    a torção, que o TQS só soma nas maciças). Fora do capitel (`caixa`), a linha entre ele e a cubeta conta com a largura da tira dela
    (`TiraMacica.b`, D-2618), e a da nervura não entra: ela tem o negativo na face (`negativo_sobre_pilar`)."""
    from estructo.lajes import lisa as ls
    k = 0 if d == "x" else 1
    das_tiras = [(t.coord, t.b) for t in tiras if t.direcao == d]
    eixos = [n.coord for n in nervuras.get(d, []) if not n.tira_do_pilar]
    saida = []
    for f in ls.picos_na_linha(proc, painel, d, macica[k], macica[k + 2], macica[1 - k], macica[3 - k], 0.0):
        if not caixa[1 - k] - 1e-6 <= f.coord <= caixa[3 - k] + 1e-6:
            if any(abs(f.coord - c) < 1e-3 for c in eixos):
                continue
            b = next((b for c, b in das_tiras if abs(c - f.coord) < 1e-3), f.largura)
            f = replace(f, m=f.m * f.largura / b, largura=b)
        saida.append(f)
    return saida


def _mais_armada(c) -> tuple:
    """A camada que vale por um grupo de linhas: a de mais aço e, com o aço igual (a mínima), a de maior momento."""
    return c.as_efetiva, c.as_necessaria, c.as_calc, c.md


def juntar_faixas(faixas: list, economia: float) -> list:
    """[(t0, t1, camada, linhas)] no menor número de faixas, a mais armada valendo para as que se juntam, com o aço (área × largura) no
    máximo `economia` acima do das faixas separadas (critério `lajes_faixas_economia_minima`: faixa própria só quando compensa)."""
    n = len(faixas)

    def grupo(i, j):
        cam = max((f[2] for f in faixas[i:j]), key=_mais_armada)
        return faixas[i][0], faixas[j - 1][1], cam, [q for f in faixas[i:j] for q in f[3]]

    def aco(g):
        return (g[1] - g[0]) * g[2].as_efetiva
    limite = (1.0 + economia) * sum(map(aco, faixas))
    # melhor[j]: o menor aço das j primeiras faixas em k grupos, com os grupos; k cresce até caber no limite
    melhor = {0: (0.0, [])}
    for _k in range(n):
        novo = {}
        for i, (total, grupos) in melhor.items():
            for j in range(i + 1, n + 1):
                g = grupo(i, j)
                if j not in novo or total + aco(g) < novo[j][0] - 1e-9:
                    novo[j] = (total + aco(g), [*grupos, g])
        if n in novo and novo[n][0] <= limite + 1e-9:
            return novo[n][1]
        melhor = novo
    return list(faixas)


def negativo_em_faixas(r: DirecaoMacico, painel, caixa: tuple, macica: tuple, picos: list, par: dm.ParametrosLaje, nome: str,
                       m_neg_lim: float) -> list:
    """D-4330: o negativo da região sobre o pilar em faixas ao longo da largura dela, como as FAN do TQS: cada linha da grelha com o
    arranjo do pico dela e as vizinhas de mesmo arranjo juntas (`lisa.bandas`), ou de arranjo próximo (`juntar_faixas`). A média na largura do capitel (D-503 item 2)
    escondia o pico junto do pilar. Ficam o que a nervura pede na face e o trecho de momento negativo (D-503 itens 4 e 5), com a
    ancoragem da barra mais grossa em todas as faixas, para as pontas saírem alinhadas."""
    from estructo.concreto import ancoragem as anc
    from estructo.lajes import lisa as ls
    if not picos or r.encosta or max(f.m for f in picos) <= m_neg_lim + 1e-9:
        return []
    d, h = r.direcao, painel.h
    k_t = 1 if d == "x" else 0
    dela = replace(par, bitolas=tuple(par.bitolas_pilar) or par.bitolas)

    def camada(f):
        c = replace(ls._camada(f.m, painel, d, dela, h), papel=PAPEL_MACICO_NEG)
        if r.as_nervura_face > c.as_calc + 1e-9:
            c.as_calc = r.as_nervura_face
            c.bitola, c.espacamento, c.avisos = dm.escolher(c.as_necessaria, c.s_max, h * 1000 / 8, dela)
        return c
    faixas = [(t0, t1, max(map(camada, fs), key=_mais_armada), fs)
              for t0, t1, _md, fs in ls.bandas(picos, macica[k_t], macica[k_t + 2], painel, d, dela, par.largura_minima_pilar, camada)]
    saida = []
    for t0, t1, cam, fs in juntar_faixas(faixas, par.faixas_economia_minima):
        saida.append(NegativoPilar(nome, caixa, max(f.m for f in fs), cam, (0.0, 0.0), (t0, t1), r.md_nervura_face, r.as_nervura_face,
                                   list(cam.avisos), tuple(f.coord for f in fs)))
    aco = "CA-60" if par.fyk >= 600 else "CA-50"
    alem = max(n.negativo.d + anc.lb_nec(par.fck, n.negativo.bitola, min(n.negativo.as_necessaria / n.negativo.as_efetiva, 1.0), 1.0,
                                         aco, True) / 1000.0 for n in saida)
    for n in saida:
        n.de = _ate_as_vigas(painel, d, (r.zona[0] - alem, r.zona[1] + alem))
    return saida


def _trocar_pelas_faixas(r: DirecaoMacico, painel, caixa: tuple, macica: tuple, nervuras, tiras, par: dm.ParametrosLaje, proc,
                         nome: str, m_neg_lim: float) -> None:
    """D-4330: as faixas (`negativo_em_faixas`) no lugar do negativo único pelo momento médio."""
    picos = picos_do_capitel(proc, painel, r.direcao, caixa, macica, nervuras, tiras)
    faixas = negativo_em_faixas(r, painel, caixa, macica, picos, par, nome, m_neg_lim)
    if not faixas:
        return
    if r.negativo is not None:
        r.avisos = [a for a in r.avisos if a not in r.negativo.avisos]
    r.negativo = r.negativo_de = None
    r.negativos_pilar = faixas
    r.m_neg = max(n.m_neg for n in faixas)
    r.avisos += [f"negativo em {r.direcao} de {n.faixa[0]:.2f} a {n.faixa[1]:.2f} m: {a}" for n in faixas for a in n.avisos]


def _centroide(poli) -> tuple[float, float]:
    return sum(p[0] for p in poli) / len(poli), sum(p[1] for p in poli) / len(poli)


def capiteis_equivalentes(caixa, pilares) -> dict:
    """L.10n5 (D-504, hipótese): numa região maciça com vários pilares (a faixa maciça da borda livre), o capitel
    equivalente de cada pilar é o quadrado centrado nele com meio lado igual ao lado MENOR da região, dentro da região;
    dois vizinhos que se sobrepõem dividem-se no meio entre os centroides. Nome → (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = caixa
    s = min(x1 - x0, y1 - y0)
    cent = {nome: _centroide(poli) for nome, poli in pilares}
    saida = {}
    for nome, (cx, cy) in cent.items():
        b = [max(x0, cx - s), max(y0, cy - s), min(x1, cx + s), min(y1, cy + s)]
        for outro, (ox, oy) in cent.items():
            if outro == nome:
                continue
            if abs(ox - cx) >= abs(oy - cy):
                meio = (cx + ox) / 2
                if ox > cx:
                    b[2] = min(b[2], meio)
                else:
                    b[0] = max(b[0], meio)
            else:
                meio = (cy + oy) / 2
                if oy > cy:
                    b[3] = min(b[3], meio)
                else:
                    b[1] = max(b[1], meio)
        saida[nome] = tuple(b)
    return saida


def _vaos_entre(caixa, caixas: list) -> list:
    """Os pedaços da região (caixa) ao longo do lado maior fora dos capitéis equivalentes (onde vale o VRd1)."""
    x0, y0, x1, y1 = caixa
    ao_longo_x = (x1 - x0) >= (y1 - y0)
    lo, hi = (x0, x1) if ao_longo_x else (y0, y1)
    ocup = sorted(((c[0], c[2]) if ao_longo_x else (c[1], c[3])) for c in caixas)
    saida, cur = [], lo
    for a, b in ocup + [(hi, hi)]:
        if a > cur + 0.05:
            saida.append((cur, y0, a, y1) if ao_longo_x else (x0, cur, x1, a))
        cur = max(cur, b)
    return saida


def _ate_as_vigas(painel, d: str, de: tuple) -> tuple:
    """As pontas da barra que passam da face da viga vão até a face de fora dela menos o cobrimento (D-503 item 5)."""
    (na, nb), (g0, g1), (e0, e1) = de, painel.faces(d), painel.eixos(d)
    a, b = (painel.apoios[lado] for lado in painel.lados_da_direcao(d))
    return (e0 - (a.b / 2 - a.cobrimento) if na < g0 else na, e1 + (b.b / 2 - b.cobrimento) if nb > g1 else nb)


def _regiao_com_varios_pilares(painel, reg, d, pilares, nervuras, secoes, par, proc, m_neg_lim, tiras=()) -> DirecaoMacico:
    """L.10n5 (D-504): região maciça com vários pilares sem viga (a faixa maciça da borda livre da laje lisa). As
    positivas da região como na D-502 (barras contínuas na faixa); o cortante pelo VRd1 só fora dos capitéis
    equivalentes (sobre o pilar, a punção); um negativo por pilar, no capitel equivalente dele, como o do capitel de
    um pilar só (D-503: momento da faixa médio na largura, momento nulo + al + ℓb, nervura na face que dá para as
    cubetas)."""
    x0, y0, x1, y1 = reg.caixa
    t0, t1 = (y0, y1) if d == "x" else (x0, x1)
    cruzam = [n for n in nervuras.get(d, []) if t0 - 1e-6 <= n.coord <= t1 + 1e-6]
    sec = secoes[d]
    as_nerv = as_das_nervuras_por_metro(cruzam, sec.intereixo)
    dd_ = min((n.d for n in cruzam), default=painel.h - par.cobrimento - 0.005)
    a, b, encosta = extensao_na_regiao(painel, reg.caixa_macica, d, par.cobrimento)
    mp, comb, _mn, _v = esforcos_na_regiao(proc, painel, reg.caixa, d)
    mp = max(mp, reg.m_tiras.get(d, 0.0))
    eqs = capiteis_equivalentes(reg.caixa, [p for p in pilares if p[0] in reg.pilares])
    v = max((esforcos_na_regiao(proc, painel, c, d)[3] for c in _vaos_entre(reg.caixa, list(eqs.values()))),
            default=0.0)
    r = dimensionar_direcao_macico(d, mp, 0.0, v, painel.h, dd_, as_nerv, b - a, par, encosta, m_neg_lim, comb)
    for nome, c in sorted(eqs.items()):
        ct0, ct1 = (c[1], c[3]) if d == "x" else (c[0], c[2])
        cu0, cu1 = (c[0], c[2]) if d == "x" else (c[1], c[3])
        ru0, ru1 = (x0, x1) if d == "x" else (y0, y1)
        perfil = perfil_momento_faixa(proc, painel, ct0, ct1, d)
        mn = max((m for u, m, _p in perfil if cu0 - 1e-6 <= u <= cu1 + 1e-6), default=0.0)
        rp = dimensionar_direcao_macico(d, 0.0, mn, 0.0, painel.h, dd_, 0.0, b - a, par, False, m_neg_lim, comb,
                                        nome)
        negativo_sobre_pilar(rp, perfil, cu0, cu1, sec, painel.h, par,
                             faces=(abs(cu0 - ru0) <= 1e-6, abs(cu1 - ru1) <= 1e-6))
        if par.capitel_em_faixas:
            _trocar_pelas_faixas(rp, painel, c, c, nervuras, tiras, par, proc, nome, m_neg_lim)
        if rp.negativos_pilar:
            r.negativos_pilar += rp.negativos_pilar
            r.avisos += [f"sobre o {nome}: {x}" for x in rp.avisos]
            r.m_neg = max(r.m_neg, rp.m_neg)
            continue
        if rp.negativo is None:
            continue
        r.negativos_pilar.append(NegativoPilar(nome, c, mn, rp.negativo, _ate_as_vigas(painel, d, rp.negativo_de), (ct0, ct1), rp.md_nervura_face,
                                               rp.as_nervura_face, list(rp.avisos)))
        r.avisos += [f"sobre o {nome}: {x}" for x in rp.avisos]
        r.m_neg = max(r.m_neg, mn)
    return r


def dimensionar_regioes(painel, nervura, nervuras: dict, secoes: dict, par: dm.ParametrosLaje, proc,
                        m_neg_lim: float = MACICO_M_NEG_LIM, pilares=(), tiras_m: dict | None = None, tiras=()) -> list:
    """As regiões maciças (capitéis) da nervurada: apoiada em vigas (D-502) ou sobre pilar sem viga (L.10n4, D-503:
    o momento da faixa médio na largura da região, o negativo além dela e a punção no lugar do VRd1). L.10n6 (D-505):
    o capitel não retangular vira uma região por faixa (`retangulos_do_capitel`) em cada direção. `tiras_m`: direção → [(caixa, m+)] das
    tiras do pilar (D-2644): entre a face do capitel e a cubeta, o positivo é o delas. `tiras`: as `TiraMacica` da laje (D-4330)."""
    saida = []

    def m_das_tiras(caixa_macica, d):
        return max((m for q, m in (tiras_m or {}).get(d, ()) if _caixa_dentro(q, caixa_macica)), default=0.0)
    for k, contorno in enumerate(c for c in (getattr(nervura, "capiteis", None) or ()) if len(c) >= 3):
        if not capitel_retangular(contorno):
            saida += _regioes_do_capitel_poligonal(k, contorno, painel, nervura, nervuras, secoes, par, proc,
                                                   m_neg_lim, pilares, m_das_tiras, tiras)
            continue
        caixa = caixa_do_capitel(contorno)
        reg = RegiaoMacica(k, caixa, painel.h, pilares=pilares_na_caixa(pilares, caixa),
                           caixa_macica=caixa_ate_as_cubetas(nervura, caixa, painel))
        reg.m_tiras = {d: m_das_tiras(reg.caixa_macica, d) for d in ("x", "y")}
        # L.10n5 (D-504): faixa maciça (vários pilares, ou um pilar numa região maior que o capitel equivalente dele):
        # um negativo por pilar; o capitel de um pilar só segue a D-503
        faixa_macica = proc is not None and bool(reg.pilares) and (len(reg.pilares) > 1 or any(
            max(abs(p - q) for p, q in zip(c, caixa)) > 1e-6
            for c in capiteis_equivalentes(caixa, [p for p in pilares if p[0] in reg.pilares]).values()))
        for d in ("x", "y"):
            if faixa_macica:
                reg.direcoes[d] = _regiao_com_varios_pilares(painel, reg, d, pilares, nervuras, secoes, par, proc,
                                                             m_neg_lim, tiras)
                continue
            reg.direcoes[d] = _direcao_da_regiao(painel, reg, caixa, d, nervuras, secoes, par, proc, m_neg_lim,
                                                 bool(reg.pilares), tiras=tiras)
        saida.append(reg)
    return saida


FOLGA_DA_REGIAO = 0.01                    # m: a tira que passa menos que isto da região maciça ainda é coberta pelas barras dela


def _caixa_dentro(q: tuple, r: tuple) -> bool:
    f = FOLGA_DA_REGIAO
    return q[0] >= r[0] - f and q[1] >= r[1] - f and q[2] <= r[2] + f and q[3] <= r[3] + f


def caixas_das_regioes(nervura, painel, direcao: str) -> list[tuple]:
    """(x0, y0, x1, y1) em que as barras das regiões maciças (`dimensionar_regioes`) se distribuem na `direcao`."""
    saida = []
    for c in (q for q in (getattr(nervura, "capiteis", None) or ()) if len(q) >= 3):
        if capitel_retangular(c):
            saida.append(caixa_ate_as_cubetas(nervura, caixa_do_capitel(c), painel))
        else:
            faixas = retangulos_do_capitel(c, direcao)
            saida += [caixa_macica_da_faixa(nervura, f, faixas, direcao, painel) for f in faixas]
    return saida


def _direcao_da_regiao(painel, reg, caixa, d, nervuras, secoes, par, proc, m_neg_lim, com_pilar: bool,
                       fora_v=(), tiras=()) -> DirecaoMacico:
    """Uma direção de uma região retangular: D-502 (positiva por metro, negativo dentro da região) ou, com pilar sem
    viga no capitel (`com_pilar`), o negativo pela faixa da D-503 (momento nulo + al + ℓb, nervura nas faces)."""
    x0, y0, x1, y1 = caixa
    t0, t1 = (y0, y1) if d == "x" else (x0, x1)
    u0, u1 = (x0, x1) if d == "x" else (y0, y1)
    cruzam = [n for n in nervuras.get(d, []) if t0 - 1e-6 <= n.coord <= t1 + 1e-6]
    sec = secoes[d]
    as_nerv = as_das_nervuras_por_metro(cruzam, sec.intereixo)
    dd_ = min((n.d for n in cruzam), default=painel.h - par.cobrimento - 0.005)
    a, b, encosta = extensao_na_regiao(painel, reg.caixa_macica, d, par.cobrimento)
    mp, comb, mn, v = esforcos_na_regiao(proc, painel, caixa, d, fora_v)
    mp = max(mp, reg.m_tiras.get(d, 0.0))
    perfil = []
    if com_pilar:
        perfil = perfil_momento_faixa(proc, painel, t0, t1, d)
        mn = max((m for u, m, _p in perfil if u0 - 1e-6 <= u <= u1 + 1e-6), default=mn)
    r = dimensionar_direcao_macico(d, mp, mn, v, painel.h, dd_, as_nerv, b - a, par, encosta, m_neg_lim, comb,
                                   ", ".join(reg.pilares))
    if com_pilar:
        negativo_sobre_pilar(r, perfil, u0, u1, sec, painel.h, par)
        if r.negativo_de is not None:
            r.negativo_de = _ate_as_vigas(painel, d, r.negativo_de)
        if par.capitel_em_faixas:
            _trocar_pelas_faixas(r, painel, caixa, reg.caixa_macica, nervuras, tiras, par, proc, ", ".join(reg.pilares), m_neg_lim)
    return r


def caixa_macica_da_faixa(nervura, faixa, faixas, direcao: str, painel=None) -> tuple:
    """L.10n6 (D-505): a faixa do capitel não retangular até a face das cubetas (`caixa_ate_as_cubetas`), sem passar
    para a faixa vizinha do mesmo capitel: o lado transversal que encosta em outra faixa fica no lugar (as barras
    da vizinha cobrem o resto)."""
    x0, y0, x1, y1 = caixa_ate_as_cubetas(nervura, faixa, painel)
    fx0, fy0, fx1, fy1 = faixa
    tol = 1e-6
    for o in faixas:
        if o == faixa:
            continue
        ox0, oy0, ox1, oy1 = o
        if direcao == "x" and ox0 < fx1 - tol and ox1 > fx0 + tol:
            if abs(oy1 - fy0) <= tol:
                y0 = fy0
            if abs(oy0 - fy1) <= tol:
                y1 = fy1
        elif direcao == "y" and oy0 < fy1 - tol and oy1 > fy0 + tol:
            if abs(ox1 - fx0) <= tol:
                x0 = fx0
            if abs(ox0 - fx1) <= tol:
                x1 = fx1
    return x0, y0, x1, y1


def _regioes_do_capitel_poligonal(k, contorno, painel, nervura, nervuras, secoes, par, proc, m_neg_lim,
                                  pilares, m_das_tiras=lambda _caixa, _d: 0.0, tiras=()) -> list:
    """L.10n6 (D-505, hipóteses conservadoras): capitel de lados paralelos às nervuras (L, T, U, cruz). Em cada
    direção das barras, o capitel se corta em faixas retangulares (`retangulos_do_capitel`); cada faixa é uma região
    da D-502 só naquela direção (positiva por metro, complementar até a face das cubetas). Com pilar sem viga no
    capitel, toda faixa com m− acima do limite leva o negativo da D-503 (momento da faixa na largura dela, momento
    nulo + al + ℓb, nervura nas faces), não só a do pilar; o cortante da faixa do pilar é a punção, o das outras é o
    VRd1 por metro fora do contorno C′ (2d das faces do pilar). Faixa com vários pilares: um negativo por pilar
    (D-504)."""
    from estructo.geometria import poligonos as pg
    no_capitel = [p for p in pilares or () if pg.ponto_no_poligono(_centroide(p[1]), contorno) != pg.FORA]
    saida = []
    for d in ("x", "y"):
        faixas = retangulos_do_capitel(contorno, d)
        dd_ = painel.h - par.cobrimento - 0.005
        cruzam = [n.d for n in nervuras.get(d, [])]
        dd_ = min(cruzam) if cruzam else dd_
        fora_v = []
        for _nome, poli in no_capitel:
            xs, ys = [q[0] for q in poli], [q[1] for q in poli]
            fora_v.append((min(xs) - 2 * dd_, min(ys) - 2 * dd_, max(xs) + 2 * dd_, max(ys) + 2 * dd_))
        for i, f in enumerate(faixas):
            reg = RegiaoMacica(k, f, painel.h, pilares=pilares_na_caixa(no_capitel, f),
                               caixa_macica=caixa_macica_da_faixa(nervura, f, faixas, d, painel),
                               poligono=tuple(tuple(map(float, q)) for q in contorno), faixa=f"{d}{i + 1}")
            reg.m_tiras = {d: m_das_tiras(reg.caixa_macica, d)}
            if proc is not None and len(reg.pilares) > 1:
                reg.direcoes[d] = _regiao_com_varios_pilares(painel, reg, d, pilares, nervuras, secoes, par, proc,
                                                             m_neg_lim, tiras)
            else:
                reg.direcoes[d] = _direcao_da_regiao(painel, reg, f, d, nervuras, secoes, par, proc, m_neg_lim,
                                                     bool(no_capitel), () if reg.pilares else tuple(fora_v), tiras)
            saida.append(reg)
    return saida


def _na_borda_livre(painel, d: str, a: float, b: float, cobrimento: float) -> tuple[bool, bool]:
    """As pontas (a, b) da barra na `direcao` que chegam a uma borda livre (até um cobrimento dela)?"""
    g0, g1 = painel.faces(d)
    la, lb = painel.lados_da_direcao(d)
    return (painel.apoios[la].livre and a <= g0 + cobrimento + 1e-3,
            painel.apoios[lb].livre and b >= g1 - cobrimento - 1e-3)


def armar_regioes(dim: "DimensionamentoNervurada", cobrimento: float, retorno_h: float = 2.0,
                  fck: float | None = None) -> list:
    """`armacao.PosicaoLaje` das complementares (embaixo) e dos negativos (em cima) das regiões maciças, retas,
    distribuídas na largura da região (D-502), que vai até a face das cubetas em volta (pedido de 28/11/2026). L.10n5
    (pedido do Eng. Rodrigo, 28/11/2026): o negativo que chega na borda livre dobra para baixo até o cobrimento de
    baixo (h − 2c) e volta para dentro junto da face de baixo. Retorno pela NBR 6118, 20.2 e figura 20.1 (bordas livres):
    ≥ 2h e ≥ ℓb (9.4.2.4, boa aderência, embaixo); `retorno_h`·h é o critério `lajes_borda_livre_retorno` (mínimo 2,
    D-504 item 9)."""
    from estructo.concreto import ancoragem as anc
    h = dim.painel.h
    perna = am._cm(h - 2 * cobrimento)

    def volta_de(bitola):
        lb = anc.lb(fck, bitola) / 1000.0 if fck else 0.0
        return am._cm(max(max(retorno_h, 2.0) * h, lb))

    def com_dobras(cam, d, a, b):
        if cam.face != dm.SUPERIOR:
            return [0, am._cm(b - a), 0], (0, 0)
        pa, pb = _na_borda_livre(dim.painel, d, a, b, cobrimento)
        volta = volta_de(cam.bitola)
        return [perna if pa else 0, am._cm(b - a), perna if pb else 0], (volta if pa else 0, volta if pb else 0)
    saida = []

    def nas_bordas(cam, d, a, b, retornos, nt0, nt1, f0, f1):
        """As 2 barras retas ao longo da borda livre (uma em cada canto do U, figura 20.1), mesma bitola do U, de um
        cobrimento da face da laje (ou do fim da faixa do U) ao outro, na direção da borda."""
        outra = "y" if d == "x" else "x"
        e0, e1 = max(nt0, f0 + cobrimento), min(nt1, f1 - cobrimento)
        if e1 - e0 <= 1e-6:
            return
        for u, tem in ((a, retornos[0]), (b, retornos[1])):
            if not tem:
                continue
            def pt(v):
                return (u, v) if d == "x" else (v, u)
            meio = pt(0.5 * (e0 + e1))
            fx = am.Faixa([pt(e0), pt(e1)], meio, meio, 2, "", outra, outra)
            saida.append(am.PosicaoLaje(0, PAPEL_BORDA_LIVRE, dm.SUPERIOR, outra, cam.bitola, 0.0,
                                        [0, am._cm(e1 - e0), 0], [fx]))

    def guardar(pos):
        """A faixa entra na posição igual que já existe (mesma marca); senão, a posição nova."""
        def chave(q):
            return q.papel, q.direcao, q.bitola, q.espacamento, q.trechos, q.retornos
        igual = next((q for q in saida if chave(q) == chave(pos)), None)
        if igual is not None:
            igual.faixas += pos.faixas
        else:
            saida.append(pos)
    for reg in dim.regioes:
        for d, r in reg.direcoes.items():
            x0, y0, x1, y1 = reg.caixas_direcao.get(d) or reg.caixa_macica or reg.caixa
            t0, t1 = (y0, y1) if d == "x" else (x0, x1)
            f0, f1 = dim.painel.faces("y" if d == "x" else "x")
            t0, t1 = max(t0, f0), min(t1, f1)
            a, b, _enc = extensao_na_regiao(dim.painel, (x0, y0, x1, y1), d, cobrimento)
            coords = [n.coord for n in dim.nervuras.get(d, []) if not n.tira_do_pilar]
            for cam in (r.complementar, r.negativo):
                if cam is None:
                    continue
                if cam is r.negativo and r.negativo_de is not None:
                    a, b = r.negativo_de                       # L.10n4 (D-503): além do capitel
                elif cam is r.negativo:
                    u0, u1 = (x0, x1) if d == "x" else (y0, y1)
                    a, b = u0 + cobrimento, u1 - cobrimento
                rep = _alinhamento_entre_nervuras(coords, t0, t1)
                trechos, retornos = com_dobras(cam, d, a, b)
                # a linha da distribuição longe da borda livre (lá ficam o U e as barras da borda, L.10n5)
                faixa = _faixa_da_regiao(d, a, b, t0, t1, cam.espacamento, rep,
                                         0.88 if retornos[0] and not retornos[1] else 0.12)
                guardar(am.PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, trechos, [faixa], retornos=retornos))
                if any(retornos):
                    nas_bordas(cam, d, a, b, retornos, t0, t1, f0, f1)
            for np_ in r.negativos_pilar:             # L.10n5 (D-504): um negativo por pilar da faixa maciça
                cam = np_.negativo
                a, b = np_.de
                nt0, nt1 = max(np_.faixa[0], t0), min(np_.faixa[1], t1)
                # D-4330: na faixa estreita, a 0,7 da largura, como a do pilar da maciça lisa (a chamada se acerta em conjunto no desenho)
                rep = nt0 + 0.7 * (nt1 - nt0) if np_.linhas else _alinhamento_entre_nervuras(coords, nt0, nt1)
                trechos, retornos = com_dobras(cam, d, a, b)
                faixa = _faixa_da_regiao(d, a, b, nt0, nt1, cam.espacamento, rep,
                                         0.88 if retornos[0] and not retornos[1] else 0.12)
                faixa.estreita = bool(np_.linhas) and not any(retornos) and len(reg.pilares) < 2     # na borda livre, a chamada comum
                pos = am.PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, trechos, [faixa], retornos=retornos)
                if np_.linhas:
                    guardar(pos)
                else:
                    saida.append(pos)
                if any(retornos) and not np_.linhas:
                    nas_bordas(cam, d, a, b, retornos, nt0, nt1, f0, f1)
            em_faixas: dict = {}
            for np_ in (n for n in r.negativos_pilar if n.linhas):
                em_faixas.setdefault(np_.pilar, []).append(np_)
            for ns in em_faixas.values():             # D-4330: as 2 barras da borda livre correm todas as faixas do pilar
                cam = max((n.negativo for n in ns), key=lambda c: c.bitola)
                retornos = com_dobras(cam, d, *ns[0].de)[1]
                if any(retornos):
                    nas_bordas(cam, d, *ns[0].de, retornos, max(ns[0].faixa[0], t0), min(ns[-1].faixa[1], t1), f0, f1)
    return saida


def _faixas_de_estribos(dim: "DimensionamentoNervurada") -> list:
    """Nervuras vizinhas com estribo no mesmo apoio, com a mesma bitola e o mesmo número de ramos, formam uma faixa: a
    envoltória delas (a maior região, o menor espaçamento), como o TQS copia a faixa de cisalhamento para as nervuras
    paralelas (TQS docs id 3896; D-501)."""
    from dataclasses import replace
    saida = []
    for d in dim.ordem:
        # a tira maciça entre duas nervuras (D-2618) não separa a faixa delas
        ns = sorted(dim.nervuras[d], key=lambda n: (n.tira_do_pilar, n.coord))
        for lado in ("a", "b"):
            grupos: list = []        # [[(nervura, estribo)]] abertos: um por trecho da nervura (D-2611)

            def fecha(grupo):
                es_ = [e for _n, e in grupo]
                base = max(es_, key=lambda e: (e.asw_adotada, e.phi, -e.s))
                perto, longe = (min, max) if lado == "a" else (max, min)
                inicio, fim = perto(e.inicio for e in es_), longe(e.fim for e in es_)
                env = replace(base, inicio=inicio, fim=fim, pecas=0, vsd=max(e.vsd for e in es_), vrd1=min(e.vrd1 for e in es_),
                              asw_calc=max(e.asw_calc for e in es_), asw_min=max(e.asw_min for e in es_),
                              avisos=sorted({a for e in es_ for a in e.avisos}))
                n0 = grupo[0][0]
                if n0.faixa:
                    env.pecas = base.pecas
                elif n0.pontas[0 if lado == "b" else 1] is not None:
                    caber_na_faixa(env, n0.pontas[0 if lado == "b" else 1])
                saida.append(FaixaEstribos(d, lado, [n.coord for n, _e in grupo], env, n0.faixa))

            def cabe(n, e, grupo):
                """D-2611: o trecho `e` da nervura `n` entra na faixa do `grupo`: começa a até um espaçamento do vizinho e os dois
                se cobrem. D-2558: a nervura que para no furo não divide a faixa com a inteira (a região dela acaba antes)."""
                m, q = grupo[-1]
                todos = grupo + [(n, e)]
                u0 = min(min(x.inicio, x.fim) for _m, x in todos)
                u1 = max(max(x.inicio, x.fim) for _m, x in todos)
                # a envoltória não pode passar por cima de outro trecho de uma nervura do grupo: seriam dois jogos no mesmo lugar
                if any(x is not proprio and min(x.inicio, x.fim) < u1 - 1e-9 and max(x.inicio, x.fim) > u0 + 1e-9
                       for m_, proprio in todos for x in m_.estribos):
                    return False
                return (not n.faixa and not m.faixa and n.pontas == m.pontas and (q.phi, q.ramos) == (e.phi, e.ramos)
                        and abs(q.inicio - e.inicio) <= max(q.s, e.s) + 1e-9
                        and min(max(q.inicio, q.fim), max(e.inicio, e.fim)) > max(min(q.inicio, q.fim), min(e.inicio, e.fim)))
            # nervuras vizinhas com estribo no mesmo apoio, a mesma bitola e o mesmo número de ramos (sem igualar
            # «pelo maior»: a nervura da borda com outra bitola fica com faixa própria; lição 37 do HANDOFF)
            for n in ns:
                seguem = []
                for e in (e for e in n.estribos if e.lado == lado):
                    g = next((g for g in grupos if cabe(n, e, g)), None)
                    if g is None:
                        g = []
                    else:
                        grupos.remove(g)
                    g.append((n, e))
                    seguem.append(g)
                for g in grupos:
                    fecha(g)
                grupos = seguem
            for g in grupos:
                fecha(g)
    return saida


def alinhamento_em_cubeta(nervura, direcao: str, coord: float) -> bool:
    """O alinhamento da grelha na `direcao` (coordenada transversal `coord`) passa por dentro de alguma cubeta: não é
    eixo de nervura (L.10n4, D-503; a linha do pilar sem viga que a grelha cria). A meia largura é a de cima do vazio
    (a menor), na direção da fôrma transversal; vazio cortado, a medida dele."""
    outra = "y" if direcao == "x" else "x"
    fa = direcao_da_forma(nervura, outra)
    k = 1 if direcao == "x" else 0
    base = nervura.forma.vazio_superior_x if fa == "x" else nervura.forma.vazio_superior_y
    for v in getattr(nervura, "vazios", None) or ():
        med = (v.medida_x if fa == "x" else v.medida_y) or base
        if abs(coord - v.centro[k]) < med / 2.0 - 1e-3:
            return True
    return False


def _limites_da_borda(nervura, painel, direcao: str, coord: float, vigas=(), aberturas=()) -> tuple[float, float, bool] | None:
    """(de, até, cubeta acima?) em m do concreto maciço em volta da nervura de borda em `coord`, da face da viga à face de baixo da primeira
    fileira de cubetas; None: não é borda, ou não é bidirecional. Argumentos de `largura_macica_na_borda`."""
    from estructo.modelo.enchimentos import contorno_da_cubeta
    if nervura.forma.tipo != "bidirecional" or not nervura.vazios:
        return None
    if abs(nervura.angulo / 90.0 - round(nervura.angulo / 90.0)) > 1e-6:
        return None
    outra, k = ("y", 1) if direcao == "x" else ("x", 0)
    faces = painel.faces(outra)
    g0, g1 = painel.faces(direcao)
    arestas = []                                              # paralelas à nervura e ao lado dela: a face da viga nesse trecho
    for c in vigas:
        for p, q in zip(c, [*c[1:], c[0]]):
            trecho = min(max(p[1 - k], q[1 - k]), g1) - max(min(p[1 - k], q[1 - k]), g0)
            if abs(p[k] - q[k]) <= 1e-6 and trecho > 1e-3:
                arestas.append((p[k], trecho))
    limites = []
    for face, antes in zip(faces, (True, False)):
        lado = [(u, t) for u, t in arestas if (u <= coord) is antes]
        # D-2640: a do painel supõe a viga centrada no eixo; só vale sem a aresta da viga ao longo da nervura
        perto = [u for u, _t in lado] + ([] if any(t > (g1 - g0) / 2 for _u, t in lado) else [face])
        limites.append(max(perto) if antes else min(perto))
    f0, f1 = limites
    lados = [(min(q[k] for q in c), max(q[k] for q in c)) for c in
             [*(contorno_da_cubeta(nervura.forma, nervura.angulo, v, "inferior") for v in nervura.vazios), *aberturas]]
    if any(a - 1e-6 < coord < b + 1e-6 for a, b in lados):
        return None
    abaixo = [b for _a, b in lados if b <= coord]
    acima = [a for a, _b in lados if a >= coord]
    if bool(abaixo) == bool(acima):
        return None
    return max([f0, *abaixo]), min([f1, *acima]), bool(acima)


def largura_macica_na_borda(nervura, painel, direcao: str, coord: float, vigas=(), aberturas=(), largura: float | None = None,
                            intereixo: float = 0.0) -> float:
    """D-2612: m, a menor largura maciça em volta da nervura de borda em `coord` (as que correm na `direcao`), da face da viga à face
    de baixo da primeira fileira de cubetas (a do vazio mais largo). `vigas`: contornos delas na planta (a face real, com a
    excentricidade); `aberturas`: contornos de furos e shafts, que contam como cubeta. 0: não é borda, ou não é bidirecional.
    `largura` (m, a tributária da linha): o limite; com fileiras de cubetas retiradas, menos o que dela entra na cubeta, até meio
    `intereixo` da linha (D-2613)."""
    limites = _limites_da_borda(nervura, painel, direcao, coord, vigas, aberturas)
    if limites is None:
        return 0.0
    de, ate, acima = limites
    if largura is None:
        return ate - de
    livre, solta = (ate - coord, coord - de) if acima else (coord - de, ate - coord)
    # a viga a mais de um intereixo (fileiras retiradas): a faixa maciça tem outras linhas, e a desta entra na cubeta do outro lado
    return min(ate - de, largura - (max(0.0, intereixo / 2.0 - livre) if solta > intereixo else 0.0))


@dataclass(frozen=True)
class FaixaDaBorda:
    """D-2640: a faixa maciça entre a viga e a primeira fileira de cubetas: `coord` (m), o meio da largura de baixo; `b`, a largura média
    (a da grelha e da mínima); `b_barras`, a de baixo, onde as barras cabem; `eixo`, o da nervura da fôrma dentro dela."""
    coord: float
    b: float
    b_barras: float
    eixo: float


def faixa_da_borda(nervura, painel, direcao: str, coord: float, vigas=(), aberturas=()) -> FaixaDaBorda | None:
    """D-2640: a faixa maciça da nervura de borda em `coord`. None quando não é borda, quando a viga está a mais de um intereixo (fileiras
    de cubetas retiradas: a faixa tem outras linhas) ou quando sobra menos que a nervura."""
    from estructo.modelo.formas_nervura import secao_da_nervura
    limites = _limites_da_borda(nervura, painel, direcao, coord, vigas, aberturas)
    s = secao_da_nervura(nervura.forma, direcao_da_forma(nervura, direcao), nervura.capa)
    if limites is None or s is None:
        return None
    de, ate, acima = limites
    if (coord - de if acima else ate - coord) > s.largura_mesa or ate - de < s.bw_inferior - 1e-6:
        return None
    # só o lado da cubeta é inclinado: metade da diferença entre a largura média e a de baixo da nervura
    return FaixaDaBorda((de + ate) / 2.0, ate - de + (s.bw_medio - s.bw_inferior) / 2.0, ate - de, coord)


def eixos_das_nervuras(nervura, direcao: str, intereixo: float) -> list[float]:
    """K.3d5m (D-1079): as coordenadas transversais dos eixos das nervuras que correm na `direcao`, tiradas da fôrma
    (o centro de cada vazio ± meio intereixo), e não das linhas da grelha."""
    k = 1 if direcao == "x" else 0
    eixos: list[float] = []
    for v in getattr(nervura, "vazios", None) or ():
        for c in (v.centro[k] - intereixo / 2.0, v.centro[k] + intereixo / 2.0):
            if all(abs(c - e) > 1e-3 for e in eixos):
                eixos.append(c)
    return sorted(eixos)


def direcao_da_forma(nervura, direcao: str) -> str:
    """A direção da fôrma das nervuras que correm na `direcao` da planta (fôrma girada 90°: trocam)."""
    girada = round(nervura.angulo / 90.0) % 2 == 1
    return ("y" if direcao == "x" else "x") if girada else direcao


def secao(nervura, painel, direcao: str, continuas: int = 0, minima_media: bool = False) -> SecaoNervura:
    """Seção T das nervuras que correm na `direcao` da planta. A fôrma chama de «x» as nervuras que correm em x (o
    intereixo delas é medido em y). `minima_media`: a armadura mínima do positivo com a largura média da alma (D-2617)."""
    from estructo.modelo.formas_nervura import secao_da_nervura
    s = secao_da_nervura(nervura.forma, direcao_da_forma(nervura, direcao), nervura.capa)
    if s is None:
        raise ErroNervurada(f"a fôrma {nervura.forma.nome} não tem nervura em {direcao}")
    l = painel.vao_x if direcao == "x" else painel.vao_y
    bw = min(s.bw_inferior, s.bw_superior)
    bf = tl.largura_colaborante(bw, s.largura_mesa, tl.distancia_a(l, continuas))
    return SecaoNervura(direcao, bw, s.bw_inferior, s.altura_total, nervura.capa, bf, s.largura_mesa,
                        s.area_por_metro, bw_minima=s.bw_medio if minima_media else 0.0)


def _as_para(md: float, sec: SecaoNervura, d_linha: float, fck: float, fyk: float) -> tuple[float, float]:
    r = fx.dimensionar_md(sec.bw, sec.h, d_linha, fck, max(md, 0.0), fyk, sec.bf, sec.hf)
    if r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ErroNervurada(f"Md = {md:.2f} kN·m por nervura não cabe na seção T de h = {sec.h * 100:g} cm")
    as_min = float(r.as_min)
    if sec.bw_minima > sec.bw:                                # D-2617: o W0 da mínima com a largura média da alma
        as_min = float(fx.dimensionar_md(sec.bw_minima, sec.h, d_linha, fck, 0.0, fyk, sec.bf, sec.hf).as_min)
    return (float(r.as_calc) if md > 1e-9 else 0.0), as_min


def md_minimo(sec: SecaoNervura, fck: float, fyk: float = 500.0, negativo: bool = False) -> float:
    """kN·m na nervura: Md,mín = 0,8·W0·fctk,sup da seção T (NBR 6118:2023, 17.3.5.2.1), com a largura da mínima (D-2617). `negativo`: W0 da
    fibra de cima, a mesa tracionada (D-2642)."""
    md = -1e-3 if negativo else 0.0
    return float(fx.dimensionar_md(max(sec.bw_minima, sec.bw), sec.h, 0.1 * sec.h, fck, md, fyk, sec.bf, sec.hf).md_min) / 100.0


def agrupar_nervuras(linhas: list, direcao: str, intereixo: float, pm1: float, pm2: float, regra_demais: str,
                     piso: float) -> list[tuple[list, fxs.Agrupamento]]:
    """D-2641: as faixas de nervuras iguais, como as FAP do TQS. `linhas`: (id, coordenada, Md da nervura, chave), a chave com o trecho e
    a passagem pelo capitel. As nervuras vizinhas (até 1,5 intereixo) de mesma chave formam uma faixa, todas com o mesmo peso e cada
    uma com pelo menos `piso` (Md,mín) na média. Devolve [(ids, agrupamento)]."""
    abertas: dict = {}
    grupos: list = []
    for q in sorted(linhas, key=lambda q: q[1]):
        g = abertas.get(q[3])
        if g is None or q[1] - g[-1][1] > 1.5 * intereixo:
            g = abertas[q[3]] = []
            grupos.append(g)
        g.append(q)
    saida = []
    for g in grupos:                       # a faixa única leva M̄, como no TQS, com qualquer `regra_demais`
        a = fxs.agrupar([fxs.Faixa(direcao, c, 1.0, md) for _i, c, md, _k in g], pm1, pm2, regra_demais, piso)
        a.media_na_zona_unica = True
        saida.append(([q[0] for q in g], a))
    return saida


LARGURA_NO_CAPITEL_JUNTAS = 0.60         # da distância entre nervuras: a maior linha maciça lida no TQS sem separar (36,57 de 60,95 cm; D-4411)
M_NO_CAPITEL = 0.01                       # kN·m: abaixo disso não há momento positivo dentro do capitel


def capitel_separa_nervuras(proc, painel, direcao: str, coords: list, caixas: list, intereixo: float) -> bool:
    """D-4411: as nervuras em `coords`, que cruzam um capitel (`caixas`), ficam em faixa própria? No TQS só se separaram com momento positivo
    dentro do capitel e barra maciça larga. Sem os dois sinais, todas as da direção são uma faixa só; com um deles, ou com alguma
    passagem sem barra maciça na grelha, ficam à parte, a favor da segurança. O momento conta em todas as linhas da malha dentro do
    capitel; a largura, só nas das nervuras (as outras têm a da célula sem fôrma)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    if proc is None or not coords:
        return True
    snap = proc.snapshot
    secoes = {s.id: dict(s.dimensoes) for s in snap.secoes}
    k = 0 if direcao == "x" else 1
    passagens = {(c, q) for c in coords for q in trechos_macicos(caixas, direcao, c)}
    pedidos, medidas = [], set()
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != painel.laje_id or es._direcao(b) != direcao:
            continue
        t = es._alinhamento(snap, b, direcao, painel)
        dentro = trechos_macicos(caixas, direcao, t)
        if not dentro:
            continue
        ests = cm.estacoes(snap, b.id)
        us = [p[k] for p in cm.pontos_da_barra(snap, b.id, ests)]
        meio = 0.5 * (min(us) + max(us))
        dentro = [q for q in dentro if q[0] <= meio <= q[1]]
        if not dentro:
            continue
        largura = secoes[b.secao_id].get("b")
        if largura is None:                                   # nervura em T dentro do capitel: fora dos casos lidos
            return True
        minhas = {(c, q) for c in coords for q in dentro if abs(t - c) <= 1e-3}
        if minhas and largura > LARGURA_NO_CAPITEL_JUNTAS * intereixo + 1e-3:
            return True
        medidas |= minhas
        pedidos.append((b.id, ests))
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    if medidas != passagens or not elu:
        return True
    mys = cm.esforco_nas_combinacoes(snap, proc.resultados, elu, pedidos, 4)
    return max(-float(m) for por_combinacao in mys for m in por_combinacao) > M_NO_CAPITEL


def md_da_nervura(g: fxs.Agrupamento, coord: float) -> float:
    """kN·m: o Md da nervura em `coord` na faixa dela: M̄, ou Mmáx na zona do máximo."""
    return g.md_zona_max if g.unica or any(abs(f.coord - coord) < 1e-9 for f in g.zona_max) else g.md_demais


def minima_do_retangulo(h: float, direcao: str, par: dm.ParametrosLaje, phi_abaixo: float = 0.0) -> float:
    """cm²/m da faixa maciça junto da viga: como o TQS (D-4410), ou ρmín·h da Tabela 17.3 com o critério desligado."""
    if not par.minima_md_min_tqs:
        return dm.rho_min_tabela(par.fck) * h * 1e4
    return dm.minima_da_faixa_tqs(h, direcao, par, h - par.cobrimento - (phi_abaixo + max(par.bitolas)) / 1000)


def escolher_arranjo(md: float, sec: SecaoNervura, fck: float, cobrimento: float, phi_abaixo: float = 0.0,
                     bitolas=BITOLAS_PADRAO, maximo: int = 2, fyk: float = 500.0,
                     minima: float = 0.0) -> tuple[Arranjo, float, float, float]:
    """(arranjo, As calc, As mín, d) da nervura: o de menor área que atende As (calculada com o d do próprio arranjo);
    entre áreas iguais, menos barras. `minima` (cm²): piso da As mín (a da faixa maciça da borda, D-2640)."""
    candidatos = []
    for n in range(1, maximo + 1):
        for phi in sorted(bitolas):
            arr = Arranjo(n, phi, not cabem_lado_a_lado(n, phi, sec.bw_inferior, cobrimento))
            dl = arr.d_linha(cobrimento, phi_abaixo)
            if dl >= sec.h - sec.hf / 2:
                continue
            as_c, as_m = _as_para(md, sec, dl, fck, fyk)
            as_m = max(as_m, minima)
            if arr.area >= max(as_c, as_m) - 1e-9:
                candidatos.append((arr.area, n, arr, as_c, as_m, sec.h - dl))
    if not candidatos:
        raise ErroNervurada(f"Md = {md:.2f} kN·m por nervura pede mais que {maximo} barras de até "
                            f"φ{max(bitolas):g}: aumente a altura da laje")
    _a, _n, arr, as_c, as_m, d = min(candidatos, key=lambda c: (round(c[0], 6), c[1]))
    return arr, as_c, as_m, d


def dimensionar(painel, mom, nervura, par: dm.ParametrosLaje, proc=None, continuas: dict | None = None,
                bitolas=BITOLAS_PADRAO, maximo: int = 2, estribo_ramos: str = RAMOS_AUTOMATICO,
                estribo_bitolas=ESTRIBO_BITOLAS, estribo_s_min: float = ESTRIBO_S_MIN,
                macico_m_neg_lim: float = MACICO_M_NEG_LIM, pilares=(),
                larguras_faixas: dict | None = None, trechos: list | None = None,
                estribo_trecho: str = TRECHO_V, largura_borda=None, aberturas=(),
                furos=None, borda_macica=None) -> DimensionamentoNervurada:
    """Nervuras das duas direções e negativos de borda. `mom`: `esforcos.momentos` da laje; `proc`: a grelha resolvida
    (cortante; None: sem verificação, com aviso). `continuas`: direção → pontas contínuas (largura colaborante).
    `larguras_faixas` (unidirecional, D-2552): coordenada da linha da grelha → largura da faixa maciça das pontas.
    `trechos` (unidirecional com furo ou capitel, D-2558): os `trechos_uni.Trecho` da malha, cada um com o esforço dele.
    `largura_borda(direção, coordenada, largura tributária, intereixo)` (D-2612): a largura maciça em volta da nervura junto da
    viga, m. `aberturas`: contornos dos furos, que limitam a região maciça do cortante (D-2613).
    `furos` (bidirecional, D-2616): `macicos_bi.FurosDaLaje`; a nervura cortada e as tiras maciças em volta do furo têm cada uma o
    esforço delas, e as outras nervuras também, sem a redistribuição do agrupamento.
    `borda_macica(direção, coordenada, interrompida por furo?)` (bidirecional, D-2640): a `FaixaDaBorda` da nervura junto da viga, que passa
    a ser dimensionada como retângulo; None: a seção T da nervura."""
    if nervura is None:
        raise ErroNervurada("laje nervurada sem a fôrma")
    uni = nervura.forma.tipo != "bidirecional"
    continuas = continuas or {}
    if uni:
        if getattr(nervura, "justapostas", None):
            raise ErroNervurada("nervurada unidirecional com nervuras justapostas fica para a L.10 (D-2552)")
        if trechos is None and getattr(nervura, "capiteis", None):
            raise ErroNervurada("nervurada unidirecional com capitel fora dos casos lidos no TQS (retangular, no canto de "
                                "duas vigas; D-2557)")
        baixo = "x" if direcao_da_forma(nervura, "x") == "x" else "y"
        s = secao(nervura, painel, baixo)
        secoes = {baixo: replace(s, bf=s.bw, minima_alma=par.uni_minima_alma)}               # como o TQS: retângulo bw × h, sem a mesa
    else:
        secoes = {d: secao(nervura, painel, d, continuas.get(d, 0), par.nervura_minima_media) for d in ("x", "y")}
        if par.nervura_md_min_negativo:
            secoes = {d: replace(s, md_min_negativo=md_minimo(s, par.fck, par.fyk, negativo=True)) for d, s in secoes.items()}
        # D-2645: com as alturas úteis do TQS, as barras em x ficam embaixo e as em y sobre elas, como nas maciças (D-2463)
        baixo = "x" if par.camadas_tqs else painel.direcao_principal
    res = DimensionamentoNervurada(painel, secoes, ordem=(baixo, "y" if baixo == "x" else "x"), unidirecional=uni,
                                   com_furo=furos is not None)
    for d, s in secoes.items():
        if s.intereixo > INTEREIXO_LAJE + 1e-9:
            res.avisos.append(f"intereixo de {s.intereixo * 100:g} cm em {d} acima de 65 cm: 13.2.4.2 pede a mesa "
                              "e as nervuras verificadas como vigas (fica para a próxima fatia)")
    if proc is None:
        res.avisos.append("cortante das nervuras não verificado (sem a grelha)")
    # fatia 8 (D-502): regiões maciças (capitéis) retangulares; as nervuras contam o cortante só fora delas
    # L.10n6 (D-505): capitel não retangular cortado em faixas ao longo de cada direção
    caixas = {d: [] if trechos is not None else faixas_macicas(nervura, d) for d in ("x", "y")}
    vazios = [*caixas_das_cubetas(nervura), *((min(q[0] for q in c), min(q[1] for q in c), max(q[0] for q in c), max(q[1] for q in c))
                                              for c in aberturas)]
    # D-2618: as caixas das cubetas só valem com a fôrma paralela aos eixos
    com_tiras = not uni and bool(vazios) and abs(nervura.angulo / 90.0 - round(nervura.angulo / 90.0)) <= 1e-6
    tiras_armadas: dict = {}
    tiras_m: dict = {}                      # D-2644: direção → [(caixa, m+ em kN·m/m)] das tiras do pilar
    com_regioes = bool(caixas["x"]) and proc is not None
    phi_abaixo = 0.0
    for d in res.ordem[:1] if uni else res.ordem:
        sec = secoes[d]
        barras_v = cortantes_das_barras(proc, painel, d) if proc is not None else {}
        perfis = perfil_cortante(barras_v)
        vs = {t: max(v for _u, v in pts) for t, pts in perfis.items()}                # kN
        g0, g1 = painel.faces(d)
        faixas = sorted(mom.faixas.get(d, []), key=lambda f: f.coord)
        f0, f1 = painel.faces("y" if d == "x" else "x")
        faixas = [f for f in faixas if f0 - 1e-6 < f.coord < f1 + 1e-6]
        # D-2552 e D-2616: na unidirecional e na laje com furo, cada nervura com o Md dela
        # D-2641: na bidirecional o agrupamento é o das nervuras, depois de separar as faixas junto das vigas
        agrupadas = par.nervuras_agrupadas_tqs and not uni
        g = None if uni or furos is not None or agrupadas else mom.agrupamentos.get(d)
        zona = {id(f) for f in g.zona_max} if g is not None and g.faixas else None
        do_trecho: dict = {}                                  # D-2558: a faixa de cada trecho de nervura, com o esforço dele
        if trechos is not None:
            faixas = tu.faixas_das_nervuras(trechos, faixas, d, sec.intereixo, do_trecho)
        extra_furo: dict = {}
        if furos is not None:                                 # D-2616: as linhas do furo saem; entram os trechos delas
            partidas = tu.faixas_das_nervuras([t for (e, _c), ts in furos.cortadas.items() if e == d for t in ts], faixas, d,
                                              sec.intereixo, do_trecho)
            faixas = [f for f in faixas if not any(abs(f.coord - c) < 1e-3 for (e, c) in furos.cortadas if e == d)
                      and f.coord not in furos.linhas[d]]
            faixas = sorted(faixas + partidas, key=lambda f: f.coord)
            extra_furo = {c: m for (e, c), m in furos.extra.items() if e == d}
            faixas = _bordas_cortadas(furos, d, faixas, [e for e in eixos_das_nervuras(nervura, d, sec.intereixo)
                                                         if f0 + 1e-6 < e < f1 - 1e-6], sec.intereixo, do_trecho)

        def m_da(f):
            return max(f.m, 0.0) if zona is None else (g.md_zona_max if id(f) in zona else g.md_demais)

        def md_linha(f):                                      # kN·m: o maior da linha (D-2644), ou o do agrupamento
            return max(m_da(f) * f.largura, f.m_linha if zona is None else 0.0)

        # largura média da alma, tirada da área da T, como a grelha
        bw_medio = (sec.area_por_metro - sec.hf) * sec.intereixo / (sec.h - sec.hf)

        # K.3d5m (D-1079): a linha da grelha entre a face e a nervura de fora (a faixa maciça de borda, D-1058, numa
        # linha só no meio dela) não é eixo de nervura: o momento, o cortante e a largura dela vão para a nervura de
        # borda da fôrma, no eixo dela (o detalhamento põe as barras nas nervuras das fôrmas, não nas linhas da grelha)
        extra_md, extra_v, extra_perfil, extra_larg, coord_de = {}, {}, {}, {}, {}
        eixos = [e for e in eixos_das_nervuras(nervura, d, sec.intereixo) if f0 + 1e-6 < e < f1 - 1e-6]
        if eixos and trechos is None:
            destinos = {}
            for f in faixas:
                # só a faixa de borda (até um intereixo do eixo de fora); a linha que cruza uma região maciça declarada
                # (capitel ou faixa maciça junto do apoio, D-502) segue como está
                if trechos_macicos(caixas[d], d, f.coord):
                    continue
                if eixos[0] - sec.intereixo < f.coord < eixos[0] - 1e-3:
                    destinos.setdefault(eixos[0], []).append(f)
                elif eixos[-1] + 1e-3 < f.coord < eixos[-1] + sec.intereixo:
                    destinos.setdefault(eixos[-1], []).append(f)
            fora = set()
            for eixo, grupo in destinos.items():
                no_eixo = [f for f in faixas if abs(f.coord - eixo) <= 1e-3]
                dona = no_eixo[0] if no_eixo else max(grupo, key=lambda f: f.largura)
                coord_de[id(dona)] = eixo
                for f in grupo:
                    if f is dona:
                        continue
                    fora.add(id(f))
                    extra_md[id(dona)] = extra_md.get(id(dona), 0.0) + md_linha(f)
                    extra_v[id(dona)] = extra_v.get(id(dona), 0.0) + vs.get(round(f.coord, 4), 0.0)
                    extra_larg[id(dona)] = extra_larg.get(id(dona), 0.0) + f.largura
                    extra_perfil.setdefault(id(dona), []).append((1.0, perfis.get(round(f.coord, 4), [])))
            faixas = [f for f in faixas if id(f) not in fora]
        # L.10n4 (D-503): o alinhamento da grelha que passa por dentro das cubetas (a linha do pilar sem viga) não é
        # nervura: o momento e o cortante da faixa dele vão metade para cada nervura vizinha. D-2618: o cortante só onde há cubetas;
        # onde elas faltam, a linha é uma tira maciça, verificada com a largura dela, como no TQS. D-2644: o momento também
        tiras: list = []
        perfis_m = (perfil_cortante(cortantes_das_barras(proc, painel, d, momento=True))
                    if com_tiras and par.linha_do_pilar_separada and zona is None and proc is not None else {})
        reais = [f for f in faixas if not alinhamento_em_cubeta(nervura, d, f.coord)]
        if trechos is None and reais and len(reais) < len(faixas):
            for f in faixas:
                if any(f is r for r in reais):
                    continue
                viz = sorted(reais, key=lambda r: abs(r.coord - f.coord))
                lados = [r for r in viz if r.coord < f.coord][:1] + [r for r in viz if r.coord > f.coord][:1]
                lados = lados or viz[:1]
                parte = 1.0 / len(lados)
                perfil_f, md_f = perfis.get(round(f.coord, 4), []), md_linha(f)
                if com_tiras and len(lados) == 2:
                    t0, t1 = limites_da_tira(f.coord, lados[0].coord, lados[1].coord, [q.coord for q in faixas if q is not f], bw_medio,
                                             sec.intereixo)
                    solidos = trechos_sem_cubeta(vazios, d, t0, t1, (g0, g1), secoes["y" if d == "x" else "x"].intereixo)
                    if t0 < f.coord < t1 and solidos:
                        na_tira, perfil_f = separar_perfil(perfil_f, solidos)
                        m_tira, m_fora = separar_perfil(perfis_m.get(round(f.coord, 4), []), solidos)
                        if m_tira:
                            md_f = max(m for _u, m in m_fora)
                        tiras.append((f.coord, t1 - t0, solidos, na_tira, m_tira))
                v_f = max((v for _u, v in perfil_f), default=0.0)
                # D-2616: a nervura cortada por furo tem um trecho de cada lado dele: a parcela inteira em cada um
                lados = [r for r in viz if any(abs(r.coord - q.coord) < 1e-6 for q in lados)]
                for r in lados:
                    extra_md[id(r)] = extra_md.get(id(r), 0.0) + parte * md_f
                    extra_v[id(r)] = extra_v.get(id(r), 0.0) + parte * v_f
                    extra_perfil.setdefault(id(r), []).append((parte, perfil_f))
            faixas = reais
        lista = []

        def do_furo(f):                                       # D-2616: (M, V) da linha maciça que passa para a nervura
            return extra_furo.get(f.coord, (0.0, 0.0)) if id(f) not in do_trecho else (0.0, 0.0)

        def md_de(f):
            return md_linha(f) + extra_md.get(id(f), 0.0) + do_furo(f)[0]
        bordas = {id(f): borda_macica(d, coord_de.get(id(f), f.coord), id(f) in do_trecho)
                  if borda_macica is not None and not trechos_macicos(caixas[d], d, coord_de.get(id(f), f.coord)) else None for f in faixas}
        md_grupo: dict = {}                                   # D-2641: nervura → (Md da faixa dela, a faixa)
        if agrupadas:
            meio = sec.intereixo / 2
            linhas = []
            # as que cruzam o capitel ficam à parte só na direção do maior vão, e só quando o TQS as separa (D-4411)
            cruzam = [c for c in (coord_de.get(id(f), f.coord) for f in faixas) if trechos_macicos(caixas[d], d, c)]
            lido_no_tqs = furos is None and not aberturas and all(capitel_retangular(q) for q in nervura.capiteis)
            a_parte = d != painel.direcao_principal and bool(cruzam) and not (
                lido_no_tqs and not capitel_separa_nervuras(proc, painel, d, cruzam, caixas[d], sec.intereixo))
            for f in faixas:
                c = coord_de.get(id(f), f.coord)
                if bordas[id(f)] is not None or (eixos and not eixos[0] + meio < c < eixos[-1] - meio):
                    continue                                  # junto da viga: cada uma com o momento dela
                t = do_trecho.get(id(f))
                linhas.append((id(f), c, md_de(f), (None if t is None else (round(t.u0, 3), round(t.u1, 3)),
                                                    a_parte and bool(trechos_macicos(caixas[d], d, c)))))
            base = mom.agrupamentos[d]
            for ids, a in agrupar_nervuras(linhas, d, sec.intereixo, base.pm1, base.pm2, base.regra_demais,
                                           md_minimo(sec, par.fck_flexao, par.fyk_flexao)):
                for i, q in zip(ids, a.faixas):
                    md_grupo[i] = (md_da_nervura(a, q.coord), a)
        for f in faixas:
            v_furo = do_furo(f)[1]
            md_proprio = md_de(f)
            md, grupo = md_grupo.get(id(f), (md_proprio, None))
            arr, as_c, as_m, dd = escolher_arranjo(md, sec, par.fck_flexao, par.cobrimento, phi_abaixo, bitolas, maximo,
                                                   par.fyk_flexao)
            v = vs.get(round(f.coord, 4), 0.0) + extra_v.get(id(f), 0.0) + v_furo
            perfil = [(u, q + v_furo) for u, q in
                      somar_perfis([(1.0, perfis.get(round(f.coord, 4), [])), *extra_perfil.get(id(f), ())])]
            coord = coord_de.get(id(f), f.coord)
            macicos = trechos_macicos(caixas[d], d, coord)
            t = do_trecho.get(id(f))
            if t is not None:
                v, perfil = t.v, t.cortantes
                if furos is not None and id(f) in extra_v:
                    v += extra_v[id(f)]
                    perfil = [(u, q + extra_v[id(f)]) for u, q in perfil]
            if macicos and proc is not None:
                # D-502: dentro da região maciça o cortante é da região; a nervura conta da face dela para fora
                meia = sec.intereixo / 2.0
                do_capitel, macicos = macicos, [macico_ate_as_cubetas(vazios, dd, d, coord - meia, coord + meia, q, (g0, g1))
                                                for q in macicos]
                # o V nas faces da região, interpolado entre as estações
                perfil = somar_perfis([(1.0, perfil)], [u for q in macicos for u in q if g0 <= u <= g1])
                perfil = [(u, vv) for u, vv in perfil if not _dentro(u, macicos)]
                # D-2619: na face da região, o V da barra que sai do capitel, como o TQS; só nas faces do próprio trecho
                da_linha = barras_v.get(round(f.coord, 4), [])
                nas_faces = [(u, vv) for q, m_ in zip(do_capitel, macicos) for u, vv in zip(m_, cortantes_na_face(da_linha, q, m_))
                             if t is None or t.u0 - 1e-6 <= u <= t.u1 + 1e-6]
                perfil = elevar_nas_faces(perfil, perfis.get(round(f.coord, 4), []), nas_faces)
                v = max((vv for _u, vv in perfil), default=0.0)
            largura = f.largura + extra_larg.get(id(f), 0.0)
            borda = bordas[id(f)]
            if borda is not None:
                pontas = tu.pontas(t, furos.apoios if trechos is None else trechos, painel, par.cobrimento) if t is not None else \
                    ((None, None), (False, False))
                try:
                    n = _faixa_macica(painel, d, borda.coord, borda.b, largura, md, f.combinacao, v, par, bitolas, phi_abaixo, perfil,
                                      (estribo_ramos, estribo_bitolas, estribo_s_min, estribo_trecho), pontas[0], borda.b_barras)
                    n.pontas, n.no_furo, n.eixo = *pontas, borda.eixo
                    lista.append(n)
                    res.avisos += [f"faixa maciça junto da viga em {d}, {'y' if d == 'x' else 'x'} = {n.coord:.2f} m: {a}" for a in n.avisos]
                    continue
                except ErroNervurada:                         # não cabem barras a 8 cm na largura dela: as da nervura, com a mesma mínima
                    minima = minima_do_retangulo(painel.h, d, par, phi_abaixo) * borda.b
                    arr, as_c, as_m, dd = escolher_arranjo(md, sec, par.fck_flexao, par.cobrimento, phi_abaixo, bitolas, maximo,
                                                           par.fyk_flexao, minima)
            n = NervuraDim(d, coord, largura, md, f.combinacao, v, dd, as_c, as_m, arr, grupo=grupo, md_proprio=md_proprio)
            n.vrd1 = tl.vrd1(sec.bw, dd, arr.area, par.fck)
            if n.v > n.vrd1 + 1e-9 and t is None and not macicos and largura_borda is not None:
                # D-2612: junto da viga a seção é maciça até a 1ª cubeta; se ela atende sem estribo, a nervura não o leva
                # (nunca mais que a largura tributária dela)
                b_ = largura_borda(d, coord, n.largura, sec.intereixo)
                vb = tl.vrd1(b_, dd, arr.area, par.fck) if b_ > sec.bw else 0.0
                if n.v <= vb + 1e-9:
                    n.vrd1, n.b_cortante = vb, b_
            if t is not None:
                n.pontas, n.no_furo = tu.pontas(t, furos.apoios if trechos is None else trechos, painel, par.cobrimento)
            if n.v > n.vrd1 + 1e-9:
                # D-2611: estribos só onde V > VRd1; pelo critério, de cada face até onde V volta a VRd1 (D-501)
                ramos, av = ramos_do_estribo(arr, estribo_ramos)
                n.avisos += av
                # sem o perfil (grelha sem estações na nervura): o vão inteiro, conservador
                t0, t1 = (g0, g1) if t is None else (max(g0, t.u0), min(g1, t.u1))
                # D-2613: a região maciça vale como apoio; cada pedaço da nervura fora dela tem os trechos dele
                livres = trechos_livres(perfil, macicos, t0, t1) if macicos else [(t0, t1, perfil)]
                regioes = []
                for i, (a, b, pts) in enumerate(livres):
                    achados = ((trechos_com_estribo(pts, n.vrd1, a, b, dd) if estribo_trecho == TRECHO_V else
                                regioes_com_estribo(pts, n.vrd1, a, b)) if pts else
                               [("a", a, 0.5 * (a + b), n.v), ("b", b, 0.5 * (a + b), n.v)])
                    for lado, ini, fim, vmax in achados:
                        # só o primeiro e o último pedaço chegam ao apoio (ou à região que encosta nele)
                        junto = (i == 0 and t0 <= g0 + 1e-3) if lado == "a" else (i == len(livres) - 1 and t1 >= g1 - 1e-3)
                        regioes.append((lado, ini, fim, vmax, not junto or abs(ini - (a if lado == "a" else b)) > 1e-3))
                for lado, ini, fim, vmax, afastado in regioes:
                    if (fim - ini) * (1 if lado == "a" else -1) <= 1e-6:
                        continue
                    e = dimensionar_estribos(max(vmax, 0.0), sec, dd, par.fck, par.cobrimento, ramos,
                                             estribo_bitolas, estribo_s_min, n.vrd1, lado, ini, fim)
                    e.afastado = afastado
                    ponta = n.pontas[1 if lado == "a" else 0]
                    if ponta is not None:            # nervura que para no furo: o último estribo fica nela
                        s_antes = e.s
                        caber_na_faixa(e, ponta)
                        if e.s < estribo_s_min - 1e-9 <= s_antes:
                            e.avisos.append(f"estribos a cada {e.s * 100:.0f} cm para caber antes do furo, abaixo de "
                                            f"{estribo_s_min * 100:g} cm")
                    n.estribos.append(e)
                    n.avisos += e.avisos
            lista.append(n)
            res.avisos += [f"nervura em {d}, {'y' if d == 'x' else 'x'} = {coord:.2f} m: {a}" for a in n.avisos]
        if not lista:
            raise ErroNervurada(f"{painel.nome}: nenhuma nervura em {d} na grelha")
        if furos is not None:
            novas = _tiras_do_furo(painel, d, furos, par, bitolas, phi_abaixo, (estribo_ramos, estribo_bitolas, estribo_s_min))
            res.avisos += [f"faixa maciça junto do furo em {d}, {'y' if d == 'x' else 'x'} = {n.coord:.2f} m: {a}"
                           for n in novas for a in n.avisos]
            lista = _parar_nos_furos(painel, d, sorted(lista + novas, key=lambda n: n.coord), aberturas, par.cobrimento)
        res.nervuras[d] = lista
        das_regioes = caixas_das_regioes(nervura, painel, d) if com_regioes else []
        for coord, b_, solidos, perfil, perfil_m in tiras:
            capiteis = [macico_ate_as_cubetas(vazios, min(n.d for n in lista), d, coord - b_ / 2, coord + b_ / 2, q, (g0, g1))
                        for q in trechos_macicos(caixas[d], d, coord)]
            _no_capitel, perfil = separar_perfil(perfil, capiteis)
            t = TiraMacica(d, coord, b_, solidos, max((v for _u, v in perfil), default=0.0),
                           tl.vrd1(b_, min(n.d for n in lista), 0.0, par.fck))
            res.tiras.append(t)
            for de, ate in solidos:
                md_t = max((m for u, m in perfil_m if de - 1e-6 <= u <= ate + 1e-6), default=0.0)
                caixa_t = (de, coord - b_ / 2, ate, coord + b_ / 2) if d == "x" else (coord - b_ / 2, de, coord + b_ / 2, ate)
                # D-2644: dentro da região do capitel as barras são as dela, com o momento da tira; fora, a tira tem as próprias
                propria = bool(perfil_m) and not any(_caixa_dentro(caixa_t, q) for q in das_regioes)
                if perfil_m and not propria:
                    tiras_m.setdefault(d, []).append((caixa_t, md_t / b_))
                # cada pedaço fora do capitel tem os estribos dele (D-2613)
                livres = trechos_livres(perfil, capiteis, de, ate)
                v = max((v for _a, _b, pts in livres for _u, v in pts), default=0.0)
                com_estribo = v > t.vrd1 + 1e-9
                if not (com_estribo or propria):
                    continue
                pontas = (None if de <= g0 + 1e-6 else de + par.cobrimento, None if ate >= g1 - 1e-6 else ate - par.cobrimento)
                try:
                    arr, as_c, as_m, dd = _arranjo_da_faixa(painel, d, b_, md_t if propria else 0.0, par, bitolas, phi_abaixo)
                except ErroNervurada as erro:
                    if propria:
                        raise
                    res.avisos.append(f"tira maciça em {d}, {'y' if d == 'x' else 'x'} = {coord:.2f} m: VSd = {v:.2f} kN > VRd1 = "
                                      f"{t.vrd1:.2f} kN e os estribos não foram calculados ({erro})")
                    continue
                n = NervuraDim(d, coord, b_, md_t if propria else 0.0, "envoltória de ELU", v, dd, as_c, as_m, arr, t.vrd1, faixa=b_,
                               pontas=pontas, tira_do_pilar=True)
                if com_estribo:
                    t.armada = True
                    for a, b, pts in livres:
                        limites = (a if pontas[0] is None else max(a, pontas[0]), b if pontas[1] is None else min(b, pontas[1]))
                        estribos_da_faixa(n, painel.h, pts, limites, par.cobrimento, par.fck, estribo_ramos, estribo_bitolas,
                                          estribo_s_min)
                tiras_armadas.setdefault(d, []).append(n)
                res.avisos += [f"tira maciça em {d}, {'y' if d == 'x' else 'x'} = {coord:.2f} m: {a}" for a in n.avisos]
        phi_abaixo = max(n.arranjo.phi for n in lista)
        if par.camadas_tqs and not uni:                       # D-2645: a folga da camada de baixo no TQS é de 1 cm; a barra maior conta a dela
            phi_abaixo = max(phi_abaixo, dm.FOLGA_CAMADA_TQS * 1000.0)
    if uni:
        d, estribo = res.ordem[1], (estribo_ramos, estribo_bitolas, estribo_s_min)
        if trechos is None:
            res.nervuras[d] = dimensionar_faixas_macicas(painel, mom, d, larguras_faixas or {}, par, proc, bitolas,
                                                         phi_abaixo, estribo)
        else:
            _macicos_dos_trechos(res, trechos, nervura, par, bitolas, phi_abaixo, estribo)
        if not res.nervuras[d]:
            res.avisos.append(f"sem as faixas maciças das pontas na grelha: em {d} só a tela da capa")
        res.avisos += [f"faixa maciça em {n.direcao}, {'y' if n.direcao == 'x' else 'x'} = {n.coord:.2f} m: {a}"
                       for q in res.ordem for n in res.faixas_macicas(q) for a in n.avisos]
    if caixas["x"] and proc is None:
        res.avisos.append("regiões maciças não dimensionadas (sem a grelha)")
    elif caixas["x"]:
        res.regioes = dimensionar_regioes(painel, nervura, {d: [n for n in ns if not n.faixa] for d, ns in res.nervuras.items()},
                                          secoes, par, proc, macico_m_neg_lim, pilares, tiras_m, res.tiras)
        for r in res.regioes:
            for dd_, rd in r.direcoes.items():
                res.avisos += [f"{r.nome} em {dd_}: {a}" for a in rd.avisos]
    for d, ns in tiras_armadas.items():      # depois das regiões maciças, que contam as nervuras que as cruzam (D-2618)
        res.nervuras[d] = sorted(res.nervuras[d] + ns, key=lambda n: n.coord)
    res.faixas_estribos = _faixas_de_estribos(res)
    if par.negativo_de_borda:
        for d in ("x", "y"):
            for lado in painel.lados_da_direcao(d):
                if painel.apoios[lado].vizinha_id or painel.apoios[lado].livre:    # borda livre: sem negativo (D-504)
                    continue
                if uni and d != baixo:
                    if res.nervuras[d]:
                        res.negativos.append(negativo_das_faixas(painel, lado, d, mom, par, borda=True))
                    continue
                por_faixa = nb.camadas(res, lado, [mom.faixas.get(lado)], par) if par.nervura_negativo_faixas and not uni else None
                res.negativos += por_faixa or [tl.negativo(painel, lado, d, mom.negativo.get(lado, 0.0), secoes[d].como_vigota(), par,
                                                           borda=True)]
    for c in res.negativos:
        res.avisos += [f"{c.papel} {c.lado}: {a}" for a in c.avisos]
    return res


S_MAX_FAIXA, S_MIN_FAIXA = 0.20, 0.08     # m: 20.1 e o menor espaçamento das barras na faixa maciça (D-2552)
LIVRE_1_BARRA = 0.04                      # m: faixa estreita em que duas barras não têm 4 cm entre eixos leva uma só


def espacamento_na_faixa(b: float, n: int, phi: float, cobrimento: float) -> float:
    """m: entre eixos de n barras de φ (mm) na largura b, as de fora com pelo menos o cobrimento até a borda da faixa;
    arredondado para baixo a cada 0,5 cm, para a obra."""
    if n < 2:
        return 0.0
    return math.floor((b - 2 * cobrimento - phi / 1000.0) / (n - 1) / 0.005 + 1e-6) * 0.005


def dimensionar_faixas_macicas(painel, mom, direcao: str, larguras: dict, par: dm.ParametrosLaje, proc,
                               bitolas, phi_abaixo: float, estribo: tuple = ESTRIBO_PADRAO) -> list:
    """D-2552: as faixas maciças das pontas das nervuras (retângulo b × h com barras na `direcao`), apoiadas nas barras
    das nervuras (`phi_abaixo`, mm). As barras ficam distribuídas em b: o arranjo de menor área com 8 ≤ s ≤ 20 cm."""
    perfis = perfil_cortante(cortantes_das_barras(proc, painel, direcao)) if proc is not None else {}
    saida = []
    for f in sorted(mom.faixas.get(direcao, []), key=lambda q: q.coord):
        b = next((v for c, v in larguras.items() if abs(c - f.coord) < 1e-3), 0.0)
        if b <= 0.0:
            continue
        saida.append(_faixa_macica(painel, direcao, f.coord, b, f.largura, max(f.m, 0.0) * f.largura, f.combinacao,
                                   max((v for _u, v in perfis.get(round(f.coord, 4), [])), default=0.0), par, bitolas, phi_abaixo,
                                   perfis.get(round(f.coord, 4), []), estribo))
    return saida


def _arranjo_da_faixa(painel, direcao: str, b: float, md: float, par: dm.ParametrosLaje, bitolas, phi_abaixo: float,
                      b_barras: float = 0.0):
    """(arranjo, As calc, As mín, d) do retângulo b × h com as barras distribuídas em b, ou em `b_barras` (D-2640)."""
    sec = SecaoNervura(direcao, b, b, painel.h, painel.h / 2, b, b, painel.h)
    candidatos = []
    for phi in sorted(bitolas):
        livre = max((b_barras or b) - 2 * par.cobrimento - phi / 1000.0, 0.0)
        n0 = 1 if livre < LIVRE_1_BARRA else 1 + math.ceil(livre / S_MAX_FAIXA - 1e-9)
        arr0 = Arranjo(n0, phi)
        as_c, as_m = _as_para(md, sec, arr0.d_linha(par.cobrimento, phi_abaixo), par.fck_flexao, par.fyk_flexao)
        n = max(n0, math.ceil(max(as_c, as_m) / dm.area_barra(phi) - 1e-9))
        if n > n0 and livre / (n - 1) < S_MIN_FAIXA - 1e-9:
            continue
        candidatos.append((round(n * dm.area_barra(phi), 6), n, phi, as_c, as_m))
    if not candidatos:
        raise ErroNervurada(f"Md = {md:.2f} kN·m na faixa maciça de {b * 100:g} cm pede barras a menos de "
                            f"{S_MIN_FAIXA * 100:g} cm: aumente a altura da laje")
    _a, n, phi, as_c, as_m = min(candidatos)
    arr = Arranjo(n, phi)
    return arr, as_c, as_m, painel.h - arr.d_linha(par.cobrimento, phi_abaixo)


def _faixa_macica(painel, direcao: str, coord: float, b: float, largura: float, md: float, combinacao: str, v: float,
                  par: dm.ParametrosLaje, bitolas, phi_abaixo: float, cortantes: list = (),
                  estribo: tuple = ESTRIBO_PADRAO, pontas: tuple = (None, None), b_barras: float = 0.0) -> NervuraDim:
    """`pontas`: onde a faixa acaba (m), None no apoio. `cortantes`: [(u, |V|)] em kN ao longo da faixa; `estribo`: (ramos, bitolas, s mínimo) dos critérios das nervuras."""
    arr, as_c, as_m, d = _arranjo_da_faixa(painel, direcao, b, md, par, bitolas, phi_abaixo, b_barras)
    r = NervuraDim(direcao, coord, largura, md, combinacao, v, d, as_c, as_m, arr, faixa=b, b_barras=b_barras, b_cortante=b_barras)
    r.vrd1 = tl.vrd1(b_barras or b, d, arr.area, par.fck)
    if v > r.vrd1 + 1e-9:
        limites = tuple(face if p is None else p for p, face in zip(pontas, painel.faces(direcao)))
        estribos_da_faixa(r, painel.h, list(cortantes), limites, par.cobrimento, par.fck, *estribo)
    return r


MEIA_LARGURA_BARRAS = 0.05                # m: metade da largura que as barras de uma nervura ocupam, para conferir a borda do furo
MD_NEG_DESPREZIVEL = 0.1                  # kN·m: abaixo disso a linha junto do furo não leva barra de cima (D-2558)


def _linha_macica(painel, t, pontas: tuple, no_furo: tuple, par: dm.ParametrosLaje, bitolas, phi_abaixo: float,
                  estribo: tuple) -> NervuraDim:
    """A barra maciça b × h de um trecho da malha (D-2558), com as barras de cima quando ela não chega ao apoio."""
    n = _faixa_macica(painel, t.direcao, t.coord, t.b, t.b, t.md, t.combinacao, t.v, par, bitolas, phi_abaixo, t.cortantes,
                      estribo, pontas)
    n.pontas, n.no_furo = pontas, no_furo
    if None not in n.pontas and t.md_neg > MD_NEG_DESPREZIVEL:
        n.md_neg = t.md_neg
        n.negativo = _arranjo_da_faixa(painel, t.direcao, t.b, t.md_neg, par, bitolas, 0.0)[0]
    return n


def _bordas_cortadas(furos, direcao: str, faixas: list, eixos: list, intereixo: float, do_trecho: dict) -> list:
    """D-2616: a faixa junto da viga que o furo interrompe: um trecho de cada lado dele, no eixo da nervura da borda."""
    from estructo.lajes import trechos_uni as tu
    for (d, c), ts in furos.bordas.items():
        if d != direcao or not eixos:
            continue
        eixo = min(eixos, key=lambda e: abs(e - c))
        faixas = [f for f in faixas if abs(f.coord - c) > 1e-3 and abs(f.coord - eixo) > 1e-3]
        faixas += tu.faixas_das_nervuras([replace(t, coord=eixo, nervura=True) for t in ts], [], d, intereixo, do_trecho)
    return sorted(faixas, key=lambda f: f.coord)


CURTA = 0.10                              # m além da face do apoio: a barra que para antes disso no furo não é posta


def _parar_nos_furos(painel, direcao: str, lista: list, contornos, cobrimento: float) -> list:
    """D-2616: nenhuma barra de baixo entra num furo: a que passa da borda dele para antes. A nervura inteira que um furo corta fora do
    que a malha leu não tem o esforço de cada lado: a laje é recusada."""
    from estructo.lajes import macicos_bi as mb
    g0, g1 = painel.faces(direcao)
    saida = []
    for n in lista:
        de, ate = (g if p is None else p for g, p in zip((g0, g1), n.pontas))
        meia = max(MEIA_LARGURA_BARRAS, n.b_barras / 2 - cobrimento)      # D-2640: na faixa da borda as barras ocupam a largura dela
        if n.faixa and not n.b_barras:
            meia = min(meia, n.faixa / 2 - mb.TOL)                        # D-2934: a tira ao lado do furo mais estreita que as barras da T
        achado = mb.fora_dos_furos(contornos, direcao, n.coord, meia, de, ate, cobrimento)
        if achado is None or (n.pontas == (None, None) and achado != (de, ate, False, False)):
            if n.pontas != (None, None) and ate - de < CURTA:
                continue
            raise ErroNervurada(f"{painel.nome}: furo no meio da nervura em {direcao}, {'y' if direcao == 'x' else 'x'} = "
                                f"{n.coord:.2f} m, junto da viga (D-2616)".replace(".", ","))
        a, b, no_i, no_f = achado
        if b - a < CURTA:
            continue
        n.pontas = (None if n.pontas[0] is None and not no_i else round(a, 4), None if n.pontas[1] is None and not no_f else round(b, 4))
        n.no_furo = (no_i or n.no_furo[0], no_f or n.no_furo[1])
        saida.append(n)
    if not saida:
        raise ErroNervurada(f"{painel.nome}: nenhuma barra em {direcao} fora dos furos (D-2616)")
    return saida


def _tiras_do_furo(painel, direcao: str, furos, par: dm.ParametrosLaje, bitolas, phi_abaixo: float, estribo: tuple) -> list:
    """D-2616: as tiras maciças entre o furo da bidirecional e as nervuras inteiras em volta, na `direcao`."""
    return [_linha_macica(painel, t, *tu.pontas(t, furos.apoios, painel, par.cobrimento), par, bitolas, phi_abaixo, estribo)
            for t in furos.tiras if t.direcao == direcao]


def _macicos_dos_trechos(res: DimensionamentoNervurada, trechos: list, nervura, par: dm.ParametrosLaje, bitolas,
                         phi_abaixo: float, estribo: tuple = ESTRIBO_PADRAO) -> None:
    """D-2558: as barras das regiões maciças da unidirecional com furo ou capitel, como o TQS. Cada linha maciça fora do capitel é um
    retângulo b × h com o Md dela, nas duas direções (as faixas das pontas também). O capitel é uma região com a
    armadura por metro das duas direções, mínima ρmín cheia, descontadas as nervuras que o atravessam."""
    painel, (baixo, outra) = res.painel, res.ordem
    res.nervuras.setdefault(outra, [])
    for t in tu.juntar_encostadas(trechos):
        pontas, no_furo = tu.pontas(t, trechos, painel, par.cobrimento)
        res.nervuras[t.direcao].append(_linha_macica(painel, t, pontas, no_furo, par, bitolas,
                                                     phi_abaixo if t.direcao == outra else 0.0, estribo))
    for k, contorno in enumerate(c for c in (getattr(nervura, "capiteis", None) or ()) if len(c) >= 3):
        caixa = caixa_do_capitel(contorno)
        reg = RegiaoMacica(k, caixa, painel.h, caixa_macica=caixa_ate_as_cubetas(nervura, caixa, painel))
        for d in (baixo, outra):
            ts = [t for t in trechos if t.capitel == k and t.direcao == d]
            x0, y0, x1, y1 = reg.caixa_macica
            t0, t1 = (y0, y1) if d == "x" else (x0, x1)
            # a caixa começa no eixo da viga, e a faixa da ponta na face dela
            g0, g1 = (painel.faces("y" if d == "x" else "x"))
            t0, t1 = max(t0, g0), min(t1, g1)
            for n in res.faixas_macicas(d):                  # a faixa da ponta já tem as barras dela, de apoio a apoio
                a, b = n.coord - n.faixa / 2, n.coord + n.faixa / 2
                if a <= t0 + 1e-3 < b < t1:
                    t0 = b
                elif t0 < a < t1 - 1e-3 <= b:
                    t1 = a
            reg.caixas_direcao[d] = (x0, t0, x1, t1) if d == "x" else (t0, y0, t1, y1)
            cruzam = [n for n in res.nervuras[d] if not n.faixa and t0 - 1e-6 <= n.coord <= t1 + 1e-6]
            as_nerv = min((n.arranjo.area for n in cruzam), default=0.0) / res.secoes[baixo].intereixo if cruzam else 0.0
            dd_ = min((n.d for n in cruzam), default=painel.h - par.cobrimento - (phi_abaixo + 5.0) / 1000.0)
            a, b, _e = extensao_na_regiao(painel, reg.caixa_macica, d, par.cobrimento)
            pior = max(ts, key=lambda t: t.md / t.b)
            reg.direcoes[d] = dimensionar_direcao_macico(
                d, pior.md / pior.b, 0.0, max(t.v / t.b for t in ts), painel.h, dd_, as_nerv, b - a, par, True,
                combinacao=pior.combinacao, fator_minimo=1.0)
            for lado, u in zip(painel.lados_da_direcao(d), painel.eixos(d)):
                no_lado = [t for t in ts if min(abs(t.u0 - u), abs(t.u1 - u)) <= painel.apoios[lado].b / 2 + tu.PERTO_DO_APOIO]
                if no_lado:
                    res.negativos_capitel.setdefault(lado, []).append(
                        ((y0, y1) if d == "x" else (x0, x1)) + (max(t.md_neg / t.b for t in no_lado),))
        res.regioes.append(reg)
        for dd, r in reg.direcoes.items():
            res.avisos += [f"{reg.nome} em {dd}: {a}" for a in r.avisos]


def negativo_das_faixas(painel, lado: str, direcao: str, mom, par: dm.ParametrosLaje, borda: bool,
                        existente: float = 0.0, m: float | None = None) -> dm.Camada:
    """D-2552: negativo das faixas maciças no apoio `lado`, por metro de faixa: seção cheia de altura h, mínima
    ρmín·h (na borda, o fator do critério `lajes_negativo_borda_minima`). `existente` (cm²/m): negativo que já cruza a
    viga em toda a largura (o das nervuras da vizinha); a camada é só o que falta. As necessária 0: nada falta."""
    h = painel.h
    m = mom.negativo.get(lado, 0.0) if m is None else m
    s_max = min(2 * h, S_MAX_FAIXA)
    fator = par.minima_borda if borda else 1.0
    regra = "Tabela 19.1: faixa maciça, ρs ≥ " + f"{fator:.2f}".replace(".", ",") + "·ρmín"
    if existente > 0.0:
        regra += f"; descontados {existente:.2f} cm²/m do negativo que cruza a viga".replace(".", ",")
    phi = min(par.bitolas)
    for _ in range(2):
        d = h - par.cobrimento - phi / 2000.0
        as_c = dm.as_flexao(m, h, d, par.fck_flexao, par.fyk_flexao)
        as_m = fator * dm.rho_min_tabela(par.fck) * h * 1e4
        cam = dm.Camada(dm.NEGATIVA_BORDA if borda else dm.NEGATIVA_CONTINUIDADE, direcao, dm.SUPERIOR, lado, m, d,
                        max(as_c - existente, 0.0), max(as_m - existente, 0.0), regra, s_max=s_max)
        if cam.as_necessaria <= 1e-9:
            return cam
        cam.bitola, cam.espacamento, cam.avisos = dm.escolher(cam.as_necessaria, s_max, h * 1000 / 8, par,
                                                              dm.SUPERIOR)
        if cam.bitola == phi:
            break
        phi = cam.bitola
    return cam


def restringir_as_faixas(posicao, faixas: list) -> None:
    """D-2552: a posição do negativo, armada no lado inteiro, passa a ter uma distribuição por faixa maciça."""
    novas = []
    for f in posicao.faixas:
        k = 0 if posicao.direcao == "x" else 1
        a, b = sorted((f.eixo[0][k], f.eixo[-1][k]))
        for n in faixas:
            nova = _faixa_da_regiao(posicao.direcao, a, b, n.coord - n.faixa / 2, n.coord + n.faixa / 2,
                                    posicao.espacamento, n.coord, 0.5)
            novas.append(replace(nova, eixo=nova.eixo if f.eixo[0][k] <= f.eixo[-1][k] else nova.eixo[::-1],
                                 lado=f.lado, chave=f.chave, parcial=True))
    posicao.faixas = novas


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


def _grupos_por_ponta(nervuras: list) -> list[list]:
    """D-2558: `_grupos` das nervuras de apoio a apoio e, à parte, os das que param no furo. A nervura cortada divide o grupo: a
    distribuição é em passos iguais, e uma faixa por cima dela poria barra dentro do furo."""
    if all(n.pontas == (None, None) for n in nervuras):
        return _grupos(nervuras)
    posicoes = sorted({round(n.coord, 4) for n in nervuras})
    por_ponta: dict = {}
    for n in nervuras:
        por_ponta.setdefault(n.pontas, []).append(n)
    saida = []
    for _p, ns in sorted(por_ponta.items(), key=lambda q: str(q[0])):
        seguidas: list = []
        for n in sorted(ns, key=lambda x: x.coord):
            i = posicoes.index(round(n.coord, 4))
            if not seguidas or i != seguidas[-1][0] + 1:
                seguidas.append([i, []])
            seguidas[-1][0] = i
            seguidas[-1][1].append(n)
        saida += [g for _i, trecho in seguidas for g in _grupos(trecho)]
    return saida


def _reta_da_barra(n: NervuraDim, a: float, b: float, trechos: list, alto: int) -> tuple[float, float, list]:
    """(início, fim, trechos) da barra de baixo da linha `n`: de apoio a apoio (`a`, `b`), ou até a ponta dela (D-2558), com a
    dobra de altura `alto` (cm) na face do furo."""
    if n.pontas == (None, None):
        return a, b, list(trechos)
    inicio, fim = (a if n.pontas[0] is None else n.pontas[0]), (b if n.pontas[1] is None else n.pontas[1])
    pernas = [trechos[2 * i] if n.pontas[i] is None else alto if n.no_furo[i] else 0 for i in (0, 1)]
    return inicio, fim, [pernas[0], am._cm(fim - inicio), pernas[1]]


def _barras_da_faixa(saida: list, n: NervuraDim, arr: Arranjo, papel: str, face: str, a: float, b: float, trechos: list,
                     cobrimento: float, vizinha: bool = False) -> None:
    """D-2552: as barras de `arr` distribuídas na largura da faixa maciça `n`, de a a b, nas posições de `saida`. `vizinha`: há laje antes
    do apoio inicial; na faixa junto da viga a barra desenhada é então outra, para as duas não parecerem um ferro só (D-2640)."""
    d = n.direcao
    larg = n.b_barras or n.faixa
    s = espacamento_na_faixa(larg, arr.n, arr.phi, cobrimento) or larg
    t0 = n.coord - s * (arr.n - 1) / 2

    def na(u, v):
        return (u, v) if d == "x" else (v, u)
    u = a + (0.3 if face == dm.INFERIOR else 0.7) * (b - a)
    rep = n.coord if not n.b_barras or arr.n < 2 else t0 + s * (arr.n // 2 - (1 if vizinha else 0))
    faixa = am.Faixa([na(a, rep), na(b, rep)], na(u, t0), na(u, 2 * n.coord - t0), arr.n, "", d, d,
                     parcial=True, linha_do_pilar=n.tira_do_pilar)
    pos = next((q for q in saida if not q.por_nervura and (q.papel, q.face, q.direcao, q.bitola, q.trechos)
                == (papel, face, d, arr.phi, trechos) and abs(q.espacamento - s) < 1e-6), None)
    if pos is None:
        pos = am.PosicaoLaje(0, papel, face, d, arr.phi, s, list(trechos))
        saida.append(pos)
    pos.faixas.append(faixa)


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
        for n in dim.faixas_macicas(d):                      # D-2552: barras distribuídas na largura da faixa
            na_, nb, tr = _reta_da_barra(n, a, b, trechos, alto)
            _barras_da_faixa(saida, n, n.arranjo, dm.INFERIOR, dm.INFERIOR, na_, nb, tr, cobrimento, bool(apa.vizinha_id))
            if n.negativo is not None:                       # D-2558: barras de cima junto do furo
                dobra = [alto if f else 0 for f in n.no_furo]
                _barras_da_faixa(saida, n, n.negativo, PAPEL_MACICO_NEG, dm.SUPERIOR, na_, nb,
                                 [dobra[0], tr[1], dobra[1]], cobrimento)
        if dim.unidirecional and i == 1:
            break
        for grupo in _grupos_por_ponta([n for n in dim.nervuras[d] if not n.faixa]):
            inicio, fim, reta = _reta_da_barra(grupo[0], a, b, trechos, alto)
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
            meio = 0.5 * (inicio + fim)
            faixa = am.Faixa([pt(inicio, rep), pt(fim, rep)], pt(meio, c0), pt(meio, c1), len(grupo),
                             "", d, d)
            pos = am.PosicaoLaje(0, dm.INFERIOR, dm.INFERIOR, d, arr.phi, dim.secoes[d].intereixo, reta,
                                 [faixa], por_nervura=arr.n)
            igual = next((q for q in saida if (q.direcao, q.bitola, q.trechos, q.por_nervura)
                          == (pos.direcao, pos.bitola, pos.trechos, pos.por_nervura)), None)
            if igual is not None:
                igual.faixas.append(faixa)
            else:
                saida.append(pos)
        phi_baixo = max(n.arranjo.phi for n in dim.nervuras[d])
    return saida
