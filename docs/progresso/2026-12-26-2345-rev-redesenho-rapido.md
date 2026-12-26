## 26/12/2026 — REV: redesenho do editor de armaduras e arrasto na folha mais rápidos

- **Editor de armaduras**: a cor de cada traço do contorno relia o desenho inteiro atrás de faixas e linhas de cota. Agora as
  referências são juntadas uma vez por redesenho e cada traço só é comparado com o que está ao lado dele. Viga V1 do
  edifício-modelo com 1.196 objetos: 608 ms → 159 ms; com 299 objetos: 66 ms → 49 ms. As cores são as mesmas, traço a traço.
- **Folha**: cada movimento do mouse no arrasto media de novo todas as vistas. Agora mede uma vez por arrasto: 5,6 ms → 0,2 ms
  por movimento numa folha de 12 desenhos.
- **Arrasto de vários desenhos**: o alinhamento usava como referência os outros desenhos escolhidos, que andam juntos, e o
  conjunto saltava para a posição antiga deles. Eles saem da conta.
- Medidas na nuvem, sem placa de vídeo; testes em `tests/test_rev_redesenho_rapido.py`.
