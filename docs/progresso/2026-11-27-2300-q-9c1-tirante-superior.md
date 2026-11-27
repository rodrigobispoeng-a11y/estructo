## 27/11/2026 — Q.9c1 tirante superior entre pilares

- O que mudou: `armacao.tirantes_superiores` (As pela maior soma num corte, faixa pela seção do pilar) e
  `as_superior_total`; `necessidades` deixa de recusar o tirante superior tracionado (suspensão e arranque
  tracionados continuam recusados); malha superior (`armar`, bloco maior, poligonal) e ramo de cima dos estribos do
  bloco de 2 estacas com essa área; `nos.verificar` ancora o tirante superior do nó à face, aderência pela 9.3.1
  (`boa_aderencia`), α = 1; `ancoragem_detalhada` usa a bitola da malha superior detalhada.
- Teste: `tests/test_blocos_tirante_superior.py` (estática à mão: H = 285,71 kN, As = 6,571 cm²; ℓb,nec 1,0763 m em má
  aderência e 0,7534 m em boa; distâncias à face). `test_necessidades_recusa_envoltoria_incompleta` passa a usar a
  suspensão como exemplo de recusa.
- Desenho: nenhuma peça nova; o bloco com tirante superior, antes recusado, sai no formato já aprovado.
- Pendências: D-668 (faixa e ancoragem, hipóteses conservadoras); tirante entre arranques sem ancoragem verificada.
