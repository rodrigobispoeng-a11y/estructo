## 24/11/2026 04h00 — Revisão de otimização, item 7: medida de planta, global e emissão

**O que mudou.** Novo `tools/medir_desempenho.py`, que mede no mesmo projeto e na mesma máquina:

- abrir o `.estr`;
- carregar e redesenhar a planta de cada pavimento (`VistaPlanta`);
- o global «Esforços e armaduras» com detalhamento, passo a passo;
- a emissão de todas as folhas (DXF e PDF) numa pasta temporária.

Grava um JSON com a máquina e os tempos.

**Medida na nuvem.** Máquina virtual com 4 processadores lógicos e o edifício-modelo de 23/11 (5 pavimentos,
12 pilares, 27 vigas, 23 lajes, 26 folhas). Outras suítes de teste rodavam ao mesmo tempo, então os números servem
só como ordem de grandeza.

| Etapa | Tempo |
|---|---|
| Abrir o arquivo | 0,58 s |
| Planta: carregar / redesenho | 0,04 a 0,41 s / 0,04 a 0,11 s (135 a 409 itens) |
| Global (4 processos) | 1 375 s (73 documentos) |
| · pilares | 1 208 s |
| · pórtico | 121 s |
| · vigas | 120 s |
| · sapatas | 26 s |
| · detalhamento | 19 s |
| · blocos | 0,5 s |
| Emissão (26 folhas, 52 arquivos) | 23,7 s |

**Leitura.**

- A planta e a emissão não são gargalo.
- O global é dominado pelos pilares (88 %), como na nota do #571, em que o gargalo é a integração da seção.
- O próximo ganho está no dimensionamento dos pilares, não na tela.

**Pendência.** Rodar no Predator depois do #585 (processos de trabalho, D-560):

    .venv\Scripts\python tools\medir_desempenho.py <arquivo.estr>
