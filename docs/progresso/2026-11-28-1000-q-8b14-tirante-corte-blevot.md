## 28/11/2026 — Q.8b14 Tirante no corte × Blévot

Restante do Q.8b depois do visual do campo (Q.8b11–Q.8b13): a comparação de métodos (Q.8b2) e a ligação com a janela
principal (Q.8b1) já existiam; faltava o painel «Tirante no corte × Blévot» das referências do All-Block.

- `estructo/fundacoes/blocos/tirante_corte.py`: γf·∫max(σn, 0) dA abaixo do centro da seção (`solido.secao`) contra o
  Blévot (`bielas.blevot`) com Nd = γf·P. Automático para um pilar no centro de 2 estacas ou de 4 em quadrado (o corte
  paralelo ao lado atravessa dois tirantes de lado); fora disso, o motivo. Dados à mão (P, e, ap, d) pela fórmula de 2
  estacas, como nas referências. Não é verificação do bloco.
- Aba na janela do bloco flexível: corte x/y e posição (padrão: plano pelo pilar), γf, «Blévot à mão», tabela com o
  tirante do sólido, o centro da tração, o Blévot e a razão; forças em tf.
- No bloco de 4 estacas do teste (e = 1,5, h = 1,1, P = 2000 kN): sólido 1,21 × Blévot.

Testes: `tests/test_blocos_tirante_corte.py` (5; oráculos à mão do Blévot para 2 e 4 estacas; o sólido é γf vezes a
tração da seção).
