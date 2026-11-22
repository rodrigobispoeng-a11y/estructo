## 22/11/2026 — P.17n Limpar edifício

Pedido do Eng. Rodrigo (19h26 Cuiabá): botão na ribbon para limpar os dados de processamento, desenhos e relatórios de
um edifício.

O que mudou:
- Domínio `estructo/limpeza.py` (sem Qt): levantamento por categoria, diferença de domínio que apaga os documentos e as
  vistas (um Ctrl+Z), registro do processamento zerado e arquivos da pasta de resultados; documento em folha emitida
  protegido, salvo com a opção «Folhas já emitidas» marcada (pedido das 19h37 Cuiabá). Hipóteses na D-459.
- Tela: «Limpar edifício» em Ferramentas › Modelo; janela com as categorias, contagens, desenhos protegidos e o aviso do
  que não volta pelo desfazer; a Central e os resultados guardados na sessão também se limpam.
- Testes: `tests/test_limpar_edificio.py` (caso contado à mão no docstring); `tests/test_menu_ferramentas.py` com o
  botão novo.
- Capturas: `docs/capturas/p-17n-*.png`.

Pendências: confirmação da D-459 pelo Eng. Rodrigo; suíte completa só depois do ok visual.
