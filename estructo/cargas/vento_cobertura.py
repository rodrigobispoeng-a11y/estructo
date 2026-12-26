"""Coeficientes de forma externos do vento em telhados de uma e de duas águas (MET.21c2, D-3078) e em arco (AS.4p, D-3980), planta retangular.
Sem Qt.

NBR 6123:2023, Tabela 7 (duas águas simétricas) e Tabela 8 (uma água). `a` e `b` são o maior e o menor lado da planta, `h` a altura até o
beiral e θ a inclinação em graus. Entre as linhas da tabela, interpolação linear em θ."""
from __future__ import annotations

# θ → (barlavento, sotavento) com o vento perpendicular à cumeeira; (faixa E/G, faixa F/H) com o vento ao longo dela; cpe médio mais nocivo
_BAIXO = {0: (-0.8, -0.4, -0.8, -0.4, -2.0), 5: (-0.9, -0.4, -0.8, -0.4, -1.4), 10: (-1.2, -0.4, -0.8, -0.6, -1.4),
          15: (-1.0, -0.4, -0.8, -0.6, -1.4), 20: (-0.4, -0.4, -0.7, -0.6, -1.2), 30: (0.0, -0.4, -0.7, -0.6, -1.1),
          45: (0.3, -0.5, -0.7, -0.6, -1.1), 60: (0.7, -0.6, -0.7, -0.6, -1.1)}
_MEDIO = {0: (-0.8, -0.6, -1.0, -0.6, -2.0), 5: (-0.9, -0.6, -0.9, -0.6, -2.0), 10: (-1.1, -0.6, -0.8, -0.6, -2.0),
          15: (-1.0, -0.6, -0.8, -0.6, -1.8), 20: (-0.7, -0.5, -0.8, -0.6, -1.5), 30: (-0.2, -0.5, -0.8, -0.8, -1.0),
          45: (0.2, -0.5, -0.8, -0.8, -1.0), 60: (0.6, -0.5, -0.8, -0.8, -1.0)}
_ALTO = {0: (-0.8, -0.6, -0.9, -0.7, -2.0), 5: (-0.8, -0.6, -0.8, -0.8, -2.0), 10: (-0.8, -0.6, -0.8, -0.8, -2.0),
         15: (-0.8, -0.6, -0.8, -0.8, -1.8), 20: (-0.8, -0.6, -0.8, -0.8, -1.5), 30: (-1.0, -0.5, -0.8, -0.7, -1.5),
         40: (-0.2, -0.5, -0.8, -0.7, -1.0), 50: (0.2, -0.5, -0.8, -0.7, -1.0), 60: (0.5, -0.5, -0.8, -0.7, -1.0)}
TABELA_7 = ((0.5, _BAIXO), (1.5, _MEDIO), (6.0, _ALTO))             # h/b até

# θ → vento vindo do lado alto (metade alta, metade baixa); vento vindo do lado baixo (alta, baixa); ao longo: até b/2 e depois; cpe médio
TABELA_8 = {5: (-1.0, -0.5, -0.5, -1.0, -1.0, -0.5, -2.0), 10: (-1.0, -0.5, -0.4, -1.0, -1.0, -0.5, -2.0),
            15: (-0.9, -0.5, -0.3, -1.0, -1.0, -0.5, -2.0), 20: (-0.8, -0.5, -0.2, -1.0, -0.9, -0.5, -2.0),
            25: (-0.7, -0.5, -0.1, -0.9, -0.8, -0.5, -2.0), 30: (-0.5, -0.5, 0.0, -0.6, -0.8, -0.5, -2.0)}
# θ → (metade alta, metade baixa) com o vento a 45° pelo lado alto; idem pelo lado baixo
TABELA_8_A_45 = {5: (-1.0, -0.9, -0.9, -1.0), 10: (-1.0, -0.8, -0.8, -1.0), 15: (-1.0, -0.7, -0.6, -1.0), 20: (-1.0, -0.6, -0.5, -1.0),
                 25: (-1.0, -0.6, -0.3, -0.9), 30: (-1.0, -0.6, -0.1, -0.6)}
