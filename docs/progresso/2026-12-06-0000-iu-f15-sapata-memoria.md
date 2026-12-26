## 05/12/2026 — IU.F15 sapatas: contas repetidas guardadas

Pedido do Eng. Rodrigo (05/12, 18h42 e 18h46 Cuiabá): otimizar o desempenho em todas as frentes e o tempo do
processamento global. Medido no edifício-modelo (nuvem, 4 processos, global com detalhamento): 898 s; pilares 561 s,
sapatas 237 s. O passo das sapatas era quase todo a associada S3 (235 s sozinha, o fim do paralelo): 275 mil cortes
da varredura pediam a área da seção e o peso próprio variável de só ~1 200 entradas diferentes.

- `sapatacalc.forma`: `Forma.area_secao`, `PesoVariavel.retangulo` e `PesoVariavel.poligono` guardados pelo conteúdo
  (floats em hexadecimal com o tipo: 0.0 e −0.0 e np.float64 não se confundem; a chave da forma fica guardada por
  instância).
- `sapatacalc.design.armadura_flexao_secao`: guardada pelo pickle dos argumentos; devolve cópia do dict.
- S3: 235 → 49 s. Passo das sapatas (4 processos): 296 → 63 s. Resultado das sapatas comparado campo a campo, floats
  bit a bit, contra o de antes (o pickle difere só pelo compartilhamento de objetos repetidos).
- Testes: `tests/test_sapata_memoria_iuf15.py`; sapatas e alavancas existentes passam.
