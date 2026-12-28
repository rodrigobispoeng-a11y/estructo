## 27/12/2026 — Junção do steel deck e do telhamento com a main

- O ramo da AS.9o recebeu a pilha do steel deck (AS.9f, g, h, j e k) e a main com o trabalho em chapas (AS.7). Com ele entram AS.9b, AS.9m, AS.9n, AS.9o, AS.9p e AS.9q.
- O aviso da viga com pinos verificada só com o perfil passa a MET-09: MET-04 a MET-08 já estavam em uso na main.
- O comprimento do banzo na cumeeira segue a D-3737; a AS.9n só muda o ponto que segura as duas águas. Na viga de altura variável os trechos param na ponta, e o que passa entra só no Lb.
- Terça que recebe o suporte da calha e também guarda-corpo ou escada sai «não prevista»: as duas torções não se somam.
- As folhas de detalhe do telhamento e do deck mudam só nos cantos dobrados e nas curvas dos laminados, agora com a geometria real; as plantas e as listas saem iguais.
- A viga com pinos em que a escada marinheiro se prende fica com o perfil sozinho, com o motivo na Central: a flecha com quem sobe (AS.10g) só tem conta nele.
- Módulo e tração do concreto da laje de steel deck saem do ponto único da NBR 6118: até C50 nada muda; acima, vale a fórmula da 2023.
- CI do PR: cada parte roda em duas metades, com processos novos. A memória de cada processo cresce até uns 4 GB ao longo da rodada, e a parte 5 derrubou o runner duas vezes sem teste vermelho; quem mais guarda é `tests/test_calculadora_ligacao_metalica_janela.py` (1,7 GB).
- Testes: caso novo em `tests/test_tercas_na_cumeeira_as9n.py`, da altura variável com duas terças.

Pendências: somar a torção da calha com a do guarda-corpo na mesma terça; flecha da viga mista com quem sobe na escada marinheiro; achar por que a janela da calculadora de ligação não solta a memória ao fechar.
