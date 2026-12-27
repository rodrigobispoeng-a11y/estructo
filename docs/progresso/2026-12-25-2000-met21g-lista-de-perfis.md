## 25/12/2026 — MET.21g: lista de perfis da peça com o aproveitamento e troca pelo clique

- Pedido do Eng. Rodrigo, com o CYPE 3D como referência: na peça de aço, «Aproveitamento» em Propriedades abre todos os perfis da mesma família, do mais
  leve ao mais pesado, com resistência, esbeltez, flecha e o aproveitamento em verde ou vermelho. Clicar noutro perfil pergunta e troca no modelo
  («Substituir» ou «Substituir e processar»); Ctrl+Z desfaz.
- Os percentuais usam os esforços do pórtico do modelo de agora; o peso e a rigidez do perfil novo entram ao processar.
- O pilar com lances de perfis diferentes tem uma lista para cada perfil; as duas diagonais do X só à tração trocam juntas (D-3077).
- Flambagem local e distorcional dos 202 perfis dobrados do catálogo numa tabela pronta (`estructo/aco/criticos_catalogo.py`, gerada por
  `tools/gerar_criticos_dobrados.py`): a lista de uma terça caiu de 109 s para menos de 1 s, e «Otimizar perfis» usa a mesma tabela. Os números são os da conta
  das faixas finitas, conferidos por amostra no teste.
- Teste: `tests/test_lista_de_perfis_met21g.py`. Capturas `docs/capturas/MET.21g-*.png`, pelo `tools/bench/capturar_met21g.py`.
