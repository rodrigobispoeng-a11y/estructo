## 21/12/2026 — VI.11c2y: barras da altura útil das vigas pela tabela de arranjos do TQS (D-2435)

- **Item:** VI.11c2y (fila da frente A: aço da obra-padrão fora de 1 %).
- **Achado:** nas vigas com o aço necessário 1 a 3,4 % acima ou abaixo do TQS, os momentos batem a 0,4 % e o As do
  RELGER sai exato com o «CG» que ele lista; a diferença é a escolha das barras que dão a altura útil (D-2311). O TQS
  percorre uma tabela de arranjos em ordem de área (PRJ-0001.INS) e aceita um pouco menos de área.
- **O que mudou:** critérios `vigas_d_tabela_barras_tqs` (sim) e `vigas_d_tolerancia_barras` (0,025);
  `dimensionamento.TABELA_BARRAS_TQS`; `barras_do_arranjo` com a tabela; em `_flexao_pelo_arranjo`, num ciclo entre
  dois arranjos fica o que voltou. Só a altura útil do cálculo muda; o desenho segue o detalhamento.
- **Medido (`tools/bench/linhas_validar_obra.py --sem-folga-tres-casas`):** obra-padrão aço ≤ 1 % 509 → 515/536
  (esforços, reações e γz iguais); geometria especial: As de flexão a 1 % 20 → 27 das linhas que mudaram, nenhuma sai
  da meta (com 3 % de tolerância a Tipo V6 saía: 8,28 × 9,00). `tools/bench/barras_arranjo_relger.py --tabela`:
  As a 1 % dos 277 negativos 225 → 250.
- **Testes:** `tests/test_vigas_tabela_barras_d2435.py` (contas à mão); testes das vigas (250 arquivos, `-n 2`) sem
  falha; `test_memoria_global_pg56` travou uma vez com `-n 3` (fork com a máquina cheia) e passa sozinho.
- **Pendências:** Tipo V8 no P9 (vão 1 à direita), TQS 3 ø16 para 6,23 (hipótese: barras do apoio escolhidas uma vez
  para os dois lados); 35 negativos com barras diferentes do RELGER (D-2435, «Aberto»).
