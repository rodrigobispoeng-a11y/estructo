## 10/12/2026 — rev-V1..V4: viewer em arquivos de origem; caches do IFC e das miniaturas com limite

Revisão do código inteiro, lote 1, item (11) (relatório «Revisão do código inteiro, etapa 1», achados V1–V4).

- **V1**: `estructo/bim/viewer/viewer.html` (~800 linhas, CSS + marcação + todo o JavaScript num arquivo só) passa a
  ser montado a partir de `estructo/bim/viewer/fonte/` (20 partes numeradas: estilo, corpo, carregador, base, abas,
  pranchas, WebGL, shaders, câmera, desenho, coordenação, toque, medidas, ficha, mouse…) por `tools/montar_viewer.py`.
  O HTML montado é igual byte a byte ao anterior e continua no repositório (o programa lê ele).
  `tests/test_viewer_fonte_v1.py` pega quem mudar o HTML sem a fonte (ou o contrário).
- **V2**: na função `tubos` do viewer, a variável local `esc` (produto escalar) sombreava o `esc` global que escapa
  HTML; renomeada para `prodEscalar`. Sem mudança de comportamento.
- **V3**: `bim/leitura_ifc.py` guardava toda versão de todo IFC já lido (malhas + arquivo do IfcOpenShell aberto).
  Agora fica só a versão atual de cada arquivo, até 8 arquivos (o usado há mais tempo sai), e `esquecer()` solta tudo
  ao trocar de projeto (`definir_projeto`).
- **V4**: as miniaturas dos detalhes (`estructo_ui/folha/miniatura_documento.py`) ficam limitadas às 200 usadas por
  último.
- Testes: `tests/test_viewer_fonte_v1.py`, `tests/test_caches_limitados_v3_v4.py`; os testes do viewer, do IFC de
  coordenação e das miniaturas passam sem mudança.
