"""Disposição geométrica da drenagem do trecho (item 1.3) — sem Streamlit, sem cálculo hidráulico.

Só a regra de distribuição dos barbacãs ao longo do trecho, usada pela elevação da página
Drenagem (e, depois, pelo 3D, pelo DXF e pelo quantitativo, itens 3.4, 5.2 e 5.4). A influência
da drenagem na hipótese de nível d'água do cálculo NÃO está aqui: ver docs/DUVIDAS.md (D-13),
decisão no item 4.2.

Regra adotada (convenção de detalhamento, não normativa — docs/DUVIDAS.md D-14): uma fiada de
barbacãs com o espaçamento s informado, centrada no trecho de comprimento L:
    n = max(1, ⌊L / s⌋)
    x_k = (L − (n − 1)·s) / 2 + k·s,  k = 0 … n − 1
Assim o espaçamento entre barbacãs é exatamente s e a distância de cada extremidade ao barbacã
mais próximo fica entre s/2 e s (nunca maior que s).
"""
import math

TOL = 1e-9


def n_barbacas(comprimento, espacamento):
    """Número de barbacãs da fiada: n = max(1, ⌊L / s⌋) (regra do docstring do módulo)."""
    if not (comprimento > 0 and espacamento > 0) or not math.isfinite(comprimento / espacamento):
        raise ValueError('Barbacãs: comprimento e espaçamento devem ser positivos.')
    return max(1, int(math.floor(comprimento / espacamento + TOL)))


def posicoes_barbacas(comprimento, espacamento):
    """Abscissas (m) dos barbacãs ao longo do trecho, medidas do início do segmento."""
    n = n_barbacas(comprimento, espacamento)
    if n == 1:
        return [comprimento / 2]
    x0 = (comprimento - (n - 1) * espacamento) / 2
    return [x0 + k * espacamento for k in range(n)]


def cota_barbacas(segment):
    """Cota (m, a partir da face inferior da base) do eixo da fiada de barbacãs na face livre:
    10 cm (ou um Ø, se maior) acima do topo da base ou do solo à frente, o que for mais alto,
    sem passar do topo do muro (convenção esquemática de detalhamento — docs/DUVIDAS.md D-14).
    Usada pela figura do corte (interface/figura_drenagem.py) e pelo 3D (murocalc/drenagem3d.py)."""
    sec, so, wh = segment['section'], segment['soil'], segment['drainage']['weep_holes']
    D = wh['diameter']
    y = max(sec['base_height'], so.get('h_front') or 0.) + max(0.10, D)
    return min(y, sec['wall_height'] - D)
