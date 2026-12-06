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

### Pedidos seguintes do Eng. Rodrigo (06/12/2026, mesma noite)
- Pilares da elevação da passiva: o apoio da viga avulsa era «PILAR» e o desenho espera `vigas.entrada.PILAR`
  («pilar»); agora desce 40 cm com a quebra, como nas vigas do modelo.
- Passiva editável como a de uma viga comum: os pedidos do editor das vigas (tipo de estribo, juntar, agrupar, apagar,
  inserir, faixas de estribo, pele, corte, bitolas impostas) ficam na calculadora (`edicoes_passiva`, os campos da
  `Viga`) e a passiva se refaz por `vpro.detalhar_passiva(..., edicoes=)`, como no processamento das vigas; a edição
  à mão volta no detalhe refeito (`reaplicar_edicao`). Furos só na viga do modelo.
- Fretagem «calcular e detalhar» (opção na janela, ligada por padrão): `protensao.desenho.fretagem_no_documento` com
  σpi/fptk da calculadora.
- 3D: botão «Ferros em 3D» (passiva, cordoalhas, ancoragens realistas do VigaCalc e fretagem no mesmo sistema). A
  perna do U da fretagem apoiada na longitudinal passou a contato esperado (`colocacao._viga`), conferido pelo raio
  nominal. Fica o C1 de ~1 mm entre o estribo e a barra de cima no desvio da emenda (gerador do 3D das vigas comuns).

## Det. Fretagem, pedidos de 06/12 (noite)

- U dentro da seção em magenta (nível «Estribo na seção»), como o estribo do Corte A; o ferro da tabela passa a ser o
  croqui do U («C») embaixo do detalhe, com a perna (25) e a altura (40), e a chamada embaixo dele.
- Cotas no estilo da cota da seção dos pilares (`pilar_detalhe._Det.cota`: linha contínua, tique a 45°, texto verde),
  no nível novo 251 «Cotas do detalhe» (verde na tela pelo `cores_tela`; na folha, camada dos textos).
- Bloco da ancoragem igual ao da elevação dos cabos (blocos PROT-ANC-ATIVA/PASSIVA do escritório, sem a ponta de 90 cm).
- Chamada pontilhada «2 ø 10» das transversais cortadas, como no Corte A.
- 4 transversais por U (antes 3): a nova na perna de baixo a 15 cm da curva (`fretagem.geometria`); nota «(U e
  transversais nas duas pontas da viga)» (o detalhe mostra o início, o fim é simétrico).
- Contorno antes da hachura, na ordem do Corte A.
