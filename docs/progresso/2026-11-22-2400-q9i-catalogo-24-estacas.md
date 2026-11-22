## 22/11/2026 — Q.9i Catálogo de blocos até 24 estacas

Pedido do Eng. Rodrigo («qual o próximo item de blocos?», resposta «faça isso» para os tipos sem modelo).

O que mudou:
- `arranjos.CATALOGO` com os tipos do TQS até 24: 3 em linha, 3-2-3 (padrão de 8), 4-3-4 (filas a e, como o B13),
  15, 16, 18, 20 e 24 em grade (prints do TQS do Eng. Rodrigo); 13, 14, 17, 19, 21, 22 e 23 ficam para o bloco livre
  (D-482).
- Tirantes e gaiolas com o mesmo comprimento nas duas direções (pedido do Eng. Rodrigo).
- 3 em linha no arranjo e no desenho do BE25 (`armacao.em_linha_x` aceita 2 ou 3 estacas na linha x).
- 3D: faixa x fora da dobra da gaiola y, pernas do ∩ e do U amarradas, barra de canto na dobra do estribo do BE25.
- `relacao_ferros.conferir`: C pelas medidas externas não vira aviso com pino grande.
- Testes: `tests/test_blocos_catalogo_24.py` (oráculos B13 e SB1 do escritório), 3 em linha no
  `test_blocos_titulo_planta`.
- Capturas: `docs/capturas/catalogo-*.png` (também em /mnt/project-files/estructo/blocos-catalogo/).

Aprovado pelo Eng. Rodrigo em 22/11/2026, 19h20 Cuiabá («pode seguir; o visual está ok»). Pendências: D-482
(diferenças do SB1). Próxima fila: bloco livre.
