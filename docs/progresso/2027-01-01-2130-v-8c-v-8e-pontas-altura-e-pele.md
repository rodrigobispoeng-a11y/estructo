## 01/01/2027 — V.8c, V.8d e V.8e: ganchos, camadas, viga inclinada e pele conferidos a cada edição da viga

- Erro corrigido, da V.8b: a barra encurtada ou trocada pelo editor fica gravada na viga e o detalhe se refaz; o pedido era tirado da armação já
  editada e a falta sumia. Agora ele sai sempre da armação do cálculo (`VigaProcessada.armacao_calculo`, D-4551).
- V.8c: em cada apoio extremo, a força que o detalhe ancorou contra o gancho, o trecho reto e os grampos desenhados, embaixo e em cima; em cada
  apoio, a parte do positivo do vão que passa a face. Na ponta livre do balanço a barra só conta inteira com o gancho.
- V.8d: se as barras trocadas formam mais camadas, a área que trabalha cai com a altura útil (D-4552). A viga inclinada, que ficava sem
  conferência, é conferida como a reta.
- V.8e: armadura de pele e a parcela lateral da torção, com área, comprimento e espaçamento (D-4553).
- Só aparece linha no que falta: na tabela do editor, na confirmação ao gravar e na Central (ARM-01). Na coluna estreita do editor o nome da
  posição foi encurtado para a face aparecer.
- O desenho do detalhe não muda. O detalhe gravado antes não fica desatualizado; ganha as conferências novas ao ser refeito.

- Corrigido na revisão: aviso falso ao acrescentar barras; gancho curto demais aceito na ponta do balanço; grampo com uma perna só.
- Corrigido, da P.15d3a: duas barras quase inteiras lado a lado eram tomadas como emenda e o apoio saía em falta sem edição. Elas somam, cada uma
  com o que ancora dos dois lados da seção.

Medida: 533 vigas sorteadas e 137 dos testes, sem edição: nenhum aviso das conferências novas. A conferência leva 3 ms por edição na nuvem, como
antes. Roteiro: `tools/bench/sortear_vigas_conferencia.py`.

Pendências: V.8f (As′ do apoio com armadura dupla, achado no sorteio); `juncao.achar` toma a barra errada quando há duas de mesma face, trecho e
bitola com quantidades diferentes; costela redesenhada com outra marca soma no positivo (sai também o aviso da pele); na troca do número de ramos do estribo, conferir se a taxa por
ramo do cálculo acusa a falta (não verificado); o dimensionamento para com divisão por zero em 2 entradas sintéticas
com furo, seção variável e torção juntos (já existia).

Teste: `tests/test_editor_viga_pontas_v8c.py`. Capturas: `docs/capturas/V.8c-gancho-tirado.png`, `V.8d-viga-inclinada.png` e
`V.8e-pele-reduzida.png`.
