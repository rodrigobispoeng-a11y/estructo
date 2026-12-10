## 10/12/2026 — BR.3: estaca broca verificada pela reação, com a carga admissível pela sondagem (FundaCalc)

- `estructo/fundacoes/estacas/broca_carga.py`: tradutor para o motor do FundaCalc (`fundacalc.calculo.calcular`,
  escavada sem fluido). `capacidade` (estrutural e, com sondagem, geotécnica; sondagem mais próxima, profundidades
  pelas cotas), `verificar` (Nk × Padm), `processar` (reação característica na base pelo pórtico resolvido) e
  `avisos_de_brocas` (Central, origem «estacas broca», BR-01 a BR-05).
- `broca.extremos`: cotas do topo (fundo do baldrame) e da base; `comprimento` passa a usá-lo.
- Processamento global: passo «Estacas broca» no grupo fundações (`execucao_global.BROCAS`), resultado em
  `ResultadoGlobal.brocas`; a janela registra a Central e a linha «Estacas broca: n de m verificada(s)».
- Testes: `tests/test_broca_carga.py` (oráculo à mão de Aoki-Velloso por Cintra e Aoki, 2010, e da carga estrutural
  da NBR 6122:2022, tabela 4; sem sondagem; NA acima da ponta; global e Central).
- OBRA-3 R02 (sem sondagem no modelo): PB4 Nk = 7,1 kN, PB5 Nk = 14,5 kN; Padm estrutural 240,3 kN; avisos BR-02
  (sem sondagem) e BR-03 (L = 1,70 m < 2 m). Detalhe e prancha sem mudança.
- Dúvidas: D-1404 (carga e esforços da verificação), D-1405 (broca abaixo de 2 m). Próxima D-1406.
