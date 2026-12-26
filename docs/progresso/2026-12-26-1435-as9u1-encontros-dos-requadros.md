## 26/12/2026 — AS.9u1: encontros dos requadros nas ligações do projeto

- «Ligações do projeto»: onde uma viga termina no meio de outra de altura parecida, a lista trazia também a ligação da que passa na que termina nela, que não existe. Agora
  fica só a da ponta que se apoia. Num vão de piso com duas peças de uma viga à outra e duas entre elas, saem os oito encontros certos.
- O contorno do vão em perfil W calcula-se pela ligação «viga em viga» com chapa simples (D-3266), com as forças do pórtico, sem conta nova.

Testes: `tests/test_encontros_dos_requadros_as9u.py`, com os encontros contados à mão e a força das pontas conferida à mão.

Obras já processadas: nada a processar de novo. O grupo que tenha sido criado com o encontro a mais deve ser refeito.

Pendências: a ligação do contorno do vão na cobertura, em perfil Ue (AS.9u2, sobre o #2659).
