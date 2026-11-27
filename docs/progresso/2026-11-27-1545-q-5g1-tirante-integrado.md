## 27/11/2026 — Q.3e fechado e Q.5g1: tirante pela integração das tensões do sólido

## O que mudou
- Q.3e marcado: o sólido próprio já tem patch, viga de Timoshenko, Bavaresco e estacas como molas (#556).
- `solido.Secao.tracao_inferior`: tração abaixo do centroide da seção.
- `blocos/integracao.py`: maior tração do fundo em cada direção, na largura toda e por faixa de linha de estacas, e
  As = T/fyd (D-651).
- Testes: viga esbelta à mão, T = 1,5·M/h a 3 %; faixas de influência à mão.

## Pendências
- Q.5g2: mostrar no visualizador e no quadro com B2 e B3, depois que o #635 entrar.
- D-651 aguardando o Eng. Rodrigo.
