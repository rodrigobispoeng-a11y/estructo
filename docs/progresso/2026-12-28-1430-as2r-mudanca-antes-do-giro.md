## 28/12/2026 — AS.2r: a mudança feita antes de girar o edifício continua na revisão do IFC

- O programa guarda, de cada barra lida do IFC, o perfil e o lugar que ela tinha na leitura, para saber na revisão seguinte se quem mudou foi o usuário ou o arquivo. Ao girar ou
  mover o edifício inteiro, esse registro andava só nos elementos que o usuário não tinha mudado.
- Na peça soldada de vários perfis (treliça, escada), a barra mudada antes do giro não era reconhecida na revisão seguinte: saía do edifício e entrava outra no lugar, sem a mudança,
  as cargas e as articulações do usuário. A barra apagada antes do giro voltava. Agora o registro dos elementos mudados e apagados anda com o edifício. A comparação do giro da barra não conta
  a volta inteira: o montante de prumo levado a 90° dava −π e o do arquivo π, e parecia mudado no arquivo.
- Na peça de um perfil só, no pilar e na viga, a revisão já reconhecia a peça pelo detalhe e guardava a mudança; os testes novos deixam isso preso.
- Testes: barra encurtada, com outro perfil, girada e deslocada; barra da treliça e da escada encurtada, com carga e articulação, e apagada; pilar e viga com outro perfil e viga
  apagada; giros de 0°, 23°, 90° e 180° com deslocamento; montante de prumo com o banzo mudado no arquivo; dois giros com duas revisões depois de cada um; desfazer. O lugar esperado é calculado no teste.
- A barra alguns décimos de milímetro fora de prumo, girada pelo usuário num edifício girado, saía da revisão com a seção virada. Também corrigido.
- Limites: a partir de umas dez rotações do edifício entre duas revisões, o arredondamento de 1 mm do registro pode passar da tolerância de 2 mm; a barra quase de prumo (poucos
  milímetros fora) da peça soldada, mudada no programa num edifício girado, volta a ser a do arquivo se a peça dela também mudar nele, com aviso, como já era; e a barra 0,1 mm fora
  de prumo que o usuário deslocou menos de 0,5 mm pode sair com a seção virada.
- Reler: a atualização pelo IFC já feita num edifício girado, com barra de peça soldada mudada antes do giro, não se corrige sozinha; o aviso daquela revisão nomeou as barras que
  saíram com carga. O edifício girado antes desta correção continua com o registro velho nessas barras: na próxima revisão elas ainda podem sair (sai o aviso).
- Fila: a barra quase de prumo, acima; a barra que muda muito de comprimento no arquivo (de 6 para 4 m) é apagada e criada de novo, sem as cargas do usuário (sai o aviso); a peça de um perfil só com chapas
  pesadas; a chapa solta à mesma distância de duas longarinas, que muda de longarina com o giro.
