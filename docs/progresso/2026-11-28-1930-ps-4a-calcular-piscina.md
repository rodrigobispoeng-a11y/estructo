## 28/11/2026 — PS.4a: calcular a piscina e o mapa das tensões no solo

3ª revisão independente do PS.2/PS.3a/PS.3b: APROVADO. Da lista, já corrigidos: o fck diferenciado da parede ou da
laje governa o cálculo (o menor, teste `test_fck_diferenciado_da_parede_governa`) e o φt sem convergir passa ao maior
Ø (d a favor da segurança). Seguem na lista: cobrimento da face superior das abas, As de retração mostrado, aviso
quando nenhuma parede é do contorno, sobreposição de textos na planta, escada contada duas vezes.

PS.4a (pedido do Eng. Rodrigo, 28/11/2026: «Mostre as tensões na base apoiadas no solo, grelha sobre laje elástica»):
- `estructo/piscinas/processamento.py`: `calcular(projeto, edificio, pavimento, piscina)` com os critérios da Central;
  `mapa_solo` (σ = kv·w no centro de cada casca da base, por combinação), `pico_solo` e as verificações (σ máxima ×
  σadm nas combinações características, NBR 6122:2022, 6.2; tração no solo; flutuação; flexão; wk; cortante).
- Geotecnia › Piscinas › Calcular piscina (`janelas/calculo_piscina.py`): veredito, mapa de cores em planta com as
  paredes por cima e a legenda (escala sequencial; tração em laranja à parte), tabela das armaduras por face.
- Captura: `docs/capturas/ps-4-calculo-piscina.png` (piscina 6 × 3 × 1,4 m com abas, lençol, banco e escada).

Testes: `test_piscina_ps4_processamento.py` (equilíbrio do mapa da água à mão: Σσ·A = 96 kN; σ média 9,09 kPa;
σadm acusando) e `test_piscina_ps4_tela.py` (janela e comando).
Próximo: PS.4b (esforços por superfície e memória), depois PS.5 (detalhamento).
