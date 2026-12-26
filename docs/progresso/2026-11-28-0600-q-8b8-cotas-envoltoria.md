## 28/11/2026 — Q.8b8 Cotas na planta e troca combinação/envoltória

**O que mudou**
- Planta do visualizador do bloco: cotas em cadeia (borda, eixos das estacas, borda) e total, em x acima do bloco e em y
  à esquerda (`PlantaBloco.cadeias`); a margem cresce quando as cotas estão ligadas, para não encostar no título.
- Camada nova «Cotas (planta e cortes)»; as cotas dos cortes do Q.8b6 também obedecem a ela.
- Caixa ao lado da «Vista 2D»: «Reações da combinação» ou «Envoltória (máx e mín)»; na envoltória, o rótulo de cada
  estaca mostra a maior e a menor reação com o nome curto da combinação de cada uma. A escolha entra no contexto.
- Testes: `tests/test_blocos_planta_cotas_envoltoria.py` (3).
- Captura: docs/capturas/Q.8b8-cotas-envoltoria.png.

**Pendências (restante do Q.8b)**
- Cores da vista em tokens do tema; «Por quê?» das reações e dos nós; a legenda do aproveitamento encosta nos rótulos das
  estacas de baixo em planta baixa.
