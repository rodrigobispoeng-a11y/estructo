## 29/11/2026 — P.12c-escada4: o cálculo da escada lisa no detalhamento do modelo

- `estructo/aplicacoes/escada_lisa_dimensionamento.py`: lance do modelo → dados da calculadora (vão entre eixos dos
  apoios, patamar pela sobra, cargas e vínculos do modelo) → motor `escada_lisa_calculo` → bitolas e espaçamentos pelo
  `esc:dim-lance` da rotina de escadas (D-541), com os As do motor. Avisos do cálculo na Central (`escada_lisa.documentos`).
- `escada_aplicacao.dados_da_escada`: detalhe novo da lisa reta sai pelo cálculo (`ParametrosEscada.calculado`); arranjo
  calculado é refeito ao atualizar do modelo; ajuste à mão na janela tira a marca e é mantido.
- Armação de partida (lance sem apoios no corte): negativa até a extensão calculada (`extensao_negativa`) no lugar de
  1/4 do vão; faixa da planta no meio da negativa.
- Correção: Es em kN/cm² na flecha da escada (αe estava 10 vezes maior; flecha contra a segurança). Oráculo à mão.
- E1 do modelo: ø8 C/15 → ø12.5 C/10 (N1), ø6.3 C/12.5 (distribuição), ø6.3 C/20 (negativa do pé); flecha 6,9 cm não
  atende com h = 12 cm (D-891 item 9, card ao Eng. Rodrigo).
- Testes: `tests/test_escada_dimensionamento_p12c.py` (15, oráculos à mão da rotina e da flecha); d541 e 3D da escada
  fixam o arranjo de partida explícito (os oráculos deles são para ø8 C/15).
- Capturas: `docs/capturas/P12c-escada4-e1-antes-depois.png`, `P12c-escada4-e1-x-rotina.png` (rotina no simulador com
  as mesmas barras).
- Pendências: extensão calculada onde a rotina não alcança (card), h da E1 (card).
- Revisor independente (1ª rodada REPROVADA, corrigido): motor que recusa o lance agora avisa «SEM verificação» na
  Central (antes voltava ao ø8 C/15 em silêncio); «Atualizar do modelo» da janela refaz o arranjo calculado; aviso
  quando nenhuma bitola até ø20 atende; ψ2 = 0,4 com a acidental padrão de acesso público (como a rotina); rótulo da
  janela; testes do caso recusado, do patamar no meio e da janela no caminho calculado.
- Decisões do Eng. Rodrigo (cartões, 29/11 17h16 UTC): manter os comprimentos da rotina com o aviso; subir a E1 do
  modelo para 17 cm numa fatia à parte (P.12c-escada5).
- (29/11 17h24 UTC, pedido do Eng. Rodrigo) gancho da N1 no pé PARA BAIXO, dentro da viga do pé (a rotina dobra para
  cima); só com viga/pilar no pé com altura para o gancho; oráculos do ponto do gancho refeitos à mão (d541, 3D).
  Captura `docs/capturas/P12c-escada4-e1-gancho-pe.png`.

## 29/11/2026 — P.12c-escada4: N1 do pé numa única dobra

Pedido do Eng. Rodrigo (29/11, 17h28 UTC): sem patamar inferior e com viga no pé que tenha altura, a N1 segue
inclinada até a viga e desce numa única dobra, sem o trecho horizontal da rotina. E1: (7, 549, 7) C=563. Os casos da
rotina sem patamar inferior ganham Δx·(u − 1) à mão (test_escada_rotina_d541). Captura:
docs/capturas/P12c-escada4-e1-dobra-unica-pe.png.
