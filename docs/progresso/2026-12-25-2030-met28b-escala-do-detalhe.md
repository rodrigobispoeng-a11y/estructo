## 25/12/2026 — MET.28b: ajustar a escala do detalhe metálico

Pedido do Eng. Rodrigo (25/12/2026, 19h00 UTC): «Permita ajustar a escala do detalhe mantendo a proporção de texto, cotas, tags, etc».

O que mudou:
- Trocar a escala de um desenho da estrutura metálica o refaz na escala nova (`aplicacoes/metalica_escala.py`): a peça muda de tamanho no papel e os textos, cotas, etiquetas, setas e
  símbolos ficam com a mesma medida e procuram lugar de novo. Antes, na folha, só a vista mudava de escala e tudo esticava junto.
- Onde: «Escala da vista» e «Escala…» do botão direito na folha, e a caixa «Escala» do editor do desenho. Uma ação do desfazer. O detalhe continua «Gerada».
- Na folha, o desenho fica no mesmo centro; se sair da moldura ou cobrir um vizinho, encosta por dentro da moldura ou vai para o primeiro lugar livre.
- A escala escolhida fica guardada e vale nas próximas gerações. O detalhe típico é reconhecido pelo lugar do nó, porque o número dele muda com o modelo. A vista criada guarda a escala nela.
- Critérios novos «escala dos detalhes de ligação» (1:10) e «escala dos detalhes de base» (1:20), para todos de uma vez.
- O desenho editado ou verificado não é refeito, para não perder a edição: a peça muda de tamanho e os textos acompanham (`definir_escala`), sem redistribuir as chamadas.
  A escolha também fica guardada nele, e «Refazer pelo cálculo» devolve o desenho nessa escala. A cópia de «Salvar como» troca de escala do mesmo jeito, sem guardar a escolha.
- Detalhe verificado ou em folha emitida: a troca na folha pergunta antes, como ao salvar no editor (DOC-22).
- Sempre que a geração muda a escala de um desenho metálico (critério, número que passou para outro nó, «Refazer pelo cálculo»), a vista da folha muda junto, na mesma ação do desfazer.
- Escala de 1:1 a 1:1000, o limite do documento.
- «Essas ferramentas são voltadas para concreto armado e não metálica» (Eng. Rodrigo, 25/12/2026, 19h54 UTC): os desenhos metálicos abrem no editor das peças metálicas (MET.30), com a troca de
  escala nele; vale também para o rascunho. A captura antiga era da janela de armaduras.

Testes: `test_escala_do_detalhe_met28b.py` e `test_escala_do_detalhe_tela_met28b.py`. Capturas do galpão sintético por `tools/bench/capturar_met28b.py`.

Pendências: o quadro de nós, as listas e a simbologia não têm escala e ficam como estavam. Concreto armado e protendido não mudaram.
