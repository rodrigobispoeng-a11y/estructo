## 14/11/2026 — P.9d Memorial detalhado dos elementos escolhidos

- `emitir.memorial_da_selecao(projeto, edificio, documento_ids, caminho, data)`: gera o memorial no nível Detalhado
  só dos detalhes escolhidos.
  - Fica fora da lista de emissão: não gera revisão («Rev. --») e não muda o edifício.
  - O detalhe sem memória (desenhado à mão) é avisado; se nenhum escolhido tiver memória, nada é gravado.
- Árvore: a pasta de detalhes aceita Ctrl/Shift para escolher vários. O menu do detalhe ganhou «Memorial detalhado…»,
  que abre a escolha do arquivo PDF (`JanelaPrincipal.memorial_detalhado`).
- Testes: `tests/test_memorial_selecao_p9d.py`. `test_verificar_p7j` passa a contar a ação nova no menu.
- Captura: `docs/capturas/P9d-memorial-selecao.png`.

Pendência: a seleção pela planta e pela lista entra quando essas telas tiverem seleção de detalhes. O formato do PDF
continua provisório (D-267).
