"""Tabelas dos métodos semiempíricos e da NBR 6122 usadas no cálculo (valores padrão).

Todos os valores podem ser alterados pelo usuário na página "Critérios"; o objeto `Parametros`
guarda a versão em uso e é gravado no arquivo de projeto (.json).
"""

import math
from copy import deepcopy
from dataclasses import asdict, dataclass, field

VERSAO = "1.0.1"
KN_POR_TF = 9.80665

# Grupos de solo de Décourt-Quaresma (coeficiente C) e grupos de α/β (Décourt, 1996)
GRUPOS_C = {
    "argila": "Argila",
    "silte_argiloso": "Silte argiloso (alteração de rocha)",
    "silte_arenoso": "Silte arenoso (alteração de rocha)",
    "areia": "Areia",
}
GRUPO_ALFA_BETA = {"argila": "argilas", "silte_argiloso": "intermediarios",
                   "silte_arenoso": "intermediarios", "areia": "areias"}
ROTULO_GRUPO_AB = {"argilas": "Argilas", "intermediarios": "Solos intermediários",
                   "areias": "Areias"}

# Aoki-Velloso (1975): K (MPa) e α (%) por tipo de solo, e grupo usado em Décourt-Quaresma
SOLOS_PADRAO = {
    "Areia":                   {"K": 1.00, "alfa": 1.4, "grupo": "areia"},
    "Areia siltosa":           {"K": 0.80, "alfa": 2.0, "grupo": "areia"},
    "Areia siltoargilosa":     {"K": 0.70, "alfa": 2.4, "grupo": "areia"},
    "Areia argilosa":          {"K": 0.60, "alfa": 3.0, "grupo": "areia"},
    "Areia argilossiltosa":    {"K": 0.50, "alfa": 2.8, "grupo": "areia"},
    "Silte":                   {"K": 0.40, "alfa": 3.0, "grupo": "silte_argiloso"},
    "Silte arenoso":           {"K": 0.55, "alfa": 2.2, "grupo": "silte_arenoso"},
    "Silte arenoargiloso":     {"K": 0.45, "alfa": 2.8, "grupo": "silte_arenoso"},
    "Silte argiloso":          {"K": 0.23, "alfa": 3.4, "grupo": "silte_argiloso"},
    "Silte argiloarenoso":     {"K": 0.25, "alfa": 3.0, "grupo": "silte_argiloso"},
    "Argila":                  {"K": 0.20, "alfa": 6.0, "grupo": "argila"},
    "Argila arenosa":          {"K": 0.35, "alfa": 2.4, "grupo": "argila"},
    "Argila arenossiltosa":    {"K": 0.30, "alfa": 2.8, "grupo": "argila"},
    "Argila siltosa":          {"K": 0.22, "alfa": 4.0, "grupo": "argila"},
    "Argila siltoarenosa":     {"K": 0.33, "alfa": 3.0, "grupo": "argila"},
}
SOLOS = list(SOLOS_PADRAO)

# Rocha: fora do domínio dos métodos semiempíricos de SPT. Com a ponta em rocha, a ponta é
# calculada pelos próprios métodos com N = Nmáx e os coeficientes de um solo equivalente
# (Décourt-Quaresma já tem as classes "silte arenoso/argiloso (alteração de rocha)"): rocha
# alterada → silte arenoso; rocha sã → areia (os maiores K e C das tabelas). O atrito no trecho
# embutido na rocha é desprezado. Cada tipo de estaca tem a sua executabilidade em rocha
# (tipos[t]["em_rocha_alterada"], ["em_rocha_sa"]).
ROCHA_ALTERADA, ROCHA_SA = "Rocha alterada", "Rocha sã"
ROCHAS = [ROCHA_ALTERADA, ROCHA_SA]
TIPOS_CAMADA = SOLOS + ROCHAS          # opções do tipo de camada nas tabelas de sondagem
ROCHA_EQUIVALENTE_PADRAO = {ROCHA_ALTERADA: "Silte arenoso", ROCHA_SA: "Areia"}

