## 20/12/2026 — IU.F146: ajuste das lajes do comando mais curto

Frente do modelador. Depois do IU.F145, o ajuste das lajes (`contorno_lajes.ajustar_lajes`) era a maior parte do
comando de mover e apagar viga no LAZER da OBRA-7 importada: ~12 ms (CPU, nuvem), com os eixos dos painéis duas vezes,
a divisão das lajes (D-510) passando por todas as lajes, e a cobertura e o apoio das lajes perto.

**O que mudou:**
- `_dividir_lajes_cruzadas`: só as lajes cuja caixa (folga de 5 cm) toca um trecho de eixo que o comando pôs ou tirou
  (`_perto_dos_eixos_mudados`); nas outras o arranjo dos eixos dentro delas é o mesmo antes e depois.
- `planta.ligacoes_pela_face` guardada pelo valor (eixos, pilares, faixas, folga), como `paineis`: o arranjo de antes do
  comando é o de depois do anterior.
- As três condições de abrir a laje avaliadas da mais barata à mais cara, só até a primeira verdadeira.
- A laje aberta ou fechada pelo ajuste é `copy.copy` (rasa): o `aplicar` copia fundo cada campo para o modelo.

**Medido (nuvem, LAZER, só planta, CPU, n = 12, A/B × main):** ajuste 12 → 8 ms; mover viga 30,5 → 25, apagar viga
39 → 35,5 ms até o quadro.

**Provas:** `tools/bench/ajustar_lajes_iguais.py` main × ramo em 11 obras (1.140 comandos, diferença e edifício depois
de executar, desfazer e refazer): iguais. `tests/test_ajuste_lajes_curto_iu_f146.py` contra o ajuste de sempre no
edifício-modelo (apagar, mover, esticar cada viga e dividir cada laje).

**Pendências:** medir no notebook com o IU.F145; histórico (`_estado` do J.22 copia fundo antes e depois, ~4 ms).
