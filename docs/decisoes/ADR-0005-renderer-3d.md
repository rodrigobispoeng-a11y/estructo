# ADR-0005 — Renderer 3D
Estado: Aprovado por Eng. Rodrigo em 09/11/2026: **VTK** (caminho do ensaio aprovado em 08/11/2026) | Proposto em: 08/11/2026 | Gate: G02

## Problema
O 3D faz parte do lançamento (PLANEJAMENTO 5) e depois vira o visualizador de armaduras e de
modelos federados (14). As metas provisórias (1.2, O2 e O3) são:

- edição → 3D em até 100 ms por elemento e 500 ms por replicação de pavimento tipo;
- cerca de 60 quadros/s no conjunto de 10 mil barras, com p95 e p99 registrados;
- seleção em até 100 ms, inclusive de uma barra fina entre muitas e depois de um corte;
- corte, isolamento, transparência e ocultar sem travar;
- RAM como métrica de aceite, porque o Predator tem 16 GB.

O critério decisivo (14.3) é a latência edição→imagem com atualização por diferença, não o FPS de
uma demonstração.

## Alternativas consideradas
1. **VTK (BSD-3) dentro do Qt** com `QVTKRenderWindowInteractor`. Biblioteca madura de
   visualização científica, wheels para Windows e Python 3.13. Tem planos de corte, picking por
   hardware (`vtkHardwareSelector`), instâncias (`vtkGlyph3DMapper`) e LOD. Roda no mesmo processo
   do Python, sem ponte. Pacote grande (≈ 100 MB) e API verbosa; muitos atores separados ficam lentos,
   então elementos iguais precisam ser agrupados em lotes.
2. **QWebEngine com three.js (MIT; QtWebEngine é LGPL no PySide6-Addons).** A família já usa
   three.js (MuroCalc). Bom ecossistema de controles de câmera e corte. Roda em outro processo
   (Chromium): cada diferença atravessa uma ponte (`QWebChannel`) em JSON, e a seleção volta pelo
   mesmo caminho. Pacote maior (Chromium) e duas linguagens no projeto.
3. **pygfx/wgpu-py (BSD-2).** Moderno (Direct3D 12 ou Vulkan), no mesmo processo e com Qt.
   Ainda antes da versão 1.0, com API mudando. Fica como terceiro candidato se os dois primeiros
   falharem numa meta.
4. **OpenGL próprio (QOpenGLWidget e moderngl, MIT).** Controle total, mas todo o resto (picking,
   corte, transparência ordenada, LOD) seria escrito do zero.
5. **Excluídos.** Qt Quick 3D é GPL ou licença comercial da Qt. Qt 3D está marcado como obsoleto no Qt 6. O
   visualizador oficial do Trimble Connect não atende o uso offline nem a atualização a cada edição
   (14.3); fica só como verificador externo de IFC.

## Evidências
Ensaio I.2 rodado no Predator em 09/11/2026: `docs/hardware/ensaio-renderer.md`. Os dois candidatos cumprem as
quatro metas provisórias; o VTK usa menos RAM e a devolve ao descarregar, abre mais rápido e roda sem ponte; o
three.js atualiza só o trecho editado (no VTK, o lote inteiro). Proposta: VTK com um lote por pavimento e tipo


Capturas visuais lado a lado (mesmo edifício, câmeras, cores e luz, com suavização, arestas, oclusão ambiente,
transparência, corte e seleção) em `docs/hardware/capturas-renderer/`, geradas por `tools/ensaio_renderer/capturas.py`:
aparência praticamente empatada; em coordenadas UTM o VTK fica correto e o three.js deforma o modelo sem
deslocamento manual da origem.

O ensaio I.2 mediu:

- conjuntos sintéticos de 1 mil, 10 mil e 100 mil elementos (extrusões e barras), mais um edifício
  de 10 pavimentos gerado pelo modelador;
- o mesmo percurso de câmera repetível nos dois candidatos;
- medidas: primeira imagem, tempo de quadro mediano, p95 e p99, latência de atualização de um
  elemento e de um pavimento, latência de seleção, corte, RAM e VRAM;
- rodado no Predator Helios 300 (hardware de referência) e registrado em
  `docs/hardware/ensaio-renderer.md`.

## Restrições
- Uso comercial fechado: VTK (BSD), three.js (MIT), pygfx (BSD) e QtWebEngine (LGPL, ligação
  dinâmica como o resto do PySide6) são compatíveis.
- Windows 11 e o hardware de referência.
- A atualização por diferença vem do domínio (ADR-0004 e G01). O renderer só consome diferenças.
- Os testes do CI rodam sem GPU. A camada do renderer fica atrás de uma interface pequena
  (`Cena3D`: aplicar diferença, selecionar, cortar, câmera), com um renderer nulo para os testes.

## Escolha proposta
Fazer o ensaio I.2 com **VTK** e **QWebEngine com three.js** e escolher pelo resultado medido.
A inclinação antes do ensaio é o VTK, por rodar no mesmo processo (sem ponte em cada diferença) e
por já trazer picking, corte e instâncias. Se o VTK falhar numa meta e o three.js não, a escolha
muda.

## Decisão
Aprovado pelo Eng. Rodrigo em 09/11/2026 (cartão de decisão): **VTK 9.5.2 dentro do Qt** (`QVTKRenderWindowInteractor`),
atrás da interface `Cena3D`. Elementos agrupados em lotes (um por pavimento e tipo de elemento), seleção pelo
`vtkHardwareSelector`, corte por plano no mapper, coordenadas em precisão dupla. O three.js não entra na pilha
do desktop; se o G14V precisar de visualização no navegador, a escolha é revista lá.

## Consequências
- Entra uma dependência grande (VTK ou PySide6-Addons), registrada em `requirements.txt` e em
  `docs/inventario/LICENCAS.md`.
- Os comandos de 3D do shell (Ver › Vista 3D e o 3D do modelador), hoje sem vista, passam a abrir a `Cena3D`.
- O G14V (visualizador completo, federação IFC) usa o mesmo renderer.

## Condição de revisão
Rever se o renderer escolhido não cumprir as metas do G05A ou do G14V no Predator, ou se a
licença de algum componente mudar.
