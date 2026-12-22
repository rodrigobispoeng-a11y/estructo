## 21/12/2026 — IU.F160: o recorte do 3D deixa de fora o pilar vizinho que não mudou

Frente do modelador (continuação do IU.F159). No notebook (medida do IU.F159, A/B em worktrees, OBRA-7 do notebook,
LAZER) o recorte do apagar viga custava 47–156 ms de CPU e 87–900 ms de parede na linha de fundo, que cede a vez à tela.

**Medida (`recorte_apagar_viga.py`, sem tela, OBRA-7 importada, LAZER, V423):** 6 elementos afetados e 502 prismas
recortados, 463 deles de pilares: o pilar vizinho da viga apagada era recortado inteiro, todos os lances do edifício.

**O que mudou:** `Cena3D.aplicar` tira dos elementos a recortar os vizinhos que só têm prismas de pilar e não estão na
diferença. O pilar não é recortado por ninguém: em `encontros.ganha` ele tem a prioridade 0 e pilar com pilar não se
recortam; `ganha_em_parte` é só de vigas; os cortes em 3D (`CORTADORES_3D`) têm como alvo a viga alavanca e a escada;
`fechar_cantos` só mexe em vigas; `_aparar_estacas` só em estacas; e `marcar_emendas` só olha os lances do próprio
pilar. O recorte dele só muda quando ele mesmo muda (aí ele está na diferença).

**Provas:** `tests/test_recorte_pilar_vizinho_iu_f160.py` (a viga apagada ou movida não recorta os pilares em que
encosta, o pilar movido sim; a cena é a de abrir o projeto de novo e o desfazer volta à do começo; falha na main no
conjunto dos recortados). `tools/bench/recorte_pilares_iguais.py`: a cena editada comando a comando igual à do edifício
inteiro recortado de novo em 10 obras (OBRA-1, OBRA-2, OBRA-3, OBRA-7 e mais seis da emissão; ~840 passos de executar,
desfazer e refazer), sem diferença com ou sem o corte. Testes do 3D, da cena, dos encontros e do IFC passam.

**Medida (nuvem):** recorte sem tela 29 → 19,5 ms (alvos 502 → 39 prismas). Na tela, A = main × B (com o IU.F159),
A/B/A/B, n=8: CPU do recorte apagar viga 28–33 → 20–22 ms, mover viga 32–35 → 28–29; a parede segue ~120 ms na nuvem
(a linha de fundo espera a tela). O resto do recorte é `fechar_cantos` e o índice sobre o edifício inteiro.

**Pendência:** medida no notebook.
