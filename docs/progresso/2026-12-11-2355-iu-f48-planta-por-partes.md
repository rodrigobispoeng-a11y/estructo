## 11/12/2026 — IU.F48 planta redesenhada só no que mudou (MS.2)

- Segunda fatia do pedido do Eng. Rodrigo (11/12/2026): modelador sem travamentos nem atrasos, meta de 100 ms por
  comando na OBRA-7. Empilhada no #1434 (IU.F47, MS.1). Ordem decidida por ele: cortar contas repetidas antes.
- `CenaPlanta` (planta/comum.py) grava os itens postos em cada trecho do desenho. `_redesenhar_cena` guarda os itens
  de cada figura com o valor dela; no comando seguinte, com o mesmo contexto (pavimento, vizinhos, escala, cores,
  esquema, unidade, fonte etc.), as figuras de valor igual ficam na cena e só as que mudaram são refeitas, postas no
  lugar delas pela ordem de empilhamento (`stackBefore`). Plotagem, ocultos e isolados desenham inteiro.
- Cotas: cota de valor igual (estilo, desenho e pontos ancorados) fica; o estilo de seleção repinta só o que mudou.
  Título arrastado marca a figura como suja. `referencias` (capturas) calculadas só quando pedidas.
- Domínio, pelo valor e com o mesmo resultado: `planta.paineis` e `figuras_das_cubetas` guardados; `_pontas_nos_pilares`,
  `apoios_da_viga` e `marcas_de_apoio` só com os elementos perto (triagem por caixas); âncoras das cotas e X dos vazios
  guardados.
- Conferido: cena item a item (tipo, Z, ordem, caneta, pincel, texto, caixa) e imagem a 7000 px iguais ao desenho
  inteiro em 13 passos na OBRA-7 e no teste `test_planta_por_partes_ms2.py` (edifício-exemplo, 10 comandos).
- OBRA-7, `DesenhoPlanta.aplicar` (6 mil itens): 0,64–1,08 s → 0,19–0,25 s fora da tela; na janela (3D aberto)
  0,56–0,79 → 0,16–0,22 s. Totais na janela: mover pilar 3,1 → 2,6 s, desfazer 1,8 → 1,1 s, mover viga 2,0 → 1,4 s,
  lançar pilar 1,9 → 1,6 s, grip 1,8 → 1,3 s, selecionar viga 0,51 → 0,39 s.
- Sobra: figuras da planta ~0,1 s (vigas e encontros), marcadores ~0,19 s, estado do projeto ~0,4 s ao desfazer,
  validação 0,3–1,1 s (MS.3), 3D (MS.4).
