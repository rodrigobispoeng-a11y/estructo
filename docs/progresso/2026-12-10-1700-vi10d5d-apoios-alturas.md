## 10/12/2026 — VI.10d5d Apoios do perfil pela projeção e altura 22/12 das RPUs da OBRA-4

- Item: VI.10d5d da comparação OBRA-4 (lajes protendidas PavPlus), empilhado na VI.10d5c. D-1515, D-1516.
- O que mudou:
  - `estructo/tqs/importar_rpus.py`: altura do registro da RPU ≠ espessura da laje sob o eixo → «Altura da laje na RPU».
  - `estructo/lajes/diagramas_rpu.py`: `secao_com_altura` (na nervurada engrossa a mesa e mantém as nervuras).
  - `estructo/lajes/perfil_cabo.py`: `pilares_na_rpu(tipo=, extensao_max=)` e `PENETRACAO_MINIMA` (2 cm).
  - `estructo/lajes/detalhar_rpus.py`: na «Projeção dos pilares», as vigas que cruzam a faixa também são apoio.
- Conferência (privado/OBRA4/vi10d5d, fora do repo), 127 RPUs × TQS: pontos altos internos iguais em quantidade
  77 → 85 e em posição 48 → 59; |Δe| por RPU p90 2,9 → 2,7 cm; ponto baixo inalterado (mediana 0,29 cm).
- Pendências: ok visual do perfil; patamares do TQS sobre apoios largos; apoios do TQS sem elemento no modelo.
