## 25/12/2026 — MET.10d: chumbador em J, parabolt e químico com haste ASTM A193 B7

- `estructo/aco/ancoragem.py`: aço, arrancamento, cone, aderência da resina, fendilhamento, alavanca, borda e interações pela EN 1992-4, com valores de partida de catálogo.
- `base_pilar`, `ligacao_mef` e `ligacao_tipos`: a base aceita a ancoragem nova; furo, arruela, rigidez e escoamento na análise passam a ser os do chumbador escolhido.
- Calculadora: tipo, aço, concreto fissurado, aderência, arrancamento e segurança de instalação; gancho, luva do parabolt e furo com resina no 3D; memorial com as contas.
- Provas: caso rodado no CYPE Connect (resistências a menos de 0,5 %) e contas à mão. Forças nos chumbadores da frente 14 % menores que as do CYPE (D-3058).
- Dependências: nenhuma nova. Pendências: a diferença das forças pela alavanca.
