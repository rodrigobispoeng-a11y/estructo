## 13/12/2026 — IU.F74 Pré-aquecimento só depois de uma parada de verdade

A thread da seleção achou o `pre_aquecer` (IU.F62b) rodando logo depois de cada comando nas séries da OBRA-7 (50–60 ms,
uma vez ~370 ms). A regra de «máquina parada» olhava só o cursor e os botões. Um comando pelo teclado (Ctrl+Z), pela IA,
ou um clique sem mexer o mouse deixam o cursor no lugar, e a geração nova torna velhas as cenas dos outros pavimentos.
Assim o pré-aquecimento refazia uma por volta, a cada 0,4 s, logo depois do comando.

O que mudou (`estructo_ui/planta/cenas.py`)
- O relógio da parada volta a zero quando muda a geração das cenas, o pavimento ativo, a seleção ou o comando em curso.
- Também volta a zero com qualquer entrada no canvas da planta: clique, tecla, roda ou movimento (`marcar_atividade`).
  O filtro de eventos fica só no canvas e na viewport, nunca na aplicação.
- Teste: `test_parada_conta_desde_o_ultimo_comando_e_a_ultima_entrada`.

Medida (OBRA-7, xvfb, privado/DESEMPENHO/m2b/parada.py)
- Cenário: 25 s parados para pré-aquecer, depois 30 comandos (mover pilar 5 cm e Ctrl+Z alternados) sem mexer o cursor,
  1,8 s entre eles.
- Maior bloqueio no 1 s depois do comando: P50 101 → 64 ms, P95 118 → 73 ms, máx 119 → 80 ms.
- Pré-aquecimentos dentro desse 1 s: 85 → 0. As cenas continuam sendo refeitas depois, com a máquina parada.
- Os 64 ms que sobram são do próprio comando (conferência adiada e pintura), não do pré-aquecimento.
