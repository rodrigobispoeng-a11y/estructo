## 26/12/2026 — Revisão das telas: visualizador de esforços

Lido linha a linha `estructo_ui/janelas/visualizador_esforcos.py` (sobre o PRE.10e). Corrigido:

- **Cargas do caso errado.** Com a camada «Cargas» ligada, as setas eram sempre as do caso em vigor na abertura do modelo; escolher
  «Caso Variável» depois mostrava o diagrama do caso e as cargas do outro. Agora acompanham a lista. O modelo só é remontado com a camada
  ligada e outro caso, para a troca de combinação continuar rápida.
- **Reta das flechas velha.** Recalcular o pavimento com a reta marcada deixava as flechas do modelo antigo nela, e trocar de pavimento
  levava a reta do outro. Agora ela é recalculada no mesmo pavimento e sai ao trocar.
- **Motivo que sumia.** «Flechas não calculadas: …» e «Tensões no solo não calculadas: …» eram apagados em seguida pelo painel do
  elemento.
- **Tabela do mapa sobre os diagramas.** Desligar «Tensões no solo» ou «Recalques» deixava a tabela e os avisos do mapa no painel.
- **Barras sobre as flechas.** Mexer numa camada ou nos nomes com as flechas ligadas trazia as barras de volta por cima do mapa.

Testes: `tests/test_visualizador_esforcos_rev.py`; os outros testes que abrem o visualizador passam. Sem cálculo mexido.

Pendências: no pórtico, a carga que chega da laje às vigas entra como concentrada, e a camada «Cargas» só desenha as distribuídas (os casos
«Permanente» e «Variável» ficam sem seta); o rodapé também não diz de que caso são as setas. É mudança de tela, para o ok visual do
Eng. Rodrigo.
