## 27/12/2026 — AS.7d: furos, parafusos e chumbadores pela mesma distribuição

- A ferramenta «Furos e parafusos» da vista de trabalho cria furos sem parafuso, parafusos ou chumbadores, com a chave no alto do painel (D-3536).
- Distribuições: por um ponto, no centro ou no canto; em um retângulo de dois cantos, pela borda ou pelo passo; polar, com o diâmetro digitado ou um segundo
  ponto, volta inteira ou só um ângulo. A prévia mostra o retângulo ou o círculo e cada furo antes do último clique.
- O furo sem parafuso vale em perfis e chapas, em todas as peças encostadas ou só na da frente. Conta na ficha e no arquivo NC, e não na lista de parafusos.
- Parafusos e chumbadores aceitam furo maior que o padrão e a cabeça do outro lado.
- Nas propriedades, um tipo vira o outro nos mesmos lugares.
- A ficha do perfil sem ligação passa a cotar os furos também na altura, com a chamada «8ø18», e a mostrar a mesa quando há furo nela.
- «Conferir modelo» aponta o furo que ficou fora das peças. Vale também para a IA, em `criar_furos_e_parafusos`.
- A ligação guardada na biblioteca leva também o furo sem parafuso, o diâmetro dele, as peças escolhidas, o escareado e o oblongo do perfil.

Aprovado pelo Eng. Rodrigo em 27/12/2026. Testes: `tests/test_furos_e_padroes_as7d.py` e `tests/test_furos_e_padroes_na_tela_as7d.py`, com contas à mão. Capturas: `tools/bench/capturar_as7d.py`.

Pendente: AS.7e, mudar a distribuição de um grupo já lançado.
