## 28/12/2026 — Esc na caixa de texto do desenho (achado na suíte final do MET.39)

- Com a caixa de digitar texto aberta num editor em janela separada, o Esc fechava a janela do editor e a digitação ficava esperando para
  sempre. Agora o Esc só cancela a digitação (`esc_proprio` na caixa; o filtro do Esc deixa passar a tecla que já chegou a um campo assim).
- Na suíte, o defeito aparecia como um teste travado até o limite de 40 minutos da parte 2.
- Teste novo em `tests/test_previas_insercao_20_12.py`: falha sem a correção e não trava.
