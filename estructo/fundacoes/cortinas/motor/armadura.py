"""Armadura adotada: grandezas informativas das posições do trecho (sem Streamlit).

Só geometria: o dimensionamento (flexão, mínimas, fissuração) é do item 4.6, a ancoragem e o
traspasse do item 4.7 (docs/ROADMAP.md).
"""
import math

# item 8.77 (decisão do Eng. Rodrigo em 2026-11-04, croqui sobre a figura "Armadura — trecho T1"): no muro em L sem
# contrafortes, a armadura principal fica POR FORA (no cobrimento) e a distribuição por dentro; base em dois U (fundação
# direta) e dente em estribo fechado. Os testes com oráculo do arranjo anterior (distribuição por fora, D-34/D-41) desligam
# com a fixture `arranjo_antes_877` (oráculos intactos)
ARRANJO_877 = True
ARRANJO_877_CF = True          # item 8.77b: o mesmo arranjo nos trechos com contrafortes


def principal_por_fora(segment):
    """Item 8.77: as verticais do fuste e as barras da base no cobrimento, a distribuição por dentro. Item 8.77b (pedido de
    2026-11-04, hipótese a confirmar, D-209): também com contrafortes — as verticais da haste por fora e as horizontais da
    haste (`haste_h`, a principal entre contrafortes, D-176) por dentro, com o d de cada uma pela camada dela
    (`contrafortes.verificar`). Desligado por `ARRANJO_877_CF` (fixture `arranjo_cf_antes_877b`)."""
    if not ARRANJO_877:
        return False
    return ARRANJO_877_CF or not (segment['section'].get('contrafortes') or {}).get('enabled')


def base_em_u(segment):
    """Item 8.77: base em dois U (fundação direta, sem contrafortes); em estacas o bloco tem o arranjo próprio (D-57)."""
    return principal_por_fora(segment) and (segment.get('foundation') or {}).get('type', 'direct') == 'direct'

# nomes das posições de murocalc.project.REINFORCEMENT_POSITIONS, para tela e memória
NOMES = {
    "stem_soil": "fuste, face do aterro (principal)",
    "stem_free": "fuste, face livre",
    "base_top": "base, face superior",
    "base_bottom": "base, face inferior",
    "distribution": "distribuição",
}


def area_por_metro(diametro_mm, espacamento_m):
    """Área de aço por metro de largura (cm²/m) de barras Ø (mm) a cada s (m):
    As = (π·Ø²/4) / s — área do círculo de diâmetro Ø (em cm) dividida pelo espaçamento."""
    if not espacamento_m > 0 or not diametro_mm > 0:
        raise ValueError("Ø e espaçamento devem ser positivos.")
    d_cm = diametro_mm / 10.
    return math.pi * d_cm ** 2 / 4. / espacamento_m
