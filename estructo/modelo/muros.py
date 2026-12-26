"""P.6c1 (D-158): muro de arrimo em L como elemento da planta, lançado como uma viga. Sem Qt e sem cálculo de esforço.

O muro é uma polilinha em planta (`pontos`), a linha de referência, com a seção em L constante ao longo dela. A seção
segue as convenções do MuroCalc (`murocalc/secao.py`, só leitura) para que as posições do P.6c3 saiam com os mesmos
números do app:

- coordenadas da seção: x horizontal apontando para o aterro, y para cima, origem na aresta inferior da base do lado
  sem aterro; `ponta` (a do app) é o x da face livre do fuste; alturas a partir da face inferior da base;
- base [0, B] × [0, h]; fuste de y = h a y = H, face livre vertical em x = a e face do aterro de x = a + t_base (pé) a
  x = a + t_topo (topo): no fuste trapezoidal só a face do aterro inclina (D-08 do app); dente opcional
  [p, p + w] × [−h_dente, 0];
- L-INT: talão sob o aterro (a + t_base < B); L-EXT (divisa): sem talão (a + t_base = B);
- linha de referência da planta (D-22 do app): L-INT na face livre do fuste (x = a); L-EXT na divisa (x = B, a face do
  aterro no pé do fuste);
- `lado_aterro` diz para que lado da linha, no sentido do primeiro para o último ponto, fica o aterro.

O topo do fuste fica na cota da planta menos `dfs` (positivo para baixo, a convenção da viga). As armaduras não são
definidas no modelador (decisão do Eng. Rodrigo de 13/11/2026, D-270, que substitui a opção A da D-158): o Estructo
dimensiona o muro no processamento (P.6c8) e o arranjo (`ArranjoMuro`, Ø em mm e espaçamento em m de cada face) é o
resultado desse dimensionamento, passado ao detalhamento (`aplicacoes/muro.py`, P.6c3) e ao desenho (P.6c4). O tipo
do arranjo fica neste módulo, junto da seção cuja validade ele pressupõe; `validar_arranjo` o confere. Arquivo antigo com
o campo `arranjo` no muro é lido sem erro e o campo descartado.
Integração com o edifício (decisão do Eng. Rodrigo de 13/11/2026, D-270): `integrado` diz se o muro entra no modelo
global. Integrado (o padrão: contenção de subsolo e garagem): entra no pórtico e na grelha e recebe os esforços das
vigas, pilares e lajes apoiados nele (frente de Análise, P.6c9). Não integrado: dimensionado isolado, sem afetar o
pórtico (P.6c8).
Solo e empuxo (P.6c7, D-270 e D-193): os campos de `estructo.modelo.empuxo.Empuxo` (método, γ, γsat, φ', c', δ, q,
nível d'água) com os mesmos nomes e unidades, como sobreposição: None = o do edifício (`Edificio.empuxo`);
`empuxo_efetivo` resolve a herança. Limitação: o NA None no muro é herança, não "sem água"; um muro sem água num
edifício com NA fica para o P.6c8 (pendência registrada no diário do P.6c7). Dois dados do solo de fundação, para a
estabilidade do P.6c8, sem padrão no edifício (None = a informar; o P.6c8 recusa o muro sem eles):
- `tensao_admissivel` (kPa): σadm do solo sob a base (`soil.sigma_adm` do MuroCalc, verificação σmáx ≤ σadm);
- `atrito_base` (rad): o MuroCalc não usa um coeficiente de atrito base-solo, e sim o ângulo φ' do solo de fundação
  (`foundation_soil.phi`), com o atrito tg(k1·φ'), k1 = 2/3 (Das, Principles of Foundation Engineering, 7ª ed., cap. 8;
  `murocalc/estabilidade.py`, `fs_deslizamento`). `atrito_base` é esse φ' do solo de fundação; o fator 2/3 é do cálculo.
Aterro, frente e drenagem (P.6c8c, o resto do trecho do MuroCalc): `inclinacao_aterro` β (rad, terrapleno inclinado,
0 ≤ β ≤ φ' do aterro), `solo_frente` (m, altura do solo à frente, do fundo da base, o `h_front` do app; os parâmetros
dele são os do aterro, como o app no modo σadm), `passivo` (o passivo desse solo entra no deslizamento) e
`drenagem_eficaz` (D-279, decisão do Eng. Rodrigo de 15/11/2026: True, o padrão, porque o escritório sempre detalha
dreno no tardoz, barbacãs e dreno de fundo nos muros de arrimo, e vale o NA informado; False satura o aterro).
Etapas construtivas (P.6c7b, D-193 item 5; contrato com a frente de Análise, S.7g): `etapas` (lista de `EtapaMuro`).
Por padrão a laje trava o topo do muro; o engenheiro marca a etapa em que ela ainda não trava (cortina em balanço
antes da laje), e a Análise calcula cada etapa não travada com o muro em balanço e usa a envoltória. Lista vazia vale
uma etapa única, travada, com a obra pronta. Como as fases do MuroCalc (`murocalc/fases.py`, só leitura), cada etapa
guarda só o que muda nela e o campo None herda da etapa anterior; a primeira herda do muro: a altura do aterro é a
altura útil do fuste (H − h), a sobrecarga e o NA são os do `empuxo_efetivo` e a situação é "Permanente".
`etapas_efetivas` resolve a herança. Limitação (a mesma do P.6c7): o NA None é herança, não "sem água".
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from estructo.modelo.niveis import NivelVinculado

TIPOLOGIAS_MURO = ("L-INT", "L-EXT")
LADOS_ATERRO = ("Esquerdo", "Direito")
EMENDAS_MURO = ("Contínua", "Arranque")
TOL_SECAO = 1e-6           # m: a + t_base = B na divisa, como o `project.validate` do app
# Ø nominais das barras CA-50 (NBR 7480), mm. P.6c5c: sem o fio Ø5 do CA-60, que o ferro do desenho do muro (CA-50,
# `desenho.ferros.BITOLAS["50A"]`) não tem; o dimensionamento já não o escolhe (candidatas do app de 6,3 a 25)
BITOLAS_MURO = (6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0)


# Fundação em estacas (P.6c10, pedido do Eng. Rodrigo de 17/11/2026: «muro com estacas», portado do MuroCalc, item 6.3 e
# 8.34a): estacas em binário, uma linha na frente e outra no tardoz, sob a base (que vira o bloco de coroamento corrido)
TIPOS_ESTACA_MURO = ("Hélice contínua", "Escavada", "Raiz", "Pré-moldada")
FOLGA_ESTACA_BORDA = 0.10      # m, da face da estaca à borda da base (MuroCalc item 8.34a, D-148 do app)
ALTURA_BLOCO_ESTACAS = 0.40    # m, altura inicial da base com estacas (MuroCalc `PILE_CAP_HEIGHT_DEFAULT`, D-148 do app)


@dataclass
class EstacasMuro:
    """Estacas em binário sob a base do muro (`foundation.piles` do MuroCalc). Medidas em m. As duas linhas ficam a
    `FOLGA_ESTACA_BORDA` das bordas da base (`linhas_de_estacas`), como o app deriva x_front e x_back de Ø e B.
    `comprimento`: 12 m, o padrão do escritório para a hélice contínua (D-255, 15/11/2026); só vai ao desenho.
    `compressao` e `horizontal`: capacidades ADMISSÍVEIS por estaca (kN, do projeto geotécnico, NBR 6122:2022; D-54 do
    app); None = não informada (a verificação da estaca fica «Não verificado»). A tração admissível é 70 % da
    compressão (D-219 do app, padrão a confirmar com o projeto geotécnico)."""
    tipo: str = TIPOS_ESTACA_MURO[0]
    diametro: float = 0.30
    espacamento: float = 2.0
    comprimento: float = 12.0
    compressao: float | None = None
    horizontal: float | None = None


def _novo_id() -> str:
    from estructo.modelo.elementos import _novo_id as novo
    return novo()


@dataclass
class BarrasMuro:
    """Uma família de barras do arranjo do dimensionamento: Ø (mm) e espaçamento (m)."""
    diametro: float = 10.0
    espacamento: float = 0.15


@dataclass
class ArranjoMuro:
    """Arranjo das armaduras, resultado do dimensionamento do muro (P.6c8, D-270); não é dado do modelador. Os padrões
    são os do `project.new_reinforcement` do MuroCalc. `dente` None = dente sem armadura. `altura_corte` (m acima do topo da base): as verticais da face do aterro alternam longa e curta,
    a curta cortada nessa altura; None = todas longas. `emenda`: «Contínua» (a vertical desce até a base) ou «Arranque»
    (espera ancorada na base e traspasse)."""
    fuste_aterro: BarrasMuro = field(default_factory=lambda: BarrasMuro(10.0, 0.15))
    fuste_livre: BarrasMuro = field(default_factory=lambda: BarrasMuro(8.0, 0.20))
    base_superior: BarrasMuro = field(default_factory=lambda: BarrasMuro(10.0, 0.15))
    base_inferior: BarrasMuro = field(default_factory=lambda: BarrasMuro(10.0, 0.15))
    distribuicao: BarrasMuro = field(default_factory=lambda: BarrasMuro(6.3, 0.20))
    dente: BarrasMuro | None = None
    altura_corte: float | None = None
    emenda: str = EMENDAS_MURO[0]
    # P.6c10 (bloco sobre estacas, MuroCalc item 6.3b): estribo fechado do bloco e o número de barras do feixe sobre cada
    # estaca na face inferior (mesmo Ø da base inferior); None = muro em fundação direta
    estribo_bloco: BarrasMuro | None = None
    feixe_estaca: int | None = None
    # barras corridas da base do bloco, em cada face, pela viga longitudinal sobre as estacas (D-400); None = a distribuição
    corrida_bloco: BarrasMuro | None = None


SITUACOES_ETAPA = ("Permanente", "Transitória")
NOME_ETAPA_UNICA = "Única"          # a etapa de um muro sem etapas (como o `nome_fase` do MuroCalc)


@dataclass
class CamadaAterro:
    """Camada do aterro (P.6c8c2; `soil.layers` do MuroCalc, item 4.2 dele). As camadas do muro vão de cima para baixo,
    a partir da superfície do aterro da obra pronta (a última etapa), interfaces horizontais; a soma das espessuras é a
    altura desse aterro (conferida no cálculo, que conhece as etapas). Unidades as de `Empuxo`: `espessura` (m), `gama`
    e `gama_sat` (kN/m³; None = o critério `muros_gama_sat`), `phi` (rad, φ' efetivo), `coesao` (kPa, c' efetivo)."""
    espessura: float = 1.0
    gama: float = 18.0
    phi: float = math.radians(30.0)
    coesao: float = 0.0
    gama_sat: float | None = None
    nome: str = ""


@dataclass
class EtapaMuro:
    """Etapa construtiva do muro (P.6c7b, D-193 item 5). None = herda da etapa anterior (a primeira, do muro).
    `altura_aterro` (m): acima do topo da base (face superior da base), de 0 a H − h; `sobrecarga` (kPa): q no aterro;
    `nivel_agua` (m): cota absoluta do NA, no referencial do `Empuxo.nivel_agua`; `situacao`: "Permanente" ou
    "Transitória" (a combinação das ações, NBR 8681). `travado_pela_laje` False: a laje ainda não trava o topo e a
    Análise calcula a etapa com o muro em balanço. O travamento só existe com laje de fato apoiada no muro integrado
    (`Muro.integrado`, modelo global); no muro isolado (P.6c8) o fuste é sempre em balanço, como no MuroCalc, qualquer
    que seja este campo (tratá-lo como apoio no topo seria contra a segurança)."""
    nome: str
    travado_pela_laje: bool = True
    altura_aterro: float | None = None      # m acima do topo da base
    sobrecarga: float | None = None         # kPa
    nivel_agua: float | None = None         # m, cota absoluta
    situacao: str | None = None             # "Permanente" ou "Transitória"


CAMPOS_HERDADOS_ETAPA = ("altura_aterro", "sobrecarga", "nivel_agua", "situacao")


FAMILIAS_ARRANJO = ("fuste_aterro", "fuste_livre", "base_superior", "base_inferior", "distribuicao", "dente",
                    "estribo_bloco", "corrida_bloco")
FAMILIAS_OPCIONAIS = ("dente", "estribo_bloco", "corrida_bloco")


@dataclass
class Muro:
    """Muro de arrimo em L da planta (P.6c1, D-158). Medidas em m; os padrões são os do `project.new_segment` do
    MuroCalc (H = 3,0; t = 0,20; h = 0,30; B = 2,0; a = 0,30)."""
    nome: str = "M1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)   # linha de referência (m, planta)
    lado_aterro: str = LADOS_ATERRO[0]
    tipologia: str = TIPOLOGIAS_MURO[0]
    altura: float = 3.0                 # H: do fundo da base ao topo do fuste
    espessura_topo: float = 0.20        # t_topo
    espessura_base: float = 0.20        # t_base (no pé do fuste); diferente de t_topo = fuste trapezoidal
    altura_base: float = 0.30           # h
    largura_base: float = 2.0           # B
    ponta: float = 0.30                 # a: x da face livre do fuste
    dente: bool = False
    dente_largura: float = 0.30
    dente_altura: float = 0.30
    dente_posicao: float = 0.0          # x da face do dente mais próxima da origem da seção
    dfs: float = 0.0                    # desnível do topo, positivo para baixo da cota da planta (como a viga)
    integrado: bool = True              # D-270: entra no pórtico e na grelha (False = dimensionado isolado)
    fck: float | None = None            # MPa; None = o do edifício
    cobrimento: float | None = None     # m; None = o do edifício em contato com o solo
    # P.6c7: solo e empuxo, sobreposição do `Edificio.empuxo` (None = o do edifício); unidades as de `Empuxo`
    metodo: str | None = None           # "Rankine" ou "Coulomb"
    gama: float | None = None           # kN/m³
    gama_sat: float | None = None       # kN/m³
    phi: float | None = None            # rad (φ' efetivo do aterro)
    coesao: float | None = None         # kPa (c' efetivo)
    delta: float | None = None          # rad (atrito muro-solo, só no Coulomb)
    sobrecarga: float | None = None     # kPa (q no aterro)
    nivel_agua: float | None = None     # m, cota absoluta do NA
    # P.6c7: solo de fundação, para a estabilidade (P.6c8); None = a informar (sem padrão no edifício)
    tensao_admissivel: float | None = None   # kPa (σadm)
    atrito_base: float | None = None    # rad: φ' do solo de fundação; atrito tg(2/3·φ'), Das cap. 8, como o MuroCalc
    # P.6c8c: o resto do trecho do MuroCalc que a estabilidade e o dimensionamento usam (padrões = o cálculo de antes)
    inclinacao_aterro: float = 0.0      # rad: β do terrapleno (0 = horizontal); 0 ≤ β ≤ φ' (Rankine/Coulomb, Das cap. 7)
    solo_frente: float = 0.0            # m: altura do solo à frente da base, do fundo da base (o `h_front` do app)
    passivo: bool = False               # empuxo passivo do solo à frente no deslizamento (reduzido por 2,0, D-31 do app)
    drenagem_eficaz: bool = True        # D-279 (15/11/2026): o padrão do escritório; False = aterro saturado
    camadas: list[CamadaAterro] = field(default_factory=list)   # P.6c8c2: [] = aterro homogêneo (o empuxo efetivo)
    etapas: list[EtapaMuro] = field(default_factory=list)   # P.6c7b: [] = uma etapa única, travada
    # P.6c7d (pedido de 13/11/2026 11h59): níveis do topo do fuste e do fundo da base (cota de assentamento, sem o dente;
    # o mesmo sentido de `altura`) vinculados a um pavimento (`estructo.modelo.niveis`). Definidos, `dfs` (topo) e
    # `altura` (base) passam a ser derivados e acompanham o pavimento. None = `dfs` e `altura` dados, como antes
    nivel_topo: NivelVinculado | None = None
    nivel_base: NivelVinculado | None = None
    estacas: EstacasMuro | None = None  # P.6c10: None = fundação direta (sapata corrida)
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3

    @property
    def trapezoidal(self) -> bool:
        return abs(float(self.espessura_base) - float(self.espessura_topo)) > TOL_SECAO

    @property
    def talao(self) -> float:
        return float(self.largura_base) - float(self.ponta) - float(self.espessura_base)


# ------------------------------------------------------------------------------------------------- seção


def _sem_sobras(pts) -> list[tuple[float, float]]:
    """O polígono sem os pontos repetidos e os colineares."""
    limpo: list[tuple[float, float]] = []
    for p in pts:
        if not limpo or math.dist(p, limpo[-1]) > TOL_SECAO:
            limpo.append(p)
    if len(limpo) > 1 and math.dist(limpo[0], limpo[-1]) <= TOL_SECAO:
        limpo.pop()
    # colineares (ponta 0: (a, hb) e (0, hb) somem na face livre; divisa: (B, hb) e (a + tb, hb) na face do aterro)
    saida: list[tuple[float, float]] = []
    n = len(limpo)
    for i, p in enumerate(limpo):
        o, q = limpo[i - 1], limpo[(i + 1) % n]
        if abs((p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])) > 1e-12:
            saida.append(p)
    return saida


def poligonos_secao(m: Muro) -> dict[str, list[tuple[float, float]]]:
    """{'concreto': base e fuste num polígono só (anti-horário), 'dente': retângulo (se ligado)}, nas coordenadas da
    seção. Pontos repetidos (ponta 0, divisa sem talão) saem."""
    H, tt, tb = float(m.altura), float(m.espessura_topo), float(m.espessura_base)
    hb, B, a = float(m.altura_base), float(m.largura_base), float(m.ponta)
    pts = [(0.0, 0.0), (B, 0.0), (B, hb), (a + tb, hb), (a + tt, H), (a, H), (a, hb), (0.0, hb)]
    out = {"concreto": _sem_sobras(pts)}
    if m.dente:
        p, w, hk = float(m.dente_posicao), float(m.dente_largura), float(m.dente_altura)
        out["dente"] = [(p, -hk), (p + w, -hk), (p + w, 0.0), (p, 0.0)]
    return out


def contorno_secao(m: Muro) -> list[tuple[float, float]]:
    """O contorno da seção num polígono só (anti-horário), com o dente unido à base: o que se desenha (Eng. Rodrigo, 24/12/2026:
    «não crie uma linha separando o dente da base»)."""
    partes = poligonos_secao(m)
    pts = partes["concreto"]
    if "dente" not in partes:
        return pts
    e, d, d_topo, e_topo = partes["dente"]               # o fundo da base é o 1º lado do concreto, de (0, 0) a (B, 0)
    return _sem_sobras([pts[0], e_topo, e, d, d_topo, *pts[1:]])


def _area(pts) -> float:
    n = len(pts)
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))


def area_secao(m: Muro) -> float:
    """m² por metro de muro: base + fuste + dente."""
    return sum(_area(p) for p in poligonos_secao(m).values())


def x_referencia(m: Muro) -> float:
    """x da seção sobre a linha da planta (D-22 do MuroCalc): L-INT na face livre do fuste; L-EXT na divisa."""
    return float(m.largura_base) if m.tipologia == "L-EXT" else float(m.ponta)


def deslocamento_esquerda(m: Muro, x: float) -> float:
    """Distância (m) na normal à esquerda da linha lançada do ponto de abscissa x da seção."""
    s = x - x_referencia(m)
    return s if m.lado_aterro == "Esquerdo" else -s


def cota_do_topo(m: Muro, cota_planta: float) -> float:
    return float(cota_planta) - float(m.dfs)


# ------------------------------------------------------------------------------------------------- planta


def _trechos(pontos) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    pts = [tuple(map(float, p)) for p in pontos]
    return [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > 1e-9]


def comprimento(m: Muro) -> float:
    return sum(math.dist(a, b) for a, b in _trechos(m.pontos))


def paralela(pontos, s: float) -> list[tuple[float, float]]:
    """A polilinha deslocada de s (m) para a esquerda, com os vértices internos na interseção das duas retas
    deslocadas (esquadria, a mesma regra das faces da viga, `solidos.faixas_da_polilinha`)."""
    trechos = _trechos(pontos)
    if not trechos:
        return []
    dirs = []
    for a, b in trechos:
        c = math.dist(a, b)
        dirs.append(((b[0] - a[0]) / c, (b[1] - a[1]) / c))
    nor = [(-d[1], d[0]) for d in dirs]
    p0 = trechos[0][0]
    saida = [(p0[0] + nor[0][0] * s, p0[1] + nor[0][1] * s)]
    for k in range(1, len(trechos)):
        v = trechos[k][0]
        a = (v[0] + nor[k - 1][0] * s, v[1] + nor[k - 1][1] * s)
        b = (v[0] + nor[k][0] * s, v[1] + nor[k][1] * s)
        d, e = dirs[k - 1], dirs[k]
        det = d[0] * e[1] - d[1] * e[0]
        if abs(det) < 1e-12:
            saida.append(a)
        else:
            t = ((b[0] - a[0]) * e[1] - (b[1] - a[1]) * e[0]) / det
            saida.append((a[0] + t * d[0], a[1] + t * d[1]))
    pf = trechos[-1][1]
    saida.append((pf[0] + nor[-1][0] * s, pf[1] + nor[-1][1] * s))
    return saida


def problema_da_linha(m: Muro) -> str | None:
    """Recusa a linha cuja varredura em esquadria não forma um sólido simples (revisão do P.6c1):
    - linha fechada (último ponto no primeiro): o canto do fechamento não teria esquadria; no primeiro corte o anel
      é lançado como dois muros ou mais (hipótese registrada no diário do P.6c1);
    - retorno sobre o próprio trecho (giro de 180°): as faces se sobrepõem;
    - trecho das paralelas extremas (x = 0 e x = B da seção, e o dente) que zera ou inverte de sentido: a esquadria
      passa do trecho seguinte e a malha se autointercepta (o caso da viga cai no retângulo pelo `MITRA_MAXIMA`;
      aqui a largura chega a B, e o sólido não teria sentido).
    Devolve a mensagem do primeiro problema, ou None."""
    trechos = _trechos(m.pontos)
    if not trechos:
        return None
    dirs = []
    for a, b in trechos:
        c = math.dist(a, b)
        dirs.append(((b[0] - a[0]) / c, (b[1] - a[1]) / c))
    for d, e in zip(dirs, dirs[1:]):
        if abs(d[0] * e[1] - d[1] * e[0]) < 1e-9 and d[0] * e[0] + d[1] * e[1] < 0:
            return "a linha do muro volta sobre o próprio trecho"
    if len(trechos) > 1 and math.dist(trechos[0][0], trechos[-1][1]) < 1e-6:
        return "a linha do muro não pode ser fechada; lance o anel em dois muros ou mais"
    xs = [0.0, float(m.largura_base)]
    if m.dente:
        xs += [float(m.dente_posicao), float(m.dente_posicao) + float(m.dente_largura)]
    for x in xs:
        par = paralela(m.pontos, deslocamento_esquerda(m, x))
        for k, (p0, p1) in enumerate(zip(par, par[1:])):
            v = (p1[0] - p0[0], p1[1] - p0[1])
            if v[0] * dirs[k][0] + v[1] * dirs[k][1] <= 1e-6:
                return ("um canto da linha é fechado demais para a largura da base (a face deslocada inverte no "
                        f"trecho {k + 1})")
    return None


def contorno_da_base(m: Muro) -> list[tuple[float, float]]:
    """Projeção da base em planta (de x = 0 a x = B), anti-horária."""
    a = paralela(m.pontos, deslocamento_esquerda(m, 0.0))
    b = paralela(m.pontos, deslocamento_esquerda(m, float(m.largura_base)))
    anel = a + b[::-1]
    return anel if _area(anel) > 0 else anel[::-1]


def faces_do_fuste(m: Muro) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """(face livre, face do aterro no topo) em planta, as linhas que a planta de fôrmas mostra no topo do muro."""
    a = float(m.ponta)
    return (paralela(m.pontos, deslocamento_esquerda(m, a)),
            paralela(m.pontos, deslocamento_esquerda(m, a + float(m.espessura_topo))))


# ------------------------------------------------------------------------------------------------- 3D


def malha(m: Muro, cota_planta: float):
    """[(nome, vértices, triângulos, arestas vivas)], uma peça só, da varredura do contorno da seção pela linha de referência, com
    esquadria nos vértices internos. Triângulos anti-horários vistos de fora."""
    from estructo.geometria.triangulacao import triangular
    topo = cota_do_topo(m, cota_planta)
    z_fundo = topo - float(m.altura)
    sec = contorno_secao(m)
    if len(sec) < 3 or _area(sec) <= 0:
        return []
    linhas = [paralela(m.pontos, deslocamento_esquerda(m, x)) for x, _y in sec]
    nv = len(linhas[0])                      # pontos da polilinha
    if nv < 2:
        return []
    ns = len(sec)
    vert = [(linhas[i][k][0], linhas[i][k][1], z_fundo + sec[i][1]) for k in range(nv) for i in range(ns)]
    idx = lambda k, i: k * ns + i           # noqa: E731
    tris: list[tuple[int, int, int]] = []
    for k in range(nv - 1):
        for i in range(ns):
            j = (i + 1) % ns
            q = (idx(k, i), idx(k + 1, i), idx(k + 1, j), idx(k, j))
            t1, t2 = (q[0], q[1], q[2]), (q[0], q[2], q[3])
            tris += [t1, t2]
    pl, tampa = triangular([(x, y) for x, y in sec])
    # a triangulação devolve os seus pontos (podem vir em outra ordem): volta aos índices da seção
    de_pl = [min(range(ns), key=lambda i, q=q: math.dist(sec[i], q)) for q in pl]
    tampa = [(de_pl[a_], de_pl[b_], de_pl[c_]) for a_, b_, c_ in tampa]
    if _area([sec[i] for i in tampa[0]]) < 0 if tampa else False:
        tampa = [(a_, c_, b_) for a_, b_, c_ in tampa]
    for a_, b_, c_ in tampa:                 # tampas: o início olha para trás, o fim para a frente
        tris += [(idx(0, a_), idx(0, b_), idx(0, c_)), (idx(nv - 1, c_), idx(nv - 1, b_), idx(nv - 1, a_))]
    if volume_da_malha(vert, tris) < 0:      # o aterro à direita espelha a seção: as faces viram para dentro
        tris = [t[::-1] for t in tris]
    ares = [(idx(k, i), idx(k + 1, i)) for k in range(nv - 1) for i in range(ns)]
    ares += [(idx(k, i), idx(k, (i + 1) % ns)) for k in range(nv) for i in range(ns)]
    return [("concreto", vert, tris, ares)]


def volume_da_malha(vert, tris) -> float:
    """Volume do poliedro fechado pelo teorema da divergência: Σ (a · (b × c)) / 6."""
    v = 0.0
    for i, j, k in tris:
        a, b, c = vert[i], vert[j], vert[k]
        v += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return v / 6.0


def volume(m: Muro) -> float:
    """m³ de concreto (base, fuste e dente), da malha com as esquadrias; muro reto: área da seção × comprimento."""
    return sum(volume_da_malha(v, t) for _n, v, t, _a in malha(m, 0.0))


# ------------------------------------------------------------------------------------------------- arquivo e validação


def construir_muro(dados: dict[str, Any], construir) -> Muro:
    """Os pontos viram tuplas (no muro e nas exceções). O campo `arranjo` de arquivo anterior à D-270 (o arranjo era
    informado no modelador) é descartado sem erro: o arranjo agora vem do dimensionamento. P.6c7b: as etapas viram
    `EtapaMuro` pelo construtor estrito (no muro e nas exceções); arquivo anterior sem o campo abre com a lista vazia."""
    from estructo.modelo.elementos import _geometria_do_arquivo
    bruto = _geometria_do_arquivo(dados)
    if isinstance(bruto, dict):
        bruto.pop("arranjo", None)
        bruto = _etapas_do_arquivo(bruto, construir)
        bruto = _camadas_do_arquivo(bruto, construir)               # P.6c8c2: arquivo antigo sem o campo abre igual
        from estructo.modelo.niveis import nivel_do_dicionario       # P.6c7d: arquivo antigo sem os níveis abre igual
        for campo in ("nivel_topo", "nivel_base"):
            if isinstance(bruto.get(campo), dict):
                bruto[campo] = nivel_do_dicionario(bruto[campo], construir, campo)
        if isinstance(bruto.get("estacas"), dict):                  # P.6c10: arquivo antigo sem o campo = direta
            bruto["estacas"] = construir(EstacasMuro, bruto["estacas"], "estacas")
        if isinstance(bruto.get("excecoes"), dict):
            for k, exc in list(bruto["excecoes"].items()):
                if isinstance(exc, dict):
                    exc.pop("arranjo", None)
                    bruto["excecoes"][k] = _camadas_do_arquivo(_etapas_do_arquivo(exc, construir), construir)
    return construir(Muro, bruto, "muro")


def _camadas_do_arquivo(bruto: dict[str, Any], construir) -> dict[str, Any]:
    if isinstance(bruto.get("camadas"), list):
        bruto = dict(bruto)
        bruto["camadas"] = [construir(CamadaAterro, x, f"camadas[{i}]") if isinstance(x, dict) else x
                            for i, x in enumerate(bruto["camadas"])]
    return bruto


def _etapas_do_arquivo(bruto: dict[str, Any], construir) -> dict[str, Any]:
    if isinstance(bruto.get("etapas"), list):
        bruto = dict(bruto)
        bruto["etapas"] = [construir(EtapaMuro, x, f"etapas[{i}]") if isinstance(x, dict) else x
                           for i, x in enumerate(bruto["etapas"])]
    return bruto


def etapa_do_dicionario(dados: Any) -> Any:
    """Dicionário (exceção H.3 lida do arquivo, parâmetro do MCP) vira `EtapaMuro`; campo desconhecido fica como está e
    a validação acusa."""
    from dataclasses import fields as campos
    if isinstance(dados, dict) and "nome" in dados and set(dados) <= {f.name for f in campos(EtapaMuro)}:
        return EtapaMuro(**dados)
    return dados


def construir_arranjo(dados: Any, construir, caminho: str = "arranjo") -> ArranjoMuro:
    """O arranjo e as famílias de barras do JSON (documento de desenho do muro) viram dataclasses."""
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho}: esperado objeto")
    arr = dict(dados)
    for f in FAMILIAS_ARRANJO:
        if isinstance(arr.get(f), dict):
            arr[f] = construir(BarrasMuro, arr[f], f"{caminho}.{f}")
    return construir(ArranjoMuro, arr, caminho)


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positivo(x: Any) -> bool:
    return _finito(x) and x > 0


def validar_muro(m: Muro, base: str) -> list:
    """Linha com dois pontos ou mais e comprimento; medidas positivas; as regras da seção do `project.validate` do
    MuroCalc (t_topo ≤ t_base; h < H; o fuste dentro da base; talão no L-INT e a + t_base = B no L-EXT; dente dentro
    da base). O arranjo das armaduras não é do muro (D-270): `validar_arranjo`."""
    from estructo.modelo import ERRO, Problema
    p: list = []
    nome = m.nome or "Muro"
    pts = m.pontos if isinstance(m.pontos, list) else []
    if len(pts) < 2 or not all(isinstance(q, (tuple, list)) and len(q) == 2 and all(_finito(c) for c in q)
                               for q in pts) or not _trechos(pts):
        p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: a linha do muro precisa de dois pontos distintos ou mais."))
    if m.lado_aterro not in LADOS_ATERRO:
        p.append(Problema(ERRO, f"{base}.lado_aterro", f"{nome}: lado do aterro deve ser Esquerdo ou Direito."))
    if m.tipologia not in TIPOLOGIAS_MURO:
        p.append(Problema(ERRO, f"{base}.tipologia", f"{nome}: tipologia deve ser L-INT ou L-EXT."))
    medidas = ("altura", "espessura_topo", "espessura_base", "altura_base", "largura_base")
    ruins = [c for c in medidas if not _positivo(getattr(m, c))]
    for c in ruins:
        p.append(Problema(ERRO, f"{base}.{c}", f"{nome}: {c.replace('_', ' ')} deve ser número positivo."))
    if not (_finito(m.ponta) and m.ponta >= 0):
        p.append(Problema(ERRO, f"{base}.ponta", f"{nome}: a ponta deve ser número de 0 para cima."))
        ruins.append("ponta")
    if not _finito(m.dfs):
        p.append(Problema(ERRO, f"{base}.dfs", f"{nome}: desnível do topo inválido."))
    if not isinstance(m.integrado, bool):
        p.append(Problema(ERRO, f"{base}.integrado", f"{nome}: integrado ao pórtico deve ser Sim ou Não."))
    if not ruins and m.tipologia in TIPOLOGIAS_MURO:
        H, tt, tb, hb, B, a = (m.altura, m.espessura_topo, m.espessura_base, m.altura_base, m.largura_base, m.ponta)
        if tt > tb + TOL_SECAO:
            p.append(Problema(ERRO, f"{base}.espessura_topo", f"{nome}: o fuste trapezoidal exige espessura no topo menor "
                                                               "ou igual à do pé."))
        if hb >= H - TOL_SECAO:
            p.append(Problema(ERRO, f"{base}.altura_base", f"{nome}: a altura da base deve ser menor que a do muro."))
        if a + tb > B + TOL_SECAO:
            p.append(Problema(ERRO, f"{base}.largura_base", f"{nome}: o fuste sai da base (ponta + espessura no pé = "
                                                             f"{a + tb:.3f} m > B = {B:.3f} m)."))
        elif m.tipologia == "L-INT" and a + tb >= B - TOL_SECAO:
            p.append(Problema(ERRO, f"{base}.largura_base", f"{nome}: o L-INT precisa de talão sob o aterro (ponta + "
                                                             "espessura no pé menor que B)."))
        elif m.tipologia == "L-EXT" and abs(a + tb - B) > TOL_SECAO:
            p.append(Problema(ERRO, f"{base}.ponta", f"{nome}: o L-EXT (divisa) não tem talão: a ponta deve ser "
                                                      f"B − espessura no pé = {B - tb:.3f} m."))
    if m.dente:
        if not (_positivo(m.dente_largura) and _positivo(m.dente_altura) and _finito(m.dente_posicao)
                and m.dente_posicao >= 0):
            p.append(Problema(ERRO, f"{base}.dente_largura", f"{nome}: dente com largura e altura positivas e posição "
                                                              "de 0 para cima."))
        elif _positivo(m.largura_base) and m.dente_posicao + m.dente_largura > m.largura_base + TOL_SECAO:
            p.append(Problema(ERRO, f"{base}.dente_posicao", f"{nome}: o dente sai da base."))
    if not p:   # a seção e a linha válidas: a varredura em esquadria precisa formar um sólido simples
        msg = problema_da_linha(m)
        if msg:
            p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: {msg}."))
    for campo, rotulo in (("fck", "fck"), ("cobrimento", "cobrimento")):
        v = getattr(m, campo)
        if v is not None and not _positivo(v):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser positivo (ou o do edifício)."))
    # P.6c7: a sobreposição do empuxo, com as faixas do edifício (`empuxo.erros_faixas`), campo a campo
    from estructo.modelo.empuxo import erros_faixas
    p.extend(Problema(ERRO, caminho, f"{nome}: {msg[:-1]} (ou vazio = o do edifício).")
             for caminho, msg in erros_faixas(sobreposicao_empuxo(m), base))
    if m.tensao_admissivel is not None and not _positivo(m.tensao_admissivel):
        p.append(Problema(ERRO, f"{base}.tensao_admissivel", f"{nome}: a tensão admissível do solo de fundação deve "
                                                              "ser positiva (ou vazia = a informar)."))
    if m.atrito_base is not None and not (_finito(m.atrito_base) and 0.0 <= m.atrito_base < math.pi / 2):
        p.append(Problema(ERRO, f"{base}.atrito_base", f"{nome}: o φ' do solo de fundação deve estar entre 0° e 90° "
                                                        "(exclusive), ou vazio = a informar."))
    if not (_finito(m.inclinacao_aterro) and 0.0 <= m.inclinacao_aterro < math.radians(50.0)):
        p.append(Problema(ERRO, f"{base}.inclinacao_aterro", f"{nome}: a inclinação β do aterro deve estar entre 0° e "
                                                              "50° (exclusive); o cálculo ainda a limita ao φ' do aterro."))
    if not (_finito(m.solo_frente) and 0.0 <= m.solo_frente <= float(m.altura) + TOL_SECAO):
        p.append(Problema(ERRO, f"{base}.solo_frente", f"{nome}: a altura do solo à frente vai de 0 à altura do muro."))
    for campo in ("passivo", "drenagem_eficaz"):
        if not isinstance(getattr(m, campo), bool):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {campo} deve ser sim ou não."))
    p.extend(validar_camadas(m, base))
    p.extend(validar_etapas(m, base))
    p.extend(validar_estacas(m, base))
    return p


def linhas_de_estacas(m: Muro) -> tuple[float, float] | None:
    """x (m, na seção) dos eixos da linha da frente e da do tardoz: a `FOLGA_ESTACA_BORDA` das bordas da base (MuroCalc
    item 8.34a: x_front = 0,10 + Ø/2 e x_back = B − 0,10 − Ø/2). None sem estacas."""
    e = m.estacas
    if e is None:
        return None
    r = float(e.diametro) / 2.0
    return FOLGA_ESTACA_BORDA + r, float(m.largura_base) - FOLGA_ESTACA_BORDA - r


def validar_estacas(m: Muro, base: str) -> list:
    """Tipo conhecido; Ø, espaçamento e comprimento positivos; espaçamento maior que Ø; as duas linhas na base com
    pelo menos um Ø livre entre as estacas (MuroCalc `project.validate`, bloco piles)."""
    from estructo.modelo import ERRO, Problema
    e = m.estacas
    if e is None:
        return []
    nome = m.nome or "Muro"
    if not isinstance(e, EstacasMuro):
        return [Problema(ERRO, f"{base}.estacas", f"{nome}: estacas inválidas.")]
    p: list = []
    if e.tipo not in TIPOS_ESTACA_MURO:
        p.append(Problema(ERRO, f"{base}.estacas.tipo", f"{nome}: tipo de estaca desconhecido."))
    for campo in ("diametro", "espacamento", "comprimento"):
        if not _positivo(getattr(e, campo)):
            p.append(Problema(ERRO, f"{base}.estacas.{campo}", f"{nome}: {campo} da estaca deve ser positivo."))
    for campo in ("compressao", "horizontal"):
        v = getattr(e, campo)
        if v is not None and not (_positivo(v) or (campo == "horizontal" and v == 0)):
            p.append(Problema(ERRO, f"{base}.estacas.{campo}", f"{nome}: a capacidade admissível ({campo}) da estaca "
                                                                 "deve ser positiva ou não informada."))
    if p:
        return p
    if e.espacamento <= e.diametro + TOL_SECAO:
        p.append(Problema(ERRO, f"{base}.estacas.espacamento", f"{nome}: o espaçamento das estacas deve ser maior que "
                                                                "o diâmetro."))
    if _positivo(m.largura_base):
        xf, xt = linhas_de_estacas(m)
        if xt - xf < 2.0 * e.diametro - TOL_SECAO:
            p.append(Problema(ERRO, f"{base}.estacas.diametro", f"{nome}: a base é estreita para duas linhas de estacas "
                                                                  f"Ø{e.diametro * 100:.0f} (eixos a {xt - xf:.2f} m)."))
    return p


MAX_CAMADAS = 20          # o máximo do app (`project._validate_layers`)


def validar_camadas(m: Muro, base: str) -> list:
    """P.6c8c2: as faixas de cada camada, as do app (`project._validate_layers` do MuroCalc): espessura > 0; γ > 0;
    0 ≤ φ' < 50°; φ' = 0 só com c' > 0; c' ≥ 0; γsat > 10 kN/m³ (γw) e ≥ γ, ou vazio; até 20 camadas; soma até a
    altura útil do fuste (H − h). A soma igual à altura do aterro e β, δ ≤ φ' de cada camada são do cálculo."""
    from estructo.modelo import ERRO, Problema
    nome = m.nome or "Muro"
    if not isinstance(m.camadas, list):
        return [Problema(ERRO, f"{base}.camadas", f"{nome}: camadas do aterro inválidas.")]
    p: list = []
    if len(m.camadas) > MAX_CAMADAS:
        p.append(Problema(ERRO, f"{base}.camadas", f"{nome}: no máximo {MAX_CAMADAS} camadas."))
    soma = 0.0
    for i, c in enumerate(m.camadas):
        bc = f"{base}.camadas[{i}]"
        if not isinstance(c, CamadaAterro):
            p.append(Problema(ERRO, bc, f"{nome}: camada {i + 1} inválida."))
            continue
        rot = f"{nome}, camada {c.nome or i + 1}"
        if not _positivo(c.espessura):
            p.append(Problema(ERRO, f"{bc}.espessura", f"{rot}: a espessura deve ser positiva."))
        else:
            soma += float(c.espessura)
        if not _positivo(c.gama):
            p.append(Problema(ERRO, f"{bc}.gama", f"{rot}: γ deve ser positivo."))
        if not (_finito(c.phi) and 0.0 <= c.phi < math.radians(50.0)):
            p.append(Problema(ERRO, f"{bc}.phi", f"{rot}: φ' deve estar entre 0° e 50° (exclusive)."))
        if not (_finito(c.coesao) and c.coesao >= 0.0):
            p.append(Problema(ERRO, f"{bc}.coesao", f"{rot}: c' deve ser de 0 para cima."))
        elif _finito(c.phi) and c.phi <= 0.0 and c.coesao <= 0.0:
            p.append(Problema(ERRO, f"{bc}.coesao", f"{rot}: solo sem atrito (φ' = 0) precisa de coesão c' positiva."))
        if c.gama_sat is not None and not (_finito(c.gama_sat) and c.gama_sat > 10.0
                                           and (not _positivo(c.gama) or c.gama_sat >= c.gama)):
            p.append(Problema(ERRO, f"{bc}.gama_sat", f"{rot}: γsat deve passar de 10 kN/m³ (γw) e ser ≥ γ, ou "
                                                       "vazio (= o critério)."))
        if not isinstance(c.nome, str):
            p.append(Problema(ERRO, f"{bc}.nome", f"{rot}: o nome da camada deve ser um texto."))
    util = altura_util_fuste(m)
    if util is not None and soma > util + 1e-3:
        p.append(Problema(ERRO, f"{base}.camadas", f"{nome}: a soma das camadas ({soma:.3f} m) passa da altura útil do "
                                                   f"fuste H − h ({util:.3f} m).".replace(".", ",")))
    return p


