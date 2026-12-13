## 13/12/2026 — IU.F76 vigas vizinhas e X dos vazios só perto do que mudou (M3b)

Continuação do IU.F75 (#1533) na frente «modelador sem travar».

### O que mudou

- `estructo/planta.py`, `_vigas_perto_do_que_mudou`: 2ª passada. As vigas perto do que mudou são refeitas primeiro,
  com as duas voltas de vizinhas delas; a que encosta numa refeita só é refeita (com as duas voltas dela) se a figura
  dessa refeita mudou. Com pilar mexido as vigas que chegam nele mudam quase sempre e a 2ª passada sairia mais cara:
  uma passada só, como antes.
- `estructo/planta.py`, `diagonais_dos_vazios`: o X de cada vazio sai da união só das faces cuja caixa chega a
  10 cm da caixa do vazio e fica guardado pelo valor do vazio e dessas faces. DECISÃO do Eng. Rodrigo (13/12/2026,
  02h30 UTC, «aceito a diferença»): o X muda no máximo 0,0003 mm (179 vazios de 4 obras reais: OBRA-3, OBRA-7 e mais 2),
  às vezes só na ordem das diagonais. Um cartão de 2 min antes tinha ficado em «manter idêntico»; a mensagem o
  substituiu.

### Conferência

- Vigas: `ESTRUCTO_CONFERIR_PLANTA=1` confere cada montagem por partes contra a conta inteira. Roteiro
  `privado/DESEMPENHO/m3b/vigas_dif.py` (grip, mover viga, mover pilar, apagar e desfazer em todos os pavimentos):
  1.274 comandos em 7 obras, sem diferença. Conferido que o roteiro pega o erro (mutação «nada refeito» levanta).
- 190 arquivos de teste das plantas, vigas, vazios e aberturas passam com `ESTRUCTO_CONFERIR_PLANTA=1`.
- `tests/test_x_vazios_perto_m3b.py`: o X pelas faces perto × a união de todas as faces (oráculo: a conta antiga),
  a menos de 0,001 mm; uma face longe não refaz nenhum X e uma face sobre um vazio refaz só ele.

### Medidas (OBRA-7, nuvem, xvfb, 12 por série; P50 / P95 em ms; antes = IU.F75)

| Ação | IU.F75 | IU.F76 |
|---|---|---|
| Grip TÉRREO | 161 / 291 | 130 / 261 |
| Mover pilar TÉRREO | 150 / 164 | 127 / 150 |
| Desfazer TÉRREO | 127 / 150 | 116 / 140 |
| GARAGEM e TIPO-01 | iguais dentro do ruído (sem vazios com X; vigas iguais) | |

### Pendências

- Pintura da planta inteira 40–58 ms (M1c, placa: ~4 ms no notebook).
- Mover pilar ainda refaz 28 ms de vigas no TÉRREO (as vigas que chegam no pilar e as vizinhas delas).