# θ → cpe médio da faixa da cumeeira nas duas águas (última coluna da Tabela 7, vazia em θ = 0); fora da faixa de θ, o valor da ponta
CUMEEIRA = ((0.5, {5: -1.0, 10: -1.2, 15: -1.2, 20: -1.2, 30: -1.1}), (1.5, {5: -1.0, 10: -1.2, 15: -1.2, 20: -1.0}),
            (6.0, {5: -1.0, 10: -1.2, 15: -1.2, 20: -1.2, 30: -1.5, 40: -1.0}))
SEM_CUMEEIRA = 1.0                          # graus
DUAS_AGUAS, UMA_AGUA, EM_ARCO = "duas águas", "uma água", "em arco"

# Abóbada cilíndrica de seção circular (NBR 6123:2023, 6.2.3). Tabela 15: f/ℓ2 → {h/ℓ2: cpe das seis partes iguais do arco, da primeira que o
# vento encontra à última}, com o vento perpendicular à geratriz. ℓ2 é o vão do arco e ℓ1 o comprimento da geratriz.
TABELA_15 = {0.1: {0.125: (-1.0, -0.4, -0.4, -0.4, -0.4, -0.3), 0.25: (-1.2, -0.5, -0.4, -0.4, -0.4, -0.3),
                   0.5: (-1.5, -1.0, -0.7, -0.5, -0.4, -0.3), 1.0: (-1.6, -1.0, -0.8, -0.6, -0.4, -0.3)},
             0.2: {0.0: (0.3, -0.3, -0.6, -0.7, -0.6, -0.2), 0.125: (-0.5, -0.5, -0.7, -0.7, -0.5, -0.2),
                   0.25: (-0.9, -0.6, -0.8, -0.8, -0.4, -0.2), 0.5: (-1.2, -0.7, -0.9, -0.8, -0.3, -0.2),
                   1.0: (-1.4, -0.8, -0.9, -0.9, -0.4, -0.4), 5.0: (-1.8, -1.0, -1.1, -1.2, -0.8, -0.7)}}
TABELA_16 = (-0.8, -0.6, -0.3, -0.2)        # quatro partes iguais de ℓ1, com o vento ao longo da geratriz
PONTA_DO_ARCO = -1.8                        # Tabela 17: partes A1 e D1, com o vento oblíquo; só para telhas, fixações e terças
LARGURA_DA_PONTA = 0.1                      # do vão do arco, em cada extremidade do comprimento (Figura 7-b)
ENSAIADO = (0.5, 3.0)                       # ℓ1/ℓ2 dos modelos das Tabelas 15 a 17
FOLGA = 1e-3                                # nos limites de f/ℓ2 e h/ℓ2
NAS_PONTAS_LONGAS = -0.2                    # partes I e J com a/b ≥ 2


class ForaDaTabela(ValueError):
    """A norma não traz o coeficiente deste telhado."""


def _linha(tabela: dict, theta: float) -> tuple:
    if theta > max(tabela) + 0.01:
        raise ForaDaTabela(f"inclinação de {theta:.1f}° acima dos {max(tabela)}° da tabela".replace(".", ","))
    theta = min(max(theta, min(tabela)), max(tabela))         # uma água abaixo de 5°: a linha de 5°, mais nociva que a de 0° da Tabela 7
    antes, depois = max(t for t in tabela if t <= theta), min(t for t in tabela if t >= theta)
    if antes == depois:
        return tabela[antes]
    k = (theta - antes) / (depois - antes)
    return tuple(x + k * (y - x) for x, y in zip(tabela[antes], tabela[depois]))


def _da_forma(forma: str, theta: float, h_b: float) -> tuple:
    if forma == UMA_AGUA:
        if h_b >= 2.0:
            raise ForaDaTabela("altura de duas vezes ou mais o menor lado, fora da tabela de uma água")
        return _linha(TABELA_8, theta)
    tabela = next((t for ate, t in TABELA_7 if h_b <= ate), None)
    if tabela is None:
        raise ForaDaTabela("altura acima de seis vezes o menor lado")
    return _linha(tabela, theta)


def transversal(forma: str, theta: float, h_b: float, barlavento: bool, lado_alto: bool = False) -> float:
    """Ce com o vento perpendicular à cumeeira. `barlavento`: a água (ou, na de uma água, a metade) que o vento encontra primeiro;
    `lado_alto`: a metade alta do telhado de uma água."""
    v = _da_forma(forma, theta, h_b)
    if forma == DUAS_AGUAS:
        return v[0] if barlavento else v[1]
    vem_do_alto = barlavento == lado_alto
    return v[(0 if vem_do_alto else 2) + (0 if lado_alto else 1)]