# Blocos típicos para o efeito de grupo: posições das estacas em unidades do espaçamento s
# entre eixos de estacas vizinhas (x para a direita, y para cima)
_R2, _R3 = 2 ** 0.5 / 2, 3 ** 0.5 / 2
ISOLADA = "1"
ARRANJOS = {
    ISOLADA: ("Estaca isolada", [(0, 0)]),
    "2": ("2 estacas em linha", [(0, 0), (1, 0)]),
    "3": ("3 estacas em triângulo", [(0, 0), (1, 0), (0.5, _R3)]),
    "4": ("4 estacas em quadrado (2×2)", [(0, 0), (1, 0), (0, 1), (1, 1)]),
    "5": ("5 estacas: 4 nos cantos + 1 central",
          [(-_R2, -_R2), (_R2, -_R2), (-_R2, _R2), (_R2, _R2), (0, 0)]),
    "6": ("6 estacas (2×3)", [(x, y) for y in range(2) for x in range(3)]),
    "7": ("7 estacas: hexágono + 1 central",
          [(0, 0), *((round(math.cos(math.radians(a)), 12), round(math.sin(math.radians(a)), 12))
                     for a in range(0, 360, 60))]),
    "8": ("8 estacas (2×4)", [(x, y) for y in range(2) for x in range(4)]),
    "9": ("9 estacas (3×3)", [(x, y) for y in range(3) for x in range(3)]),
}


def arranjo_filas(filas: int, por_fila: int) -> str:
    """Chave do bloco de `filas` filas de `por_fila` estacas (malha retangular, Blocos e
    reações): a do bloco típico de ARRANJOS quando há um igual, senão "filas:FxN"."""
    unitarias = [(x, y) for y in range(filas) for x in range(por_fila)]
    return next((k for k, (_, pos) in ARRANJOS.items() if pos == unitarias),
                f"filas:{filas}x{por_fila}")


def posicoes_arranjo(chave: str) -> list[tuple[float, float]]:
    """Posições (em unidades de s) do bloco típico ou do bloco em filas "filas:FxN"."""
    if chave in ARRANJOS:
        return ARRANJOS[chave][1]
    if chave.startswith("filas:"):
        filas, por_fila = (int(v) for v in chave[6:].split("x"))
        return [(x, y) for y in range(filas) for x in range(por_fila)]
    raise KeyError(chave)

# Décourt-Quaresma (1978): coeficiente C (kPa)
C_PADRAO = {"argila": 120.0, "silte_argiloso": 200.0, "silte_arenoso": 250.0, "areia": 400.0}

AOKI, DECOURT, TEIXEIRA = "Aoki-Velloso", "Décourt-Quaresma", "Teixeira"

# Teixeira (1996), valores de Cintra & Aoki (2010): R = α·Np·Ap + β·Nl·U·L, para 4 < N < 40.
# α (kPa) por solo e grupo de estaca; β (kPa) só pelo grupo de estaca.
GRUPOS_TX = {"pre_moldada": "Pré-moldada", "franki": "Franki",
             "escavada": "Escavada a céu aberto", "raiz": "Raiz"}
SOLOS_TX = ["Argila siltosa", "Silte argiloso", "Argila arenosa", "Silte arenoso",
            "Areia argilosa", "Areia siltosa", "Areia", "Areia com pedregulhos"]
_ALFA_TX = ((110, 100, 100, 100), (160, 120, 110, 110), (210, 160, 130, 140),
            (260, 210, 160, 160), (300, 240, 200, 190), (360, 300, 240, 220),
            (400, 340, 270, 260), (440, 380, 310, 290))
ALFA_TX_PADRAO = {s: dict(zip(GRUPOS_TX, map(float, v))) for s, v in zip(SOLOS_TX, _ALFA_TX)}
BETA_TX_PADRAO = {"pre_moldada": 4.0, "franki": 5.0, "escavada": 4.0, "raiz": 6.0}
# os 15 solos de Aoki-Velloso nos 8 de Teixeira: pela fração principal e a secundária mais
# próxima; na dúvida, o de menor α (a favor da segurança)
SOLO_TX_PADRAO = {
    "Areia": "Areia", "Areia siltosa": "Areia siltosa", "Areia siltoargilosa": "Areia siltosa",
    "Areia argilosa": "Areia argilosa", "Areia argilossiltosa": "Areia argilosa",
    "Silte": "Silte argiloso", "Silte arenoso": "Silte arenoso",
    "Silte arenoargiloso": "Silte arenoso", "Silte argiloso": "Silte argiloso",
    "Silte argiloarenoso": "Silte argiloso", "Argila": "Argila siltosa",
    "Argila arenosa": "Argila arenosa", "Argila arenossiltosa": "Argila arenosa",
    "Argila siltosa": "Argila siltosa", "Argila siltoarenosa": "Argila siltosa",
}

