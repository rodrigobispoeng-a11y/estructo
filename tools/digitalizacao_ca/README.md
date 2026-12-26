# Digitalização das Figuras 4 e 5 da NBR 6123:2023 (D-472)

Scripts usados uma vez para gerar `estructo/normas/dados/ca-nbr6123-2023.json`. As imagens das figuras (páginas do PDF
da norma rasterizadas a 250 dpi com `pdftoppm`, `fig-040.png` e `fig-041.png`) não vão para o repositório (direito
autoral); rodar os scripts na pasta onde elas estiverem.

0. `calib.py`: calibração dos eixos por trechos entre linhas de grade (usada por `f4.py`, `f5.py` e `overlay.py`).
1. `comp.py <png> <prefixo> <grade x> <grade y> <região> [dilatação] [área mínima]`: calibra os eixos logarítmicos pelas
   linhas de grade e separa os componentes conexos (curvas).
2. `ends.py`, `f4.py`: Figura 4, curvas encadeadas a partir dos componentes.
3. `track.py`, `f5.py`: Figura 5, curvas seguidas linha a linha.
4. `tab_fino.py [n]`: interpolação (n = 193 pontos em ℓ1/ℓ2 na versão atual) entre curvas numa grade log10 e preenchimento conservador fora delas.
5. `overlay.py`: desenha as curvas da grade sobre a figura, para conferência.

## Figuras 12 a 18 (VN.5, D-4091)

`reticulados.py <pasta das imagens>` confere os vértices gravados em `estructo/cargas/vento_reticulados.py` contra as figuras.