def validar_etapas(m: Muro, base: str) -> list:
    """P.6c7b: cada etapa com nome não vazio e único no muro; altura do aterro de 0 a H − h (a altura útil do fuste,
    sem conferir quando a seção já tem erro); sobrecarga ≥ 0; NA finito; situação conhecida; travamento Sim ou Não.
    None é herança e não se confere."""
    from estructo.modelo import ERRO, Problema
    nome = m.nome or "Muro"
    if not isinstance(m.etapas, list):
        return [Problema(ERRO, f"{base}.etapas", f"{nome}: etapas construtivas inválidas.")]
    p: list = []
    util = altura_util_fuste(m)
    nomes: list[str] = []
    for i, e in enumerate(m.etapas):
        be = f"{base}.etapas[{i}]"
        if not isinstance(e, EtapaMuro):
            p.append(Problema(ERRO, be, f"{nome}: etapa {i + 1} inválida."))
            continue
        rotulo = f"{nome}, etapa {e.nome or i + 1}"
        if not isinstance(e.nome, str) or not e.nome.strip():
            p.append(Problema(ERRO, f"{be}.nome", f"{nome}: a etapa {i + 1} precisa de nome."))
        elif e.nome.strip() in nomes:
            p.append(Problema(ERRO, f"{be}.nome", f"{nome}: nome de etapa repetido ({e.nome.strip()})."))
        else:
            nomes.append(e.nome.strip())
        if not isinstance(e.travado_pela_laje, bool):
            p.append(Problema(ERRO, f"{be}.travado_pela_laje", f"{rotulo}: travado pela laje deve ser Sim ou Não."))
        if e.altura_aterro is not None and not (
                _finito(e.altura_aterro) and e.altura_aterro >= 0.0
                and (util is None or e.altura_aterro <= util + TOL_SECAO)):
            limite = f"{util:.3f} m".replace(".", ",") if util is not None else "H − h"
            p.append(Problema(ERRO, f"{be}.altura_aterro", f"{rotulo}: a altura do aterro fica de 0 a H − h = "
                                                             f"{limite} (ou vazia = a da etapa anterior)."))
        if e.sobrecarga is not None and not (_finito(e.sobrecarga) and e.sobrecarga >= 0.0):
            p.append(Problema(ERRO, f"{be}.sobrecarga", f"{rotulo}: a sobrecarga deve ser de 0 para cima (kPa), ou "
                                                         "vazia = a da etapa anterior."))
        if e.nivel_agua is not None and not _finito(e.nivel_agua):
            p.append(Problema(ERRO, f"{be}.nivel_agua", f"{rotulo}: o nível d'água deve ser uma cota (m), ou vazio = "
                                                         "o da etapa anterior."))
        if e.situacao is not None and e.situacao not in SITUACOES_ETAPA:
            p.append(Problema(ERRO, f"{be}.situacao", f"{rotulo}: a situação deve ser Permanente ou Transitória, ou "
                                                       "vazia = a da etapa anterior."))
    return p


