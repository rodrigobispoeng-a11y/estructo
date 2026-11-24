## 24/11/2026 05h00 UTC — T.5N3c Armação das lajes importada dos desenhos do TQS

- `estructo/tqs/dwg_ferros.py`: comprimentos variáveis (quantidade em 0x1B8 e os doubles antes das faixas),
  espaçamento do ferro distribuído (0x68) e o deslocamento dos campos quando o ferro tem texto próprio (ARN0003V N6).
  Todos os desenhos ARP/ARN, vigas, pilares e blocos do Mod-Padrão lidos sem aviso.
- `estructo/tqs/armadura_lajes.py`: `ler_planta` (ARP/ARN H e V da pasta da planta; vertical numerada depois da
  horizontal, D-526) e `ferros_da_planta` (ferro da planta no ponto e no ângulo do TQS, dobras rebatidas como as do
  Estructo, faixa com espaçamento e quantidade, C=VAR).
- `Pavimento.armadura_lajes_tqs`; `laje_desenho.documento` desenha a face importada com os ferros do TQS;
  `edificio_pasta.armaduras_das_lajes` lê na importação.
- Mod-Padrão (Tipo): plantas positiva e negativa com os ferros do TQS sobre a forma importada (capturas em
  /mnt/project-files/estructo/importar-tqs/10-laje-*.png).
- Testes: `tests/test_tqs_armadura_lajes.py` (5) e um ferro de laje sintético em `tests/test_tqs_dwg_ferros.py`.
- Pendente: captura de uma planta de lajes do TQS para conferir (D-526); T.5N3b blocos e sapatas depende de importar a
  geometria dos blocos do TQS; T.5N3d trava no editor do pilar.
