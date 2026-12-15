## 15/12/2026 — GD.11 render só das perspectivas que mudaram

Meta do Eng. Rodrigo (14/12/2026): no «Gerar detalhamento», renderizar só as perspectivas que mudaram, 0 se nada mudou.

- Medido na OBRA-3 (main 94ef1c3, xvfb, `tools/bench/gd11.py`): 1ª geração 4 renders (117 s); 2ª geração na mesma
  sessão 0 render; projeto gravado e reaberto, 3ª geração 0 render. A meta já valia pela chave do EM.4 (figura +
  prismas dos pavimentos dela + estilo + pixels, gravada na tabela `imagens` do .estr).
- Teste novo `tests/test_gd11_render_so_mudadas.py`: mudar a viga do pavimento Tipo refaz só as 4 quinas (o Térreo
  isolado não); voltar ao modelo de antes não renderiza.
- Roteiros de medida da frente GD (`gd.py`, `gd11.py`, `folhas_it.py`, `sig_estr.py`, `abrir_folhas.py`,
  `cmd_perfil.py`, `cmp_saida.py`, `cronos.py`) em `tools/bench/`, sem caminhos da máquina (variáveis de ambiente).

Sem mudança de código do app nem de desenho.
