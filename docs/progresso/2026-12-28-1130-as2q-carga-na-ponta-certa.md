## 28/12/2026 — AS.2q: carga e articulação na ponta certa ao revisar o IFC

- Na revisão do IFC de um edifício girado no programa, o arquivo novo podia dar a barra a partir da outra ponta. A carga lançada pelo usuário, medida do começo da barra, ia para
  o outro lado, e a ponta articulada também. Agora a barra do arquivo segue o sentido que ela já tinha no edifício, com o perfil no mesmo lugar.
- Na peça curva, que é uma barra por trecho, os trechos trocavam de id entre si e a carga ia para o trecho da outra ponta. Também corrigido.
- A cantoneira de abas desiguais só cabe num dos sentidos. Quando o perfil muda para ela e o sentido é o contrário, quem troca de ponta são as cargas e as articulações. Este caso
  acontecia também sem girar o edifício. A carga na largura ou na altura da seção guarda o sentido quando o perfil novo fica virado de 180°.
  Se o perfil é o mesmo e o arquivo só vira a seção, essa carga segue a seção, como antes.
- A barra que fica mais curta no arquivo, com carga lançada além do fim novo, sai num aviso da revisão. Quando é o começo da barra que muda de
  lugar, a carga anda com ele, porque se mede dali.
- Reler o mesmo arquivo no edifício girado não refaz mais as barras: antes elas saíam como mudadas.
- A barra virada à mão no programa e mudada no arquivo fica com a carga no lugar em que estava no edifício.
- O campo `sentido_das_barras` da AS.2p saiu, porque a assinatura da barra já guarda o sentido; o projeto gravado com ele abre.
- Testes: lugar e força de cada carga antes e depois do giro, reações 8,33 e 1,67 kN (10 kN a 1 m do apoio, vão de 6 m), arco, cantoneira nas quatro posições e o sólido da barra
  dada da outra ponta em W, U, cantoneira e altura variável.
- Recalcular: edifício lido de IFC, girado no programa e depois atualizado por outra revisão do arquivo, com carga ou articulação lançada à mão nas barras. A atualização já feita não
  se corrige sozinha: conferir a posição das cargas nessas barras.
- Fila: a barra que muda muito de comprimento no arquivo (de 6 para 4 m) é apagada e criada de novo, sem as cargas do usuário (sai o aviso); a barra mudada no programa antes de o edifício girar perde a mudança na revisão seguinte, porque a assinatura dela não gira junto, e na peça soldada de vários perfis ela é
  apagada e criada de novo, sem as cargas do usuário (sai o aviso); a chapa solta à mesma distância de duas longarinas muda de longarina com o giro; a peça de um perfil só com
  chapas pesadas.