# ------------------------------------------------------------------------------------------------- etapas (P.6c7b)


def altura_util_fuste(m: Muro) -> float | None:
    """H − h (m): do topo da base ao topo do fuste; None com a seção inválida."""
    if _positivo(m.altura) and _positivo(m.altura_base) and m.altura > m.altura_base:
        return float(m.altura) - float(m.altura_base)
    return None


def etapas_efetivas(edificio, m: Muro) -> list[EtapaMuro]:
    """As etapas do muro com tudo resolvido (nenhum campo None, salvo o NA "sem água" herdado do empuxo), cópias.

    Herança (como `murocalc/fases.py`, `valores`): o campo None de uma etapa vale o da etapa anterior já resolvida; a
    primeira etapa parte do muro: altura do aterro = H − h (`altura_util_fuste`), sobrecarga e NA do
    `empuxo_efetivo(edificio, m)` e situação "Permanente". `travado_pela_laje` e o nome não herdam. Lista vazia: uma
    etapa só, "Única", travada pela laje, com esses valores do muro."""
    ef = empuxo_efetivo(edificio, m)
    anterior = EtapaMuro(NOME_ETAPA_UNICA, True, altura_util_fuste(m), ef.sobrecarga, ef.nivel_agua,
                         SITUACOES_ETAPA[0])
    if not m.etapas:
        return [anterior]
    saida: list[EtapaMuro] = []
    for e in m.etapas:
        atual = EtapaMuro(e.nome, e.travado_pela_laje,
                          **{c: getattr(e, c) if getattr(e, c) is not None else getattr(anterior, c)
                             for c in CAMPOS_HERDADOS_ETAPA})
        saida.append(atual)
        anterior = atual
    return saida