# Tipos de estaca
HELICE, ESC_SECO, ESC_FLUIDO, RAIZ, STRAUSS, FRANKI, PM_QUADRADA, PM_CIRCULAR = (
    "helice", "escavada_seco", "escavada_fluido", "raiz", "strauss", "franki", "pm_quadrada",
    "pm_circular")
NOME_TIPO = {
    HELICE: "Hélice contínua",
    ESC_SECO: "Escavada sem fluido estabilizante",
    ESC_FLUIDO: "Escavada com fluido estabilizante",
    RAIZ: "Estaca raiz",
    STRAUSS: "Estaca Strauss",
    FRANKI: "Estaca Franki (fuste apiloado)",
    PM_QUADRADA: "Pré-moldada de concreto — quadrada",
    PM_CIRCULAR: "Pré-moldada de concreto — circular",
}
TIPOS = list(NOME_TIPO)
PRE_MOLDADAS = (PM_QUADRADA, PM_CIRCULAR)
# NBR 6122:2022, 8.2.1.2: tipos em que a limitação da ponta (Rp ≤ Rl; Rp = 0 sem contato
# garantido) é obrigatória, qualquer que seja a marcação nos Parâmetros
PONTA_NBR = (HELICE, ESC_FLUIDO)
# escavadas com e sem fluido: por padrão a resistência de ponta não é considerada (Rp = 0)
ESCAVADAS = (ESC_SECO, ESC_FLUIDO)
QUADRADAS = (PM_QUADRADA,)


def _tipo(F1, F2, f1_auto, a, b, limite_ponta, fck, gc, gf, sigma_lim, arm):
    return {"F1": F1, "F2": F2, "F1_auto": f1_auto,
            # Décourt (1996): α (ponta) e β (atrito) para argilas / intermediários / areias
            "alfa_argilas": a[0], "alfa_intermediarios": a[1], "alfa_areias": a[2],
            "beta_argilas": b[0], "beta_intermediarios": b[1], "beta_areias": b[2],
            # NBR 6122:2022, 8.2.1.2: Rp ≤ Rl e Padm = (Rp + Rl)/2; Rp = 0 sem contato da
            # ponta garantido. Obrigatório na hélice e na escavada com fluido (PONTA_NBR);
            # nos demais tipos marcados, extensão a favor da segurança
            "limite_ponta": limite_ponta,
            # NBR 6122:2022, Tabela 4 (moldadas in loco): classe do concreto e γc para as
            # classes de agressividade I e II / NBR 6118 (pré-moldadas)
            "fck": fck, "gama_c": gc, "gama_f": gf, "gama_s": 1.15, "fyk": 500.0,
            "sigma_lim": sigma_lim,
            # NBR 6122, Tabela 4: armadura mínima (% de Ac), comprimento útil mínimo (m, com o
            # trecho de ligação com o bloco) e armadura em todo o comprimento
            "taxa_arm_min": arm[0], "comp_arm_min": arm[1], "arm_integral": arm[2]}


