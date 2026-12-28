## 28/12/2026 — AS.2s: a barra que muda muito de comprimento no IFC continua a mesma

- Na revisão do IFC, a barra que passava de 6 para 4 m não era reconhecida: saía do edifício e entrava outra, sem as cargas, as articulações e o nome que o usuário deu. O mesmo com viga e
  pilar. Agora a peça de mesmo perfil, ou de mesma marca, na mesma reta (até 50 mm) e por cima da anterior em pelo menos metade da mais curta é a mesma, seja qual for o comprimento.
- A procura passou a ser nesta ordem: a de mesmo tamanho, no lugar ou que andou; a que cresceu ou encurtou na mesma reta; e a que mudou
  nas duas coisas. Na barra dividida continua o trecho mais comprido, e na barra dupla cada uma fica na linha dela.
- Avisos na revisão, porque a carga se mede do começo da peça: carga além do fim novo (agora também em viga e pilar); peça que mudou de comprimento pelo começo; e peça que o arquivo
  dividiu em mais de uma, ou em que a vizinha tomou parte do lugar, em que as cargas ficam só no trecho que continua. Estes dois casos já podiam acontecer sem aviso nas mudanças menores.
- Duas barras que viram uma: continua a mais comprida, e a outra sai no aviso das que saem com carga.
- Testes: barra de 6 para 4 e 2 m, de 2 e 1,5 para 6 m, encurtada pelo começo, dividida, unida (com a ponta 0 a 60 mm adiante), dupla
  encurtada nas duas, vizinha e paralela, fila de três, treliça soldada com o edifício girado, viga do pavimento e pilar; reação de 8,33 kN (10 kN a 1 m, vão de 6 m) para 7,50 kN (vão de 4 m).
- Limite: se uma barra encurta e fica com o tamanho exato que a da fila vizinha tinha, a menos de 600 mm dela (1,5 m se a marca é a mesma), e a vizinha também muda, as duas ainda podem se confundir. Já era assim;
  a revisão avisa a que saiu com carga.
- Reler: em edifício já atualizado por outro IFC, a barra que saiu com carga foi nomeada no aviso daquela revisão; a carga não volta sozinha.
- Fila: a peça de um perfil só com chapas pesadas; a chapa solta à mesma distância de duas longarinas, que muda de longarina com o giro.
