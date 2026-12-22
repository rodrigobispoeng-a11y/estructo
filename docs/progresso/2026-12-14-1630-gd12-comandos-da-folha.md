## 14/12/2026 — GD.12 comandos da folha no editor

Meta do Eng. Rodrigo (cartão de 14/12/2026 13h10 UTC): todo comando da folha no editor com P95 ≤ 50 ms.

Medido na OBRA-3 (nuvem, xvfb), mover um detalhe em uma folha de cada tipo: 36–164 ms (pilares P95 467 ms), mais
uma fatia de ~220 ms logo depois na folha das perspectivas. Metade era a pintura da folha inteira, feita duas vezes.

O que mudou:
- `folha.memoria(chave)`: a tela abre uma memória só para o comando e o que ele refaz (folha, propriedades, carimbo,
  conflitos); a caixa de cada documento passa para o guardado do modelo, que segue de um comando a outro com a mesma
  chave (projeto, histórico, revisão) e se apaga em toda diferença que mexe em mais que vistas, com ou sem memória
  aberta. A relação de cada documento confere também a lista de objetos.
- `relacao_prancha.desenho` uma vez por operação (a tela pedia três vezes).
- ezdxf: o pincel com padrão vai só ao pintor; o `_set_cosmetic_brush` regravava o pincel no item a cada pintura e a
  folha se pintava de novo logo depois. Pincel cheio ou vazio: o `paint` do Qt direto.
- A folha pinta só a região que mudou (`MinimalViewportUpdate`; `ESTRUCTO_FOLHA_PINTURA_INTEIRA=1` volta ao de antes).
- Os documentos montados ao abrir uma folha são conferidos um por passo nas fatias da conferência.

Resultado OBRA-3: P95 29–51 ms por tipo de folha (8 folhas abertas: 71 → 33 ms); nenhuma fatia depois acima de 14 ms.
Conferido: 64 telas (comandos, desfazer, seleção, também com zoom 4×) pintadas por região iguais à pintura inteira;
imagens das folhas do roteiro EM.10 iguais; as 37 folhas montadas iguais (montagem 20,5 → 16,9 s).

Pendente: abrir folha ≤ 0,3 s; OBRA-7; GD.10 e GD.11.
