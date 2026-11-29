## 29/11/2026 — P.12c-escada3 Escada lisa: negativo das pontas por cálculo

- Motor (`aplicacoes/escada_lisa_calculo.py`): `vinculo_pe` e `vinculo_topo` («apoiado» ou «engastado»);
  `momentos_de_engaste` (método das forças, Simpson por pedaço, exato para o integrando cúbico) com o peso 1/cos α no
  lance; `NegativoPonta` por ponta com Md, camada (mínimo da Tabela 19.1 de borda sem continuidade ou de negativa),
  ponto de momento nulo, ℓb,nec e extensão ao longo da barra (x0/cos α + 1,5·d + 10φ, 19.4.1 e 18.3.2.3.1);
  cortante pela envoltória e VRd1 também com o negativo engastado; positivo e flecha do biapoiado. Item 8 do D-891.
- Revisor independente: reprovou a 1ª versão (aℓ = d em vez de 1,5·d da laje sem estribos; x0 em projeção somado a
  comprimentos ao longo da barra; VRd1 só com o positivo; coluna Situação cortada). Corrigido; o oráculo do pé
  engastado foi refeito pela norma (19.4.1), não pelo código.
- Testes [C] (`tests/test_escada_negativo_pontas_p12c.py`, 10): pontas apoiadas (ø5 c/16, 0,5307 m); pé engastado
  (pℓ²/8, x0 = ℓ/4, extensão 1,1009 m, Vd = 5/8·pℓ·1,4); biengastada (pℓ²/12, x0 = 0,2113ℓ, VRd1 com o negativo); patamar no pé espelha o do topo; engaste de carga
  parcial com EI constante (fórmulas fechadas, biengastada e engastada-apoiada); rigidez variável simétrica
  (X = ∫M0·w/∫w = 1,5); compatibilidade com patamar; vínculo inválido; propriedade (Hypothesis).
- Tela: seção «Pontas» (pé e topo, apoiada ou engastada); linhas «Negativo do pé/topo» com Md, As,mín, bitola,
  espaçamento e extensão (dica com x0 e ℓb,nec); nota do lance mais curta (não cortava mais o texto); colunas da
  tabela pelo conteúdo. Capturas `docs/capturas/P12c-escada3-apoiadas.png` e `P12c-escada3-engastadas-patamar.png`.
- Pendência: P.12c-escada4, ligar o motor ao detalhamento da escada do modelo (a N2 segue por arranjo).
