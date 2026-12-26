## 25/12/2026 — MET.28 Macros de ligação metálica

Pedido do Eng. Rodrigo: macros específicas para cada ligação, como no Advance Steel, só com as opções usadas nos projetos dele.

- Sete ligações na vista de trabalho, no plano e no 3D: placa de base, chapa de topo, chapa simples na alma, emenda com talas, emenda com chapa de
  topo, chapa de nó e enrijecedores. Escolhem-se as peças em qualquer ordem; várias de uma vez criam uma ligação em cada encontro.
- Painel à direita com o desenho da chapa em escala. Opções: espessura e dimensões, posição, chanfro, recortes do perfil, quantidade e posição dos
  furos, diâmetro e tipo dos parafusos e chumbadores, furos de graute, lados e perna da solda. Campo vazio é automático e mostra o valor adotado.
- Os perfis ficam cortados e recortados no 3D, nas vistas e na fabricação. A ligação lançada substitui a típica.
- A ligação se refaz quando a peça muda, no mesmo Ctrl+Z, e acompanha cópia, giro, espelho e exclusão. Se deixa de caber, fica sem chapas e diz por quê.
- Velocidade: prismas lidos uma vez por passada e tampas repetidas guardadas. Num galpão com 204 ligações, o 3D da vista caiu de 13,2 para 1,6 s.
- Parafusos e chumbadores ganham as linhas do corpo no 3D.

**Ok visual do Eng. Rodrigo em 25/12/2026.** Pendências: resistência não verificada (D-3203) e limites da D-3204. Capturas em `docs/capturas/met28-*.png`.
