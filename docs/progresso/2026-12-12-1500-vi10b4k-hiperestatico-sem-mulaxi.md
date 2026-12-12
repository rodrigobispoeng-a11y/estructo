## 12/12/2026 — VI.10b4k: hiperestático de protensão no pórtico sem o MULAXI (D-2023)

- O que mudou: o caso «Hiperestático de protensão» (e o do ato) é resolvido num snapshot com a área dos lances de
  pilar sem o MULAXI/MULETR (`vtn.portico_sem_mulaxi`, `vtn.resolver_casos`), como o caso HIPER do CASSIM.DAT do TQS
  («não afetada por MULAXI»); o VTN e o enrijecido usam o mesmo caso. Critério novo `portico_hiperestatico_sem_mulaxi`,
  padrão sim (D-2023).
- OBRA-3 R02: hiperestático do P8 1,47 → 0,51 tf no topo (TQS 0,53); Σ|ΔN| do caso 5 13,75 → 1,91 tf; sapata S8
  enrijecido 9,16 → 8,33 (TQS 7,64), VTN 6,36 → 5,89 (5,37).
- Testes: `tests/test_portico_hiperestatico_sem_mulaxi_d2023.py` (novo) e os de VTN, hiperestático, pilar nascendo,
  critérios, combinações e fundações com o enrijecido.
- Pendências: P8 ainda +0,7 tf em G + Q no enrijecido (platibandas V301/V324 da Cobertura penduradas na grelha).
