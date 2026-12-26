## 26/12/2026 — AS.5b: ligações da escada e do guarda-corpo

- `estructo/aco/ligacoes_escada.py`: parafusos, furos e solda do degrau; solda, placa, parafusos, chumbadores e mesa do apoio do montante; suporte do corrimão.
  As conferências entram nas linhas «Degrau de escada» e «Guarda-corpo» do relatório «Perfis de aço».
- Achado: montante soldado direto na mesa de um U 8" não atende. A partida da macro passou a ser a placa parafusada de 12,5 mm.
- A Central (MET-03) avisa o que não é verificado: placa do pé, ligação do topo, torção na viga de apoio, chumbador de 3/8" e montante sobre tubo.
- Corrimão a 92 cm nas longarinas de escada, com suportes em L; vão entre montantes medido na inclinação.
- Correção da última revisão: na mesa com tração e compressão na mesma aba, a conta usava a largura na raiz (243 mm) e governa a da linha dos parafusos
  (162 mm). O teste repetia a hipótese errada; o oráculo foi refeito à mão com o equilíbrio na linha dos parafusos (D-3637). Com isso a longarina
  U 8" não atende com montantes a 1,20 m, e o vão de partida na escada passou a 0,80 m.

Pendências: fila AS.5c.
