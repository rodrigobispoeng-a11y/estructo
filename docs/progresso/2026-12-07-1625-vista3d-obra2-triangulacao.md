## 07/12/2026 — Vista 3D da OBRA-2: triangulação robusta e peça ruim isolada

Achado da comparação de emissão em lote: ao abrir a OBRA-2 a vista 3D levantava
`ValueError: polígono não triangulável (auto-interseção?)` em `triangulacao._cortar_orelhas` (renderer_vtk._montar →
malha_de_prismas → _peca). Com tela (X virtual) o programa fechava ao mostrar a janela principal; sem tela, a vista
ficava vazia com o erro.

Causa: o prisma das nervuras de uma laje treliçada tem as nervuras ligadas por uma «espinha» de largura < 1 µm que as
pontas das nervuras atravessam por ~0,5 µm (auto-interseção). Só o contorno já falhava, sem os furos.

O que mudou:
- `triangulacao.triangular_aneis`: `triangular_robusto` (cai na decomposição trapezoidal quando o corte de orelhas
  recusa ou a área não bate) com os pontos começando pelos vértices dos anéis, como `triangular`; polígono comum sai
  bit a bit igual.
- `malha3d._peca` usa `triangular_aneis` (as paredes do prisma continuam pelos índices dos anéis).
- `malha3d._peca_ou_vazia`: a peça que ainda assim falhar sai vazia e vai para o registro; `_malha_de_prismas` e
  `cena3d.preparar` (abrir projeto) usam ela, então uma peça nunca derruba a vista.

Testes: `tests/test_vista3d_obra2_triangulacao.py` (contorno real transladado, pente sintético com área 0,81 m² à mão,
igualdade com `triangular` no polígono comum, peça com erro não derruba a malha).

Pendência (fora deste item): a geração das nervuras da treliçada importada produz a espinha sub-µm; vale olhar na
frente da importação TQS se o contorno deveria sair em nervuras separadas.
