## 15/11/2026 — Dimensionamento dos pilares do modelo em paralelo

- `dimensionar_pilares(..., processos=n)` e `processar_pilares(..., processos=n)`: a primeira passada (cada lance
  independente) roda num `ProcessPoolExecutor` com o edifício carregado uma vez por processo (funções de módulo,
  vale no Windows com spawn); as opções de cada lance são lidas no processo principal e o erro delas vira o resultado
  do lance, como no serial; a uniformização entre lances segue serial. Padrão 1 (sem mudança para quem chama).
- Teste `test_paralelo_igual_ao_serial` (lento): mesmo resultado do serial, inclusive o `repr`, com 2 processos;
  inclui um pilar cujas opções falham.
- Revisão: 1ª rodada reprovada (erro das opções subia no paralelo e virava resultado no serial); corrigido e coberto.
- Pendências: passar `processos` no `pilares_do_modelo.dimensionar` e no `tools/exemplo_3d.py` (arquivos da frente
  de Emitir até o PR dela mesclar). Quem chamar com `processos` > 1 de um script no Windows precisa do
  `if __name__ == "__main__"`.
