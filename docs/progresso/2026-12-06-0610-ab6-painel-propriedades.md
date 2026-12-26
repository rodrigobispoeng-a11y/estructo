## 06/12/2026 — AB.6 painel Propriedades dos elementos

Pedido do Eng. Rodrigo (06/12, 01h35 Cuiabá): «verifique também as janelas de propriedades de elemento e veja como
podem ser otimizadas e melhoradas». Varredura de pilar, viga, laje, sapata, bloco, escada, muro, furo e abertura.

Achados: painel de 250 px com rótulos em 3 ou 4 linhas e textos cortados; campos além da borda (escada, muro); abas do
pilar retangular e viga da escada lisa vazias à vista; Sim/Não em lista suspensa; bloco com «BlocoEstacas B1 · tipos
diferentes»; pilar com 51 campos sem busca.

O que mudou:
- `entrada.CampoChave` (Sim/Não como chave) e `entrada.CampoSegmentado` (2 ou 3 opções curtas lado a lado): continuam
  `CampoEscolha` (mesma API e sinais), só o desenho e o clique mudam; a roda do mouse não troca o valor.
- `inspector`: grade rótulo 40 % / campo 60 %, `RotuloElidido` (uma linha, «…» e o texto inteiro na dica), texto
  calculado que quebra, subtítulo com o tipo, busca de propriedade acima de 12 campos, rótulo âmbar no campo alterado,
  campos que não se aplicam fora da tela (`travados` e a regra `ocultos_para(valores)` do adaptador, reavaliada a
  cada escolha na tela). `LARGURA_PROPRIEDADES` = 320 px no modelador.
- `AtributosPilar.ocultos_para` (abas pela forma, canto só no Em L) e `AtributosEscada.ocultos_para` (viga só na
  espinha de peixe e no balanço; lado e posição dos degraus só no balanço).
- Bloco sem descrição: título com o nome, subtítulo «Bloco sobre estacas» e o caminho para editar.
- Teste `tests/test_painel_propriedades_ab6.py`; capturas `docs/capturas/AB6-propriedades-claro.png` e `-escuro.png`.

Próximo (AB.6c): figura viva do elemento no alto do painel, com as figuras do AB.3.
