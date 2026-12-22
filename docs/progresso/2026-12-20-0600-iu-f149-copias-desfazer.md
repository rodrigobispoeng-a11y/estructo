## 20/12/2026 — IU.F149: cópias do desfazer sem o `deepcopy` nó a nó

Frente do modelador. No notebook o apagar viga do LAZER (OBRA-7 importada, 3D à vista) ficava em 61 ms, com o cProfile
do comando em ~77 % no `copy.deepcopy`. Na nuvem, domínio parte a parte (`tools/bench/apagar_viga_partes.py`): as cópias
pesadas eram a nervura da L407 (0,8 ms), os dados do TQS de cada viga (`armadura_tqs`, 0,15–0,35 ms por viga, copiados 4
a 6 vezes: planejamento, os dois estados do J.22 e o `aplicar`).

**O que mudou:**
- `elementos.copia_dos_dados`: os campos só de dados do TQS (`armadura_tqs`, `desenho_tqs`) pela ida e volta do
  `pickle` (mesmo valor, mesmos tipos, partilha interna mantida, `memo` respeitado); o que o pickle não leva cai no
  `deepcopy`. Pilar, Viga, BlocoEstacas e Sapata ganham o `__deepcopy__` do M3 (`_copia_funda`) com esses campos por
  ela; `_copiar_campos` e `_estado` usam `copia_do_campo`.
- J.22: o estado «antes» de cada elemento guarda os próprios valores dos campos (`_estado_sem_copia`), pela mesma regra
  do `_instantaneo` do rollback (o `aplicar` troca os valores com setattr e nunca muda um por dentro); o «antes» dos
  elementos da propagação vem do `e.antes` da diferença, sem cópia. O «depois» continua copiado (é o valor vivo).

**Medidas (nuvem, A/B × main):** domínio do apagar V423 20,2 → 15,0 ms (planejar 2,7 → 1,5; executar 9,6 → 5,9). Na
janela com o 3D (`medir_modelador.py`, LAZER, n=20, duas rodadas): cmd 33,6/26,2 → 22,8/22,2 ms.

**Provas:** `tests/test_copias_desfazer_iu_f149.py` (oráculo: o `deepcopy` genérico da biblioteca e o `_estado` copiado
antes do comando; J.22 fora de ordem aceita e recusa como antes). `tools/bench/copias_iguais_f149.py` × main
(`PYTHONHASHSEED=0`): saídas iguais (`cmp`) em 11 obras (as 10 da emissão e a OBRA-7 importada), 1.140 comandos
(diferença, estados do J.22, edifício depois de executar/desfazer/refazer) e 3.489 elementos copiados.

**Pendências:** sobra a nervura copiada 3 vezes por comando (ajuste, «depois» do J.22, aplicar; ~1 ms cada na nuvem) e o
`ajustar_lajes` (~7 ms). Medir no notebook.
