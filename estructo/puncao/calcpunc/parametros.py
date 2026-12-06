"""Critérios de cálculo do CalcPunc (valores padrão, editáveis na página Critérios) e tabelas da
NBR 6118:2026 usadas na punção.

Dois conjuntos prontos de critérios:
- CRITERIOS_NBR: o padrão do app, com as decisões D1 a D9 do PLANEJAMENTO.md;
- CRITERIOS_ALTERNATIVO: convenções simplificadas (sem momento em C, momentos em módulo, ρ
  digitado, sem colapso progressivo, estribos em pente), as dos memoriais de referência usados
  nos testes de comparação.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields, replace

VERSAO = "1.0.1"
NOME_APP = "PunçãoCalc"                 # nome do produto em tudo que o usuário vê
ARQUIVO_APP = "puncaocalc"              # prefixo dos arquivos baixados (sem acento)

# ---------------------------------------------------------------- posições do pilar

ESQUERDA, DIREITA, INFERIOR, SUPERIOR = "esquerda", "direita", "inferior", "superior"
LADOS = (ESQUERDA, DIREITA, INFERIOR, SUPERIOR)

# bordas livres de cada posição (o pilar é faceado com a borda livre); seletor 3 × 3 da página Punção
POSICOES: dict[str, frozenset[str]] = {
    "interno": frozenset(),
    "borda_esquerda": frozenset({ESQUERDA}),
    "borda_direita": frozenset({DIREITA}),
    "borda_inferior": frozenset({INFERIOR}),
    "borda_superior": frozenset({SUPERIOR}),
    "canto_sup_esq": frozenset({SUPERIOR, ESQUERDA}),
    "canto_sup_dir": frozenset({SUPERIOR, DIREITA}),
    "canto_inf_esq": frozenset({INFERIOR, ESQUERDA}),
    "canto_inf_dir": frozenset({INFERIOR, DIREITA}),
}

NOME_POSICAO = {
    "interno": "Pilar interno",
    "borda_esquerda": "Pilar de borda (borda livre à esquerda)",
    "borda_direita": "Pilar de borda (borda livre à direita)",
    "borda_inferior": "Pilar de borda (borda livre embaixo)",
    "borda_superior": "Pilar de borda (borda livre em cima)",
    "canto_sup_esq": "Pilar de canto (bordas livres em cima e à esquerda)",
    "canto_sup_dir": "Pilar de canto (bordas livres em cima e à direita)",
    "canto_inf_esq": "Pilar de canto (bordas livres embaixo e à esquerda)",
    "canto_inf_dir": "Pilar de canto (bordas livres embaixo e à direita)",
}

INTERNO, BORDA, CANTO = "interno", "borda", "canto"


def tipo_posicao(posicao: str) -> str:
    return (INTERNO, BORDA, CANTO)[len(POSICOES[posicao])]


# ---------------------------------------------------------------- armadura de punção

ESTRIBO, STUD = "estribo", "stud"
NOME_ARMADURA = {ESTRIBO: "Estribos (dobrados ou fechados)", STUD: "Conectores tipo stud"}

# detalhamento dos estribos (D22 e D26): fechados com porta-estribos (padrão) ou pente dobrado
FECHADO, PENTE = "fechado", "pente"
NOME_DETALHE = {FECHADO: "Fechados com porta-estribos", PENTE: "Pente (estribo dobrado)"}

BITOLAS_MM = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0)
DENSIDADE_ACO = 7850.0          # kg/m³


def area_barra(phi_mm: float) -> float:
    """Área da seção de uma barra (cm²)."""
    return math.pi * phi_mm ** 2 / 400.0


def massa_linear(phi_mm: float) -> float:
    """Massa nominal por metro (kg/m), aço com 7850 kg/m³."""
    return DENSIDADE_ACO * math.pi * (phi_mm / 1000.0) ** 2 / 4.0


# ---------------------------------------------------------------- Tabela 19.2 (K)

TABELA_K = ((0.5, 0.45), (1.0, 0.60), (2.0, 0.70), (3.0, 0.80))
K_CIRCULAR = 0.6


def coef_k(razao: float) -> float:
    """K da Tabela 19.2 com interpolação linear, limitado aos extremos da tabela (0,45 abaixo de
    C1/C2 = 0,5 e 0,80 acima de 3,0)."""
    if razao <= TABELA_K[0][0]:
        return TABELA_K[0][1]
    for (r0, k0), (r1, k1) in zip(TABELA_K, TABELA_K[1:]):
        if razao <= r1:
            return k0 + (k1 - k0) * (razao - r0) / (r1 - r0)
    return TABELA_K[-1][1]


# ---------------------------------------------------------------- critérios


# armadura obrigatória (19.5.3.5): no mínimo 3 linhas, mesmo com τSd ≤ τRd1 (critério do projetista)
LINHAS_OBRIGATORIA = 3

# FR.7a (D-1066, D-1242): como a armadura obrigatória equilibra 50 % de FSd
# - OBRIGATORIA_CONTORNO: as barras de um contorno, n·Asw1·fywd·sen α ≥ 0,5·FSd (CalcPunc D60; o padrão)
# - OBRIGATORIA_TRD3: a parcela da armadura no τRd3 (19.5.3.3) multiplicada por u·d,
#   1,5·(d/sr)·n·Asw1·fywd·sen α ≥ 0,5·FSd (procedimento França 9552); com sr ≤ 0,75d pede metade ou menos
OBRIGATORIA_CONTORNO, OBRIGATORIA_TRD3 = "contorno", "tau_rd3"


@dataclass(frozen=True)
class Criterios:
    """Critérios de cálculo. Cada campo é uma escolha de projeto onde a norma é omissa ou deixa
    opção; os valores padrão são os aprovados no planejamento (decisões D1 a D9)."""

    # Ações e materiais
    kn_por_tf: float = 10.0                  # D4: conversão de tf para kN
    gama_f: float = 1.4                      # majoração das ações (NBR 8681)
    gama_f_colapso: float = 1.2              # 19.5.4: FSd do colapso progressivo
    gama_c: float = 1.4
    gama_s: float = 1.15
    fyk: float = 500.0                       # MPa, CA-50

    # Tensão solicitante
    momento_em_C: bool = True                # D1: τSd em C conforme 19.5.2, com u0 no lugar de u
    wp_no_centroide: bool = True             # D2: Wp em torno do centroide do perímetro u
    e_estrela_reduzido: bool = True          # e* pelo centroide do perímetro reduzido u*
    considerar_sinal: bool = True            # D8: MSd* só alivia o momento que puxa para a laje
    alternar_sinais: bool = False            # envoltória com os dois sinais de cada momento
    furos_na_excentricidade: bool = True     # aberturas descontadas também em e* e Wp

    # Tensões resistentes
    rho_das_barras: bool = True              # D5: ρ pela armadura negativa informada
    aumento_trd2: bool = False               # 19.5.3.1: +20 % (só pilar interno sem aberturas)
    limites_sigma_cp: bool = True            # 19.5.3.2: σcp ≤ 3,5 MPa; zero se σcp,x ou σcp,y ≤ 1

    # Armadura de punção
    fywd_estribo: tuple[float, float] = (250.0, 435.0)   # 19.4.2 / 19.5.3.3
    fywd_stud: tuple[float, float] = (300.0, 435.0)      # D11
    h_fywd: tuple[float, float] = (15.0, 35.0)           # espessuras da interpolação (cm)
    so: float | None = None                  # cm; None = ⌊0,5d⌋
    sr: float | None = None                  # cm; None = ⌊0,75d⌋
    linhas_minimas: int = 3                  # D7: 19.5.3.3 ("preferencialmente" 3 linhas)
    alerta_trd3: float = 2.0                 # D6: alerta se τSd(C') > k·τRd1 (0 desliga)
    armadura_obrigatoria: bool = False       # 19.5.3.5: cada linha resiste a 50 % de FSd
    obrigatoria_modo: str = OBRIGATORIA_CONTORNO     # FR.7a (D-1242): forma de contar os 50 % de FSd
    max_linhas: int = 30

    # Colapso progressivo (19.5.4)
    colapso_progressivo: bool = True

    # Pilares em L (D35)
    desprezar_reentrancia: bool = False      # tira de C′ e C″ o trecho em frente à reentrância
    alerta_reentrancia: float = 2.0          # alerta se a reentrância passa de k·d (0 desliga)

    # Pilares alongados e pilares-parede (D46)
    so_extremidades: bool = False            # C′ e C″ só até 1,5d de cada canto (MC2010 7.3.5.2)

    # Detalhamento
    ponta_fator_phi: float = 10.0            # D9: ponta reta ≥ máx(10Ø; 7 cm) (9.4.6.1)
    ponta_minima: float = 7.0                # cm
    comprimento_adicional: float = 0.0       # cm somados a cada perna (D22)
    detalhe_estribo: str = FECHADO           # D26: estribos fechados com porta-estribos ou pente
    phi_porta_estribo: float = 8.0           # D27: mm, uma das BITOLAS_MM
    prolongamento_porta_estribo: float = 10.0    # D27: cm além do último estribo
    gancho_fechado_fator_phi: float = 5.0    # D27: ganchos a 135° ≥ máx(5Ø; 5 cm) (9.4.6.1 a)
    gancho_fechado_minimo: float = 5.0       # cm

    @property
    def linhas_minimas_efetivas(self) -> int:
        """Mínimo de linhas que vale no cálculo: o dos critérios e, com a armadura obrigatória
        (19.5.3.5, laje que atua na estabilidade global), pelo menos LINHAS_OBRIGATORIA."""
        return max(self.linhas_minimas, LINHAS_OBRIGATORIA if self.armadura_obrigatoria else 0)

    def com(self, **mudancas) -> "Criterios":
        return replace(self, **mudancas)

    def para_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict | None) -> "Criterios":
        if not d:
            return cls()
        nomes = {f.name for f in fields(cls)}
        valores = {k: (tuple(v) if isinstance(v, list) else v) for k, v in d.items()
                   if k in nomes}
        return cls(**valores)

    def saneado(self) -> "Criterios":
        """Os mesmos critérios com os tipos esperados. Valores inválidos (arquivo editado à mão)
        voltam ao padrão; so e sr não positivos ficam automáticos."""
        padroes, valores = Criterios(), {}
        for f in fields(Criterios):
            padrao, valor = getattr(padroes, f.name), getattr(self, f.name)
            if isinstance(padrao, bool):
                valores[f.name] = valor if isinstance(valor, bool) else padrao
            elif isinstance(padrao, tuple):
                par = [_real(x) for x in valor] if isinstance(valor, (tuple, list)) else []
                # fywd > 0 (divide a força de cada barra); espessuras ≥ 0
                minimo_ok = (lambda x: x >= 0.0) if f.name == "h_fywd" else (lambda x: x > 0.0)
                ok = len(par) == 2 and all(x is not None and minimo_ok(x) for x in par)
                if ok and f.name == "h_fywd":
                    ok = par[1] > par[0]         # a interpolação do fywd divide por h1 − h0
                valores[f.name] = tuple(par) if ok else padrao
            elif padrao is None:
                r = _real(valor)
                valores[f.name] = r if r is not None and r > 0.0 else None
            elif isinstance(padrao, str):
                # opções de texto: só as da tela
                valores[f.name] = valor if valor in _OPCOES_TEXTO[f.name] else padrao
            else:
                r = _real(valor)
                ok = r is not None and (r > 0.0 if f.name in _POSITIVOS else r >= 0.0)
                if ok and f.name == "kn_por_tf":         # D4: só as conversões da tela
                    ok = any(abs(r - c) < 1e-9 for c in CONVERSOES_TF)
                if ok and f.name == "phi_porta_estribo":     # D27: bitola comercial
                    ok = any(abs(r - b) < 1e-9 for b in BITOLAS_MM)
                ok = ok and r <= _MAXIMOS.get(f.name, math.inf)
                if isinstance(padrao, int):
                    ok = ok and r == int(r)
                valores[f.name] = type(padrao)(r) if ok else padrao
        return Criterios(**valores)


# só valores maiores que zero: fatores das ações, divisores e o limite de linhas
_POSITIVOS = {"kn_por_tf", "gama_f", "gama_f_colapso", "gama_c", "gama_s", "fyk", "max_linhas"}

# tetos (um arquivo com milhões de linhas, ou um gancho de quilômetros, travaria o cálculo e o
# desenho); os campos da página Critérios usam os mesmos limites
_MAXIMOS = {"linhas_minimas": 50, "alerta_reentrancia": 20.0, "max_linhas": 200, "ponta_fator_phi": 50.0,
            "ponta_minima": 50.0, "comprimento_adicional": 100.0,
            "prolongamento_porta_estribo": 200.0, "gancho_fechado_fator_phi": 50.0,
            "gancho_fechado_minimo": 50.0}


def maximo(campo: str) -> float:
    """Teto do critério numérico (infinito quando não há)."""
    return _MAXIMOS.get(campo, math.inf)


# valores aceitos dos critérios de texto
_OPCOES_TEXTO = {"detalhe_estribo": tuple(NOME_DETALHE),
                 "obrigatoria_modo": (OBRIGATORIA_CONTORNO, OBRIGATORIA_TRD3)}

# kN por tf aceitos (D4): 10, a favor da segurança, ou a gravidade padrão
CONVERSOES_TF = (10.0, 9.80665)


def _real(x) -> float | None:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    try:
        x = float(x)
    except OverflowError:                       # inteiro enorme num arquivo editado à mão
        return None
    return x if math.isfinite(x) else None


# nome curto de cada critério (avisos e comparação entre conjuntos)
ROTULOS_CRITERIOS = {
    "kn_por_tf": "tf → kN", "gama_f": "γf", "gama_f_colapso": "γf do colapso",
    "gama_c": "γc", "gama_s": "γs", "fyk": "fyk",
    "momento_em_C": "momento em C", "wp_no_centroide": "eixo do Wp",
    "e_estrela_reduzido": "e*", "considerar_sinal": "sinal dos momentos",
    "alternar_sinais": "alternar sinais", "furos_na_excentricidade": "aberturas em e* e Wp",
    "rho_das_barras": "ρ pelas barras", "aumento_trd2": "+20 % em τRd2",
    "limites_sigma_cp": "limites de σcp", "fywd_estribo": "fywd dos estribos",
    "fywd_stud": "fywd dos studs", "h_fywd": "espessuras do fywd", "so": "so", "sr": "sr",
    "linhas_minimas": "linhas mínimas", "alerta_trd3": "alerta de τRd3",
    "armadura_obrigatoria": "armadura obrigatória",
    "obrigatoria_modo": "forma da armadura obrigatória", "max_linhas": "máximo de linhas",
    "colapso_progressivo": "colapso progressivo", "ponta_fator_phi": "ponta k·Ø",
    "ponta_minima": "ponta mínima",
    "comprimento_adicional": "comprimento adicional (detalhamento)",
    "detalhe_estribo": "detalhamento dos estribos",
    "phi_porta_estribo": "Ø do porta-estribo",
    "prolongamento_porta_estribo": "prolongamento do porta-estribo",
    "gancho_fechado_fator_phi": "gancho do estribo fechado k·Ø",
    "gancho_fechado_minimo": "gancho mínimo do estribo fechado",
    "desprezar_reentrancia": "trecho em frente à reentrância do L",
    "alerta_reentrancia": "alerta de reentrância do L",
    "so_extremidades": "só as extremidades do pilar alongado",
}


def diferencas(a: Criterios, b: Criterios) -> list[str]:
    """Rótulos dos critérios em que a e b diferem."""
    return [r for campo, r in ROTULOS_CRITERIOS.items() if getattr(a, campo) != getattr(b, campo)]


CRITERIOS_NBR = Criterios()

# conjunto alternativo: as aberturas não entram na excentricidade (só em u)
CRITERIOS_ALTERNATIVO = Criterios(
    momento_em_C=False, considerar_sinal=False, rho_das_barras=False, limites_sigma_cp=False,
    furos_na_excentricidade=False, fywd_stud=(250.0, 435.0), linhas_minimas=0, alerta_trd3=0.0,
    colapso_progressivo=False, ponta_fator_phi=0.0, detalhe_estribo=PENTE)

PRESET_NBR = "NBR 6118:2026 (recomendado)"
PRESET_ALTERNATIVO = "Alternativo (pente, sem momento em C)"
PRESETS = {PRESET_NBR: CRITERIOS_NBR, PRESET_ALTERNATIVO: CRITERIOS_ALTERNATIVO}
