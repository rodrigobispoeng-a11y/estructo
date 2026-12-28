## 26/12/2026 — AS.4i: junção da pilha dos perfis de altura variável com a main

O ramo da AS.4i passa a levar de uma vez os PRs #2436, #2443, #2447, #2460, #2461, #2470, #2537 e #2555, todos aprovados, junto com o #2440 (que já
traz a main com o #2446) e o #2449.

- D-3509 no I de altura variável: o comprimento destravado que passa da peça (pilar partido, balanço) vale na flexão (`altura_variavel.verificar`, `destravados`).
- Dupla cantoneira: o trecho com o comprimento da D-3509 usa Cb = 1 e mantém a conta por lado comprimido.
- Vigas opostas de detalhes diferentes (MET.29d) com mestre e escravas (MET.29e): cada lado é um grupo, e a mudança de um não vai ao outro.
- Joelho e cumeeira do 3D sem cálculo aparecem com o nome da macro na lista dos nós sem ligação.
- Canto dos perfis e cantoneiras no 3D da ligação: vale a regra da MET.33 que está na main.

Pendência: o #2463 (MET.29f) fica fora, à espera do ok visual.

Telas das AS.4e, AS.4h e AS.4i aprovadas pelo Eng. Rodrigo em 26/12/2026, nos cartões dos PRs 2537, 2555 e 2563.
