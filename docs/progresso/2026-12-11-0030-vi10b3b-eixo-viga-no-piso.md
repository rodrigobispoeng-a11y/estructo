## 11/12/2026 — VI.10b3b (C3): eixo da viga no plano do piso no Modelo IV

- Diagnóstico pelo .POR/.RSX do TQS (só leitura, scripts em privado/VI10/C3): na V50 da OBRA-2 seções, ligação P1 e
  carga são iguais às do Estructo; o TQS põe o eixo de todas as vigas na cota do piso, o Estructo punha no centroide.
  Com o eixo no plano, a V50 dá M− 7,28 × 7,19 do TQS (antes 5,66) e N 15,4 × 16,2 (antes 4,6).
- `analitico/portico.py` + critério `portico_viga_no_plano_do_piso` (padrão 1, D-1662): no Modelo IV como no VI.
- Teste novo `test_portico_viga_no_plano_d1662.py`: geometria pelo .POR medido; pórtico simples pelo método dos
  deslocamentos (30,93 kN·m à mão, 30,80 no solver; tolerância 1 % pela deformação axial desprezada à mão);
  contraprova com o centroide (28,59). Testes de geometria do centroide fixam o critério em 0.
- Efeito: OBRA-2 Mk+ mediana 1,021 → 1,000 (±10 % 73 → 81 %), Mk− ±10 % 66 → 74 %; OBRA-3 neutra nas vigas;
  momentos dos pilares mais perto do TQS nas duas (OBRA-2 topo 0,915 → 0,989). Números em D-1662.
- Pendente: C8 (OBRA-3 Cobertura V313/V305/V319); rodada nas 3 obras no notebook.
