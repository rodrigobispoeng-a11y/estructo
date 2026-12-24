## 24/12/2026 — Revisão linha a linha do código (1): erros

Pedido do Eng. Rodrigo (24/12/2026): conferir todas as linhas em busca de erro, repetição e código sem uso.

Varredura automática de todo o código (`estructo` e `estructo_ui`, 1.274 arquivos): regras de erro do ruff, pyright, importações dentro de
função, assinatura de cerca de 56 mil chamadas contra a função real, nomes de campo, critérios, chaves de dicionário e textos comparados.

Corrigido:

- «Corte da piscina» (Geotecnia › Piscinas) caía com erro ao traçar o corte e nada entrava na piscina.
- Vigas protendidas usavam sempre ψ1 = 0,4 e ψ2 = 0,3; agora seguem os critérios e os ψ próprios dos casos (D-2870). Sem critério
  mudado, o resultado é o mesmo.
- Sapata: um projeto do SapataCalc com verificação em lote dava erro de módulo inexistente; agora a mensagem é clara.
- Muros e cortinas: um cálculo de comprimento de trecho e uma condição da armadura que nunca valiam, tirados sem mudar resultado.

Testes: `test_piscina_ps4_tela.py`, `test_protensao_criterios.py` e os do SapataCalc.
