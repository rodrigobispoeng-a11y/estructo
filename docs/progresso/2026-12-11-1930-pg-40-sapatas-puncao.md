## 11/12/2026 — PG.40 sapatas sem contas repetidas na busca da punção

- Pedido do Eng. Rodrigo (11/12/2026): primeiro cortar as contas repetidas, até o limite; só depois portar o núcleo.
- Medida (diagnóstico, 3ª rodada): sapatas = 68,6 % do global da OBRA-3 sem os pilares, quase tudo na busca do
  contorno crítico da punção (80 contornos por combinação e por altura tentada).
- Nas 45 sapatas da OBRA-3, 135 mil recortes do polígono ativo pelos contornos, só 2.686 diferentes.
- Guardados pelo valor das coordenadas (chave `forma.chave_pontos`, que separa 0.0 de −0.0 e 0 de 0.0):
  momentos do recorte (`design._momentos_recorte`), contorno afastado (`contorno_offset`, devolve lista nova),
  perímetro e Wp (`perimetro`), d no contorno da trapezoidal (`structure._d_contorno`); peso no polígono com a chave
  nova; varredura do momento resistente em 201 profundidades por seção (`_varredura_guardada`, não depende de Md).
- 45 sapatas da OBRA-3, 1 processo: 178 → 40 s, sha do `repr` de todas as análises igual.
- Teste: `tests/test_sapatas_puncao_rapida_pg40.py` (conta direta como oráculo). Suítes das sapatas passam.
