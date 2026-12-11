## 11/12/2026 — CI.3: pontos dos documentos convertidos de uma vez ao abrir; D-1950 (documentos sob demanda)

- `desenho.documento._pontos`: com todos os pontos em listas (o caso do arquivo), `list(map(tuple, lista))` no lugar
  do teste por ponto. Mesmo resultado.
- Botanique, abrir sem perfilador: 3,2 s (main) → 3,0 s (com o CI.1). O I9 (documentos sob demanda) não foi feito:
  D-1950, conferência estrita ao abrir mantida.
- Testado: abrir das 10 obras da nuvem dá o mesmo projeto (`asdict` igual) que a main.
