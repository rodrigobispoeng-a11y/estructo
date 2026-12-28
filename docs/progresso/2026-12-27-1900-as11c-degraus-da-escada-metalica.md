## 27/12/2026 — AS.11c: degraus com cantoneiras, de chapa dobrada e de madeira

- `estructo/modelo/degraus_da_escada.py` (novo): cantoneiras de apoio, chapa dobrada com o espelho e prancha de madeira, nas escadas reta, em L e em U. No painel, «Piso» e «Preso à longarina» mostram só
  o que combina.
- `estructo/aco/degraus_da_escada.py` (novo): flexão oblíqua da chapa dobrada, prancha pela NBR 7190-1:2022 e a ligação com cantoneiras; entram nas linhas do degrau, da contenção lateral e da força no
  corrimão.
- A prancha tem marca própria (MD), peso pela densidade da classe, sem pintura e fora do corte de chapas; no IFC o material é madeira, e no 3D ela tem a cor dela.
- Dúvidas D-4343 a D-4345. Teste: `tests/test_degraus_da_escada_as11c.py`. Capturas: `tools/bench/capturar_as11c.py`.
- Pendências: com guarda-corpo nas longarinas, os degraus em cantoneiras pedem perfis mais fortes que os de partida (D-4343). Chumbador do pé encostado na longarina: AS.11d.
