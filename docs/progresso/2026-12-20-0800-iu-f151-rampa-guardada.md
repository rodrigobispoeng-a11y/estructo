## 20/12/2026 — IU.F151: rampa das lajes guardada

Frente do modelador, a planta depois do comando. Amostragem da linha da tela no «depois» do apagar viga do LAZER
(OBRA-7 importada, `medir_modelador.py QUEM=1`): `figuras_da_planta` 60 % (vigas da planta 45 %, `rampa_da_laje` 14 %,
quase todo no `buffer` do shapely). A rampa era refeita para todas as lajes do ativo e dos vizinhos a cada comando, e
só a GARAGEM (vizinha de baixo) tem rampa.

**O que mudou:** `planta._duas_vigas_perto`: a laje com menos de duas vigas inclinadas cuja caixa cruza a caixa do
contorno alargada pela folga não é rampa (a faixa do shapely fica por dentro dessa caixa: triagem exata), sem montar o
polígono. `_rampa_guardada`: a resposta guardada (`lru_cache`) pelo contorno e pelas vigas inclinadas do pavimento, de
que ela só depende; contorno que não se guarda vai à conta direta.

**Medidas (nuvem):** `_figuras_lajes` da GARAGEM 1,49 → 0,32 ms e do TÉRREO 1,41 → 0,21 ms por chamada; no «depois»
da janela a diferença fica no ruído da nuvem (±5 ms).

**Provas:** `tests/test_rampa_guardada_iu_f151.py` (oráculo: a conta inteira, triagem desligada, em 1.200 casos
sorteados e numa rampa feita à mão). `tools/bench/rampas_iguais_f151.py` × main: iguais as 3.716 figuras de lajes
(ativo e vizinho, duas voltas) de 11 obras.

**Pendências:** no «depois» sobram as vigas da planta (M3, ~45 %) e o redesenho (figuras refeitas ~13 ms, desenhos e
cargas ~9 ms de CPU).
