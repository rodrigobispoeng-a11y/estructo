## 19/12/2026 — CB.1: carimbo editável na emissão

Pedido do Eng. Rodrigo (19/12/2026): editar livremente o carimbo das pranchas na emissão; dados preenchidos ou mudados à
mão em vermelho na tela e pretos na impressão; campo de texto para todos os dados, aberto com dois cliques no carimbo
ou pelo botão direito «Editar dados do carimbo».

O que mudou
- `Folha.carimbo_manual` ({campo: texto}) guarda só o que difere do automático; o resto continua acompanhando o projeto.
- `estructo/desenho/carimbo.py`: `CAMPOS_EDITAVEIS`, `aplicar_manuais`, `manuais_editados` e o comando de domínio
  `editar_carimbo(folhas, folha_id, manuais)` (nome estável, parâmetros serializáveis); `dados_do_carimbo` aplica os
  manuais e lista as chaves em «manuais»; `ElementoCarimbo.manual` marca os textos escritos à mão (os dois carimbos).
- Tela: `VistaFolha` pinta os textos manuais em vermelho (`COR_MANUAL`); dois cliques ou o botão direito no carimbo abrem
  `estructo_ui/janelas/carimbo.py` (um campo por dado que o modelo de carimbo desenha, ↺ por campo e «Tudo
  automático»); a janela principal grava como as outras alterações da lista de emissão (`SubstituirFolhas` na pilha das
  configurações, MOD-21: fora do Ctrl+Z do modelo; para voltar, ↺ ou «Tudo automático»).
- DXF/PDF: o texto manual vai na camada do carimbo, BYLAYER, como os automáticos (preto); a escala escrita à mão não é
  trocada pela escala da emissão.
- Com o template particular do escritório, autores e escritório continuam os do template (campos desabilitados).

Testes: `tests/test_carimbo_editavel_cb1.py` (11). Capturas em `docs/capturas/cb-1-*.png`, pelo
`tools/bench/captura_carimbo_cb1.py`. Revisor: reprovou na 1ª rodada (Ctrl+Z dito e inexistente; campos que o carimbo
do escritório não desenha; capturas fora do repo); corrigido.

Nota: o código escrito à mão vira o nome do arquivo emitido e não acompanha a revisão seguinte (fica como escrito).

Pendências: ok visual do Eng. Rodrigo.
