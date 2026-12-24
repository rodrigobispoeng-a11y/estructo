## 24/12/2026 — SE.9c: ponta da estaca em carga e recalque da sapata comparados com o TQS

- Dois edifícios de teste processados no SISEs (EST-SISES-9C1 e EST-SISES-9C2): três estacas com seis cargas e duas sapatas com os métodos de CRV.
- Estaca: a ponta recebe o que passa da resistência lateral, como já estava. O recalque dela era 7 a 10 % maior que o do TQS; com a ponta em 6 anéis
  de áreas iguais sai a 0,2 %. Molas a 1 % e recalque da cabeça a 1,4 %.
- Sapata, opção «recalque estimado»: passa a valer o recalque do centro, com camadas de 1 m contadas da base até o fim da sondagem. Com o mesmo E e ν,
  o CRV é o da listagem. O padrão, tensão básica, não muda.
- Muda resultado: estaca com carga acima da resistência lateral (molas até 10 % mais rígidas) e base com o recalque estimado escolhido (CRV 15 a
  16 % menor, no exemplo).
- Testes: `tests/test_interacao_ponta_e_recalque_se9c.py`. O valor fixado em `test_tres_em_linha_com_a_ponta_em_carga` foi refeito por conta à parte.

Pendências: carga acima da ruptura (regra do TQS não identificada, D-2796).
