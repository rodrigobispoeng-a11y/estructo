## 22/12/2026 — VI.11c3j: apoio da viga na seção do pilar que chega à planta (D-2497)

- **Item:** fila da frente A: largura do apoio do P3 na Piso 1 V1 da geometria especial (TQS 0,40 m, Estructo 0,20 m).
- **O que mudou:** `vigas/entrada.py` usa a seção do lance que chega quando o pilar varia de seção; antes usava a que sobe.
- **Medido:** geometria especial, aço das vigas a 1 % 173 → 174/176; os VSd do Piso 1 no P3 e no P5 ficam a 0,2 % do TQS.
- **Validação completa da obra-padrão com a D-2495 e a D-2496** (que só tinha sido medida nas vigas), antes desta correção:
  equilíbrio 8/8, reações 268/268 (267 a 2 %), esforços 1596/1596 a 2 %, aço 536/536 a 5 % (534 a 1 %), γz 4/4.
- **yg do cortante (D-2454):** novas leituras registradas na dúvida; segue aberta.
- **Testes:** `tests/test_vigas_apoio_lance_que_chega_d2497.py` (dois dos três falham sem a correção).
- **Ok visual** do Eng. Rodrigo em 22/12/2026 (muda a elevação da viga sobre pilar que varia de seção).
