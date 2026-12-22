## 20/12/2026 — IU.CH3: prévias ao inserir (chamadas, tags, nuvem) e texto digitado na tela

Pedidos do Eng. Rodrigo (20/12/2026, 10h43 a 10h45 Cuiabá): prévia da posição final do texto em todas as chamadas e
tags; prévia ao vivo da nuvem de revisão; Texto e Nota como no AutoCAD (clicar, digitar na tela, Enter ou clicar fora).

Levantamento: a IU.CH1 (13/12) já cobria texto com chamada, tag, tag inteligente e tag do ferro no modelador e nos
editores. Faltavam a Chamada de detalhe (Ver) do modelador e a Tag do Detalhe BIM no 3D.

- Chamada de detalhe: entra em `COMANDOS_CHAMADA`; a tag «DET. n» da prévia e a gravada vêm de
  `comandos_modelador.campos_chamada_detalhe` (o mesmo número).
- Detalhe BIM: `EditorDetalheBIM.previa_da_tag` põe na camada (`CamadaAnotacoesBIM.previa`) a tag com o texto sugerido
  presa ao cursor, na cor da escolha; sai ao concluir ou trocar de ferramenta.
- Nuvem: `desenho2d.previa_chamada.nuvem` (os mesmos arcos em caligrafia do desenho gravado) no modelador e nos
  editores (`_Anotacao.nuvem_da_previa`); a diagonal elástica sai.
- Texto e Nota: `desenho2d/texto_na_tela.py` (caixa transparente, borda tracejada, letra com a altura impressa na tela,
  mínimo 9 px; a última linha de base no ponto, como a âncora do texto). Modelador: `perguntar_texto` abre a caixa
  quando o ponto já foi clicado. Editores: `_Texto` e a Nota recebem `pedir_texto(ponto)` e não perguntam mais antes
  do clique. Os ganchos `perguntar_texto` dos testes continuam valendo.

Testes: `tests/test_previas_insercao_20_12.py` (9) e os 311 dos arquivos de chamadas, textos, notas, nuvem e Detalhe
BIM passam. Capturas em `docs/capturas/PI1..PI4`.

Pendência: Título (G.18) segue com a janela própria («Em todos os pavimentos»).
