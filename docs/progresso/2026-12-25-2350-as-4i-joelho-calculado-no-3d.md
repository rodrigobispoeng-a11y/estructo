## 25/12/2026 — AS.4i: joelho e cumeeira calculados vão ao 3D

- A lista «Ligações do projeto» reconhece o joelho e a cumeeira, com perfil constante e de altura variável, e agrupa os nós de mesmos perfis, ângulos, alturas e esforços parecidos.
- O modelo dá os ângulos das vigas, a altura e a inclinação do perfil no lugar da ligação e os esforços do pórtico na face do pilar ou no encontro das vigas (D-3693).
- «Importar ligações» leva o detalhe calculado à macro: chapa, sobras, mísula, enrijecedores, diagonal, nervura, chapa de fechamento, parafusos e soldas. A macro ganhou a espessura da nervura
  e a dos enrijecedores da ponta da mísula.
- Antes de importar, a macro é montada com esses parâmetros e comparada com o calculado; o que sairia diferente não entra e aparece com o motivo.
- Na calculadora aberta pela lista, ângulos, pontas e comprimentos vêm do nó e não se editam. Trocar a posição da chapa atualiza a altura e o lugar dos esforços.
- Central: aviso ACO-04 com os joelhos e cumeeiras do 3D sem cálculo aceito (sem cálculo, a calcular, não atende, desatualizada ou diferente do calculado).
- Corrigido: a lista não abria em edifício com terça ou outra peça apoiada em viga de altura variável.
- Conferido à mão nos testes: ângulo e altura do perfil variável no nó, equilíbrio da meia viga no joelho e na cumeeira, medidas e furos das chapas criadas, posições da chapa em pé, deitada e na diagonal.
- Exemplo do galpão de altura variável: 8 joelhos com 33 % e 4 cumeeiras com 36 % de uso, nas soldas, com malha de 80 mm.
- Dependência nova: nenhuma.
- Pendências: AS.4j (emenda, chapa de topo e chapa simples no perfil variável; joelho com viga dos dois lados do pilar). Falta comparar com um caso do CYPE 3D.
