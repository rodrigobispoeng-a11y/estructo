## 27/12/2026 — AS.11f: guarda-corpo na escada de longarina central

- O comando do guarda-corpo aceita a longarina central: montantes nas pontas dos degraus, dos dois lados ou de um (D-4444). No aço, placa parafusada, placa de dentro e nervura embaixo do piso; na madeira, placa embaixo da prancha.
- A força no corrimão vai do montante ao degrau, ao suporte, ao tubo, ao pé e ao topo (D-4445).
- Valores de partida da escada: tubo TQ 200 × 9,50 e graute de 20 mm, para passar com a força no corrimão. Escada já lançada não muda.
- A chapa em pé do primeiro degrau não se solda mais no canto arredondado do tubo, onde não encosta.
- Placa do pé 60 mm mais larga, com os chumbadores mais afastados do tubo.
- Revisão independente: a primeira reprovou. Corrigidos o peso do guarda-corpo de um lado só, o engaste da força de través, a força de través na chapa do topo e o segundo guarda-corpo na mesma escada, agora recusado.
- Testes: `tests/test_guarda_corpo_na_central_as11f.py`, com conta à mão. A recusa da longarina central como apoio saiu do teste da AS.11d, porque agora ela é aceita.

Pendências: topo em viga de concreto não atende com o corrimão (AS.11h); escada espelhada e refeita (AS.11i, depois da D-4243); flecha do corrimão com o giro do tubo; torção na viga do piso.
