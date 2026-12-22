## 13/12/2026 — D-2079 sobrecarga reduzida nos pilares e fundações e nó da estaca sem γn (OBRA-7)

- `analitico/sobrecarga_reduzida.py`: caso «Variável reduzida» no pórtico (`portico_resolvido`), redutor por nível
  (`Pavimento.redutor_sobrecarga` ou NBR 6120:2019, 6.12, contada de cima), troca da «Variável» nas combinações de ELU
  e características de pilares, sapatas e blocos (`combinacoes_de_pilares`); o gerador não vê o caso.
- `tqs/redutores_sobrecarga.py`: o quadro «Fatores de redução de sobrecarga por piso» do ESPACIAL/FLCARRPO.LST vai ao
  pavimento pela cota, na importação da pasta. Redução opcional: só o redutor informado reduz (Eng. Rodrigo, 13/12); a NBR só sugere.
- `blocos/nos.verificar(gama_n_estaca=)` e critério `blocos_gama_n_no_estaca` (padrão 0, como o TensEst do TQS).
- Critério `cargas_reducao_sobrecarga` (padrão 1).
- Testes: `test_sobrecarga_reduzida_d2079.py` (7, equilíbrio à mão 360 → 288 kN), `test_blocos_no_estaca_sem_gama_n_d2079.py` (3).
- D-2079 decidida (13/12 01h06 UTC). Pendências: B2/B10/B12/BE18+BE56 pelo CEB-FIP como o TQS (7 a 24 estacas); campo do redutor
  no painel do pavimento (tela); rodada completa da OBRA-7 com a main.
