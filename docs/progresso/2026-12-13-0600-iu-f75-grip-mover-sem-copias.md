## 13/12/2026 — IU.F75 grip e mover sem cópias e contas repetidas (resto do M3)

Continuação do M3 (planta.aplicar e o comando) na frente «modelador sem travar». Resultado idêntico ao da main.

### O que mudou

- `estructo/modelo/elementos.py`: `_linha_sobre_a_laje` (conferência das cargas lineares, K.4d) guardada pelo valor
  dos pontos, do contorno e dos furos; o «antes» do comando seguinte acha a resposta pronta. O contorno é preparado uma
  vez (`pg.preparar_poligono` / `pg.ponto_no_poligono_preparado`, o mesmo corpo de `ponto_no_poligono`, que fica
  intacto). No grip do Tipo-01 da OBRA-7 a conferência das lajes com paredes era 30 ms do comando.
- `estructo/modelo/elementos.py`: `__deepcopy__` próprio de `VazioLaje`, `VigotasJustapostas` e `CargaLinearLaje`
  (objeto novo da mesma classe, `memo` respeitado, números, textos e tuplas de números passados como estão, como o
  `deepcopy` faz). O grip numa nervurada copiava a laje 4 vezes (estado do J.22 antes e depois, `_copiar_campos`,
  ajuste das lajes): 3,6× mais rápido.
- `estructo/planta.py`: as figuras das cubetas da laje são refeitas só quando muda a nervura, o nome ou o tipo; o
  contorno entra só com vigotas justapostas (`justapostas_da_laje` o lê; `cubetas_da_laje` não).
- `estructo_ui/planta/desenho.py`: figura que fica na cena só repõe os dicionários em que gravou.

### Conferência

- `tests/test_grip_nervurada_m3.py`: ponto no polígono preparado × original (pontos sorteados, vértices, lados e
  perto deles); linha sobre a laje × o laço antigo copiado no teste; cópia funda × `deepcopy` genérico (objeto
  compartilhado, atributo extra); cubetas guardadas × refeitas, e refeitas com justapostas (mutação conferida).
- Roteiro `privado/DESEMPENHO/m3b/m3_dif.py` rodado na main e no ramo em 7 obras (OBRA-7, ED-TREL, OBRA-3, LEILA,
  OBRA-1, RAQUEL, FERNANDO): comandos sorteados com e sem a conferência adiada, desfazer, refazer e validação inteira;
  ~2.900 passos, saídas iguais (aceite/recusa, modelo, cubetas, validação).

### Medidas (OBRA-7, nuvem, xvfb, «Só planta», 12 por série; P50 / P95 em ms)

| Ação | main | ramo |
|---|---|---|
| Grip TÉRREO | 187 / 408 | 161 / 291 |
| Grip GARAGEM | 261 / 1.001 | 146 / 172 |
| Grip TIPO-01 | 335 / 1.059 | 147 / 190 |
| Mover pilar TÉRREO / GARAGEM / TIPO-01 | 176 / 141 / 153 | 150 / 118 / 128 |
| Desfazer TÉRREO / GARAGEM / TIPO-01 | 141 / 131 / 134 | 127 / 107 / 113 |

### Pendências

- A pintura da planta inteira é 38–54 ms de cada número (M1c, placa de vídeo: ~4 ms no notebook).
- Sobra na planta: vigas perto do que mudou (TÉRREO 31 ms: a roda de 3 voltas pega 37–57 das 69 vigas), X dos vazios
  (TÉRREO 19 ms; a união das faces muda a conta de longe, já descartado no M3), figuras na cena 7–22 ms, seleção da
  árvore depois do grip (~7 ms, percorre a árvore inteira).
