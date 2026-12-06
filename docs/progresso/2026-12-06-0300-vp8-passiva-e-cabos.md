## 06/12/2026 — VP.8 passiva e cabos num detalhe só, com as ferramentas de edição do traçado

Pedido do Eng. Rodrigo (06/12/2026, depois do ok visual do VP.6): «quero ver a armadura passiva junto com a elevação
dos cabos; quero ver os botões de edição das elevações, de ajuste de traçado, como no FNSvigas».

O que mudou:
- `vpro.documento_viga`: a passiva (`detalhar_passiva` → `viga_desenho.documento`) e, abaixo, os cabos, com a face
  externa do 1º apoio no mesmo x; `aplicacao["protensao"]` no formato da viga protendida do modelo, então o editor de
  armaduras abre na aba «Protensão». O cabo ativo é o editável; os outros vêm abaixo dele.
- `vpro.aplicar_acao`: «Elevação do cabo» leva o grip mais perto ao z pedido (`elevar_ponto`) e «Trecho reto do cabo»
  deixa os grips do trecho na mesma altura (`trecho_reto`), suave, dentro do cobrimento e com o raio mínimo (o mesmo
  `_impor` do arrasto de grip); o resto muda só os ajustes do detalhe do cabo.
- `estructo_ui/janelas/editor_vpro.py` (`JanelaEditorVPro`): o editor de armaduras (`EdicaoDocumento`) com seletor do
  cabo; os pedidos da aba vão à calculadora, que recalcula; Ctrl+Z volta a ação; «Diagramas» traz a calculadora para a
  frente. O botão da calculadora passa a «Detalhar viga (passiva e cabos)».

Testes: `tests/test_vpro_vp8.py`. Capturas: `docs/capturas/VP8-passiva-e-cabos.png`,
`docs/capturas/VP8-trecho-reto-e-secoes.png`.

Pendências: fretagem atrás das placas (a da viga do modelo pede `VigaProcessada`) fica para depois; a tabela de
protensão da prancha também.