# ------------------------------------------------------------------------------------------------- solo e empuxo (P.6c7)


def sobreposicao_empuxo(m: Muro) -> dict[str, Any]:
    """Os campos do empuxo que o muro sobrepõe (os não None)."""
    from estructo.modelo.empuxo import CAMPOS_EMPUXO
    return {c: getattr(m, c) for c in CAMPOS_EMPUXO if getattr(m, c, None) is not None}


def empuxo_efetivo(edificio, m: Muro, projeto=None):
    """O `Empuxo` deste muro: o do edifício com os campos que o muro sobrepõe (None = o do edifício). Cópia: mexer no
    resultado não muda nem o edifício nem o muro.

    P.6c7c (D-271): γsat vazio no muro e no edifício vale o critério `muros_gama_sat` no escopo do muro (elemento),
    do edifício ou do escritório, lido em `projeto.criterios`; sem `projeto`, o padrão do catálogo (20 kN/m³). O
    resultado nunca tem γsat None. A chamada com dois argumentos continua valendo (frente de Análise)."""
    import copy
    from dataclasses import replace
    from estructo.modelo.empuxo import Empuxo, gama_sat_do_criterio
    base = getattr(edificio, "empuxo", None)
    base = copy.deepcopy(base) if isinstance(base, Empuxo) else Empuxo()
    ef = replace(base, **sobreposicao_empuxo(m))
    if ef.gama_sat is None:
        ef.gama_sat = gama_sat_do_criterio(projeto, edificio, getattr(m, "id", None))
    return ef


