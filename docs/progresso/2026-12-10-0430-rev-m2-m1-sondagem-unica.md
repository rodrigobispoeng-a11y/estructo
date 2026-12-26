## 10/12/2026 — rev-M2/M1: sondagem com uma cópia só; cortina usa o motor do muro onde eram iguais

Revisão do código inteiro, lote 1, item (10) (relatório «Revisão do código inteiro, etapa 1», achados M1 e M2).

- **M2**: o leitor de laudos de sondagem SPT tinha duas cópias de ~1.300 linhas (`fundacoes/sapatas/sapatacalc/
  sondagem.py` e `fundacoes/cortinas/motor/sondagem.py`), iguais a menos do nome do bloco nas mensagens de
  `validar_sondagem` ('boring' × 'furo'). Agora há `estructo/fundacoes/sondagem.py`, com o parâmetro `bloco`; as
  duas antigas reexportam (a da cortina fixa `bloco="furo"`). Mensagens conferidas uma a uma contra as cópias antigas.
- **M1 (resto)**: dos arquivos do motor do MuroCalc copiados duas vezes (muro e cortina), três eram iguais a menos dos
  imports: `unidades`, `armadura`, `empuxo`. O caminho da cortina passa a ser o MESMO módulo do muro (troca em
  `sys.modules`). Os demais (`secao`, `estacas`, `bloco_estacas`, `ancoragem`, `esforcos`, `estabilidade`,
  `dimensionamento`) dependem de `project`/`trecho` diferentes ou divergem de fato (a cópia do muro cortou os ramos de
  cortina): juntar exige escolher o comportamento, então ficam para depois, um a um, com o resultado medido.
- Testes: `tests/test_sondagem_copia_unica_m2.py`, `tests/test_motor_cortina_usa_muro_m1.py`; os testes dos motores de
  cortina e muro, da sondagem e das sapatas passam sem mudança.

Pendências: unir `ancoragem` (difere só no ELU por combinação, que a do muro já faz) e `estacas` quando `esforcos` e
`estabilidade` estiverem unidos.
