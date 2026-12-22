## 13/12/2026 — IU.CH1 linhas de chamada e cotas com osnap e prévia

Pedidos do Eng. Rodrigo (13/12/2026): «ao inserir uma linha de chamada, o primeiro ponto é a origem da seta, com
captura nos osnaps; ao clicar, a linha cria uma linha elástica e uma prévia da caixa de texto onde o texto será
posicionado; vale para todas as linhas de chamada» e «comportamento parecido para cotas: depois do primeiro e do último
ponto, a linha da cota já aparece presa ao mouse, pedindo o ponto que define o alinhamento».

### O que mudou

- `estructo/desenho/previa_chamada.py` (novo, sem Qt): a prévia da chamada (linha, patamar, ponta, letras Romans e a
  caixa com 0,5 mm de folga) e da tag (caixa centrada no cursor, linha saindo da borda), com a mesma geometria do
  desenho gravado (`AnotacoesNucleo.desenhar_anotacao`); o número da cota pela `GeometriaCota`.
- `estructo_ui/desenho2d/previa_chamada.py` (novo): os caminhos do Qt, com a medida da fonte Romans da tela.
- Modelador: texto com chamada e tag pedem o texto ANTES do 1º clique (a prévia já mostra o texto certo; a janela não
  pergunta de novo no fim); a tag inteligente reconhece o elemento no 1º clique e mostra a descrição; o 1º clique soma
  o «Mais próximo» aos osnaps ligados (a seta encosta em qualquer face); a linha tracejada genérica sai enquanto a
  chamada está na tela. Cotas: além da linha (que já vinha), o número da medida preso ao mouse.
- Editores de documento (armaduras, folha, típicos, ampliado): texto com chamada, tag, tag do ferro e tag inteligente
  mostram a chamada inteira presa ao cursor (`desenho_da_previa` nas ferramentas); as cotas mostram a linha e o número
  presos ao mouse depois dos pontos medidos (`cota_da_previa`), também na cota contínua.

### Conferência

- `tests/test_previa_chamada.py`: oráculos à mão (1 mm a 1:50 = 0,05 m; patamar 2 + folga 1 mm = 0,15 m; caixa a
  0,5 mm das letras; seta de 2,5 mm); no modelador a caixa da prévia envolve o texto gravado a 0,025 m em cada lado
  (mesma geometria); texto pedido uma vez; osnap «Mais próximo» só no 1º clique; cota com o número; editor com a
  caixa, a seta cheia e a cota presa ao mouse; tag do ferro com a descrição.
- Tempo: < 16 ms por movimento do mouse no modelador (edifício-modelo) e no editor; a conta pura < 4 ms.
- Testes vizinhos (chamadas, tags, estilos de anotação, ferramentas, cotas, capturas, snaps): 184 passaram.

### Capturas

`docs/capturas/iu-ch1-*.png`: chamada no modelador à direita e à esquerda (prévia) e gravada; cota no modelador; tag do
ferro, cota no editor (prévia e gravada).

### Pendências

- Marcação da vista 3D (Texto com chamada por arraste) fica como está: é arrasto, não clique a clique.
