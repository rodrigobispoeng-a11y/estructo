## 13/12/2026 — EM.11 Perspectiva na tela sem renderizar de novo

Pedido do Eng. Rodrigo (13/12): editor de folhas quase instantâneo. 3º ranking de desempenho, item 3: a folha
«Perspectivas da estrutura» renderizava as figuras de novo ao abrir (OBRA-3: 139 s), porque o arquivo guarda as
imagens a 300 dpi (emissão) e a tela pede 120 dpi.

O que mudou:
- `perspectivas_folha.arquivo_da_figura(reduzir_de=)`: a tela, sem a imagem a 120 dpi, reduz (Lanczos) a da emissão
  já pronta (desta sessão ou da tabela `imagens` do arquivo) em vez de renderizar; a reduzida não vai para o arquivo.
  Sem a da emissão, renderiza a 120 dpi como antes.
- `_memo_da_operacao`: os prismas do edifício (com o recorte dos encontros) uma vez por leitura da folha, para todos
  os documentos de perspectiva (eram 5 contas na OBRA-7).

Resultado (OBRA-7, nuvem, imagens de 300 dpi gravadas pelo «Gerar detalhamento», folha aberta depois de outra):
17,4 → 4,9 s, 6 → 0 renders. DXF e PDF não mudam (a emissão não passa por aqui).

Muda a tela: a imagem reduzida é mais lisa que a renderizada a 120 dpi (o pontilhado das cubetas some na tela; no
papel nada muda). Cartão ao Eng. Rodrigo com as capturas lado a lado (privado/DESEMPENHO/em10/).

Testes: `tests/test_folha_comandos_em10.py::test_tela_reduz_a_imagem_da_emissao_sem_renderizar` (oráculo: a redução
pelo Pillow no teste; contagem de renders).

Pendências: chave da imagem sem os prismas (o recorte ainda pesa ~2 s ao abrir a folha).
