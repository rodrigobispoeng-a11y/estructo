## 04/12/2026 — IU.F4 corte esquemático na folha com escala livre e texto fixo; sem cópia de desenho na folha

Pedidos do Eng. Rodrigo (04/12/2026, 18h22–18h56 Cuiabá): corte esquemático na folha a ~60 % do tamanho; escolher
qualquer escala pelo botão direito com o texto sempre com 2 mm impressos; não deixar duplicar um desenho nas folhas.

- `corte_esquematico.exportar_dxf(..., escala, texto_mm)`: com escala, as letras saem com `texto_mm` impressos e o
  título com o dobro, logo acima do nível mais alto. A tela (Dados do edifício) não muda.
- Critério de pranchas novo `escala_corte` (1:250 padrão). Gerar detalhamento começa nela; não cabendo, a área
  reservada cresce até A4 e só então o corte passa à escala seguinte. No edifício do Rodrigo: 1:200 com área ampliada
  → 1:250 na área padrão.
- Menu do botão direito da vista na folha: «Escala…» (qualquer 1:N). No corte, o desenho é refeito na escala nova
  com o texto fixo, numa ação de desfazer. Antes de emitir, o corte é refeito na escala da vista.
- «Copiar» saiu do menu da vista; `comandos.criar` recusa uma segunda vista do mesmo documento.
- Testes: `tests/test_corte_escala_livre_04_12.py` (5), menu em `test_folha_navegacao_25_11`, campo novo em
  `test_criterios_pranchas`.
- Capturas: `docs/capturas/iu-f4-corte-antes-depois.png`, `docs/capturas/iu-f4-corte-escala-livre.png`.
- Pendência: em escalas muito pequenas (1:500 num prédio de 9 níveis) as cotas de pé-direito somem por falta de
  espaço, como antes; a chamada de detalhe ampliado ficou com a thread própria.
