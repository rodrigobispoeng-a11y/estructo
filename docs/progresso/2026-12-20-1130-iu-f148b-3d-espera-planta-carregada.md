## 20/12/2026 — IU.F148b: o 3D espera a 2ª etapa da planta também com a máquina carregada

O teste `test_3d_espera_a_2a_etapa_da_planta_iu_f148` caía no Linux do CI sob carga (lotes de 06h33, 08h03 e 08h13 UTC)
e passava sozinho. Causa: o 3D esperava a 2ª etapa da planta até `ESPERA_MAXIMA_S` = 0,5 s pelo relógio; com a máquina
carregada a planta (relógio de 200 ms + duas voltas fatiadas) passava disso, o 3D se punha em dia com a planta ainda no
meio e as duas contas caíam juntas de novo, como antes do IU.F148. Reproduzido na nuvem com 12 laços de CPU ao lado:
main 1 falha por rodada; com a correção, 3 rodadas de 4 testes sem falha.

**O que mudou:** `ESPERA_MAXIMA_S` 0,5 → 5 s (só rede de segurança: a 2ª etapa sempre termina, pelo quadro ou pelo
relógio dela). Sem carga nada muda: o 3D aplica na volta seguinte ao fim da planta. Teste sem mudança.
