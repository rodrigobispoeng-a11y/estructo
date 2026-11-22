# 22/11/2026 — Q.9i Catálogo de blocos até 24 estacas

Pedido do Eng. Rodrigo («qual o próximo item de blocos?», resposta «faça isso» para os tipos sem modelo).

O que mudou:
- `arranjos.CATALOGO` de 1 a 24 estacas: 3 em linha, 3-2-3 (padrão de 8), 4-3-4 (filas a e, como o B13), 13 a 24
  (D-482).
- 3 em linha no arranjo e no desenho do BE25 (`armacao.em_linha_x` aceita 2 ou 3 estacas na linha x).
- 3D: faixa x fora da dobra da gaiola y, pernas do ∩ e do U amarradas, barra de canto na dobra do estribo do BE25.
- `relacao_ferros.conferir`: C pelas medidas externas não vira aviso com pino grande.
- Testes: `tests/test_blocos_catalogo_24.py` (oráculos B13 e SB1 do escritório), 3 em linha no
  `test_blocos_titulo_planta`.
- Capturas: `docs/capturas/catalogo-*.png` (também em /mnt/project-files/estructo/blocos-catalogo/).

Pendências: D-482 aberta (disposições sem modelo e diferenças do SB1); aguarda o ok visual. Próxima fila: bloco livre.
