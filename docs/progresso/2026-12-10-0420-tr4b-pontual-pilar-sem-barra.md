## 10/12/2026 — TR.4b: carga pontual em pilar sem barra fica fora da grelha (D-1437)

- Causa do negativo das treliçadas da OBRA-2 Cobertura (L107, L114, L115) 2 a 3× o do TQS: a carga pontual do P20
  (3 tf, pilar sem viga nem laje na planta) ia à ponta do beiral L122 a 2,9 m, com 85 kN·m de transporte. O TQS põe nó
  isolado com o apoio do pilar. Agora a carga fica fora da grelha (aviso K4-PONTUAL-PILAR-SEM-BARRA) e vai só ao pórtico.
  Antes, chegava duas vezes ao pórtico (direto no pilar e pela transferência da grelha).
- Conferido com o RSX do TQS (NC1): V142 18,4 × 18,2 mm no meio do vão (antes 43). OBRA-2 Cobertura: 16 de 17
  treliçadas (só a L112, borda livre).
- A mesa colaborante (hipótese da D-1436) não era a causa: com a mesa do TQS, L107 12,8 → 11,6.
- FERNANDO L210/L211 seguem recusadas: D-1438 aberta (o I = 0,30 do .GRE é o redutor de ELU 0,3/0,4 em todas as barras,
  não da vigota; a diferença está nas cargas dos pilares que nascem na L1 e na rigidez dela). Próxima fatia TR.4c.
- Testes: `tests/test_pontual_pilar_sem_barra_tr4b.py` (3; falham sem a correção); cargas pontuais, IP.2, TR.3/TR.4 e
  transferência passam.
- Revisor: aprovado. Lista (não bloqueia): regiões D-468 não têm par no pórtico (célula sobre pilar sem barra sumiria;
  na prática a laje põe nós na face do pilar); pilar que nasce na própria planta sem barra perde a carga nos dois
  modelos (modelo degenerado).
