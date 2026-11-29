## 28/11/2026 — Perspectivas móveis na folha, com escala própria e chamadas à mão

Pedidos do Eng. Rodrigo (28/11/2026 15h30–15h31 Cuiabá): «Permita mover as vistas 3D na prancha para melhor ajuste»,
«Inclusive alterar a escala», «Adicionar linhas de chamada».

O que mudou:
- `perspectivas_folha.documento` marca a figura de cada objeto; `separar` faz um documento por perspectiva (imagem,
  chamadas e os detalhes ampliados cuja região está nela) e um do título. A folha monta todos na mesma origem (a
  montagem fica igual) e cada um se arrasta e troca de escala sozinho, como qualquer desenho da folha.
- `perspectivas_folha.trocar_escala`: a escala da vista e a do documento juntas (um Ctrl+Z); imagens e linhas mudam
  de tamanho, os textos ficam com a mesma altura impressa. A caixa «Escala da vista» da folha usa isso.
- Conflito e aviso de sobreposição entre perspectivas só pelas imagens gerais (`folha._sobrepoe`): as chamadas e
  os detalhes de uma passam pela caixa envolvente da outra, como na prancha 001. A NOTA e o pavimento isolado não
  avisam mais «sobre as notas» (o lugar deles).
- Editor do documento da perspectiva (duplo clique na folha): a imagem no fundo (esmaecida no fundo preto) e o
  «Texto com chamada» igual às chamadas da folha (linha com ponto, altura do estilo, caixa alta).
- Testes: `tests/test_perspectivas_folha.py` (escala 1:N → 1:2N: imagem com metade do tamanho, textos iguais;
  mover; conflito só pelas imagens; chamada à mão).
- Capturas: `docs/capturas/VIS-perspectivas-folha-antes.png`, `VIS-perspectivas-folha-movida.png` (posterior
  esquerda em 1:192, movida), `VIS-perspectiva-editor-chamada.png`.

Pendências: ok visual do Eng. Rodrigo (RV-726).
