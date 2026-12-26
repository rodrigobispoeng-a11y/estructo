## 25/12/2026 — MET.30b Vistas e cortes novos no editor das peças metálicas, e refazer do modelo

Continuação da MET.30, aprovada pelo Eng. Rodrigo em 25/12/2026.
Telas da MET.30b aprovadas por ele em 25/12/2026, às 20h47 UTC.

- «Criar corte»: dois pontos dizem por onde passa o corte, um terceiro o lado para onde se olha; a janela pede letra, profundidade, escala e o que
  sai no corte, com a amostra ao lado. As marcas do corte entram na vista de origem.
- «Criar vista»: frente, trás, cima, baixo, pontas ou perspectiva, com ou sem ocultas, cotas e marcas. «Mover vista» leva a vista com tudo o que é
  dela. A vista criada tem escala própria, e a cota feita nela mede a peça em mm.
- «Refazer do modelo»: a peça volta do modelo de agora; cotas, símbolos, marcas, textos e vistas postos à mão ficam, presos à vista e ao ponto da
  peça de cada um. O que perdeu a peça fica no lugar e sai num aviso. Uma ação do desfazer.
- «Detalhar elementos» segue sem passar por cima do desenho editado (D-391): ele fica com ⚠, e quem refaz é o projetista.
- Código: `aplicacoes/metalica_vistas_da_peca.py`, `aplicacoes/metalica_refazer.py`, `desenho/projecao_metalica.py`, `janelas/desenho_metalica.py`.
- O desenho gerado não muda: os do galpão sintético saíram iguais aos de antes.

Oráculos: posições e medidas do corte e da vista por conta à mão na seção do perfil. Capturas por `tools/bench/capturar_met30b.py`.

**Pendências:** o conjunto que muda de marca fica com o nome antigo no desenho, com aviso. Tags que leem a espessura e a dimensão, chamadas geradas
que se movem pelos pontos e mais ferramentas de solda são a MET.30c.
