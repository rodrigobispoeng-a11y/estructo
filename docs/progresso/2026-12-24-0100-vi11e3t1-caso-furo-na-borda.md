## 24/12/2026 — VI.11e3t1: modelo-padrão do furo na borda da laje e passada das chamadas mais rápida

- Modelo-padrão novo (`tools/obra_padrao_lajes_tqs.py --furo-borda`, EST-OP-LAJES-FBO): 19 furos encostados na viga ou a 20 cm dela, no piso
  de nervurada bidirecional (6), unidirecional (5), treliçada (5) e na cobertura maciça (3). Ida ao TQS sem aviso, 126 operações.
- Estado de partida no Estructo: 12 das 19 lajes não são detalhadas (as 5 unidirecionais, as 5 treliçadas e as 2 maciças com o furo na viga); as 6
  bidirecionais são calculadas com aviso de caso não conferido (D-2616).
- `_barras_fora_das_chamadas` (planta de lajes) guarda a caixa e as linhas de cada ferro e só refaz as do que mudou. No piso bidirecional do modelo a
  passada cai de 47 para 5 s com o perfilador ligado; as 13 plantas do modelo saem idênticas, pixel a pixel.

Pendência: rodar no TQS do notebook e comparar (VI.11e3t).
Testes: `test_obra_padrao_lajes_furo_borda.py`.