def validar_empuxo_do_muro(edificio, m: Muro, base: str, projeto=None) -> list:
    """As relações entre campos (γsat ≥ γ, δ ≤ φ') no empuxo efetivo, quando o muro sobrepõe algum campo e tanto a
    sobreposição quanto o empuxo do edifício são válidos por si (os erros deles já saem em `validar_muro` e na
    validação do edifício). γsat vazio entra resolvido pelo critério (P.6c7c), com `projeto` quando houver."""
    from estructo.modelo import ERRO, Problema
    from estructo.modelo.empuxo import Empuxo, erros_faixas, gama_sat_do_criterio, validar_empuxo
    proprios = sobreposicao_empuxo(m)
    do_edificio = getattr(edificio, "empuxo", None)
    gsat_edificio = gama_sat_do_criterio(projeto, edificio)
    # o critério sobrescrito no próprio muro (escopo elemento) também muda o γsat efetivo, sem campo sobreposto
    criterio_no_muro = (isinstance(do_edificio, Empuxo) and do_edificio.gama_sat is None and m.gama_sat is None
                        and gama_sat_do_criterio(projeto, edificio, getattr(m, "id", None)) != gsat_edificio)
    if ((not proprios and not criterio_no_muro) or not isinstance(do_edificio, Empuxo)
            or validar_empuxo(do_edificio, gama_sat=gsat_edificio)
            or erros_faixas(proprios)):
        return []
    nome = m.nome or "Muro"
    return [Problema(ERRO, caminho, f"{nome}: {msg[:-1]} (com os valores herdados do edifício).")
            for caminho, msg in validar_empuxo(empuxo_efetivo(edificio, m, projeto), base)]


