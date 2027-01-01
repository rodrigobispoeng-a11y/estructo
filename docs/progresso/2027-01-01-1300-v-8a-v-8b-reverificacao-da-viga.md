## 01/01/2027 — V.8a e V.8b: diagramas no editor da viga e reverificação da viga inteira

- V.8b: cada edição do detalhe confere a viga de uma ponta à outra, e não só nas seções de maior momento. O detalhe guarda o As pedido pela
  envoltória decalada em cada estação, nas duas faces. A barra encurtada ou deslocada que ainda cobria o meio do vão passava sem aviso; agora
  o trecho sai em vermelho na tabela («Trecho de 2,34 a 3,33 m, embaixo»), na confirmação ao gravar e na Central (ARM-01).
- V.8a: botão «Diagramas» na aba Viga. O detalhe fica em cima e os diagramas embaixo, no mesmo x da elevação, com zoom e movimento juntos. O
  primeiro diagrama é a As adotada × pedida, que muda a cada edição; depois Mk, Vk, Nk, Tk e w, com envoltória, reações, valores a 1/12,
  linhas a 1/24 e escala fixa. Os esforços vêm do processamento já feito; sem ele, aparece só a armadura.
- O desenho do detalhe não muda. O detalhe gravado antes não fica desatualizado por não ter o pedido ao longo da viga; ganha-o ao ser refeito.
- Corrigido na revisão: a torção é pedida também na face sem momento; a barra que passa menos que o ℓb,mín além da seção não conta; na seção
  de armadura dupla o pedido é o As da seção, sem aviso falso na troca de bitola equivalente.
- Fluidez (pergunta do Eng. Rodrigo, 01/01/2027): a escala dos diagramas era refeita a cada ponto. Agora é calculada uma vez por pintura, e a
  imagem sai idêntica ponto a ponto. Com os diagramas abertos, na nuvem: zoom de 69 para 14 ms por quadro e edição de 101 para 43 ms; fechados,
  a conferência soma 2 a 3 ms por edição. Roteiro: `tools/bench/medir_diagramas_no_editor.py`.

Medida: em 101 vigas dos testes, nenhum trecho em falta sem edição.

Limitações: a comparação é em cm², com a altura útil do cálculo (V.8d); a ancoragem com gancho nos apoios extremos e a parte do positivo que
chega aos apoios não são conferidas depois da edição (V.8c), nem a armadura de pele (V.8e); viga inclinada, protendida e com a armadura do TQS ficam sem a conferência.

Teste: `tests/test_editor_viga_reverificacao_v8.py`. Capturas: `docs/capturas/V.8a-diagramas-no-editor.png` e `docs/capturas/V.8b-trecho-em-falta.png`.
