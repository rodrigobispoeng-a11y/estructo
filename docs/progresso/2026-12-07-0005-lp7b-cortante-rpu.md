## 07/12/2026 — LP.7b: cortante ao longo da RPU com a protensão

Frente «Lajes protendidas», fatia LP.7b (thread «Fazer a LP.7 das lajes protendidas»), empilhada no PR da LP.7a. Só
cálculo e o texto do relatório geral do «Detalhar todas»; nenhuma tela nem prancha muda.

O que mudou:
- `lajes/cortante_rpu.py` (novo, sem Qt): VSd = |dM/ds ÷ b + γp·P∞·sen θ| por estação e combinação de ELU, VRd1 de
  19.4.1 com 0,15·σcp (0,9·P∞/A), fora dos apoios (pilar 2d, viga d).
- `lajes/detalhar_rpus.py`: `RpuDetalhada.cortante` e a linha «Cortante (19.4.1, por metro)» no relatório, com a
  contagem das RPUs que não atendem no resumo.
- Testes: `tests/test_lajes_protendidas_cortante.py` (8, oráculo à mão no cabeçalho).
- D-1237; próxima dúvida D-1238.