def aviso_sobrecarga_do_muro(edificio, m: Muro, base: str, projeto=None) -> list:
    """D-450: AVISO quando o q efetivo do muro (o do edifício ou o sobreposto) fica abaixo do critério
    `muros_sobrecarga_minima` (20 kPa). Só aviso: o engenheiro pode justificar um valor menor."""
    from estructo.modelo import AVISO, Problema
    from estructo.modelo.empuxo import sobrecarga_minima
    from estructo.unidades import KN_POR_TF
    q = m.sobrecarga if getattr(m, "sobrecarga", None) is not None else getattr(
        getattr(edificio, "empuxo", None), "sobrecarga", None)
    if not isinstance(q, (int, float)) or isinstance(q, bool) or not math.isfinite(q) or q < 0:
        return []                       # o erro de faixa já sai na validação
    minimo = sobrecarga_minima(projeto, edificio, getattr(m, "id", None))
    if q >= minimo - 1e-9:
        return []
    caminho = f"{base}.sobrecarga" if getattr(m, "sobrecarga", None) is not None else f"{base.split('.pavimentos')[0]}.empuxo.sobrecarga"
    return [Problema(AVISO, caminho, f"{m.nome or 'Muro'}: sobrecarga no aterro q = {f'{q / KN_POR_TF:.2f}'.replace('.', ',')} tf/m² "
                                     f"({q:.0f} kPa), abaixo do mínimo de {f'{minimo / KN_POR_TF:.2f}'.replace('.', ',')} tf/m² "
                                     f"({minimo:.0f} kPa) dos critérios (D-450).")]


