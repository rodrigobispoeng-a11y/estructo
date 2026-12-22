## 11/12/2026 — PG.25: detalhamento dos pilares sem refazer o equilíbrio das seções

Pedido do Eng. Rodrigo (11/12/2026): processamento quase instantâneo. Primeira medida por etapa, OBRA-3 importada do TQS,
global «Esforços e armaduras» com detalhamento, 3 processos, nuvem com 4 CPUs (main 348c8ee):

| etapa | s |
|---|---|
| importação | 18 |
| pórtico (em paralelo com as grelhas) | 23 |
| vigas (grelhas, ELU, flechas) | 56 |
| pilares | 91 |
| sapatas | 29 |
| detalhamento | 117 (pilares 80, lajes 36, o resto 1) |

O detalhe dos pilares passava 97 % do tempo em `armacao_modelo.barras_tracionadas`: o equilíbrio (Newton) de TODAS as
seções verificadas do lance (média de 1215 por lance na OBRA-3; nos 23 lances todo comprimidos não há saída antecipada),
e `lances_de_armacao` roda 3 vezes por pilar (lances, arranjos e armação).

O que mudou:
- `pilares/armacao_modelo.py`: `tracionadas_guardadas()` guarda a resposta de `barras_tracionadas` pelo próprio
  `ResultadoPilar` enquanto dura o bloco (o objeto fica vivo no memo, o id não se repete); `guardar_tracionadas`
  faz a mesma conta de todos os lances em processos de trabalho (um lance por tarefa, os de mais seções primeiro), só
  com mais de 20 000 seções a verificar (abaixo disso abrir os processos custa mais).
- `aplicacoes/pilares_do_modelo.documentos`: o `_armados` dentro do memo (o Detalhar elementos ganha os 3×).
- `execucao_global._detalhar`: recebe os processos do global; os tipos dentro do memo e, antes dos pilares, a conta em
  paralelo.

Medida (só o passo de detalhamento, sobre o mesmo resultado do global gravado em pickle):
- main: detalhamento 111 s, pilares 80 s;
- memo sem processos: pilares 26 s;
- memo + 3 processos: pilares 11,5 s, detalhamento 48 s.
O texto dos 174 detalhes (`repr` com uuid, ids de 12 hex e hashes normalizados) é IGUAL ao da main nas duas variantes.
Duas rodadas da main seguidas também dão o mesmo texto depois de normalizar os hashes do snapshot (determinismo).

Testes: `tests/test_detalhe_pilares_pg25.py` (respostas iguais às do teste à mão `test_barras_tracionadas_pelo_equilibrio`,
uma conta por resultado com 3 pedidos e com memo aninhado, em paralelo igual ao direto, sem processos abaixo do mínimo).

Fila (HANDOFF, «Processamento quase instantâneo»): lajes da Cobertura da OBRA-3 (20,8 s de desenho, afastar textos e
choques finais), pilares 91 s, vigas 56 s, sapatas 29 s, OBRA-7 (pórtico 1205 s, pilares 5831 s).