# F1/F2: Cintra & Aoki (2010); Strauss como escavada (os F1/F2 de Monteiro, 1997 — 4,2/3,9 —
# valem só com a tabela de K e α do próprio Monteiro; com os K e α de Aoki-Velloso, o atrito
# ficava 54 % maior que o da escavada). α/β: Décourt (1996); Strauss como
# escavada e Franki como cravada (α = β = 1). Estrutural e armadura: NBR 6122:2022, Tabela 4
# (classes de agressividade I e II; a linha das classes III e IV em TABELA4_CAA34).
# sigma_lim = 0: estaca armada em todo o comprimento (sem limite de tensão para dispensar armadura)
TIPOS_PADRAO = {
    HELICE:      _tipo(2.0, 4.0, False, (0.30, 0.30, 0.30), (1.00, 1.00, 1.00), True,
                       30.0, 2.7, 1.4, 6.0, (0.4, 4.0, False)),
    ESC_SECO:    _tipo(3.0, 6.0, False, (0.85, 0.60, 0.50), (0.80, 0.65, 0.50), True,
                       25.0, 3.1, 1.4, 5.0, (0.4, 2.0, False)),
    ESC_FLUIDO:  _tipo(3.0, 6.0, False, (0.85, 0.60, 0.50), (0.90, 0.75, 0.60), True,
                       30.0, 2.7, 1.4, 6.0, (0.4, 4.0, False)),
    RAIZ:        _tipo(2.0, 4.0, False, (0.85, 0.60, 0.50), (1.50, 1.50, 1.50), False,
                       20.0, 1.6, 1.4, 0.0, (0.4, 0.0, True)),
    STRAUSS:     _tipo(3.0, 6.0, False, (0.85, 0.60, 0.50), (0.80, 0.65, 0.50), True,
                       20.0, 2.5, 1.4, 5.0, (0.4, 2.0, False)),
    FRANKI:      _tipo(2.5, 5.0, False, (1.0, 1.0, 1.0), (1.0, 1.0, 1.0), False,
                       20.0, 1.8, 1.4, 0.0, (0.4, 0.0, True)),
    PM_QUADRADA: _tipo(1.0 + 0.25 / 0.80, 2 * (1.0 + 0.25 / 0.80), True, (1.0, 1.0, 1.0),
                       (1.0, 1.0, 1.0), False, 35.0, 1.4, 1.4, 0.0, (0.0, 0.0, True)),
    PM_CIRCULAR: _tipo(1.0 + 0.25 / 0.80, 2 * (1.0 + 0.25 / 0.80), True, (1.0, 1.0, 1.0),
                       (1.0, 1.0, 1.0), False, 35.0, 1.4, 1.4, 0.0, (0.0, 0.0, True)),
}

# NBR 6122:2022, Tabela 4: linha das classes de agressividade III e IV (C40), quando difere:
# com concreto C40 ou superior, vale o menor fcd entre as duas linhas (a favor da segurança).
TABELA4_CAA34 = {HELICE: (40.0, 3.6), ESC_SECO: (40.0, 5.0), ESC_FLUIDO: (40.0, 3.6)}
for _t, (_f, _g) in TABELA4_CAA34.items():
    TIPOS_PADRAO[_t]["fck_caa34"], TIPOS_PADRAO[_t]["gama_c_caa34"] = _f, _g
# Valores da NBR 6122:2010 (fck máximo de projeto, γc, taxa de armadura) gravados por versões
# antigas: ao abrir um projeto, são trocados pelos da 2022 (Parametros.de_dict)
TABELA4_2010 = {HELICE: (20.0, 1.8, 0.5), ESC_SECO: (15.0, 1.9, 0.4), ESC_FLUIDO: (20.0, 1.8, 0.4),
                STRAUSS: (15.0, 1.9, 0.4), RAIZ: (20.0, 1.6, 0.5)}

# fck mínimo do concreto (MPa), usado como padrão do fck informado. No dimensionamento vale
# mín(fck informado; classe da NBR 6122:2022, Tabela 4) para as moldadas in loco.
FCK_MIN = {HELICE: 30.0, ESC_SECO: 25.0, ESC_FLUIDO: 30.0, RAIZ: 20.0, STRAUSS: 20.0,
           FRANKI: 20.0, PM_QUADRADA: 35.0, PM_CIRCULAR: 35.0}
for _t, _v in FCK_MIN.items():
    TIPOS_PADRAO[_t]["fck_min"] = _v

