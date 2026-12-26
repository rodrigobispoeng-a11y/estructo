## 25/12/2026 — AS.4e: joelho, cumeeira, placa de base e CNC do I de altura variável

- Este ramo junta o joelho e a cumeeira (#2436), as ligações do projeto (#2460) e o I de altura variável (#2470).
- Calculadora «Ligação metálica»: em Viga e Pilar, o botão «Altura variável…» abre as medidas do perfil, e aparecem a altura na ligação e o comprimento da barra. Vale no joelho, na cumeeira e na placa de base.
- A mesa de fora fica reta e a de dentro segue a altura, no 3D, na malha e no detalhe em DXF. A chapa de topo, os enrijecedores e as soldas acompanham a mesa inclinada.
- Placa de base no 3D do modelo: a macro aceita o perfil e centra a placa na altura do pé.
- CNC: o perfil sai em três chapas, a alma e as duas mesas, quando as duas pontas estão detalhadas. A mesa inclinada sai com o comprimento real.
- Conferido à mão nos testes: alturas e comprimentos das mesas, lugar das chapas, equilíbrio do joelho soldado e massa das chapas do CNC.
- Hipóteses na D-3690 e na D-3691.
- Corrigido na junção dos ramos: o pilar que chega ao nó pela viga soldada nele não é mais tomado como apoio no detalhe da ligação; a ligação guardada não perde mais os dados do pórtico; a calculadora recusava números com ponto de milhar
  que ela mesma escrevia e não repunha as escolhas do pórtico ao reabrir.
- Teste ajustado na junção: `test_nenhuma_peca_do_3d_entra_na_outra` contava os pontos da curva do perfil (MET.33) como se fossem da chapa, e agora deixa de fora o canto maciço de um perfil só.
- Pendências: joelho e cumeeira no 3D do modelo e emenda deste perfil (AS.4h); comparar com o CYPE Connect. A thread das placas de base muda `_base_de_pilar` (base de treliçado): quem entrar por último junta.
