## 28/12/2026 — Segunda junção do telhamento e do steel deck com a main

- O ramo da AS.9o recebeu o piso metálico (AS.6f), as folhas metálicas (MET.37), as cargas em 3D (MET.35), o tirante flexível (MET.39), a torção do pórtico (D-4166 e D-4240) e o resto da main até o #2797.
- A terça que leva a calha tem agora duas contas de torção: a da calha (D-3900) e a do pórtico, que já recebe o momento da calha. Vale a pior; com outra carga lançada na terça, as duas somam-se em módulo.
- A tesoura nova deita os banzos em U. O teste da escora da calha cobre o banzo de pé e o deitado.
- `conjuntos_metalicos.UMA` é a terça só na linha; a cantoneira só da tesoura passou a `UMA_CANTONEIRA`. O texto gravado no modelo não muda.
- Na planta de telhamento, os números das cotas de duas águas vizinhas recuam cada um para a sua, sem se encostar.
- Testes: `tests/test_torcao_da_calha_e_do_portico.py`.

Pendências: as da junção de 27/12.
