## 20/12/2026 — IU.F145: vista 3D e seleção do Delete depois do quadro da planta

Frente do modelador. No notebook, com o 3D aberto, apagar viga no LAZER da OBRA-7 importada dava 83 ms e mover viga
64 ms. Na nuvem (obra importada com `tools/emitir_obra.importar`, `medir_modelador.py ... 3d 06-LAZER`, CPU): comando do
apagar 44 ms = ajuste das lajes 12 + histórico 9 + 3D (`Cena3D.aplicar`) 13 + seleção limpa no 3D 5, e o desenho do 3D
(VTK) entrava antes do quadro da planta.

**O que mudou:** `EditorEmConstrucao.aplicar_diferenca` aplica primeiro nas plantas; se a planta ficou em duas etapas
(IU.F105), `Vista3D.aplicar(dif, depois_do_quadro=canvas.depois_de_pintar)` guarda a diferença na fila da vista
escondida e a aplica logo depois do quadro da planta (200 ms sem quadro), na mesma ordem. O Delete limpa a seleção pela
`_selecionar_depois_do_comando_em_duas_etapas`: plantas na hora, árvore/painel/3D depois do quadro (o mesmo caminho do
clique, IU.F115, com a planta do comando). `ESTRUCTO_3D_DEPOIS_DO_QUADRO=0` desliga.

**Medido (nuvem, LAZER, 3D, n = 12, total até o quadro da planta):** apagar viga 126 → 37 ms (comando 44 → 27), mover
viga 108 → 30 ms. O 3D chega uma volta da tela depois, com a mesma cena.

**Provas:** `tests/test_3d_depois_do_quadro_iu_f145.py` (sem as duas etapas a cena muda na hora; com elas, antes do
quadro a cena é a de antes e a planta já está sem a seleção, e depois é a mesma cena do caminho de sempre, prisma a
prisma; dois Delete no mesmo quadro; desfazer; desligado aplica na hora).

**Largado:** IU.F144, `VazioLaje` imutável com a cópia funda devolvendo o próprio vazio (−2,6 ms no domínio): quebra o
contrato dos testes IU.F107/M3 (vazio copiado independente) e testes que mudam o vazio no lugar; patch em
privado/DESEMPENHO/IU-F144-vazios-imutaveis-largado.patch.

**Pendências:** ajuste das lajes ~12 ms no mover e no apagar (eixos dos painéis 2×, divisão das lajes, apoio e
cobertura das lajes perto); medir no notebook.
