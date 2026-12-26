## 06/12/2026 — AB.3 figuras vivas nas calculadoras

Pedido do Eng. Rodrigo (thread «APARÊNCIA E BOTÕES»): «nas calculadoras, gostaria de figuras esquemáticas ou a própria
geometria do elemento que está sendo dimensionado, algo mais visual».

O que mudou:
- `estructo_ui/janelas/croqui_calculadora.py` (novo): base `Croqui` (enquadramento automático, concreto com hachura,
  cotas alinhadas, chamadas, rodapé de legenda fora do desenho, cores do tema) e uma figura por calculadora:
  - `CroquiSecaoViga`: seção retangular ou T, estribo, barras do arranjo (tracionadas, comprimidas, pele), linha
    neutra da verificação e chamadas sem sobreposição; fica no cartão «Seção» ao lado da memória.
  - `CroquiLaje`: planta com lx, ly, vigas de bordo, faixa da laje vizinha igual e símbolo de engaste.
  - `CroquiEscada`: perfil do lance com os degraus, patamar no topo ou no pé, vínculo de cada ponta (apoio ou
    engaste) e, com o cálculo em dia, a armadura principal na face inferior.
  - `CroquiEstaca`: perfil da sondagem (camadas com cor pelo tipo de solo, NSPT em barras, NA) com a estaca do
    arrasamento à ponta.
  - `CroquiSapata`: planta (chanfro e pilar) e corte (h1, h0, folga da sapata do modelo, terreno com Df).
- As figuras não calculam: desenham a entrada e o resultado do núcleo. Laje, escada, estaca e sapata acompanham os
  campos antes do Calcular; a armadura da escada some quando os dados mudam e volta no próximo cálculo.
- Teste `tests/test_croquis_calculadoras_ab3.py` (figura em cada calculadora, acompanha os campos, sem dados mostra o
  aviso, pinta nos dois temas).
- Capturas: `docs/capturas/AB3-calculadoras-claro.png`, `AB3-calculadoras-escuro.png`, `AB3-escada-tela.png`.

Pendências: AB.5 (rótulos do catálogo e avisos da viga em kN com a tela em tf).
