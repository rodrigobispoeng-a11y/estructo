## 24/12/2026 — IU.F165: «Enquadrar» do 3D mostra a peça inteira

**O que mudou**
- «Enquadrar», as vistas do cubo e a troca de projeção recuavam a câmera 1,5 diagonal da caixa, o que só basta com campo de visão de 39° ou mais. A vista abre com 30°,
  então o pilar ou o tubulão visto de frente perdia o pé e o topo. A largura da vista também não entrava na conta.
- Agora a câmera recua até os 8 cantos da caixa caberem na altura e na largura (`cena3d.recuo_que_cabe`), com folga de 1,2 por causa da barra flutuante de baixo. O 1,5
  diagonal (1,1 na ortogonal) continua como mínimo: o que já cabia não muda.

**Oráculos**: distâncias à mão em `tests/test_cena3d.py`; em `tests/test_vista3d_vtk.py`, os cantos projetados pela câmera do VTK em três tamanhos de vista, três direções e
nas duas projeções.

**Pendências**
- Visual aprovado pelo Eng. Rodrigo em 24/12/2026. Captura `docs/capturas/IU.F165-antes-depois.png`, por `tools/bench/capturar_enquadrar.py`.
- A abertura axonométrica do visualizador 3D (campo de 35°) tem distância própria e não mudou.
