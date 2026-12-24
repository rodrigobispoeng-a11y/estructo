## 2026-12-24 · SE.3d · Blocos vizinhos e média das sondagens no pórtico

- Fundação discretizada (opção 3 de `portico_molas_dos_blocos`, desligada por padrão): entram no recalque as estacas de todos os blocos com
  pilar, e o solo é a média das sondagens do critério novo `portico_molas_sondagens` (padrão: as duas mais próximas, com peso).
- Corrigido: com a carga exatamente igual à resistência lateral, a repartição entre fuste e ponta não convergia.
- O recalque ao longe sai de uma curva interpolada: 64 blocos de quatro estacas de 12 s para poucos segundos.
- Pendente: SE.3e (reações do pórtico e fatores mínimo e máximo).
