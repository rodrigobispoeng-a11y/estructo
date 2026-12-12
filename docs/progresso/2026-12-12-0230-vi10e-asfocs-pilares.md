## 12/12/2026 — VI.10e aço necessário dos pilares pela ASFOCS (D-1885)

- Item: placar geral Estructo × TQS (VI.10e), achado da frente do arranjo dos pilares da OBRA-7.
- Mudou: `resultados_pilares.ler_asfocs` e `arquivos_dos_pilares` (listagens das subpastas de cada pilar);
  `comparar_pilares.ler_pilares` junta a LISPIL das subpastas e põe o As nec. da ASFOCS em cada lance
  (`LanceLispil.as_nec_asfocs`); a linha «Aço necessário» do pilar usa o As nec. (ASFOCS, senão ASnec da LISPIL,
  senão AS das Nb); novas linhas informativas «Esforços de cálculo» (Nd, Md, λ × LISPIL; ℓe do Estructo).
- Medido nas listagens: com as subpastas, a OBRA-3 passa de 1 para 42 pilares com LISPIL; As nec./AS efetivo mediana
  0,67 (OBRA-1/2/3/4/13), 0,81 (OBRA-9), 0,92 (OBRA-10); OBRA-11 sem ASFOCS (fica o ASnec da LISPIL).
- Teste: `tests/test_pilares_asfocs_d1885.py` (oráculo à mão, ASFOCS sintética); o teste da D-1883 passa a cobrar o
  ASnec da LISPIL (5,1 cm²) no lugar do AS das Nb.
- Pendente: As necessário contínuo do lado do Estructo (D-1885, hipótese).
