## 11/12/2026 — D-1760: cabos das vigas protendidas pela RPU sob a viga e escala vertical exagerada do PRO####E

- `protensao/vigacalc/protensao_tqs.py`: `ler_cabos` divide as ordenadas desenhadas por ESC H / ESC V
  (`_exagero_vertical`; 1:75 × 1:50 = 1,5). Sem texto de escala, ou com as duas iguais, nada muda.
- `tqs/cabos_vigas.py`: com RPUs no pavimento (importadas do editor de lajes protendidas), cada viga protendida com
  RPU por cima recebe o cabo do PRO####E de mesmo número de cabos e perfil a 2 cm do da RPU; sem cabo assim fica o
  cabo calculado, com aviso para regerar a elevação no TQS, e a viga não entra no emparelhamento por comprimento e
  altura (que trocava cabos entre vigas de mesmo vão).
- Origem: diagnóstico da importação da OBRA-14 em memória (Térreo 0 de 13 vigas com cabo; Cobertura 8 trocas).
- Oráculo: cálculo à mão no próprio teste (viga 1000 × 30, cabo 20/5/20 cm, desenho × 1,5).
- Testes: `test_cabos_vigas_rpu_escala.py` (4 novos); subconjunto protensão/TQS/RPU/cabos todo passando.
- Pendente: rodar a importação real de novo com os PRO regerados e conferir cabo a cabo com o TABPRO.LST.

### Segunda rodada (11/12/2026, 00h30 Cuiabá)

- `protensao_tqs._exagero_vertical`: «ESC H= 1:75» e «ESC V= 1:50» em textos separados (o V 30 abaixo do H) também
  formam o par; antes só no mesmo texto ou na mesma linha, e o Térreo do ensaio ficava com k = 1.
- `cabos_vigas._tabela_ao_lado`: a tabela pode vir como `PROT-FOR####T` (edifício de 2024 da OBRA-14).
- `analitico/grelha.py`: D-1761, ponta entre pilares justapostos sem apoio duplicado.
- Testes: `test_cabos_vigas_rpu_escala.py` (+1 e o caso dos textos separados), `test_grelha_ponta_entre_pilares_d1761.py`
  (novo); subconjunto grelha/protensão/cabos/RPU passando.
