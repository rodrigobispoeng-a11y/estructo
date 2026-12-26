## 23/11/2026 — Juntar qualquer ferro, chamada que acompanha o ferro, barra de no máximo 12 m e costela quebrada

Pedidos do Eng. Rodrigo (23/11/2026, manhã):
- «Juntar ferros» e «Agrupar»: os ferros escolhidos ficam realçados; qualquer ferro (com dobras, fora do mesmo
  alinhamento) se junta, desde que da mesma categoria (negativo com negativo, positivo com positivo):
  `ferramentas_ferro.juntar_formas` e `categoria_do_ferro`; o segundo clique já recusa a outra categoria;
- ao esticar ou encurtar um ferro pelo grip, a chamada continua centralizada, em tempo real: os textos soltos do
  detalhe (palavras na mesma base) andam com o meio do trecho reto (`comandos_documento._textos_do_ferro`) e a vista
  mostra o ferro e os textos como vão ficar enquanto o grip anda (`_mostrar_arrasto`);
- nenhuma barra com mais de 1200 cm (`armacao.emendar`) e costela quebrada nos apoios internos com traspasse (D-519).

Testes: `test_juntar_qualquer_ferro.py`, `test_viga_barra_maxima.py`; `test_vigas_v6_armacao.py::test_balanco_e_pele`
com o oráculo novo da pele em duas peças (pedido dele, conta à mão no teste).

Pendências da mesma manhã (próximo lote): níveis travados por padrão menos os ferros, trocar o nível das linhas
desenhadas, hachura com as propriedades do modelador, propriedades do objeto na barra lateral, afastamento do texto
da faixa de estribos.