# Execução com a ponta abaixo do nível d'água: escavada sem fluido (sem revestimento nem fluido,
# o furo não se mantém e a concretagem não é a seco) e Strauss (risco de estrangulamento do
# fuste e de concreto lavado) não são executáveis; o cálculo fica bloqueado.
for _t in TIPOS_PADRAO:
    TIPOS_PADRAO[_t]["abaixo_na"] = _t not in (ESC_SECO, STRAUSS)
    # geometria mínima (trava do cálculo): Ø ≥ 20 cm, exceto nas pré-moldadas; comprimento
    # ≥ 2 m na escavada sem fluido e ≥ 4 m nas demais
    TIPOS_PADRAO[_t]["d_min_cm"] = 0.0 if _t in PRE_MOLDADAS else 20.0
    TIPOS_PADRAO[_t]["comp_min_m"] = 2.0 if _t == ESC_SECO else 4.0

# NBR 6122:2022, anexos de execução: não executar estacas a menos de k diâmetros de outra em
# intervalo inferior a 12 h (k, anexo); Franki e pré-moldadas não têm essa regra
EXECUCAO_12H = {STRAUSS: (5, "G"), ESC_SECO: (3, "I"), ESC_FLUIDO: (5, "J"), RAIZ: (5, "K"),
                HELICE: (5, "N")}

# Execução em rocha (a ponta só pode penetrar na rocha nos tipos executáveis; apoiar a ponta
# no topo da rocha é sempre possível): só a raiz embute em rocha sã — é o único tipo com
# procedimento de embutimento em rocha na NBR 6122:2022 (Anexo K, K.3.2); a escavada com fluido
# tem ponta em rocha (Anexo J, J.3.3) e atravessa rocha alterada, como a hélice contínua;
# escavada sem fluido, Strauss, Franki e pré-moldadas (nega no topo), em nenhuma. Editáveis
# nos Parâmetros.
_ROCHA = {HELICE: (True, False), ESC_SECO: (False, False), ESC_FLUIDO: (True, False),
          RAIZ: (True, True), STRAUSS: (False, False), FRANKI: (False, False),
          PM_QUADRADA: (False, False), PM_CIRCULAR: (False, False)}
# NSPT na ponta a partir do qual a execução deve ser confirmada (limite prático do equipamento
# ou nega da cravação; 0 = sem verificação) — usado só em alertas da auditoria
_N_EXEC = {HELICE: 50.0, PM_QUADRADA: 40.0, PM_CIRCULAR: 40.0, FRANKI: 40.0, STRAUSS: 30.0,
           ESC_SECO: 30.0}
for _t, (_alt, _sa) in _ROCHA.items():
    TIPOS_PADRAO[_t]["em_rocha_alterada"] = _alt
    TIPOS_PADRAO[_t]["em_rocha_sa"] = _sa
    TIPOS_PADRAO[_t]["n_exec"] = _N_EXEC.get(_t, 0.0)

# Teixeira: grupo de cada tipo de estaca (colunas de α e β). O método original não contempla
# hélice contínua, escavada com fluido nem Strauss: adotam-se os valores de escavada. Nas
# escavadas, Teixeira recomenda também Padm = Rp/4 + Rl/1,5 (fs_parcial_tx).
_GRUPO_TIPO_TX = {HELICE: "escavada", ESC_SECO: "escavada", ESC_FLUIDO: "escavada",
                  RAIZ: "raiz", STRAUSS: "escavada", FRANKI: "franki",
                  PM_QUADRADA: "pre_moldada", PM_CIRCULAR: "pre_moldada"}
for _t, _g in _GRUPO_TIPO_TX.items():
    TIPOS_PADRAO[_t]["grupo_tx"] = _g
    TIPOS_PADRAO[_t]["fs_parcial_tx"] = _g == "escavada"
for _s in SOLOS_PADRAO:
    SOLOS_PADRAO[_s]["teixeira"] = SOLO_TX_PADRAO[_s]

