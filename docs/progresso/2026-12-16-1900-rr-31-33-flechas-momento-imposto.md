## 16/12/2026 — RR.31 a RR.33 flechas da grelha não linear com momento imposto, em lote e sem ler os nós

Frente RR (thread «Cortar o tempo do processamento global (6)»).

- OBRA-7 importada hoje do pacote do TQS (com o engaste parcial das vigas nos pilares do AT.2c, 0,9): a flecha da
  06-LAZER levava 237 s (e não os ~68 s medidos antes com uma importação mais antiga). Perfil: cada iteração da grelha
  não linear voltava ao `resolver_snapshot` inteiro (o caminho rápido do FL.1 recusava o momento imposto): duas
  montagens e duas resoluções por iteração.
- RR.31: `_resolver_montado` com `dados` faz a 2ª passada do momento imposto com os `_Dados` da 1ª, trocando só os
  elementos das pontas rotuladas; a `ResolucaoComTrocas` não recusa mais o momento imposto. LAZER 237 → ~115 s.
- RR.32: `nucleo._esforcos_dos_elementos` recupera em lote (np.matmul das pilhas t, k, f) os elementos sem GL
  liberado, com as pilhas das duas últimas listas guardadas por linha (`_pilhas`); `_rigidez` soma as cargas num
  `add.at` só. Os mesmos bits (o matmul em pilha faz o mesmo gemv por elemento; o add.at soma na mesma ordem).
- RR.33: `nucleo.resolver_parcial` (`Resolvido.resultado()`) e `snapshot.ResultadoParcial` (`completo()`): as iterações
  que não fecham a etapa só leem os esforços das barras.
- OBRA-7 (nuvem, 4 núcleos): 14 flechas capturadas iguais bit a bit à main (`tools/bench/flechas_pavimento.py`),
  CPU 822 → 327 s (LAZER 237 → 86, a 2ª maior 198 → 75 s); global sem pilares 924 → 596 s (a main com a captura das
  flechas ligada), vigas 07e2fca1973b iguais.
- Rust: as contas que sobram na iteração passam pelo BLAS (produtos 12 × 12), pelo LAPACK (inversa da condensação) e
  pelo SuperLU; um porte não daria o mesmo resultado bit a bit. O ganho veio de não fazer conta jogada fora.
- Testes: `tests/test_esforcos_em_lote_rr32.py` (lote e pilhas guardadas iguais ao laço, resolver inteiro igual) e
  `tests/test_flechas_remontagem_fl1.py` (trocas com momento imposto iguais à montagem inteira, uma montagem só;
  resultado parcial igual ao completo).
- Fila: montagem da rigidez (~15 s na LAZER, coo → csr a cada iteração), redução e fatoração (SuperLU ~16 s),
  `_Rigidez` das barras com o fator mudado (~9 s), `_Calculo.novos` (~8 s).
