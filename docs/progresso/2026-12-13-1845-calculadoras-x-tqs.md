## 13/12/2026 — Calculadoras do Estructo × calculadoras do TQS V26 (1ª rodada)

- Rodadas no TQS V26 (notebook, calculadoras isoladas): consolos (8 casos), almofada de elastômero (3), flexão
  composta normal (4), fissuras (1). As saídas do TQS ficam fora do repositório (pasta calculadoras-tqs do projeto).
- Flexão composta: As a menos de 1 % do Estructo nos 4 casos (retangular, T e flexo-compressão simétrica).
- Fissuras: σs e região de envolvimento batem; o TQS toma a maior das duas expressões e η1 = 1 no modo área
  (D-2250). Mínimo da T: D-2251. Pela regra de 13/12 (padrão = TQS), as duas viram critérios das vigas com o padrão do
  TQS: `vigas_wk_maior` e `vigas_as_min_t_pela_alma` (a norma como opção); oráculos antigos com o fixture
  `vigas_norma_antes_d2250`.
- Roadmap: P.12e1 com os pedidos de 13/12 (consolo e almofada na mesma janela, consolo no modelador e no
  processamento global, NBR 9062 como o TQS); P.12e4 nova (molas da fundação, depois ao pórtico pela ISE).
- Pendentes: molas (a calculadora do TQS fecha ao calcular fora do menu do TQS), calculadoras do editor de vigas.
