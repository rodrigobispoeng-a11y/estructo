## 11/12/2026 — IU.F41: selecionar pinta só o que entrou ou saiu da seleção (I11)

Item I11 da segunda rodada do diagnóstico de desempenho.

- `VistaPlanta.selecionar` passa a `_estilo_selecao` os ids que entraram ou saíram da seleção; só os itens deles são
  repintados. Vale só se nada mais mudou desde a última pintura inteira (`_assinatura_do_estilo`: itens, cores,
  estado e modo de plotagem, zoom e escala) e fora da plotagem; senão pinta tudo, como antes. O primeiro clique depois
  de um zoom continua pintando tudo (o tracejado na tela é em pixels), como hoje.
- OBRA-7, pavimento maior (6.027 itens): selecionar 93 ms → 2 ms por clique (o primeiro depois do zoom, 93 ms).
- Teste: `tests/test_selecao_so_o_que_mudou_i11.py` (oráculo: caneta, pincel e cor de texto de todos os itens iguais
  aos da pintura inteira depois de cada troca de seleção).
