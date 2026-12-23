## 23/12/2026 — VI.11e3g: negativos da nervurada unidirecional contra o TQS

- **Comparação:** 113 faixas negativas do Piso 1 do modelo unidirecional. Os momentos já eram iguais (até 0,009 kN·m); a diferença era só
  a armadura mínima.
- **Correção:** a mínima do negativo passa a contar só a alma da nervura, como o TQS (D-2555, critério `lajes_nervurada_uni_minima_alma`).
  As 113 faixas ficam com o mesmo As necessário.
- **Pranchas:** as barras não mudam no modelo-padrão, porque o espaçamento máximo governa.
- Ferramenta: `tools/bench/nervurada_uni_negativos_tqs.py`.
- Pendências: unidirecional com furo ou capitel (pede caso no TQS).
