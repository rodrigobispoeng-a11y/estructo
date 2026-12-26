## 26/12/2026 — REV (3D, 3): painéis das janelas 3D, ferros em 3D e render com dados antigos

Revisão linha a linha do código (pedido do Eng. Rodrigo de 26/12/2026).

**Erros corrigidos**
- Janela 3D: o volume e as cotas do painel Propriedades eram os de quando o elemento foi escolhido, e as árvores Modelos e Camadas, as da
  abertura da janela: elemento criado depois não aparecia (o olho do tipo não o ocultava) e o apagado continuava na lista. Os painéis se
  refazem 0,8 s depois do último comando, com os níveis abertos e a rolagem mantidos; painel fechado só se refaz ao abrir.
- Ferros em 3D: editar o desenho com a janela aberta deixava a bitola, o comprimento e o peso antigos da barra escolhida; a lista «Peças» não
  acompanhava as peças novas (caixa deslizante da cortina).
- Renderizar: o botão continuava «Enviada à folha de perspectivas» depois de um render novo, que não tinha sido enviado; render cancelado ou
  com erro deixava a prévia diferente da imagem que «Salvar» e «Enviar» usam.
- Detalhe BIM: Ctrl+Z numa tag trazia a descrição de antes da última mudança do modelo.

**Desempenho** (5.459 elementos, nuvem): conferir se algo mudou custa 13 ms; refazer as árvores, só quando mudou, cerca de 0,13 s fora do
comando.

**Testes**: `tests/test_janelas_3d_em_dia_26_12.py` (6); todos falham no código anterior.
