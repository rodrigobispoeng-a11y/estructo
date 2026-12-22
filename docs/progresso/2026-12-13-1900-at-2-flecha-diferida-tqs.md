## 13/12/2026 — AT.2: flecha diferida como a grelha não linear do TQS (D-2241)

- Thread «Alinhar os padrões de cálculo às escolhas do TQS» (regra D-2240). Lidos os critérios GRELHANL do TQS
  (`ILENTA` = 1, `ALFAF1` = 1,5, `ALFAF2` = 1,3, padrão de fábrica e das obras) e a página «Grelha Não-linear» do TQS.
- `flecha_diferida_metodo` ganha «αf por parcela de carga (como o TQS)», agora o padrão; critérios novos
  `flecha_alfa_peso_proprio` e `flecha_alfa_permanentes`.
- `els_grelha`: o corpo do incremental virou `_resolver_caminho` (o incremental proporcional usa o mesmo, sem mudança de
  resultado); novos `grupos_da_flecha`, `resolver_por_parcelas` (parcelas em ordem: PP, demais permanentes,
  variáveis) e `combinar_resultados`.
- `vigas.processamento`: `LongoPorParcelas`, `deformada_longa`; `flechas_da_viga` (uma grelha por viga e as flechas em
  paralelo) passa a seguir o método do critério. `flechas_grelha.calcular` usa o mesmo longo prazo nas lajes.
- Testes: `test_flecha_diferida_tqs_d2241.py` (superposição linear 1e-6, faixa à mão 5 % sem e com fissura, vigas com a
  deformada combinada). Os oráculos do αf da norma ficam com o fixture `padroes_antes_da_d2240` (sem mexer neles).
- Laje de teste 4 × 16 m: 74,7 mm (αf da norma, × 3) → 58,0 mm (como o TQS, × 2,33).
- Pendências: alvenarias como o `IMEDIATA2` do TQS; conferir numa obra contra a listagem de flechas do TQS.
