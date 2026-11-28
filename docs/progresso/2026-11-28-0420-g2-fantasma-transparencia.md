## 28/11/2026 — G.2 fatia 2: modo fantasma e transparência de todos os modelos (thread «Visualizador 3D», 04h20 UTC)

## Pedido
Eng. Rodrigo (28/11, «Aprovado. Siga para o próximo item»): os dois botões da barra marcados «em construção: fatia 2».

## O que mudou
- `Cena3D.definir_fantasma` / `definir_opacidade_modelos` / `fantasmas()` (sem Qt); `OPACIDADE_FANTASMA` 0,08.
- Renderer VTK: com o fantasma, o que está oculto ou fora do isolamento vai para o lote de contexto (fora do clique),
  opacidade 0,08 e aresta a 30 %; a transparência dos modelos multiplica a opacidade de cada elemento (opaco, do
  usuário, do material, esmaecido) e manda tudo para o lote transparente (a seção cortada sai, D-29).
- IFC das disciplinas: opacidade do estilo vezes o mesmo fator (`CamadaIFC.definir_fator`).
- Barra: botão fantasma marcável; «Ajustar transparência» com a régua «Modelos» 5–100 % como o tc-14 do Trimble;
  «Reinicializar modelo» desliga os dois. O estado da vista salva guarda `fantasma` e `opacidade_modelos`.

## Testes
`tests/test_fantasma_transparencia.py` (oráculos à mão: 0,35 × 0,5 = 0,175; 0,25 × 0,5; 0,08), mais os da cena, do
renderer, da janela 3D, das vistas salvas e do IFC. `test_secao_cortada_de_costas_nao_aparece` estava desatualizado
desde a caixa verde aprovada (c3fee0b): corrigido no #676 (6a723b1).

## Pendências
PR depois do #676, junto com as Vistas salvas (ramo local).
