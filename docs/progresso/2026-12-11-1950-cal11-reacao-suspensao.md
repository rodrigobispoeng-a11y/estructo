## 11/12/2026 — CAL.11 calibração do detalhamento: reação da viga apoiada na ponta (suspensão)

- Item: etapa de calibração do detalhamento automático, fatia CAL.11 (fila da CAL.10: estribos e suspensão nas cargas
  concentradas).
- Achado: `vigas.processamento.reacao_de_calculo` lia V(s⁺) − V(s⁻) sem zerar o cortante fora da viga. Na ponta do
  diagrama os dois lados davam o mesmo valor e a reação da viga que TERMINA sobre outra saía zero; a suspensão (18.3.6,
  D-293/D-405) sumia. OBRA-3 R02: 50 de 53 vigas apoiadas com Rd = 0 (sobram 8, pontas levantadas de verdade); OBRA-2:
  26 de 100 depois da correção.
- Mudou: a reação usa a soma dos saltos dentro do apoio (`esforcos.reacao_dentro_do_apoio`) e, sem ela, V = 0 fora da
  viga, como `DiagramasViga.reacoes`.
- Medido (vigas que recebem outras, kg): OBRA-3 R02 1 417,6 → 1 450,0 (+32); OBRA-2 3 231,8 → 3 283,8 (+52). São os
  grampos de suspensão que faltavam.
- Testes: `tests/test_reacao_viga_apoiada_ponta_cal11.py` (biapoiada q = 10 kN/m, L = 4 m: 20 kN nas pontas; salto
  interno 40 kN; maior combinação; ponta levantada = 0).
- D-2002 (PR seguinte): grampos da bitola de menor peso (OBRA-3 1 450,0 → 1 429,4; OBRA-2 3 283,8 → 3 256,3).
- Fila: cargas de 0–1 kN levam 1 grampo cada (conferir se os estribos do trecho cobrem a suspensão, como o TQS,
  decisão); trechos de estribos cortados na carga (o TQS corta ~h + 10 cm; sem ganho de aço onde a mínima governa).

**Decisão (11/12/2026 19h31 UTC, cartão da D-2002):** o Eng. Rodrigo escolheu «ø10 sempre». O critério
`vigas_suspensao_grampo_mais_leve` fica desligado por padrão; os grampos continuam ø10 (D-405).