def a_45(theta: float, h_b: float, vem_do_alto: bool, lado_alto: bool) -> float:
    """Ce do telhado de uma água com o vento a 45°."""
    _da_forma(UMA_AGUA, theta, h_b)                             # os limites são os mesmos
    return _linha(TABELA_8_A_45, theta)[(0 if vem_do_alto else 2) + (0 if lado_alto else 1)]


def parede_a_barlavento(h_b: float) -> float:
    """Ce da parede que recebe o vento (Tabela 6), que age na face de baixo do beiral (Tabela 7, nota 1)."""
    return 0.7 if h_b <= 1.5 else 0.8


def longitudinal(forma: str, theta: float, a: float, b: float, h: float) -> tuple[tuple[float, float], ...]:
    """((distância da ponta de barlavento até onde vale, Ce), …) com o vento ao longo da cumeeira."""
    v = _da_forma(forma, theta, h / b)
    if forma == DUAS_AGUAS:
        primeira, ce1, ce2 = max(b / 3, a / 4), v[2], v[3]
    else:
        primeira, ce1, ce2 = b / 2, v[4], v[5]
    k = min(max(a / b - 1.0, 0.0), 1.0)
    ce3 = ce2 + k * (NAS_PONTAS_LONGAS - ce2)
    return ((primeira, ce1), (max(a / 2, primeira), ce2), (float("inf"), ce3))


def cpe_medio(forma: str, theta: float, h_b: float) -> float:
    """O cpe médio mais nocivo das bordas, só para telhas, fixações e terças de borda."""
    return _da_forma(forma, theta, h_b)[-1]


def cpe_medio_na_cumeeira(forma: str, theta: float, h_b: float) -> float | None:
    """O cpe médio da faixa junto à cumeeira; None no telhado que não a tem."""
    if forma != DUAS_AGUAS or theta < SEM_CUMEEIRA:
        return None
    tabela = next(t for ate, t in CUMEEIRA if h_b <= ate)
    return _linha({k: (v,) for k, v in tabela.items()}, min(theta, max(tabela)))[0]


# --- telhado em arco (AS.4p, D-3980) --------------------------------------------------------------------------------
def _entre(tabela: dict, x: float) -> tuple[float, ...]:
    x = min(max(x, min(tabela)), max(tabela))
    antes, depois = max(k for k in tabela if k <= x), min(k for k in tabela if k >= x)
    k = (x - antes) / (depois - antes) if depois > antes else 0.0
    return tuple(p + k * (q - p) for p, q in zip(tabela[antes], tabela[depois]))


def arco_transversal(f_l2: float, h_l2: float) -> tuple[float, ...]:
    """cpe das seis partes iguais do arco, de barlavento a sotavento, com o vento perpendicular à geratriz. Linear em f/ℓ2 e em h/ℓ2.

    Arco mais abatido que 1/10, sem linha na tabela: em cada parte, a maior sucção entre a linha de 1/10 e o telhado plano da Tabela 7."""
    menor, maior = min(TABELA_15), max(TABELA_15)
    if f_l2 > maior + FOLGA:
        raise ForaDaTabela("flecha do arco acima de 1/5 do vão")
    if h_l2 > max(TABELA_15[maior if f_l2 > maior - FOLGA else menor]) + FOLGA:
        raise ForaDaTabela("parede alta demais para a tabela de telhado em arco (altura maior que o vão)")
    k = min(1.0, max(0.0, (f_l2 - menor) / (maior - menor)))
    ce = _entre(TABELA_15[maior], h_l2) if k == 1.0 else tuple(
        p + k * (q - p) for p, q in zip(_entre(TABELA_15[menor], h_l2), _entre(TABELA_15[maior], h_l2)))
    if f_l2 < menor - FOLGA:
        plano = _da_forma(DUAS_AGUAS, 0.0, h_l2)
        ce = tuple(min(c, plano[0 if n < 3 else 1]) for n, c in enumerate(ce))
    return ce
