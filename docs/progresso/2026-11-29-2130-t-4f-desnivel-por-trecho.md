## 29/11/2026 — T.4f Desnível do topo da viga por trecho (D-798)

Pedido (coordenador, 29/11/2026, seguindo a recomendação do cartão da D-798): guardar o desnível da viga por trecho,
como a seção (`secoes_trecho`), com teste na V209 do Guilherme-Anna, mantendo iguais as vigas de desnível único.

O que mudou:
- `modelo/elementos.py`: chave opcional «dfs» em cada entrada de `Viga.secoes_trecho`; `dfs_do_trecho`,
  `tem_desnivel_por_trecho`, `trechos_ao_longo` ((s, b, h, dfs) por mudança) e `trecho_em`; validação do «dfs» e erro
  com rampa (`dfs_fim`) junto.
- `tqs/importar_ldf.py`: o «DFS» de cada trecho do DIMENSOES vai para o trecho; o desnível da viga é o do maior
  comprimento (como antes); sai o aviso «fica X cm na viga inteira». O «DFS» dos nós continua valendo sobre o do trecho.
- `analitico/portico.py`: `viga_no_trecho` traz o dfs do trecho; a barra fica no centroide abaixo do topo do trecho.
- `geometria/solidos.py`: o prisma do trecho com entrada em `secoes_trecho` sai com b, h e topo dele (antes o 3D
  ignorava a seção do trecho também).
- `planta.py` e `estructo_ui/planta/desenho.py`: a seção do trecho leva o desnível no círculo; no trecho do título vai
  sob a face de baixo.
- `tqs/formas_dxf.py` (desníveis do trecho na conferência), `aplicacoes/pilares_do_modelo.py` (tirante), `tqs/ida.py`
  e `vigas/entrada.py` (avisos).
- `tools/capturar.py`: capturas `d798_v209_planta` e `d798_v209_3d` (pasta do TQS por ESTRUCTO_PASTA_TQS, fora do
  repositório).

Testes: `tests/test_d798_desnivel_por_trecho.py` (10, oráculo à mão no cabeçalho) e os da importação, planta, 3D,
pórtico, vigas, grelha e TQS (≈1.100, todos passam). Importação completa do Guilherme-Anna antes × depois: só a V209
muda (e some o aviso dela).

Pendências: degrau do topo no detalhe da viga (aviso na Central); ida ao TQS com seção e DFS por trecho; resposta do
Eng. Rodrigo ao cartão da D-798.