def validar_arranjo(arr: ArranjoMuro, m: Muro | None = None, base: str = "arranjo", nome: str | None = None) -> list:
    """Arranjo do dimensionamento (D-270) usado no detalhamento: Ø da NBR 7480 e espaçamento positivo em cada família
    (o dente pode ficar sem armadura); emenda conhecida; corte das verticais curtas acima do topo da base e abaixo do
    topo do muro `m` (sem o muro, só positivo). `nome`: o do muro nas mensagens (padrão: o de `m`)."""
    from estructo.modelo import ERRO, Problema
    p: list = []
    nome = nome or (getattr(m, "nome", "") if m is not None else "") or "Muro"
    if not isinstance(arr, ArranjoMuro):
        return [Problema(ERRO, base, f"{nome}: arranjo das armaduras inválido.")]
    for f in FAMILIAS_ARRANJO:
        b = getattr(arr, f)
        if b is None and f in FAMILIAS_OPCIONAIS:
            continue
        if isinstance(b, BarrasMuro) and b.diametro == 5.0:
            p.append(Problema(ERRO, f"{base}.{f}", f"{nome}: {f.replace('_', ' ')} com a bitola Ø5, que o muro "
                                                            "(CA-50) não usa; a menor é Ø6,3."))
        elif not isinstance(b, BarrasMuro) or b.diametro not in BITOLAS_MURO or not _positivo(b.espacamento):
            p.append(Problema(ERRO, f"{base}.{f}", f"{nome}: {f.replace('_', ' ')} com Ø da NBR 7480 e "
                                                            "espaçamento positivo."))
    if arr.feixe_estaca is not None and not (isinstance(arr.feixe_estaca, int) and arr.feixe_estaca >= 1):
        p.append(Problema(ERRO, f"{base}.feixe_estaca", f"{nome}: o feixe sobre a estaca tem uma barra ou mais."))
    if arr.emenda not in EMENDAS_MURO:
        p.append(Problema(ERRO, f"{base}.emenda", f"{nome}: emenda deve ser Contínua ou Arranque."))
    if arr.altura_corte is not None:
        livre = ((m.altura - m.altura_base) if m is not None and _positivo(m.altura) and _positivo(m.altura_base)
                 else None)
        if not _positivo(arr.altura_corte) or (livre is not None and arr.altura_corte >= livre - TOL_SECAO):
            p.append(Problema(ERRO, f"{base}.altura_corte", f"{nome}: a altura de corte das barras curtas fica "
                                                                     "entre o topo da base e o topo do muro."))
    return p
