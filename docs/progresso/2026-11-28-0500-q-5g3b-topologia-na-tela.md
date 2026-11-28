## 28/11/2026 — Q.5g3b B5 na janela do sólido

**O que mudou**
- Janela do bloco flexível (sólido 3D): aba «Topologia (B5)» com a fração de volume (padrão 30 %), o limite de
  densidade mostrado (padrão 0,5) e o botão «Otimizar (B5)». O cálculo roda fora da linha da interface
  (`janelas.em_segundo_plano`). A vista mostra só os elementos com ρ ≥ limite, coloridos do concreto claro ao escuro,
  com o bloco em sombra, o contorno, os pilares e as estacas. Mudar o limite só redesenha.
- Representação refinada (pedido do Eng. Rodrigo, 28/11): densidade em escala de cores (azul → vermelho) em camadas
  aninhadas do limite (padrão 0,30) até 0,95, as de fora semitransparentes, com isolinhas de 0,05 em cinza médio;
  cada camada é a isosuperfície (densidade levada aos nós),
  recortada no volume do bloco e suavizada, com sombreamento Phong; a treliça B3 aparece por cima em tubos finos
  (opção «Treliça B3», superfície semitransparente).
- Aba «Treliça na topologia (B5)»: cada barra com força da treliça B3, na mesma base do quadro de armaduras (só as
  cargas dos pilares, reações do R2), com a densidade média da topologia ao longo dela
  (`topologia.densidade_nas_barras`). Perto de 1, a barra passa por onde a otimização pôs concreto.
- Testes: mais 2 em `tests/test_blocos_topologia.py` (densidade ao longo das bielas acima da média do bloco; a aba na
  janela).
- Captura: docs/capturas/Q.5g3b-topologia-b5.png.

**Pendências**
- Com passo 0,15 m o B5 do bloco de 4 estacas leva alguns minutos; a janela usa o passo do sólido.
