"""VI.10f5 (OBRA-7, P6/P16; D-2057): com as linhas do meio das células (`grelha_nervurada_celulas_tqs`, D-1941) o G11
da nervura não soma a meia-faixa do vazio (D-2054) do lado em que outra linha da malha já chega à mesma face com o
seu G11 a até meio intereixo. No P6 do 08-TIPO-03 as linhas a cada 0,305 m (nervura e meio da célula) saíam todas
com b = 0,61 (Σb = 2,59 m na face de 1,5 m) × Σb = 1,39 m no FOR0014M.GRE do TQS (0,05 + 0,10 + 0,47 + 0,15 + 0,47 +
0,15)."""
from estructo.analitico import grelha


def _gerador(pontos):
    g = object.__new__(grelha._Gerador)
    g.nos = {f"N{i}": {"xyz": (x, y, 0.0)} for i, (x, y) in enumerate(pontos)}
    g._g11_pilar = {f"N{i}": None for i in range(len(pontos))}
    return g


T, N = (1.0, 0.0), (0.0, 1.0)        # barras em +x chegando à face x = 0; normal da face em y


def test_linha_vizinha_a_meio_intereixo_ocupa_a_meia_faixa():
    """Face x = 0, G11 em y = 0, 0,305 e 0,61 (intereixo 0,61): do nó do meio, o vizinho de cada lado está a
    0,305 = e/2 (conta, com 1 mm de folga) → os dois lados ocupados."""
    g = _gerador([(0.0, 0.0), (0.0, 0.305), (0.0, 0.61)])
    a = (0.0, 0.305)
    assert g._g11_vizinho_na_faixa("N1", a, T, N, 1.0, 0.305)
    assert g._g11_vizinho_na_faixa("N1", a, T, N, -1.0, 0.305)


def test_sem_vizinho_na_meia_faixa_continua_a_d2054():
    """Vizinhos a 0,5875 m (malha do teste da D-2054, e = 0,65, e/2 = 0,325) ou noutra face (x = 0,25, a 25 cm da
    reta da face) não ocupam a meia-faixa: a D-2054 segue valendo."""
    g = _gerador([(0.0, 0.3875), (0.0, 0.975), (0.25, 0.70)])
    a = (0.0, 0.3875)
    assert not g._g11_vizinho_na_faixa("N0", a, T, N, 1.0, 0.325)
    assert not g._g11_vizinho_na_faixa("N0", a, T, N, -1.0, 0.325)
