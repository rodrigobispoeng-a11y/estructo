## 28/11/2026 — P.6h7b: reações das lajes da cortina travada no pórtico

- Decisão do Eng. Rodrigo (cartão): «Reações como carga nas lajes»; a cortina segue isolada (D-684).
- `estructo/analitico/cortina_portico.py`: por trecho e laje da fase final, F = Rk_m · L normal à linha (contido →
  escavado), no mestre do diafragma (com Mz) ou repartida como corpo rígido nos nós das vigas e pilares da planta (D-685,
  decidido no cartão: corpo rígido nas vigas e pilares). Caso `Empuxo`, aviso P6H7-CORTINA-REACOES; erro quando a cortina não calcula.
- `cargas.carregar_portico` e `_com_cargas` recebem as cargas nodais e registram o caso.
- Teste `tests/test_cortina_p6h7b.py`: equilíbrio à mão por planta, mestre do diafragma, equilíbrio no solver, cortina
  não integrada, repartição estática.

Pendências: P.6h8 (atirantada).
