## 23/12/2026 — VI.11d3c16: pórtico do modelo de cargas volta a resolver (D-2606)

- **O que mudou:** a conferência do resíduo do solver, quando acusa, refina a solução com mais casas antes de recusar o pórtico. Mesmo limite
  de 1e-6 (D-1443). A D-2594 tinha levado o caso a 2,3e-6, só por arredondamento.
- **O que não muda:** os pórticos que já passavam dão a mesma solução, bit a bit.
- **Teste:** três molas em série com a conta à mão; estrutura solta e fator errado continuam recusados.
- **Pendência:** repetir os pilares do EST-OP-CARGAS-16B no notebook (D-2604).
