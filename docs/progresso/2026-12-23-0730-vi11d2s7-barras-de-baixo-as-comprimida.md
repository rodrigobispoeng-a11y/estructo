## 23/12/2026 — VI.11d2s7: barras de baixo das vigas até a As′ do apoio

- **Detalhe das vigas com armadura dupla no apoio (D-2621, critério `vigas_comprimida_do_apoio_embaixo`):** as barras de baixo cobrem a As′
  das pontas e passam ℓb,nec da face. Apoios cobertos: TRANS-5 6 → 12 de 12; TRANS-16 30 → 56 de 62. Aço das vigas +0,7 % e +4,7 %.
- **Vigas sem armação (D-2622):** uma bitola fina que não cabia na seção parava a viga toda; 13 vigas de 15 × 50 passam a ter armação.
- Roteiro novo: `tools/bench/comprimida_no_apoio.py`. Capturas: `docs/capturas/vi11d2s7-*.png`.
- Pendências: 6 apoios extremos do TRANS-16 sem comprimento para ancorar a As′ (fica o aviso); VI.11d2s8.
