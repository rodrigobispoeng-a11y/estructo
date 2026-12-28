## 28/12/2026 — AS.11i

**Item:** escada de longarina central e o guarda-corpo dela, espelhados, se refazem do lado certo.

- Defeito reproduzido: com guarda-corpo de um lado só, a escada espelhada ficava certa até a macro se refazer; aí o guarda-corpo passava para o outro
  lado. Com os dois lados a geometria se mantinha, mas as peças trocavam de lugar entre si, e com elas o que o usuário tivesse marcado em cada uma.
- O lado segue a escada também quando o guarda-corpo não foi escolhido junto ou se espelha em outro comando (achado do revisor).
- Causa: o espelho não trocava o parâmetro «Na longarina central» nem as chaves das peças da esquerda e da direita da escada central.
- Correção pela regra da D-4243, em `modelo/conjuntos_metalicos.py` e `modelo/comandos.py`. A dúvida ganhou o parágrafo da longarina central; nenhuma dúvida nova.
- Teste: cantos refletidos à mão e o lugar de cada peça pelo id, em degrau de chapa, grade e madeira e com o topo em viga de concreto; dois lados,
  esquerda e direita; dois eixos; movendo e copiando; num comando, em dois e só a escada; desfazer.

**Pendências:** escada espelhada antes desta correção não guarda o lado: conferir antes de refazer.
