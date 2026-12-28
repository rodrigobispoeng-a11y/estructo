## 26/12/2026 — AS.9j Prancha da laje de steel deck

- Uma planta por área: chapas com as marcas da lista, vigas de apoio com perfil e número de pinos, barras sobre os apoios, sentido das nervuras, cotas,
  eixos e marcas dos cortes. Ao lado, quadros de chapas e pinos, armadura e laje (área, concreto, arremate de borda, escoras, cobrimento) e notas.
- Cortes 1:10 do apoio interno, da borda na ponta das chapas e da borda ao longo delas; lajes iguais dividem os cortes.
- Tela e barras sobre os apoios escolhidas pela NBR 8800:2024, N.3.2.1 e L.5.2 (D-3683), com escolha à mão na macro.
- Oráculos: contas à mão no teste. Testes: `tests/test_prancha_steel_deck_as9j.py`. Capturas: `docs/capturas/AS.9j-*.png` (`tools/bench/capturar_as9j.py`).
- Revisão independente: reprovou a emissão que caía com viga de concreto no apoio, as cotas projetadas da área girada, o apoio comum que podia ficar sem
  barras ou com barra curta e pavimentos com perfis diferentes numa planta só. Corrigidos com teste.

Pendências: armadura sobre a viga paralela às nervuras (N.3.2.1.4), só em nota; prancha de telhamento e de paredes (AS.9b).
