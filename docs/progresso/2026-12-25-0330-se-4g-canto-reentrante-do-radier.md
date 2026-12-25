## 25/12/2026 — SE.4g: canto reentrante do radier

- O reforço de momento no canto reentrante é armado e desenhado; antes saía «detalhe à parte» e reprovava o radier (`fundacoes/radier_recorte.py`, D-2852).
- A malha tem barra a um cobrimento da borda do recorte. Antes a barra mais perto podia ficar com menos que o cobrimento.
- Na planta do radier recortado os textos procuram posição livre, como no radier com furos.
- Teste: `tests/test_radier_recorte_se4g.py`; no modelo inteiro, cada barra é conferida contra o polígono do radier. Captura: `capturar_radier.py <saída> 0.60 1.0 recorte`.
- Reprocessar: radiers de contorno recortado ou inclinado. O retangular não muda.
- Pendência: furo a menos de 20 cm do recorte sai com aviso de trecho estreito.