# Estaca sob carga transversal (Winkler): kh = m·z·(largura × espessura), m em tf/m⁴,
# interpolado pelo NSPT dentro da faixa; faixa sem limite superior usa a média de m.
# Variação linear: z = distância do nó ao topo da estaca; constante: z = 1 m.
ARGILOSO, ARENOSO = "argiloso", "arenoso"
MOLAS_PADRAO = [
    {"solo": ARGILOSO, "spt_min": 0, "spt_max": 0, "m_min": 0, "m_max": 50, "linear": True},
    {"solo": ARGILOSO, "spt_min": 0, "spt_max": 2, "m_min": 50, "m_max": 100, "linear": True},
    {"solo": ARGILOSO, "spt_min": 2, "spt_max": 4, "m_min": 100, "m_max": 200, "linear": True},
    {"solo": ARGILOSO, "spt_min": 4, "spt_max": 8, "m_min": 200, "m_max": 400, "linear": False},
    {"solo": ARGILOSO, "spt_min": 8, "spt_max": 15, "m_min": 400, "m_max": 600, "linear": False},
    {"solo": ARGILOSO, "spt_min": 15, "spt_max": 30, "m_min": 600, "m_max": 800,
     "linear": False},
    {"solo": ARGILOSO, "spt_min": 30, "spt_max": None, "m_min": 800, "m_max": 1000,
     "linear": False},
    {"solo": ARENOSO, "spt_min": 0, "spt_max": 4, "m_min": 100, "m_max": 200, "linear": True},
    {"solo": ARENOSO, "spt_min": 5, "spt_max": 10, "m_min": 200, "m_max": 400, "linear": True},
    {"solo": ARENOSO, "spt_min": 10, "spt_max": 30, "m_min": 400, "m_max": 600, "linear": True},
    {"solo": ARENOSO, "spt_min": 30, "spt_max": 50, "m_min": 600, "m_max": 1000, "linear": True},
    {"solo": ARENOSO, "spt_min": 50, "spt_max": None, "m_min": 1000, "m_max": 2000,
     "linear": True},
]
# Recalque (Aoki & Lopes): módulo de elasticidade do solo Es = α·K·N (Cintra & Aoki, 2010), com
# o K de Aoki-Velloso do solo (MPa) e α pelo tipo de estaca: 6 nas cravadas, 4 na hélice
# contínua e 3 nas escavadas (raiz e Strauss como escavadas). Coeficiente de Poisson por classe.
ALFA_ES_PADRAO = {"cravada": 6.0, "helice": 4.0, "escavada": 3.0}
GRUPO_ES = {PM_QUADRADA: "cravada", PM_CIRCULAR: "cravada", FRANKI: "cravada", HELICE: "helice",
            ESC_SECO: "escavada", ESC_FLUIDO: "escavada", STRAUSS: "escavada", RAIZ: "escavada"}
ROTULO_GRUPO_ES = {"cravada": "Cravadas", "helice": "Hélice contínua", "escavada": "Escavadas"}
NU_PADRAO = {"argiloso": 0.30, "arenoso": 0.35}
# Classe do solo para molas e módulos, pelo grupo de Décourt
CLASSE_GRUPO = {"argila": ARGILOSO, "silte_argiloso": ARGILOSO, "silte_arenoso": ARENOSO,
                "areia": ARENOSO}

MINIMO, MEDIA = "minimo", "media"
# NSPT no atrito por trecho (Aoki-Velloso e Teixeira): a leitura a z metros representa o metro
# acima dela (de z − 1 a z) ou o metro abaixo (de z a z + 1, onde o amostrador penetra, como em
# Danziger & Lopes, 2021). A ponta e Décourt-Quaresma usam as leituras e não mudam.
SPT_ACIMA, SPT_ABAIXO = "acima", "abaixo"
# Seção da estaca na rigidez EI do Winkler
SECAO_BRUTA, SECAO_HOMOGENEIZADA, SECAO_FISSURADA = "bruta", "homogeneizada", "fissurada"
SECOES_WINKLER = (SECAO_BRUTA, SECAO_HOMOGENEIZADA, SECAO_FISSURADA)
# Condição do topo da estaca no Winkler: livre (força e momento informados) ou engastada no
# bloco rígido (rotação nula; o momento informado é absorvido pelo bloco e o de engastamento
# sai do cálculo)
CABECA_LIVRE, CABECA_ENGASTADA = "livre", "engastada"
CABECAS_WINKLER = (CABECA_LIVRE, CABECA_ENGASTADA)


