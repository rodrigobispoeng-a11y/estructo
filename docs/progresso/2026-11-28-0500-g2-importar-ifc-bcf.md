## 28/11/2026 — G.2: «Importar IFC» e BCF 2.1 na ribbon BIM (thread «Visualizador 3D», 05h00 UTC)

## Pedido
Eng. Rodrigo (28/11, «Siga para o próximo item»): os botões BIM › Importar IFC e BIM › BCF, que estavam em construção.

## O que mudou
- Importar IFC: abre o 3D da compatibilização (painel «Modelos») e pede o arquivo e a disciplina, como o «Carregar
  IFC» do painel; o IFC entra na mesma origem da estrutura.
- `estructo/bim/bcf.py` (sem Qt): BCF 2.1 da buildingSMART (.bcfzip com `bcf.version` e, por tópico, `markup.bcf`,
  `viewpoint.bcfv`, `snapshot.png`), elementos na ordem dos esquemas markup.xsd e visinfo.xsd. Item → Topic (GUID =
  id, status Pendente/Em análise/Resolvida/Cancelada = Open/In Progress/Resolved/Closed, disciplina no Labels,
  categoria no TopicType), comentários → Comment, câmera → Perspective/OrthogonalCamera, corte → ClippingPlanes
  (Direction = −normal, aponta para o lado invisível), setas e linhas → Lines.
- Importar BCF: tópico com o GUID de um item atualiza o status e soma só os comentários novos; tópico novo vira item
  da disciplina do rótulo EST × … ou da escolhida; numa alteração com desfazer (`SubstituirAnotacoes`); captura gravada
  na pasta das capturas. Namespaces e status de outros programas (Active, Closed, Done…) são aceitos.
- Ribbon: menu BCF (Exportar/Importar), dicas e ícone novo `importar_bcf`.

## Testes
`tests/test_bcf.py` (oráculos à mão: câmera em (10, 0, 0) → CameraDirection (−1, 0, 0); corte z = 3 mantendo o lado de
baixo → Direction (0, 0, +1); caixa 0–2 → seis planos; BCF escrito à mão como o de outro programa),
`tests/test_bcf_tela.py` (Importar IFC pela ribbon com a parede do test_ifc_disciplinas; exportar e importar pela janela,
reimportação sem duplicar, desfazer, arquivo ruim).

## Pendências
O BCF não leva a visibilidade dos componentes (IFC GUID dos elementos da estrutura ainda não são estáveis) nem as
nuvens e textos das marcações (a 2.1 só tem linhas). PR depois do #676 (ramo local bcf).
