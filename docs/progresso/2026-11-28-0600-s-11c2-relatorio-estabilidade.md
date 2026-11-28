## 28/11/2026 — S.11c2 (relatório de estabilidade global na tela)

- Domínio (`estructo/analitico/estabilidade.py`):
  - `relatorio_combinacoes`: uma linha por combinação de ELU com vento (sem desaprumo), com CTot, CHor, M1 e M2
    característicos (verticais × 1, vento × ψ), FAVt (D-370), γz da combinação de cálculo e o fator dos horizontais do
    processamento (15.7.2); `agrupar` deixa a combinação governante de cada caso de vento, ψ e verticais.
  - `gama_z_do_caso`: o γz do caso simples agora usa só o deslocamento do vento (como o M2 do PORALF); o deslocamento
    das verticais fica no FAVt. `casos_verticais` inclui os casos verticais do usuário (D-469) no Nk.
  - `do_edificio`: pórtico, transferência, desaprumo e vento sempre (indicador; o critério D-368 diz se entram no
    dimensionamento), combinações e `segunda_ordem_global` para o maior γz de cálculo.
  - Árvore de explicação (`NoExplicacao`, `explicar_caso`, `explicar_combinacao`, `explicar_alfa`): combinação →
    ações → critérios → fórmula com o item → valores → resultado.
  - `desaprumo.gama_z` ganhou `deslocamentos` (outra combinação só para o u do ΔM); sem ele, igual a antes.
- Critérios novos: `favt_deslocamento_pp` (0,5), `favt_deslocamento_permanente` (0,75), `favt_deslocamento_variavel`
  (1), categoria Análise (D-370).
- Tela: janela «Estabilidade global» no botão da aba Análise › Estabilidade (estava em construção), não modal, cálculo
  fora da linha da interface; casos de vento e combinações em tf (troca para kN), situação colorida, explicação ao lado.
- Gráfico polar (pedido do Eng. Rodrigo, 28/11 01h25 Cuiabá, com a imagem do TQS): γz dos casos, FAVt ou γz de
  cálculo por ângulo de vento, centro em 1,0, faixas verde (limite de nós fixos), amarela (1,3) e rosa; o pior valor
  de cada ângulo (`estabilidade.pontos_polares`).
- Testes: `test_estabilidade_favt.py` (oráculo à mão: balanço com momento no topo e vento), `test_janela_estabilidade.py`.
- Capturas: `docs/capturas/S11c2-combinacao.png` e `S11c2-caso.png` (Residencial Alfa de 21/11 com vento de teste,
  V0 = 36 m/s, categoria IV, classe B, não gravado no exemplo).
- Pendências: ok visual do Eng. Rodrigo; D-370 (fração da variável, FAVt como critério de classificação); S.11d (ELS).
