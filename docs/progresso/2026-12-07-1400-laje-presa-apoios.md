## 07/12/2026 — LJ.0: laje presa às vigas, pilares e bordos

Pedido do Eng. Rodrigo (07/12/2026 13h48 Cuiabá), com a captura da L2 do Tipo esticada 1 m acima da V2: «impeça que
uma laje possa ser arrastada dessa forma»; regra (13h48): «a única forma de manipular o formato da laje é movendo vigas,
pilares e fechamento de borda».

Causa: o Estender (caixa de cruzamento) esticava os cantos da laje que caíam na caixa mesmo com as vigas paradas (com o
filtro «Só lajes», a caixa pega só a laje); e o Mover só prendia a laje com a lista `vigas_contorno`, vazia nas lajes
importadas ou lançadas sem ela (a L2 do Tipo do Edifício Exemplo 3D é uma delas).

O que mudou:
- `contorno_lajes.apoio_por_lado`, `lados_soltos` e `apoios_da_laje` (apoio em planta pela mesma regra de
  `comprimento_apoiado`, faixa da viga e folga de 2 cm).
- `comandos.estender`: a laje que perderia apoio num lado apoiado (fração do comprimento do lado, com as vigas e os
  bordos como ficam) fica como estava; se só ela mudaria, recusa com «o formato da laje só muda movendo as vigas, os
  pilares e os fechamentos de bordo; estique-os junto». Esticar junto os pilares e as vigas continua levando a laje.
- `comandos.lajes_presas`: sem a lista, os apoios vêm da geometria; a laje apoiada não anda, gira nem espelha sozinha
  (arrastar a laje pelo corpo é o Mover e recusa igual).
- Laje desenhada à mão sem nenhum apoio continua livre.

Testes: `tests/test_laje_presa_apoios.py` (oráculos à mão); `test_laje_sem_contorno` (M2 trocado pela regra nova) e
`test_cargas_regiao` (move a laje com as vigas que a apoiam).

Capturas: `docs/capturas/laje-presa-antes.png` (main: a L2 solta 1 m acima da V2) e `laje-presa-depois.png` (recusado,
a L2 continua de V3 a V2).

Pendências: ok visual do Eng. Rodrigo.
