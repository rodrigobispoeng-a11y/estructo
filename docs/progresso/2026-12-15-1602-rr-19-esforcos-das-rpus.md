## 15/12/2026 — RR.19 esforços das RPUs mais rápidos (hiperestático no pórtico)

Frente RR (thread «Cortar o tempo do processamento global (2)»).

- No global da OBRA-7 o processo do pórtico gastava ~250 s de 390 no hiperestático das RPUs das três plantas
  protendidas (`hiperestatico.pavimento_efetivo` → `elevacao_completa` → `esforcos_rpu.envoltoria_da_rpu`), em série
  depois das grelhas: cada RPU pedia os campos de momento de TODAS as lajes da mesma grelha de novo, e cada estação de
  cada RPU percorria todas as barras do pavimento.
- `esforcos_rpu.campos_guardados()` (bloco em `hiperestatico.calcular`, `cabos_planta.gerar_todos` e
  `detalhar_rpus.detalhar_todas`): as RPUs da mesma grelha reaproveitam os campos; fora do bloco nada fica guardado.
  `_na_caixa`: o corte de cada região só olha as barras cuja faixa toca a caixa do polígono (as outras nunca têm
  trecho no corte). Mesmo resultado, número a número.
- OBRA-7 (`tools/bench/hiperestatico_rpus.py`, conta como no pórtico): TIPO-03 54 → 7 s, PENTHOUSE_02 48 → 8 s,
  TÉRREO 177 → 113 s (o resto é a descida das grelhas de cima, que no pórtico já estão prontas); RPUs com o mesmo
  hash. No global (com RR.17 e RR.18): pórtico pronto em 593 → 415 s, global 1.014 → 798 s, vigas e documentos iguais.
- Tentativa descartada: mandar o hiperestático aos processos de trabalho junto com as grelhas (pórtico 391 → 210 s,
  mas as grelhas da transferência atrasavam ~100 s); com a conta mais rápida o ganho some.
- Testes: `tests/test_rr19_rpu_campos_rapidos.py` (o corte só com as barras perto é igual ao com todas, Hypothesis e
  cortes na borda; campos uma vez por grelha no bloco e nada guardado fora), mais os de `esforcos_rpu`.
