## 26/12/2026 — MET.28g2: chapa de topo e cantoneiras em viga com viga contra o CYPE Connect

- Chapa de topo: parafusos e flambagem iguais aos do CYPE, solda da alma 1,5 % maior (D-3670). Nada mudou no cálculo.
- Cantoneira soldada: o encosto da aba na alma saiu da conta, como no CYPE. O filete de cima passa de 21,8 para 29,8 % (31,4 a 31,7 no CYPE), e o de baixo, de 46,6 para 38,3 % (36,2 a 36,5) (D-3422).
- Ligação com cantoneira soldada já calculada tem de ser recalculada.
- O ramo já traz a comparação das chapas de mesa (#2656), que mexe na mesma solda de borda; os números são com as duas mudanças juntas.
- Testes com os números lidos na tela do CYPE em `tests/test_ligacao_casos_cype.py`.
- Pendências: aceite das tolerâncias dos testes de solda (3 % a 7 %, e 13 % no filete de baixo, a favor da segurança).
