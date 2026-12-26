## 10/12/2026 — M5 (revisão do código): pilares mais rápidos, Newton em (θ, t) na verificação ELU

Item M5 do relatório «Revisão do código inteiro, etapa 1» (lote 2, aprovado pelo Eng. Rodrigo em 10/12/2026, com mudança
no último dígito aceita desde que medida).

Perfil antes (edifício-modelo): 88 % do tempo dos pilares na verificação ELU dos arranjos; cada momento pedia o ponto
da curva Mx-My na sua direção por um brentq em θ com um brentq em t dentro de cada passo (13 planos integrados e ~8
integrações por passo, ~35 por momento).

O que mudou (`concreto/secao/elu.py`): `_direcao_por_newton` resolve as duas equações juntas (N(θ, t) = n e o ângulo
do momento = β) pelo método de Newton, começando na interpolação linear das duas direções vizinhas da amostra, com a
jacobiana por diferenças finitas (3 planos numa integração só) e passo amortecido (fica no intervalo da amostra e o
resíduo cai). Para quando o passo fica abaixo de 1e-12 em θ e em t, o xtol dos dois brentq. Quando não converge,
sai do intervalo ou a jacobiana se anula, vale a busca em dois níveis de antes, sem mudança. Não guarda nada entre
chamadas: o resultado é função pura dos argumentos.

Medido no edifício-modelo contra a main 8cfbcc0 (global pórtico + vigas + pilares, as duas rodadas ao mesmo tempo):
- pilares 741 s → 409 s (−45 %); total 784 s → 458 s;
- pórtico, vigas e esforços dos pilares iguais bit a bit; nenhum texto muda (mesmos arranjos, bitolas, avisos);
- nos resultados dos 100 lances, maior diferença absoluta 5,8e-13 (aproveitamentos e momentos resistentes): o
  último dígito, como aceito.
- bancada de 2 500 momentos em 5 seções: verificação 70 % mais rápida, 2 499 convergem pelo Newton, maior diferença
  relativa 1,4e-11.

Testes: `tests/test_elu_direcao_newton.py` (o ponto achado cumpre N = n e a direção β, conferidos com `resultantes`;
mesmo aproveitamento da busca em dois níveis a 1e-9). `test_secao_elu.py` (oráculos à mão) passa pelo caminho novo.
Nenhum oráculo alterado.

Fila: as 25 direções da varredura ainda usam a busca de t completa (13 planos + brentq); um Newton em t só ali pode
tirar mais uns 20 %.
