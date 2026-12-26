## 06/12/2026 — G.19f: cotas do Det. Fretagem no nível padrão das cotas dos detalhes

- O #983 (VP.8) e o #991 (G.19) mesclaram com dois níveis «Cotas do detalhe» (251 na protendida, 252 no padrão).
  `protensao/desenho.N_COTAS_DETALHE` passa a ser `estilos_cota.NIVEL_COTAS` e as cotas do Det. Fretagem saem direto
  nele por `_Det.cota(nivel=...)`; sai a regra duplicada de `cores_tela` (a do nome do nível já pinta de verde).
- Sem mudança no desenho (mesmo nome, cor e camada). Testes: test_vpro_vp8, cores_tela, estilos_cota (246 passam).
