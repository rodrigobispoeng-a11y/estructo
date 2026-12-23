## 23/12/2026 — VI.11e3q: cortante da nervura na face do capitel como o TQS (D-2619)

- A barra da grelha entre a face do capitel e a primeira cubeta passa a contar no VSd dos estribos da nervura, como nas faixas do .FAT.
- Piso 1 do modelo-padrão de geometria: y = 6,305 de 26,3 para 57,1 kN (TQS 56,6), estribos de ø 5 C/14 para ø 6,3 C/8; y = 5,695 de 28,3 para
  30,8 kN (TQS 30,6). Estribos da laje: 315 → 322. As outras lajes nervuradas dos modelos-padrão ficam iguais.
- `perfil_cortante` separado em `cortantes_das_barras` (lê a grelha) e `perfil_cortante` (junta as barras da linha).

Teste: `test_laje_nervurada_face_do_capitel_d2619.py`. Os testes da D-2613 e da D-2618 só mudaram no ponto em que leem as barras.

Captura: `docs/capturas/VI.11e3q-antes-depois.png`.

Pendências: ver o fim da D-2619.

Revisão independente: reprovou a primeira versão (o V da face passava para o outro lado de um furo na mesma nervura, e a parcela da linha
vizinha se perdia na face). Os dois corrigidos, com teste; a revisão não foi repetida.
