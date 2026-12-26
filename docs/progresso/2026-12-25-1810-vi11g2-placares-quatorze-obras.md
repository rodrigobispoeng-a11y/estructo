## 25/12/2026 — VI.11g2: placares das obras-padrão repetidos, com cinco correções (D-3370 a D-3374)

Item: VI.11g2 (`docs/roadmap/23-vi.md`). Pedido do Eng. Rodrigo de 25/12/2026: continuar a validação das obras-padrão.

**O que mudou**
- Quatro variantes de lajes que só tinham sido comparadas no notebook entraram no placar da nuvem (furo na borda, duas de vigotas justapostas e a
  unidirecional com furo). São quatorze modelos e 25.546 linhas; 111 estavam fora da meta, 101 delas nas quatro novas.
- D-3370: nó da biela da sapata isolada sob o pilar com momento no limite do núcleo.
- D-3371: o «INE» do trecho com furo não corta a mesa da flexão.
- D-3372: faixa da nervurada bidirecional partida no recorte do pilar.
- D-3373: sobra de 11 cm e quatro vigotas de 12 cm nas justapostas.
- D-3374: faixas da treliçada que se cruzam junto da face do pilar.
- `tools/bench/barras_de_laje_gre.py` lia a coluna errada da seção da barra.

**Placar:** 12 linhas fora da meta em 25.546, nenhuma pior nos dez modelos anteriores. As doze: oito do EST-OP-LAJES e uma em cada um dos
EST-OP-TRANS-5, TRANS-16, FBO e JUSS. Quase todas são diferenças de 0,1 a 1,3 kN·m em esforços pequenos.

**Avaliado e não adotado:** `grelha_furo_sem_linha_na_borda` (D-2461). Ligado, tira a linha que sobra no FBO e piora em 22 % o negativo da
Cobertura do EST-OP-LAJES. Segue desligado.

**Testes:** `test_sapata_no_da_biela_d3370`, `test_mesa_viga_furo_da_laje_d2734`, `test_laje_nervurada_furo_na_viga_d2733` (agora com as 20 linhas do
.GRE) e `test_trelicada_faixas_junto_do_pilar_d3374`, com valores lidos dos arquivos do TQS ou contas à mão no próprio teste.

**Pendências:** obras-padrão novas para o que nenhuma cobre (decisão do Eng. Rodrigo).
