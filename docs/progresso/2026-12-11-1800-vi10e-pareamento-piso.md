## 11/12/2026 — VI.10e: pilares × TQS pareados pelo piso (D-1882)

- `comparar_pilares.piso_do_topo` e `cotas_dos_pisos`; `lances_do_estructo(..., cotas_pisos=...)` dá o piso de cada
  lance e `comparar_pilar` pareia pelo piso (o L.n do TQS); sem piso, continua pela ordem.
- Lance do Estructo sem par no TQS mantém N e armadura nas linhas «só no Estructo».
- `resultados_pilares.ler_selec`: seção nomeada entre aspas com espaço («'013 '») lida inteira.
- `tools/validar_obra.py` e o comando «Comparar pilares» passam as cotas dos pisos.
- Testes: tests/test_pilares_pareamento_piso_d1882.py (oráculos à mão).