@dataclass
class Parametros:
    solos: dict = field(default_factory=lambda: deepcopy(SOLOS_PADRAO))
    tipos: dict = field(default_factory=lambda: deepcopy(TIPOS_PADRAO))
    C: dict = field(default_factory=lambda: dict(C_PADRAO))
    fs_global: float = 2.0          # NBR 6122: métodos semiempíricos
    usar_fs_decourt: bool = True     # Padm = Rp/4,0 + Rl/1,3 (Décourt-Quaresma)
    fs_ponta_dq: float = 4.0
    fs_lateral_dq: float = 1.3
    # Teixeira (1996): terceiro método, composto com os demais
    usar_teixeira: bool = True
    alfa_tx: dict = field(default_factory=lambda: deepcopy(ALFA_TX_PADRAO))
    beta_tx: dict = field(default_factory=lambda: dict(BETA_TX_PADRAO))
    n_max_tx: float = 40.0           # faixa de validade: 4 < N < 40
    fs_ponta_tx: float = 4.0         # escavadas: Padm = Rp/4 + Rl/1,5
    fs_lateral_tx: float = 1.5
    n_max: float = 50.0
    n_min_lateral_dq: float = 3.0
    # NBR 6122:2022, 8.2.1.2 (hélice, escavada com fluido e os tipos marcados): Rp ≤ k·Rl,
    # k = 1,0, e Padm = (Rp + Rl)/2; sem contato efetivo da ponta garantido pelo executor,
    # Rp = 0 e Padm = Rl/2
    fator_ponta_nbr: float = 1.0
    contato_ponta: bool = True
    # escavadas com e sem fluido: considerar a resistência de ponta (desmarcado, Rp = 0 e
    # Padm = Rl/2, padrão do app; a limpeza do fundo dessas estacas raramente é garantida)
    ponta_escavadas: bool = False
    # NBR 6122:2022, 8.2.1.2: escavada com fluido com os procedimentos especiais do Anexo J
    # assegurados pelo executor: Rp = valor calculado (sem Rp ≤ Rl), Padm = (Rl + Rp)/2
    anexo_j_fluido: bool = False
    # Critérios opcionais (0 = desligado), para compatibilizar com outros programas
    comprimento_sem_atrito: float = 0.0  # m: trecho a partir do topo sem atrito lateral
    leitura_spt_atrito: str = SPT_ACIMA  # SPT_ACIMA ou SPT_ABAIXO (ver as constantes)
    kn_por_tf: float = KN_POR_TF         # conversão usada para exibir tf (9,80665 ou 10)
    # Tração: Padm,t = k·Rl/FS (+ peso próprio da estaca, se marcado)
    fator_atrito_tracao: float = 0.7
    peso_proprio_tracao: bool = False
    gama_concreto: float = 25.0      # kN/m³
    gama_solo: float = 18.0          # kN/m³: bloco de solo na tração do grupo (submerso abaixo
                                     # do N.A.: usar o peso específico submerso)
    # NBR 6122:2022, 8.3: sapata hipotética do grupo, verificada como fundação rasa por método
    # analítico com o efeito da profundidade (Tabela 1: FS = 3,0)
    fs_sapata: float = 3.0
    phi_max_sapata: float = 40.0     # graus: limite do ângulo de atrito correlacionado
    # Winkler e recalque
    molas: list = field(default_factory=lambda: deepcopy(MOLAS_PADRAO))
    alfa_es: dict = field(default_factory=lambda: dict(ALFA_ES_PADRAO))
    nu_solo: dict = field(default_factory=lambda: dict(NU_PADRAO))
    alfa_e: float = 1.0              # NBR 6118, 8.2.8: αE do agregado (granito/gnaisse = 1,0)
    # EI do Winkler: seção bruta de concreto, homogeneizada com a armadura longitudinal (no
    # trecho armado) ou fissurada, (EI)sec = fator·Ecs·Ic (NBR 6118, 15.7.3: pilares 0,8)
    secao_winkler: str = SECAO_BRUTA
    fator_ei_fissurada: float = 0.8
    cabeca_winkler: str = CABECA_LIVRE
    # cabeça livre: em cada plano, calcula também com o momento no sentido contrário e adota o
    # que der o maior momento fletor (o sinal de M em relação a H muda u e M; ver
    # analise.planos_opostos)
    envoltoria_momento: bool = False
    desloc_h_adm_mm: float = 12.0    # deslocamento horizontal admissível no topo
    recalque_adm_mm: float = 20.0
    indeslocavel_m: float = 1.0      # profundidade do indeslocável abaixo da ponta (mínimo)
    # o indeslocável fica, no mínimo, no fim da sondagem (último NSPT), como no método original
    # de Aoki & Lopes (camada impenetrável); com 1 m apenas, o recalque da estaca isolada fica
    # ~15–20 % menor e o do grupo bem menor (bulbo de tensões cortado)
    indeslocavel_fim_sondagem: bool = True
    indeslocavel_grupo: float = 2.0  # grupo: indeslocável ≥ este múltiplo da menor largura do
                                     # bloco abaixo da ponta (bulbo de tensões do grupo)
    coef_rusch: float = 0.85
    sigma_s_max: float = 420.0       # MPa: tensão no aço para εc = 2 ‰ (NBR 6118)
    criterio_final: str = MINIMO     # MINIMO, MEDIA ou o nome de um método (AOKI, DECOURT, TEIXEIRA)
    # ponta em rocha: solo equivalente de cada classe de rocha (N = Nmáx na ponta)
    rocha_equivalente: dict = field(default_factory=lambda: dict(ROCHA_EQUIVALENTE_PADRAO))

    def para_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict | None) -> "Parametros":
        """Lê parâmetros salvos, completando com os padrões o que faltar (arquivos antigos)."""
        p = cls()
        if not d:
            return p
        for nome, valor in d.items():
            if nome in ("solos", "tipos", "C", "alfa_tx", "beta_tx", "alfa_es", "nu_solo"):
                atual = getattr(p, nome)
                for chave, v in (valor or {}).items():
                    if isinstance(v, dict) and chave in atual:
                        atual[chave].update(v)
                    elif chave in atual:
                        atual[chave] = v
            elif hasattr(p, nome):
                setattr(p, nome, valor)
        # projeto gravado antes da opção: as escavadas consideravam a ponta
        if "ponta_escavadas" not in d:
            p.ponta_escavadas = True
        # padrão anterior (até 2026-10): escavada com fluido penetrava rocha sã
        if (d.get("tipos") or {}).get(ESC_FLUIDO, {}).get("em_rocha_sa") is True:
            p.tipos[ESC_FLUIDO]["em_rocha_sa"] = False
        # projeto gravado com a Tabela 4 da NBR 6122:2010: passa para a de 2022
        for tipo, (fck, gc, taxa) in TABELA4_2010.items():
            t, novo = p.tipos[tipo], TIPOS_PADRAO[tipo]
            if (t["fck"], t["gama_c"]) == (fck, gc):
                t["fck"], t["gama_c"] = novo["fck"], novo["gama_c"]
                if t["taxa_arm_min"] == taxa:
                    t["taxa_arm_min"] = novo["taxa_arm_min"]
        return p

    def fatores_aoki(self, tipo: str, d_m: float) -> tuple[float, float]:
        t = self.tipos[tipo]
        if t["F1_auto"]:
            f1 = 1.0 + d_m / 0.80
            return f1, 2 * f1
        return t["F1"], t["F2"]

    def alfa_beta(self, tipo: str, solo: str) -> tuple[float, float]:
        grupo = GRUPO_ALFA_BETA[self.solos[solo]["grupo"]]
        t = self.tipos[tipo]
        return t[f"alfa_{grupo}"], t[f"beta_{grupo}"]

    def coef_teixeira(self, tipo: str, solo: str) -> tuple[float, float]:
        """α (kPa) do solo na ponta e β (kPa) do tipo de estaca, pelo método de Teixeira."""
        grupo = self.tipos[tipo]["grupo_tx"]
        return self.alfa_tx[self.solos[solo]["teixeira"]][grupo], self.beta_tx[grupo]

    def classe_solo(self, solo: str) -> str:
        """Classe (argiloso/arenoso) para molas e módulos; rocha como arenoso (o mais rígido
        das tabelas, a favor da segurança em relação à rocha real)."""
        return ARENOSO if solo in ROCHAS else CLASSE_GRUPO[self.solos[solo]["grupo"]]

    def metodos(self) -> list[str]:
        """Métodos semiempíricos considerados na carga geotécnica."""
        return [AOKI, DECOURT] + ([TEIXEIRA] if self.usar_teixeira else [])
