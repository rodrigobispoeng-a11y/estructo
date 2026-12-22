## 20/12/2026 — IU.F153: menos vigas refeitas depois do comando

Frente do modelador, o «depois» da planta (o bloqueio logo depois do 1º quadro). Apagar a V423 no LAZER da OBRA-7
importada: amostragem `medir_modelador.py QUEM=1` com as vigas da planta (M3) em ~52 % do «depois». A conta por partes
desistia e refazia as 45 vigas (~22 ms) para 4 figuras mudadas: a nervurada L407 (34 × 24 m) que abre punha a caixa
inteira dela, com 1 m de margem, como mudada (31 vigas), e V404, V413 e V415, que só perderam o id da V423 em `apoios`,
punham as caixas inteiras delas.

**O que mudou:** `planta._vigas_que_tocam` (laje que muda: só as vigas cuja figura chega a 1 cm da caixa dela; a figura
lê a laje só por pontos de prova a 1 cm do contorno dela, em `_faces_rentes_a_laje`); `_so_apoios_de_vigas_que_nao_existem`
(ids sem viga não pesam em `escolhidos`); limite da conta por partes de 1/2 para 3/4 das vigas.

**Medidas (nuvem, janela, A/B × main, n=20, 3 rodadas):** apagar viga LAZER «depois» 42,3/40,0/41,3 → 37,5/34,8/37,4 ms;
1º quadro e total no ruído. `figuras_da_planta` depois do apagar: 27 → 24 ms (16 + 3 ms por partes × 22,7 inteira).

**Provas:** `tests/test_vigas_por_partes_lajes_iu_f153.py` (oráculo: a conta inteira depois de apagar com o ajuste das
lajes, desfazer, refazer e apagar laje). `tools/bench/igual_planta.py` com AJUSTAR=1, 11 obras × 150 comandos, sementes
153, 1530 e 1531: as mesmas diferenças da main, exceto 3 a mais numa cobertura de uma das obras (semente 1531) do mesmo tipo das
que a main já tem: o ângulo do apoio em viga difere no último algarismo (2,9501719010386487 × …696) depois do grip na
ponta de uma vizinha.

**Pendências:** diferenças da conta por partes que a main já tem com o grip na ponta (`apoios` e `arestas` de uma
vizinha: OBRA-1, OBRA-2 e outras três obras; e um ático sem vigas); o resto do «depois» é a conta
das vigas (~16 ms com 28 alvos) e a lista de edifícios (`_atualizar_no_edificios`, ~13 %).
