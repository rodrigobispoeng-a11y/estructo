## 26/12/2026 — MET.22b a MET.22b11: chapas de nó dos contraventamentos juntas com a main

- Junta a pilha das chapas de nó (MET.22b, 22b2, 22b4 a 22b10) e as chapas menores (MET.22b11), aprovadas pelo Eng. Rodrigo até 26/12, com a main até a MET.25g. O nó de treliça
  (MET.29h a 29o) não vem junto: segue nos PRs dele. Só `geometria/medidas_redondas.py` (MET.29o) está aqui, igual ao de lá, porque as chapas em múltiplos de 5 mm a usam.
- **Marcas fixas (AS.2):** a chapa de nó típica não está no modelo e nasce em cada montagem; a marca dela agora fica presa ao lugar (`Tipicos.onde`), e não muda quando a chapa muda
  de forma. Teste em `test_marcas_fixas_as2b.py`.
- **Central de avisos:** a chapa de nó que não atende passa de MET-04 para MET-08; MET-04 a MET-07 ficaram com as soldas e a alma do pilar.
- Testes da main que contavam peças do galpão-exemplo sem chapa de nó foram refeitos: os quatro pilares de canto e as tesouras com contraventamento têm peças próprias, e os nós típicos
  passam de 3 para 10.
- **Pendências:** quem juntar o nó de treliça resolve `chapa_de_no.py` e `ligacoes_metalicas.py`; a solução já está no ramo `claude/juncao-no-de-trelica-e-chapas-de-no-2`.
- Juntos também o #2622 (MET.28h, com o nó de treliça da MET.29m), o #2593 (MET.29n) e o #2598 (MET.29o), estes dois aprovados em 26/12/2026. A chapa de nó do 3D
  tem as duas regras de medidas redondas: a que acompanha as barras (MET.22b11) e a que as cobre (MET.29o).
- As chapas de nó típicas têm agora a mesma identificação em toda montagem (`tipica:no:…`), como as ligações típicas da MET.28d: a lista de desenhos não as toma por
  chapas do modelo.
- Com a MET.22f (#2482) na main, o 3D da tela mostra também as chapas de nó e as ligações típicas, que não estão no modelo: só o que foi lançado, já desenhado pelo
  modelo, fica de fora. O tubo partido na chapa do X aparece cortado. Teste: cada chapa típica sai uma vez, com os cantos no lugar, no elemento que a recebe.
- Revisão independente da junção, corrigido: a cantoneira de ligação lançada e parafusada saía duas vezes no 3D; um perfil fora do catálogo derrubava o 3D. Ficam na
  fila: a viga inclinada com ligação típica e a barra com uma ponta lançada e a outra típica aparecem com o perfil do modelo, sem o corte da ponta típica.
