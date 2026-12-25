## 25/12/2026 — TK.3c: pilar inclinado e escada helicoidal no Tekla

**O que mudou**
- «Enviar ao Tekla» leva o pilar inclinado e a escada helicoidal; «Importar» e «Atualizar pelo Tekla» trazem os dois de volta (D-3330).
- Correção: o pilar movido no Tekla com inserção de canto voltava com o centro no lugar do canto. Agora volta o deslocamento.

**Oráculo** (`tests/test_tekla_inclinados.py`): volumes e cotas calculados à mão, e a ida e a volta com a leitura simulada.

**Pendências**
- Falta conferir no Tekla real (`tools/bench/tekla_inclinados.py`): a ponte em C# foi só compilada, com as bibliotecas do Tekla 2025.
- A laje nervurada de volta com o tipo dela virou a TK.3e.
