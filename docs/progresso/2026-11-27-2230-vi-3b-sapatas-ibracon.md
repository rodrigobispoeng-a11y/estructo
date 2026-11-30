## 27/11/2026 — VI.3b: sapatas com fonte A (IBRACON v. 2, cap. B14)

Thread «Validar pilares e vigas com livros (VI.2c, VI.3)», fila seguinte ao VI.3a (#659). Ramo feito sobre o VI.3a.
Não muda desenho nem cálculo: só testes e documentação. As lajes ficaram para o VI.3c (o IBRACON v. 1 tem os
exemplos 9 a 12 do B07).

O que mudou:
- `tests/test_vi3b_sapatas_ibracon.py` (11 testes), contra o IBRACON/ABECE, v. 2, 14.3.2.4 e 14.3.2.5:
  - ex. 1 (força centrada): área, rigidez, volume do tronco à mão, momento em S1, armadura, contorno C;
  - ex. 2 (força e um momento): tensões no solo, momento na seção S, armadura, contorno C com momento;
  - ex. 3 (força e dois momentos, contato parcial): contato exato conferido pelo equilíbrio com uma integração
    independente; Wp, K e τRd2; armaduras das duas direções.
- Fichas 19.5.2 e 22.6 (novas) em `docs/validacao/matriz-normativa/NBR-6118.md`.
- D-665 (decidida: «aceito» do Eng. Rodrigo, 27/11 17h36).

Achados (D-665): o livro não desconta a reação sob o pilar no contorno C (o motor desconta, 19.5.2.1); σmáx e momento
com e arredondado; τRd2 com αv2 do C20 num C25; tensões lidas no ábaco que não fecham o equilíbrio (Σ = 1121 kN contra
1040); 3º termo de τSd do ex. 3 sem conferência. Tolerância de x ajustada para a precisão de impressão do livro
(registrado no item 7 da D-665; as armaduras não mudaram).

Testes (só os do item): `tests/test_vi3b_sapatas_ibracon.py` (11 passam).

Pendências (fila): VI.3c (lajes, IBRACON v. 1); VI.2d (L e U; CT-D6); VI.4.
