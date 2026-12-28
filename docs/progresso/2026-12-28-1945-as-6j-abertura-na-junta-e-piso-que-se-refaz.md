## 28/12/2026 — AS.6j: abertura na junta das peças e o piso que se refaz por causa de outra peça

- Abertura com a borda dentro da junta de 5 mm, ou a menos de 50 mm antes dela: a borda vai até a peça do outro lado, com requadro, rodapé e guarda-corpo, e a macro diz quanto ela cresceu (D-4433).
  Em 80 pisos sorteados com a borda junto da junta, três tinham cerca de 1 m de lado sem rodapé; agora, nenhum, e o «Conferir modelo» não aponta choque.
- Requadro com perfil trocado à mão: sobe e desce com o piso quando as vigas mudam de cota (D-4434). Corrigido junto: o piso que descia perdia o requadro inteiro, sem aviso.
- Ligação, viga ou guarda-corpo que deixa uma ponta do piso sem grampo: a barra de estado diz em que peças e quantos (D-4435).
- Furos, aço e chanfros dados à mão nas chapas do piso ficam quando ele se refaz por causa de outra peça; também no piso espelhado; a espessura e a forma voltam às da macro, com aviso (D-4436).
- Guarda-corpo lançado nas vigas: o montante sai de cima da ponta recortada pela ligação (D-4437).
- O piso é gerado uma vez só ao se refazer, em vez de duas (D-4438): num piso de 35 aberturas, lançar uma ligação junto dele passa de 3,4 para 2,3 s. O resultado é o mesmo, peça a peça.
- Um teste antigo mudou: `test_a_divisa_dos_pisos_nao_depende_do_arredondamento` tem, em duas das cinco alturas, a borda da abertura a menos de 5 cm da junta, e o aviso novo não conta nele. Os valores
  conferidos são os mesmos.

Os projetos abrem como estavam; a mudança aparece ao reaplicar o piso ou o guarda-corpo, ou ao lançar algo junto do piso.

- A revisão independente achou um aviso falso de forma mudada à mão ao lançar o guarda-corpo, a perda sem aviso no piso ao lado e o furo que se perdia no piso espelhado, corrigidos.

Pendências (AS.6k): a abertura de viés com guarda-corpo perde de 0,3 a 1,1 % da carga do piso nas vigas, como já era; a viga do pavimento que chega ao requadro ainda não se apoia nele no pórtico.
Roteiros: `tools/bench/sortear_encontros_do_piso.py` (com «junta») e `tools/bench/capturar_as6j.py`.
