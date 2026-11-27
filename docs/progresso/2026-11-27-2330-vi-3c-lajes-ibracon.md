## 27/11/2026 — VI.3c: lajes com fonte A (IBRACON v. 1, cap. B07)

Thread «Validar pilares e vigas com livros (VI.2c, VI.3)», fila seguinte ao VI.3b (#661). Ramo feito sobre o VI.3b.
Não muda desenho nem cálculo: só testes e documentação.

O que mudou:
- `tests/test_vi3c_lajes_ibracon.py` (16 testes), contra o IBRACON/ABECE, v. 1, B07:
  - ex. 12: as 12 linhas das Tabelas 7.13 (positivos) e 7.14 (negativos), Md → x → As por metro (C30), e as mínimas
    da Tabela 19.1;
  - ex. 10: laje em balanço com γn = 1,35 (à mão no Md), domínio 3, As = 7,62 cm²/m;
  - ex. 9: largura colaborante da vigota treliçada e armadura com CA-60 e com CA-50.
- Fichas 13.2.4.1, 14.6.2.2 e 19.3.3.2 (novas) em `docs/validacao/matriz-normativa/NBR-6118.md`.
- D-666 (item 1 aguarda o Eng. Rodrigo; demais com a recomendação adotada).

Achados (D-666): o livro calcula a mínima do negativo de continuidade com a maior espessura das duas lajes, o motor
com a menor (recomendação: maior, a decidir); vigota com CA-60 no livro e CA-50 no motor (a favor da segurança); γn
da laje em balanço fica para a L.7c (borda livre ainda não dimensionada).

Testes (só os do item): `tests/test_vi3c_lajes_ibracon.py` (16 passam).

Pendências (fila): decisão da D-666 item 1; VI.2d (L e U; CT-D6); VI.3d (blocos, estaca, viga de equilíbrio, muro,
consolo do IBRACON v. 2); VI.4.
